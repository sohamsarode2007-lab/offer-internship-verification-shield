"""
Domain Verification Service

IMPORTANT SCOPE: this checks the domain supplied to it. For pasted text and
document uploads that is the domain CLAIMED in the offer. The /analyze route
uses the parsed From domain for original .eml uploads and reports the body-claimed
domain separately. This module itself does not authenticate message headers.

Checks (in order):
  1. Hostname syntax (regex) - invalid -> insufficient_information, no lookups.
  2. Free mailbox (gmail.com, ...)          -> HARD FAIL
  3. Brand lookalike (tcs-careers.in, ...)  -> HARD FAIL
     (exact brand on a non-official domain; brand as a hyphenated token; edit
     distance 1 for 5-7 char brands, 1-2 for 8+ char brands)
  5. MX record: NXDOMAIN / no MX            -> HARD FAIL
  6. SPF and DMARC TXT records              -> warning only if missing
  7. Creation date < 30 days (RDAP from the registry, then WHOIS) -> HARD FAIL; lookup failure = "age unknown"
     (not counted as a pass).

Overall: any hard fail -> 'fail'; DNS unavailable -> 'insufficient_information';
otherwise 'pass' (warnings listed in details).
"""
import re
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Union, Optional, List, Tuple

import dns.exception
import dns.resolver
from rapidfuzz.distance import Levenshtein

from app.utils.field_utils import get_field_value
from app.services import brand_advisories, careers_page, rdap, web_archive
from app.utils.email_domains import is_disposable_mailbox, is_free_mailbox

logger = logging.getLogger(__name__)

DNS_TIMEOUT_SECONDS = 3.0
MIN_DOMAIN_AGE_DAYS = 30


def _make_resolver() -> dns.resolver.Resolver:
    try:
        r = dns.resolver.Resolver()
    except Exception:  # no system resolver configuration (e.g. minimal containers)
        r = dns.resolver.Resolver(configure=False)
        r.nameservers = ["1.1.1.1", "8.8.8.8"]
    r.timeout = DNS_TIMEOUT_SECONDS
    r.lifetime = DNS_TIMEOUT_SECONDS
    return r


# Module-level so tests can patch `_resolver.resolve`.
_resolver = _make_resolver()

HOSTNAME_RE = re.compile(r"^(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")

# Second-level suffixes under which the registrable domain has three labels.
MULTI_LABEL_SUFFIXES = {
    "co.in", "ac.in", "gov.in", "net.in", "org.in", "edu.in", "res.in", "nic.in",
    "firm.in", "gen.in", "ind.in", "mil.in",
    "co.uk", "ac.uk", "org.uk", "gov.uk", "com.au", "net.au", "org.au", "co.jp", "com.sg",
}

# Brand -> official registrable domains. Only widely known corporate domains.
BRAND_OFFICIAL_DOMAINS = {
    "tcs": {"tcs.com", "tcsion.com"},
    "infosys": {"infosys.com"},
    "wipro": {"wipro.com"},
    "hcl": {"hcl.com", "hcltech.com"},
    "hcltech": {"hcltech.com", "hcl.com"},
    "accenture": {"accenture.com"},
    "cognizant": {"cognizant.com"},
    "techmahindra": {"techmahindra.com"},
    "capgemini": {"capgemini.com"},
    "deloitte": {"deloitte.com"},
    "amazon": {"amazon.com", "amazon.in", "amazon.jobs"},
    "google": {"google.com", "google.co.in"},
    "microsoft": {"microsoft.com"},
    "ltm": {"ltm.com", "ltimindtree.com"},
    "ltimindtree": {"ltm.com", "ltimindtree.com"},
    "persistent": {"persistent.com"},
    "mphasis": {"mphasis.com"},
    "hexaware": {"hexaware.com"},
    "birlasoft": {"birlasoft.com"},
    "kpit": {"kpit.com"},
    "coforge": {"coforge.com"},
    "zensar": {"zensar.com"},
    "cyient": {"cyient.com"},
    "zoho": {"zoho.com"},
    "freshworks": {"freshworks.com"},
    "flipkart": {"flipkart.com"},
    "swiggy": {"swiggy.com"},
    "eternal": {"eternal.com"},
    "paytm": {"paytm.com"},
    "phonepe": {"phonepe.com"},
    "razorpay": {"razorpay.com"},
    "meesho": {"meesho.com"},
    "nykaa": {"nykaa.com"},
    "reliance": {"ril.com", "jio.com", "ajio.com"},
    "mahindra": {"mahindra.com", "techmahindra.com", "mahindracareers.com"},
    "larsentoubro": {"larsentoubro.com"},
    "ibm": {"ibm.com"},
    "oracle": {"oracle.com"},
    "cisco": {"cisco.com"},
    "intel": {"intel.com"},
    "kpmg": {"kpmg.com"},
    "pwc": {"pwc.com"},
}
# Brands that only match by exact label or as a hyphen-separated word, never by edit distance.
EDIT_DISTANCE_EXEMPT = {"persistent", "mphasis", "cyient", "eternal", "reliance", "mahindra", "cisco", "intel"}
ALL_OFFICIAL_DOMAINS = set().union(*BRAND_OFFICIAL_DOMAINS.values())


