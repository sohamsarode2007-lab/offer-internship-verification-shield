"""Expected results for every demo letter in fixtures/demo, as the demo runs them.

Conditions match run_demo: the five fictional company domains answer MX/SPF/DMARC (every other name
is NXDOMAIN), the fictional company register is loaded, and the simulated VIT Pune reports are
seeded with DEMO_MODE=1. Every company, person and address in the letters is fictional.

Point breakdowns (risk_scoring.py docstring):
  legit_emberlake / demo_quillmere_genuine / registry_name_match_quillmere: registry match Active,
    domain passes -> 0
  demo_kothrud_gmail_small_firm: free mailbox +30, no GSTIN/CIN/LLPIN +20 -> 50
  registry_struck_off_tarnwick / registry_cin_mismatch_halvorn: registry fail +25, domain pass -10,
    raised to 31 by the likely-legitimate guard -> 31
  legit_brightpath_young_startup: no registration number +20, domain pass -10, raised to 31 -> 31
  demo_fake_iit_placement: NXDOMAIN +30, no number +20, institution lookalike +25 -> 75
  demo_emberlake_lookalike_bank: NXDOMAIN +30, no number +20, personal-data request +20,
    domain flagged in 5 reports +25 -> 95
  scam_fake_govt_scheme_fee: payment +65, urgency +20, free mailbox +30, no number +20 -> 100 (cap)
  scam_gmail_placement_desk: payment +65, free mailbox +30, no number +20, 12 reports +40 -> 100 (cap)
  scam_shared_upi_corvane: payment +65, NXDOMAIN +30, no number +20, 6 reports +25 -> 100 (cap)
  demo_telegram_task_job: payment +65, NXDOMAIN +30, no number +20, scam-chat wording +40,
    3 reports +25 -> 100 (cap)
"""
from pathlib import Path

import pytest

from test_demo_seed import seeded  # noqa: F401  (fixture: simulated VIT Pune reports, DEMO_MODE=1)

DEMO = Path(__file__).resolve().parent.parent / "fixtures" / "demo"
LEGIT, VERIFY, HIGH = "likely legitimate", "insufficient evidence, verify manually", "high risk"

CASES = [
    ("legit_emberlake", LEGIT, 0.0),
    ("demo_quillmere_genuine", LEGIT, 0.0),
    ("registry_name_match_quillmere", LEGIT, 0.0),
    ("demo_kothrud_gmail_small_firm", VERIFY, 50.0),
    ("registry_struck_off_tarnwick", VERIFY, 31.0),
    ("registry_cin_mismatch_halvorn", VERIFY, 31.0),
    ("legit_brightpath_young_startup", VERIFY, 31.0),
    ("demo_fake_iit_placement", HIGH, 75.0),
    ("demo_emberlake_lookalike_bank", HIGH, 95.0),
    ("scam_fake_govt_scheme_fee", HIGH, 100.0),
    ("scam_gmail_placement_desk", HIGH, 100.0),
    ("scam_shared_upi_corvane", HIGH, 100.0),
    ("demo_telegram_task_job", HIGH, 100.0),
]


@pytest.fixture
def run(demo_client, seeded):  # noqa: F811
    def _run(stem):
        text = (DEMO / f"{stem}.txt").read_text(encoding="utf-8")
        r = demo_client.post("/analyze", data={"text": text})
        assert r.status_code == 200, r.text
        body = r.json()
        body["by_name"] = {c["check_name"]: c for c in body["checks"]}
        return body
    return _run


@pytest.mark.parametrize("stem,band,score", CASES, ids=[c[0] for c in CASES])
def test_demo_letter_band_and_score(run, stem, band, score):
    body = run(stem)
    assert (body["risk_band"], body["overall_risk_score"]) == (band, score)


def test_emberlake_registry_match_active(run):
    registry = run("legit_emberlake")["by_name"]["gstin_verification"]
    assert registry["status"] == "pass"
    assert registry["details"].startswith("Company registry match: Emberlake Analytics Pvt. Ltd.; Active;")


def test_quillmere_genuine_does_not_trip_the_personal_data_check(run):
    checks = run("demo_quillmere_genuine")["by_name"]
    assert checks["personal_data_request"]["status"] != "fail"
    assert checks["gstin_verification"]["details"].startswith(
        "Company registry match: Quillmere Software Private Limited; Active;")


def test_kothrud_small_firm_is_free_mailbox_without_payment_demand(run):
    checks = run("demo_kothrud_gmail_small_firm")["by_name"]
    assert checks["domain_verification"]["status"] == "fail"
    assert "free mailbox" in checks["domain_verification"]["details"]
    assert checks["payment_detection"]["status"] == "pass"


def test_tarnwick_is_struck_off(run):
    registry = run("registry_struck_off_tarnwick")["by_name"]["gstin_verification"]
    assert registry["status"] == "fail" and "Struck Off" in registry["details"]


def test_halvorn_cin_belongs_to_another_company(run):
    registry = run("registry_cin_mismatch_halvorn")["by_name"]["gstin_verification"]
    assert registry["status"] == "fail"
    assert "different company" in registry["details"] and "Ashcombe Data Labs" in registry["details"]


def test_brightpath_has_no_registration_number(run):
    body = run("legit_brightpath_young_startup")
    assert body["by_name"]["gstin_verification"]["status"] == "insufficient_information"
    assert any(f.startswith("No GSTIN, CIN or LLPIN in the offer") for f in body["risk_factors"])


def test_fake_iit_placement_names_the_real_domain_and_asks_no_money(run):
    checks = run("demo_fake_iit_placement")["by_name"]
    assert checks["institution_match"]["status"] == "fail"
    assert "iitb.ac.in" in checks["institution_match"]["details"]
    assert checks["payment_detection"]["status"] == "pass"


def test_emberlake_lookalike_asks_for_bank_details_and_was_reported(run):
    checks = run("demo_emberlake_lookalike_bank")["by_name"]
    assert checks["personal_data_request"]["status"] == "fail"
    assert checks["community_reports"]["status"] == "fail"
    assert "flagged in 5 reports" in checks["community_reports"]["details"]


def test_govt_scheme_fee_has_payment_demand_and_urgency(run):
    body = run("scam_fake_govt_scheme_fee")
    assert body["by_name"]["payment_detection"]["status"] == "fail"
    assert any(f.startswith("Urgency language near the payment demand") for f in body["risk_factors"])


def test_gmail_placement_desk_flagged_in_12_reports(run):
    community = run("scam_gmail_placement_desk")["by_name"]["community_reports"]
    assert community["status"] == "fail" and "flagged in 12 reports" in community["details"]


def test_corvane_flagged_in_6_reports(run):
    community = run("scam_shared_upi_corvane")["by_name"]["community_reports"]
    assert community["status"] == "fail" and "flagged in 6 reports" in community["details"]


def test_telegram_task_job_scam_wording_and_two_flagged_indicators(run):
    checks = run("demo_telegram_task_job")["by_name"]
    assert checks["scam_text_patterns"]["status"] == "fail"
    details = checks["community_reports"]["details"]
    assert "This email address (ca•••@pune-tech-hiring.example) has been flagged in 3 reports" in details
    assert "This UPI ID (jobveri•••@paytm) has been flagged in 3 reports" in details
