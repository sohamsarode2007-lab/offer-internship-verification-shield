"""Institution lookalike check, using a fictional table."""
import pytest

from app.services import institution_match as im, risk_scoring

TABLE = [{"key": "bvit", "names": ["brightvale institute of technology", "bvit hyderabad"], "domains": ["bvit.example"],
          "verified_on": "2026-12-04", "source": "https://bvit.example"}]


@pytest.fixture(autouse=True)
def table(monkeypatch):
    monkeypatch.setattr(im, "_table", lambda: TABLE)


@pytest.mark.parametrize("domain", ["bvit.example", "mail.bvit.example"])
def test_the_recorded_domain_passes(domain):
    assert im.check_domain(domain)["status"] == "pass"


@pytest.mark.parametrize("domain", [
    "bvit-careers.example", "bvit-hyderabad-internships.example", "brightvale-institute-of-technology.example",
    "brightvaleinstituteoftechnology.example",
])
def test_domains_named_like_the_institution_fail(domain):
    r = im.check_domain(domain)
    assert r["status"] == "fail" and "bvit.example" in r["details"]


@pytest.mark.parametrize("domain", ["gmail.com", "acmeworks.example", "bvits.example", "brightvale.example", "", None, "not a domain"])
def test_other_domains_are_left_out(domain):
    assert im.check_domain(domain) is None


def test_the_fail_adds_25_and_a_pass_adds_nothing():
    base = [{"check_name": "domain_verification", "status": "insufficient_information", "details": "none"},
            {"check_name": "payment_detection", "status": "pass", "score": 100.0, "details": "none"}]
    fail = im.check_domain("bvit-careers.example")
    ok = im.check_domain("bvit.example")
    assert risk_scoring.calculate_risk_score(base, facts={})["overall_risk_score"] == 40
    assert risk_scoring.calculate_risk_score(base + [fail], facts={})["overall_risk_score"] == 65
    assert risk_scoring.calculate_risk_score(base + [ok], facts={})["overall_risk_score"] == 40


def test_the_shipped_table_entries_are_complete():
    import importlib
    importlib.reload(im)
    entries = im._table()
    domains = [domain for inst in entries for domain in inst["domains"]]
    assert len(domains) == len(set(domains))
    for inst in entries:
        assert len(inst["key"]) >= 3
        assert inst["domains"] and inst["names"] and inst["verified_on"] and inst["source"].startswith("https://")