def registrable_domain(host: str) -> Tuple[str, str]:
    """Return (registrable_domain, registrable_label), e.g. careers.tcs-x.co.in -> (tcs-x.co.in, tcs-x)."""
    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in MULTI_LABEL_SUFFIXES:
        reg = labels[-3:]
    else:
        reg = labels[-2:]
    return ".".join(reg), reg[0]


def find_lookalike(host: str) -> Optional[str]:
    """Return an explanation if the domain imitates a known brand, else None."""
    reg, label = registrable_domain(host)
    if reg in ALL_OFFICIAL_DOMAINS:
        return None
    tokens = [t for t in re.split(r"[-_]", label) if t]
    for brand, official in BRAND_OFFICIAL_DOMAINS.items():
        official_list = ", ".join(sorted(official))
        if label == brand:
            return f"'{reg}' uses the brand name '{brand}' but is not an official domain ({official_list})"
        if len(tokens) > 1 and brand in tokens:
            return f"'{reg}' embeds the brand '{brand}' with extra words; official domain(s): {official_list}"
        # Typosquat: edit distance 1 for 5-7 char brands, 1-2 for 8+ char brands.
        # (Shorter brands are handled by the exact/token rules above only.)
        if len(brand) >= 5 and brand not in EDIT_DISTANCE_EXEMPT:
            max_d = 1 if len(brand) <= 7 else 2
            for candidate in {label, *tokens}:
                d = Levenshtein.distance(candidate, brand)
                if 1 <= d <= max_d:
                    return (f"'{reg}' is {d} character(s) away from the brand '{brand}' "
                            f"(possible typosquat); official domain(s): {official_list}")
    return None


def classify_brand_domain(company_name: Optional[str], domain: Optional[str]) -> Tuple[str, Optional[str]]:
    """Compare a recognized table label with its recorded domains; this is informational only."""
    name = re.sub(r"[^a-z0-9]", "", (company_name or "").casefold())
    if not name or not domain:
        return "cannot_verify", None
    aliases = {"tcs": "tataconsultancyservices", "hcl": "hcltechnologies",
               "ltm": "ltimindtree", "pwc": "pricewaterhousecoopers"}
    matches = [(brand, sites) for brand, sites in BRAND_OFFICIAL_DOMAINS.items()
               if (len(brand) >= 4 and brand in name) or (aliases.get(brand) and aliases[brand] in name)]
    if not matches:
        return "cannot_verify", None
    brand, sites = max(matches, key=lambda item: len(item[0]))
    registrable = registrable_domain(domain)[0]
    return ("listed_domain_match" if registrable in sites else "different_from_listed_domain", brand)


def _txt_records(name: str) -> Tuple[Optional[List[str]], Optional[str]]:
    """Return (records, error). error is 'missing' or 'unavailable'."""
    try:
        answers = _resolver.resolve(name, "TXT")
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
        return None, "missing"
    except (dns.exception.Timeout, dns.resolver.NoNameservers, dns.exception.DNSException):
        return None, "unavailable"
    out = []
    for rdata in answers:
        try:
            out.append(b"".join(rdata.strings).decode("utf-8", errors="ignore"))
        except Exception:
            continue
    return out, None


