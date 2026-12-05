"""
Optional informational check of the sender domain's home and careers pages.

Enabled unless CAREERS_PAGE_LOOKUPS=0. It can only ever add a sentence; it never changes the status
or the score, because anyone can publish a convincing careers page on a domain they control, so
a page proves nothing about who sent an offer. Absence is never reported (a missing page says
nothing either). Safety: https only, the hostname must already have passed domain validation,
the name is resolved once, every address must be public and the connection goes to that exact address (no DNS
rebinding), redirects are not followed, the body is size-capped, and
nothing from the page is stored or shown beyond the fixed sentence.
"""
import logging
import re
import urllib.parse
from typing import Optional

from app.services import safe_fetch
from app.services.env_config import flag_on, float_env

logger = logging.getLogger(__name__)

PATHS = ("/", "/careers", "/careers/", "/jobs", "/join-us")
MAX_BYTES = 64 * 1024
TIMEOUT_SECONDS = 3.0
KEYWORDS = ("careers", "open positions", "job openings", "internship", "apply now")


def is_enabled() -> bool:
    return flag_on("CAREERS_PAGE_LOOKUPS")


def _open(url: str) -> Optional[bytes]:
    """Body of a 200 response (size-capped) or None, through the pinned-address client (no redirects).

    Separate function so tests can replace it. Raises safe_fetch.UnsafeTarget for non-public hosts.
    """
    parts = urllib.parse.urlsplit(url)
    timeout = float_env("CAREERS_PAGE_TIMEOUT", TIMEOUT_SECONDS, 0.5, 10.0)
    status, _location, _cert, body = safe_fetch.request("GET", "https", parts.hostname or "", parts.path or "/",
                                                        timeout=timeout, read_bytes=MAX_BYTES,
                                                        user_agent="offer-verification-shield (informational check)")
    return body if status == 200 else None


def _normalized(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def evaluate(domain: str, company_name: str | None = None, cin: str | None = None) -> dict:
    """Fetch each path at most once. Informational only; a cloned page can repeat any name, number or wording."""
    result = {"company_reference": False, "careers_page": False}
    if not is_enabled() or not domain:
        return result
    name = _normalized(company_name or "")
    name_usable = bool(name) and len(name.replace(" ", "")) >= 12
    cin_value = (cin or "").casefold()
    for path in PATHS:
        if result["company_reference"] and result["careers_page"]:
            break
        try:
            body = _open(f"https://{domain}{path}")
        except Exception as exc:
            logger.info("[CAREERS_PAGE] lookup unavailable: %s", type(exc).__name__)
            continue
        if not body:
            continue
        page = body.decode("utf-8", errors="ignore").casefold()
        plain = _normalized(page)
        if (name_usable and name in plain) or (cin_value and cin_value in page):
            result["company_reference"] = True
        if path != PATHS[0] and any(k in plain for k in KEYWORDS):
            result["careers_page"] = True
    return result


def company_reference_found(domain: str, company_name: str | None = None, cin: str | None = None) -> bool:
    return evaluate(domain, company_name, cin)["company_reference"]


def careers_page_found(domain: str) -> bool:
    return evaluate(domain)["careers_page"]
