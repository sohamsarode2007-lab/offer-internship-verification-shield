"""Non-Indian contact number on a domestic-looking offer: trigger, non-trigger, scoring and privacy."""
import pytest

from app.services import fact_extraction, risk_scoring
from app.services.contact_number import detect_foreign_contact as detect


def run(text):
    return detect(fact_extraction.extract_facts(text))


TRIGGERS = [
    "Stipend Rs 15,000 per month. WhatsApp +1 (415) 555-0123 to confirm.",
    "Stipend INR 20000. Contact +234 8012345678 now.",
    "Stipend Rs 15,000. +234 801 234 5678",
    "CIN U72200KA2019PTC126734. Call +44 20 7946 0958.",
]
NON_TRIGGERS = [
    "Stipend $500 per month. WhatsApp +1 415 555 0123.",                      # not an Indian-looking offer
    "Stipend Rs 15,000. Call +91 98765 43210.",                              # Indian number only
    "Stipend Rs 15,000. Call +1 415 555 0123 or +91 98765 43210.",           # Indian number alongside
    "Stipend Rs 15,000. Call +1 415 555 0123 or 98765 43210.",
    "Stipend Rs 15,000. Call +1 415 555 0123 or 9876543210.",
    "Stipend Rs 15,000. Need +2 years experience, +15000 bonus.",            # not phone numbers
    "Stipend Rs 15,000. Call 1 415 555 0123.",                               # no leading +
    "Stipend Rs 15,000 per month at a Pune company.",                        # no number at all
]


@pytest.mark.parametrize("text", TRIGGERS)
def test_foreign_number_on_a_domestic_offer_is_flagged(text):
    r = run(text)
    assert r and r["status"] == "fail" and r["check_name"] == "foreign_contact_number"


@pytest.mark.parametrize("text", NON_TRIGGERS)
def test_other_texts_leave_the_check_out(text):
    assert run(text) is None


def test_the_number_and_country_code_are_not_echoed():
    r = run("Stipend INR 20000. Contact +234 8012345678 now.")
    assert "234" not in r["details"] and "8012345678" not in r["details"]


FOREIGN = {"check_name": "foreign_contact_number", "status": "fail", "score": 100.0, "details": "x"}
BASE = [{"check_name": "domain_verification", "status": "insufficient_information", "details": "none"},
        {"check_name": "payment_detection", "status": "pass", "score": 100.0, "details": "none"}]


def total(extra):
    return risk_scoring.calculate_risk_score(BASE + extra, facts={})


def test_it_adds_10_points_and_is_never_high_risk_by_itself():
    assert total([])["overall_risk_score"] == 40
    with_it = total([FOREIGN])
    assert with_it["overall_risk_score"] == 50 and with_it["risk_band"] != "high risk"


def test_a_payment_demand_still_forces_high_risk_with_it():
    pay = [{"check_name": "payment_detection", "status": "fail", "score": 0.0, "details": "fee"}]
    res = risk_scoring.calculate_risk_score([BASE[0]] + pay + [FOREIGN], facts={})
    assert res["risk_band"] == "high risk" and res["overall_risk_score"] >= 61


def test_api_shows_the_check_and_the_reason_without_echoing_the_number(api_client):
    text = "Trainee role at Quillmere Labs. Stipend Rs 15,000 per month. Call +234 8012345678 to confirm your seat."
    r = api_client.post("/analyze", data={"text": text}).json()
    names = {c["check_name"]: c for c in r["checks"]}
    assert names["foreign_contact_number"]["status"] == "fail"
    assert r["overall_risk_score"] == 50
    assert any("non-Indian country code" in x["text"] for x in r["reasons"])
    assert "8012345678" not in str(r)


def test_api_leaves_the_check_out_for_an_indian_number(api_client):
    text = "Trainee role at Quillmere Labs. Stipend Rs 15,000 per month. Call +91 98765 43210 to confirm your seat."
    r = api_client.post("/analyze", data={"text": text}).json()
    assert "foreign_contact_number" not in {c["check_name"] for c in r["checks"]}