def check_mx_records(domain: str) -> Dict[str, Any]:
    try:
        answers = _resolver.resolve(domain, "MX")
        if len(answers) > 0:
            return {"check_name": "mx_records", "status": "pass",
                    "explanation": f"'{domain}' publishes {len(answers)} MX record(s)."}
        return {"check_name": "mx_records", "status": "fail",
                "explanation": f"'{domain}' publishes no MX records, so it cannot receive email."}
    except dns.resolver.NXDOMAIN:
        return {"check_name": "mx_records", "status": "fail",
                "explanation": f"'{domain}' does not exist in DNS (NXDOMAIN)."}
    except dns.resolver.NoAnswer:
        return {"check_name": "mx_records", "status": "fail",
                "explanation": f"'{domain}' publishes no MX records, so it cannot receive email."}
    except Exception as e:
        return {"check_name": "mx_records", "status": "unknown",
                "explanation": f"MX lookup for '{domain}' could not be completed ({type(e).__name__})."}


def check_spf_record(domain: str) -> Dict[str, Any]:
    records, err = _txt_records(domain)
    if records and any(r.startswith("v=spf1") for r in records):
        return {"check_name": "spf_record", "status": "pass", "explanation": f"'{domain}' publishes an SPF record."}
    if err == "unavailable":
        return {"check_name": "spf_record", "status": "unknown", "explanation": f"SPF lookup for '{domain}' failed."}
    return {"check_name": "spf_record", "status": "warning", "explanation": f"'{domain}' publishes no SPF record."}


def check_dmarc_record(domain: str) -> Dict[str, Any]:
    records, err = _txt_records(f"_dmarc.{domain}")
    if records and any(r.startswith("v=DMARC1") for r in records):
        return {"check_name": "dmarc_record", "status": "pass", "explanation": f"'{domain}' publishes a DMARC policy."}
    if err == "unavailable":
        return {"check_name": "dmarc_record", "status": "unknown", "explanation": f"DMARC lookup for '{domain}' failed."}
    return {"check_name": "dmarc_record", "status": "warning", "explanation": f"'{domain}' publishes no DMARC policy."}


def _whois_creation_date(domain: str) -> Optional[datetime]:
    """Return the WHOIS creation date, or None if it cannot be determined."""
    try:
        import whois  # python-whois
        w = whois.whois(domain)
        created = w.creation_date
        if isinstance(created, list):
            created = min(c for c in created if isinstance(c, datetime)) if created else None
        return created if isinstance(created, datetime) else None
    except Exception:
        return None


def _creation_date(domain: str) -> Optional[datetime]:
    return _rdap_creation_date(domain) or _whois_creation_date(domain)


def _rdap_creation_date(domain: str) -> Optional[datetime]:
    return rdap.creation_date(domain)


def check_domain_age(domain: str) -> Dict[str, Any]:
    created = _creation_date(domain)
    if created is None:
        return {"check_name": "domain_age", "status": "unknown",
                "explanation": f"Registration age of '{domain}' is unknown (WHOIS lookup failed or returned no date)."}
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    age_days = (datetime.now(timezone.utc) - created).days
    if age_days < MIN_DOMAIN_AGE_DAYS:
        return {"check_name": "domain_age", "status": "fail",
                "explanation": f"'{domain}' was registered only {age_days} day(s) ago."}
    return {"check_name": "domain_age", "status": "pass",
            "explanation": f"'{domain}' was registered {age_days} days ago."}


def _result(status: str, domain: Optional[str], details: str, sub_checks: List[Dict[str, Any]],
            warnings: Optional[List[str]] = None) -> Dict[str, Any]:
    score = {"pass": 95.0, "fail": 25.0}.get(status)
    return {
        "check_name": "domain_verification",
        "status": status,
        "domain": domain,
        "score": score,
        "confidence": 0.9 if status in ("pass", "fail") else 0.0,
        "explanation": details,
        "details": details,
        "warnings": warnings or [],
        "sub_checks": sub_checks,
        "scope": "claimed_domain_in_text",
    }


def _resolve_input_domain(input_data: Union[Dict[str, Any], str, None]) -> Optional[str]:
    if isinstance(input_data, str):
        return input_data.strip() or None
    if isinstance(input_data, dict):
        domain = get_field_value(input_data, "sender_domain", "domain")
        if not domain:
            email_val = get_field_value(input_data, "sender_email")
            if email_val and "@" in email_val:
                domain = email_val.split("@")[-1].strip() or None
        return domain
    return None


