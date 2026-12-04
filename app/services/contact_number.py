"""
Non-Indian contact number on an offer that looks domestic (regular-expression rule only; no network call)

A number written with a country code other than +91 is flagged when BOTH hold:
  - the offer looks domestic: it states an amount in rupees (Rs, INR, the rupee sign, LPA) or contains a GSTIN, CIN,
    LLPIN, labelled PAN or Udyam number; and
  - the text contains no Indian-format number at all (+91, or ten digits starting 6-9, optionally split after the fifth digit), so an overseas head-office
    line next to an Indian recruiter's number does not trigger it.

A foreign number needs a leading "+" immediately followed by digits and 8 to 14 digits in total, so "+2 years" or
"+ 15000" are not read as numbers. +91 numbers are never foreign.

Result: a check dict with status 'fail' when it triggers, otherwise None (the caller leaves the check out, because the
absence of a foreign number says nothing about whether an offer is genuine). Genuine employers do give overseas
numbers, so this is a small warning that never forces any band.

Privacy: details never contain the number or its country code.
"""
import re
from typing import Any, Dict, Optional

from app.utils.field_utils import get_field_value

CHECK_NAME = "foreign_contact_number"

_FOREIGN_RE = re.compile(r"(?<![\w+])\+(?!91)(\d{1,3})[\s().-]{0,2}(\d(?:[\s().-]{0,2}\d){5,11})(?!\d)")
_INDIAN_RE = re.compile(r"\+91[\s().-]{0,2}\d|(?<!\w)(?:91[\s().-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\w)")
_REGISTRATION_FIELDS = ("gstin", "cin", "llpin", "pan", "udyam")

_DETAILS = ("A contact number in the text starts with a country code other than +91, but the offer is priced in "
            "rupees or names an Indian company registration and gives no Indian number. Genuine employers "
            "sometimes list overseas numbers: check who you would be calling.")


def _digit_count(match: "re.Match[str]") -> int:
    return sum(ch.isdigit() for ch in match.group(0))


def _looks_domestic(facts: Dict[str, Any]) -> bool:
    if get_field_value(facts, "monetary_amounts"):
        return True
    return any(get_field_value(facts, name) for name in _REGISTRATION_FIELDS)


def detect_foreign_contact(facts: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    raw_text = get_field_value(facts, "raw_text") or ""
    if not raw_text or not _looks_domestic(facts):
        return None
    foreign = [m for m in _FOREIGN_RE.finditer(raw_text) if 8 <= _digit_count(m) <= 14]
    if not foreign:
        return None
    remainder = raw_text
    for m in reversed(foreign):
        remainder = remainder[:m.start()] + " " + remainder[m.end():]
    if _INDIAN_RE.search(remainder):
        return None
    return {"check_name": CHECK_NAME, "status": "fail", "score": 100.0, "details": _DETAILS}
