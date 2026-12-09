"""
Live web-search lookup (Tavily): do search results tie this sender domain to the company, and do they report it?

On by default whenever TAVILY_API_KEY is set; WEB_LOOKUP=0 switches it off. When a domain or eligible company name exists
but the key, budget, or service is unavailable, an explicit insufficient-information row is returned.
Each analysis spends 3 search credits from the daily budget (basic existence: 1; advanced news: 2).
The budget is `request_budget` "web_search", default 30 credits a day, set with `WEB_SEARCH_DAILY_BUDGET`.
When the key, budget, or service is unavailable, the result says the search could not provide information.

What leaves the server: the sender's registrable domain when available, and the company name only when it carries a legal suffix
(Pvt, Ltd, LLP, Inc, ...). Never the offer text, a person's name, a phone number, an email address or a file.
Free mailbox domains and the domains of known employers are not looked up.

Result (check name "web_lookup"):
  - status 'fail'            at least 2 different other websites have a result whose title or snippet contains a
                             scam-word AND names the claimed domain or the whole company name;
  - status 'pass'            no such results, and (when a domain is available) a result from that domain appeared;
  - status 'insufficient_information'  anything else (nothing found, or fewer than 2 reporting sites).
The row lists at most 3 result links for the person to read. Search results are not stored, cached or logged.
Limits: a search engine can surface unrelated pages that share a name, so this can only raise a review flag; the scoring
step caps its effect and never lets it alone produce high risk.
"""
import json
import logging
import os
import re
import socket
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

from app.services import request_budget
from app.services.domain_verification import ALL_OFFICIAL_DOMAINS, HOSTNAME_RE, registrable_domain
from app.services.env_config import flag_on, float_env
from app.services.identity_tie import LEGAL_WORDS, _tokens
from app.utils.email_domains import is_disposable_mailbox, is_free_mailbox

logger = logging.getLogger(__name__)

CHECK_NAME = "web_lookup"
ENDPOINT = "https://api.tavily.com/search"
CREDITS_PER_ANALYSIS = 3
MIN_REPORTING_SITES = 2
_SCAM_WORDS = re.compile(r"\b(?:scam|scammer|fraud|fraudulent|fake|cheat(?:ed|ing)?|phishing|beware|complaints?|duped)\b", re.I)


def enabled() -> bool:
    return bool(os.getenv("TAVILY_API_KEY")) and flag_on("WEB_LOOKUP")


def _searchable(domain: Optional[str]) -> Optional[str]:
    host = (domain or "").strip().lower()
    if not HOSTNAME_RE.fullmatch(host):
        return None
    reg = registrable_domain(host)[0]
    if not reg or is_free_mailbox(reg) or is_disposable_mailbox(reg) or reg in ALL_OFFICIAL_DOMAINS:
        return None
    return reg


def _shareable_name(company: Optional[str]) -> Optional[str]:
    words = re.findall(r"[A-Za-z0-9&.'-]+", company or "")
    if not words or not any(w.lower().strip(".") in LEGAL_WORDS for w in words):
        return None
    return " ".join(words)[:80]