def verify_domain(input_data: Union[Dict[str, Any], str, None]) -> Dict[str, Any]:
    """Verify the contact domain claimed in the offer text. See module docstring."""
    domain = _resolve_input_domain(input_data)

    if not domain:
        return _result("not_applicable", None,
                       "No contact email or website domain was found in the offer text.", [])

    host = re.sub(r"^https?://", "", str(domain).strip().lower()).split("/")[0].split(":")[0]
    host = host.removeprefix("www.").rstrip(".")

    if not HOSTNAME_RE.match(host):
        return _result("insufficient_information", None,
                       "The contact domain in the text is not a valid hostname; no lookup was made.", [])

    if is_free_mailbox(host):
        return _result("fail", host,
                       f"Contact address uses the free mailbox provider '{host}', not a company domain.",
                       [{"check_name": "free_mailbox", "status": "fail",
                         "explanation": f"'{host}' is a free/public mailbox provider."}])

    if is_disposable_mailbox(host):
        return _result("fail", host,
                       f"Contact address uses the disposable (temporary) mailbox service '{host}'; "
                       "companies do not send offers from these.",
                       [{"check_name": "disposable_mailbox", "status": "fail",
                         "explanation": f"'{host}' is a throwaway mailbox service."}])

    lookalike = find_lookalike(host)
    if lookalike:
        return _result("fail", host, f"Lookalike domain: {lookalike}.",
                       [{"check_name": "brand_lookalike", "status": "fail", "explanation": lookalike}])

    reg_domain, _ = registrable_domain(host)
    claimed = get_field_value(input_data, "company_name", "company_name_legacy") if isinstance(input_data, dict) else None
    mismatch = brand_advisories.official_domain_mismatch(claimed, reg_domain)
    if mismatch:
        return _result("fail", host, mismatch,
                       [{"check_name": "employer_official_domain", "status": "fail", "explanation": mismatch}])

    mx = check_mx_records(host)
    if mx["status"] == "unknown":
        return _result("insufficient_information", host,
                       f"DNS was unavailable, so '{host}' could not be checked. " + mx["explanation"], [mx])
    if mx["status"] == "fail":
        return _result("fail", host, mx["explanation"], [mx])

    spf = check_spf_record(host)
    dmarc = check_dmarc_record(host)
    age = check_domain_age(reg_domain)
    sub_checks = [mx, spf, dmarc, age]

    if age["status"] == "fail":
        return _result("fail", host, f"Newly registered domain: {age['explanation']}", sub_checks)

    warnings = [c["explanation"] for c in (spf, dmarc, age) if c["status"] in ("warning", "unknown")]
    details = f"Claimed contact domain '{host}' exists and accepts email (MX present)."
    tier, matched_brand = classify_brand_domain(claimed, reg_domain)
    if tier == "listed_domain_match":
        details += f" This matches a domain listed for {matched_brand} in the project's employer domain table (informational only)."
    elif tier == "different_from_listed_domain":
        details += f" This differs from the domain listed for {matched_brand} in the project's employer domain table (informational only; the table may be incomplete)."
    if warnings:
        details += " Warnings: " + " ".join(warnings)
    if age["status"] in ("warning", "unknown"):
        first_seen = web_archive.first_capture_month(reg_domain)
        if first_seen:
            details += (f" The Internet Archive's earliest saved copy of '{reg_domain}' is from {first_seen} "
                        "(informational only; it does not show who sent this offer).")
    cin = get_field_value(input_data, "cin") if isinstance(input_data, dict) else None
    careers = careers_page.evaluate(reg_domain, claimed, cin)
    if careers["company_reference"]:
        details += (f" A page on '{reg_domain}' contains the claimed company name or CIN (informational only; "
                    "a copied or cloned page can contain the same text).")
    elif careers["careers_page"]:
        details += (f" '{reg_domain}' publishes a page that reads like a careers page (informational only; "
                    "anyone can publish one, so it does not show who sent this offer).")
    details += " Note: this checks the domain written in the text, not the actual sender."
    return _result("pass", host, details, sub_checks, warnings)
