"""
Institution lookalike check (data: app/data/institutions.json, domains read from each institution's own site)

Looks at the sender's domain only. It fails when the domain is named like a listed institution without being that
institution's domain: the institution's key or full name as a whole label or hyphen-separated words (iith-careers.com,
iit-hyderabad-internships.org), or one letter away from a key of 5+ characters. It passes when the sender's registrable
domain is one the table lists for an institution. Any other domain is not checked and the row is left out (None).

A pass only means the domain matches the table entry; it does not say the email came from the institution.
The table lists only institutions that have been read and recorded; an institution not in it is not checked.
"""
import json
import os
import re
from functools import lru_cache
from typing import Any, Dict, List, Optional

from app.services.domain_verification import HOSTNAME_RE, registrable_domain

CHECK_NAME = "institution_match"
DATA_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "institutions.json")


@lru_cache(maxsize=1)
def _table() -> List[Dict[str, Any]]:
    with open(DATA_PATH, encoding="utf-8") as f:
        return json.load(f)["institutions"]


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _within_one(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def _candidates(label: str) -> List[str]:
    words = [w for w in re.split(r"[^a-z0-9]+", label.lower()) if w]
    joined = ["".join(words[i:i + n]) for n in (2, 3) for i in range(len(words) - n + 1)]
    return list(dict.fromkeys([_norm(label)] + words + joined))


def check_domain(sender_domain: Optional[str]) -> Optional[Dict[str, Any]]:
    host = (sender_domain or "").strip().lower()
    if not HOSTNAME_RE.fullmatch(host):
        return None
    reg, label = registrable_domain(host)
    for inst in _table():
        if reg in inst["domains"]:
            return {"check_name": CHECK_NAME, "status": "pass", "score": 100.0,
                    "details": f"The sender's domain is the website domain recorded for {inst['names'][0].title()}."}
    names = {}
    for inst in _table():
        for term in [inst["key"], *inst["names"]]:
            names[_norm(term)] = inst
    for cand in _candidates(label):
        for term, inst in names.items():
            if cand == term or (len(term) >= 5 and len(cand) >= 5 and _within_one(cand, term)):
                return {"check_name": CHECK_NAME, "status": "fail", "score": 0.0,
                        "details": (f"The sender's domain '{reg}' is named like {inst['names'][0].title()} but is not a "
                                    f"domain recorded for it ({', '.join(inst['domains'])}).")}
    return None