def _search(query: str, **options: Any) -> Dict[str, Any]:
    body = json.dumps({"query": query, "search_depth": "basic", "max_results": 8,
                       "include_answer": False, "include_raw_content": False, **options}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {os.getenv('TAVILY_API_KEY')}"})
    timeout = float_env("WEB_LOOKUP_TIMEOUT", 10.0, 1.0, 20.0)
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # fixed https host
        data = json.loads(resp.read(1_000_000).decode("utf-8", "replace"))
    if not isinstance(data, dict):
        raise ValueError("Tavily returned an invalid response")
    return data


def _site(url: str) -> str:
    host = re.sub(r"^https?://", "", str(url or "").lower()).split("/")[0].split(":")[0]
    return registrable_domain(host)[0] or host


def assess(domain: Optional[str], name: Optional[str], existence: List[Dict], reports: List[Dict]) -> Dict[str, Any]:
    """Pure decision step over search results (no network)."""
    label = re.sub(r"[^a-z0-9]", "", registrable_domain(domain)[1]) if domain else ""
    name_tokens = _tokens(name) if name else []
    own_site_seen = bool(domain) and any(_site(r.get("url")) == domain for r in existence)
    sites, links = set(), []
    for r in reports:
        text = f"{r.get('title', '')} {r.get('content', '')}".lower()
        names_it = (bool(domain) and domain in text) or (label and len(label) >= 4 and label in re.sub(r"[^a-z0-9]", "", text)) or \
            (name_tokens and all(t in text for t in name_tokens))
        site = _site(r.get("url"))
        if (not domain or site != domain) and _SCAM_WORDS.search(text) and names_it:
            sites.add(site)
            if len(links) < 3:
                links.append((str(r.get("title") or site)[:90], str(r.get("url") or "")[:200]))
    if len(sites) >= MIN_REPORTING_SITES:
        status = "fail"
        details = (f"Web search results from {len(sites)} different websites mention scams or complaints together with "
                   "this sender's website or company name. Search results can be about a different business with a "
                   "similar name, so read them before you decide. Results: " + "; ".join(f"{t} ({u})" for t, u in links))
    elif own_site_seen:
        status, details, links = "pass", "The sender's own website appears in web search results for the company name.", []
    else:
        status, details, links = "insufficient_information", "Web search found nothing that settles this either way.", []
    return {"check_name": CHECK_NAME, "status": status, "score": 0.0 if status == "fail" else 100.0,
            "details": details}


def lookup(facts: Dict[str, Any], sender_domain: Optional[str]) -> Optional[Dict[str, Any]]:
    if not flag_on("WEB_LOOKUP"):
        return None
    domain = _searchable(sender_domain)
    company = facts.get("company_name")
    name = _shareable_name(company.get("value") if isinstance(company, dict) else company)
    if not domain and not name:
        return None
    if not os.getenv("TAVILY_API_KEY", "").strip():
        return {"check_name": CHECK_NAME, "status": "insufficient_information", "score": None,
                "details": "Web search could not run because TAVILY_API_KEY is not configured."}
    if not request_budget.try_spend("web_search", CREDITS_PER_ANALYSIS):
        return {"check_name": CHECK_NAME, "status": "insufficient_information", "score": None,
                "details": "Web search could not run because today's search budget is exhausted."}
    step = "general company search"
    try:
        subject = f'"{name}"' if name else f'"{domain}"'
        domain_context = f' {domain}' if domain else ""
        with ThreadPoolExecutor(max_workers=2) as pool:
            existence_future = pool.submit(_search, subject + domain_context)
            reports_future = pool.submit(_search, f'{subject}{domain_context} scam OR fraud OR complaint',
                                         search_depth="advanced", topic="news")
            existence_data = existence_future.result()
            step = "news search"
            reports_data = reports_future.result()
        existence = existence_data.get("results", [])
        reports = reports_data.get("results", [])
        if not all(isinstance(rows, list) for rows in (existence, reports)):
            raise ValueError("Tavily returned invalid search results")
    except urllib.error.HTTPError as e:
        logger.warning("[WEB_LOOKUP] %s returned HTTP %d", step, e.code)
        return {"check_name": CHECK_NAME, "status": "insufficient_information", "score": None,
                "details": f"Web search could not complete during the {step} (HTTP {e.code}). Check the Tavily key, access, or quota."}
    except (TimeoutError, socket.timeout):
        logger.warning("[WEB_LOOKUP] %s timed out", step)
        return {"check_name": CHECK_NAME, "status": "insufficient_information", "score": None,
                "details": f"Web search timed out during the {step}; try again later."}
    except Exception as e:
        logger.warning("[WEB_LOOKUP] %s failed: %s", step, type(e).__name__)
        return {"check_name": CHECK_NAME, "status": "insufficient_information", "score": None,
                "details": f"Web search could not complete during the {step} ({type(e).__name__})."}
    return assess(domain, name, existence, reports)
