"""Build a request-only checklist from extracted offer facts and check outcomes."""

import re


ITEMS = (
    ("offer_text", "Offer text", "Adding the full message lets the checker inspect payment requests and wording."),
    ("sender_email", "Sender email or domain", "Adding the sender address lets the checker examine its domain."),
    ("eml_headers", "Original .eml headers", "Adding the original email lets the checker read its sender-authentication headers."),
    ("company_name", "Company name", "Adding the claimed company name lets the checker compare it with registration records."),
    ("gstin_pan", "GSTIN or PAN", "Adding a GSTIN or PAN lets the checker validate its format and available consistency checks."),
    ("cin", "CIN", "Adding a CIN lets the checker compare it with available company records."),
    ("link", "Offer link", "Adding a link lets the checker inspect its destination and available threat signals."),
    ("phone", "Phone number", "Adding a contact number lets the checker inspect its country code."),
)


def build(facts: dict, text: str, checks: list[dict], *, has_eml: bool = False, link_checked: bool = False) -> list[dict]:
    checks_by_name = {c.get("check_name"): c for c in checks}
    has = lambda name: bool((facts.get(name) or {}).get("value"))
    phone_pattern = r"(?<!\w)(?:\+91[\s().-]*)?[6-9](?:[\s().-]*\d){9}(?!\w)"
    present = {
        "offer_text": bool(text.strip()),
        "sender_email": has("sender_email") or has("sender_domain"),
        "eml_headers": has_eml,
        "company_name": has("company_name") or has("company_name_legacy"),
        "gstin_pan": has("gstin") or has("pan"),
        "cin": has("cin"),
        "link": bool(re.search(r"https?://|\bwww\.", text, re.I)),
        "phone": bool(re.search(phone_pattern, text)),
    }
    out = []
    for key, title, advice in ITEMS:
        status = "present" if present[key] else "missing"
        check = checks_by_name.get({"sender_email": "domain_verification", "gstin_pan": "gstin_verification", "cin": "gstin_verification"}.get(key, ""))
        if key == "eml_headers" and has_eml:
            check = checks_by_name.get("sender_authentication")
        if key == "link" and present[key]:
            status = "present" if link_checked else "could_not_check"
        elif status == "present" and check and check.get("status") == "insufficient_information":
            status = "could_not_check"
        out.append({"id": key, "title": title, "status": status, "advice": advice})
    return out
