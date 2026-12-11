"""Simulated VIT Pune reports (fixtures/demo/simulated_senders.csv), DEMO_MODE only.

Expected bands derived by hand from risk_scoring.py's docstring before running
(DEMO_MODE=1, seeded reports, all DNS mocked as NXDOMAIN by api_client):

scam_shared_upi_corvane.txt
  payment demand 'security deposit'         +65 (no urgency terms)
  contact domain corvanestaffing.example     +30 (NXDOMAIN)
  no GSTIN/CIN/LLPIN                         +20
  UPI careerdesk.fees@ybl, 6 seeded reports  +25 (3-9 bucket); no template match
  total 140 -> capped at 100 -> high risk

scam_gmail_placement_desk.txt
  payment demand 'onboarding charge'         +65
  contact domain gmail.com (free mailbox)    +30
  no GSTIN/CIN/LLPIN                         +20
  email placement.desk.vit@gmail.com, 12 seeded reports +40 (10+ bucket)
  total 155 -> capped at 100 -> high risk
"""
import pytest

from app.services import community_reports as cr
from app.services import demo_seed
from app.services.risk_scoring import calculate_risk_score

PEPPER = "vit-demo-seed-test-pepper"
DEMO_LETTERS = demo_seed.SENDERS_CSV.parent


def _session():
    from app.db.database import get_db
    from app.main import app
    gen = app.dependency_overrides[get_db]()
    return gen, next(gen)


@pytest.fixture
def seeded(api_client, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    monkeypatch.setenv("INDICATOR_PEPPER", PEPPER)
    monkeypatch.setenv("INDICATOR_KEY_VERSION", "1")
    gen, db = _session()
    demo_seed.seed_vit_simulation(db)
    yield db
    gen.close()


def _seed_ids():
    return {demo_seed.seed_report_id(s["key"], i) for s in demo_seed.load_senders() for i in range(s["reports"])}


def _sender(key):
    return next(s for s in demo_seed.load_senders() if s["key"] == key)


def _community(body):
    return next(c for c in body["checks"] if c["check_name"] == "community_reports")


def test_simulation_definition_is_fictional_and_shaped_as_specified():
    senders = demo_seed.load_senders()
    assert len(senders) == 10
    assert sum(s["reports"] for s in senders) == sum(demo_seed.WEEKLY_REPORTS) == 53
    assert [s["reports"] for s in senders].count(2) == 1                 # exactly one sender below the threshold
    assert sum(1 for s in senders if s["disputed"]) == 1
    assert {s["indicator_type"] for s in senders} >= {"email", "domain", "upi", "phone"}
    upis = [s for s in senders if s["indicator_type"] == "upi"]
    assert 2 <= len(upis) <= 3 and all(3 <= s["reports"] <= 8 for s in upis)
    assert {s["category"] for s in upis} >= {"security_deposit", "training_or_kit_fee", "registration_fee"}
    gmail = [s for s in senders if s["value"].endswith("@gmail.com")]
    assert len(gmail) == 1 and 10 <= gmail[0]["reports"] <= 14 and "placement" in gmail[0]["value"]
    for s in senders:
        if s["indicator_type"] in ("domain", "email"):
            domain = s["value"].rsplit("@", 1)[-1]
            assert domain.endswith(".example") or domain == "gmail.com", s["value"]
        if s["indicator_type"] == "phone":
            assert s["value"] == "+91 98765 43210"                         # obviously fake
    with pytest.raises(ValueError, match="WEEKLY_REPORTS"):
        demo_seed._schedule(senders[:-1])


def test_seeding_is_idempotent_and_demo_flagged(seeded):
    from app.models.models import CommunityReport, InstitutionObservation
    ids = _seed_ids()
    reports = seeded.query(CommunityReport).filter(CommunityReport.id.in_(ids)).all()
    assert len(reports) == len(ids) == 53
    assert all(r.is_demo and r.consent_version == cr.CONSENT_VERSION == 5 for r in reports)
    observations = seeded.query(InstitutionObservation).filter(InstitutionObservation.report_id.in_(ids))
    assert observations.count() == 53 and all(o.is_demo and o.is_simulated for o in observations)
    assert demo_seed.seed_vit_simulation(seeded) == 0                        # second run adds nothing
    assert seeded.query(CommunityReport).filter(CommunityReport.id.in_(ids)).count() == 53


@pytest.mark.parametrize("demo_mode", [None, "0"])
def test_seeding_refuses_outside_demo_mode(api_client, monkeypatch, demo_mode):
    if demo_mode is None:
        monkeypatch.delenv("DEMO_MODE", raising=False)
    else:
        monkeypatch.setenv("DEMO_MODE", demo_mode)
    monkeypatch.setenv("INDICATOR_PEPPER", PEPPER)
    gen, db = _session()
    try:
        with pytest.raises(RuntimeError, match="DEMO_MODE"):
            demo_seed.seed_vit_simulation(db)
        with pytest.raises(RuntimeError, match="DEMO_MODE"):
            demo_seed.seed_vit_checks(db)
    finally:
        gen.close()


def test_seeding_stores_no_raw_values(seeded):
    from app.models.models import CommunityDispute, CommunityIndicator
    stored = " ".join(f"{r.digest} {r.masked_display}" for r in seeded.query(CommunityIndicator).all())
    for sender in demo_seed.load_senders():
        if sender["indicator_type"] != "domain":                          # a sender domain is shown in full by design
            assert sender["value"] not in stored
    disputed = [s for s in demo_seed.load_senders() if s["disputed"]]
    assert len(disputed) == 1
    digest = cr._digest(disputed[0]["indicator_type"], disputed[0]["value"], PEPPER)
    dispute = seeded.query(CommunityDispute).filter_by(digest=digest).one()  # the database may hold other tests' disputes
    assert dispute.reason == "our_business_detail" and dispute.domain_verified is False


def test_placement_cell_shows_seeded_senders_with_counts_and_labels(seeded, api_client):
    body = api_client.get("/placement-cell/dashboard").json()
    assert body["institution"] == "VIT Pune" and body["simulated"] is True
    shown = {s["indicator"]: s for s in body["top_senders"]}
    for sender in demo_seed.load_senders():
        masked_value = cr.masked(sender["indicator_type"], sender["value"])
        if sender["reports"] < 3:
            assert masked_value not in shown                              # the 2-report sender never appears
            continue
        row = shown[masked_value]
        assert row["reports"] == sender["reports"]
        assert row["most_common_category"] == sender["category"]
        assert row["simulated"] is True
        assert (row["dispute_status"] is not None) == sender["disputed"]
    assert shown["pl•••@gmail.com"]["reports"] == 12
    assert shown["careerd•••@ybl"]["reports"] == 6
    assert shown["nimbuslearn-hiring.example"]["dispute_status"] == "disputed by the company, under review"
    assert "onboarding@talentbridge-jobs.example" not in str(body) and "on•••@talentbridge-jobs.example" not in shown
    assert all("placement.desk.vit" not in s["indicator"] for s in body["top_senders"])
    csv_text = api_client.get("/placement-cell/senders.csv").text
    assert "careerd•••@ybl" in csv_text and "simulated demo data" in csv_text and "talentbridge" not in csv_text


def test_seeded_data_is_invisible_without_demo_mode(seeded, api_client, monkeypatch):
    monkeypatch.delenv("DEMO_MODE", raising=False)
    body = api_client.get("/placement-cell/dashboard").json()
    assert body["simulated"] is False
    assert not body["top_senders"]
    csv_text = api_client.get("/placement-cell/senders.csv").text
    assert "gmail.com" not in csv_text and "nimbuslearn" not in csv_text and "careerd" not in csv_text
    assert api_client.get("/indicators/stats").json()["indicators"] == []
    text = (DEMO_LETTERS / "scam_shared_upi_corvane.txt").read_text(encoding="utf-8")
    community = _community(api_client.post("/analyze", data={"text": text}).json())
    assert community["status"] == "pass" and "flagged" not in community["details"]


def test_withdrawn_seeded_report_is_excluded(seeded, api_client):
    report_id = demo_seed.seed_report_id("upi_careerdesk", 0)
    cr.withdraw_report(seeded, f"demo-seed:{report_id}")                  # the seeded withdrawal-code verifier
    body = api_client.get("/placement-cell/dashboard").json()
    assert next(s for s in body["top_senders"] if s["indicator"] == "careerd•••@ybl")["reports"] == 5
    text = (DEMO_LETTERS / "scam_shared_upi_corvane.txt").read_text(encoding="utf-8")
    community = _community(api_client.post("/analyze", data={"text": text}).json())
    assert "has been flagged in 5 reports from VIT Pune students" in community["details"]


def test_corvane_letter_gives_the_exact_upi_warning_end_to_end(seeded, api_client):
    text = (DEMO_LETTERS / "scam_shared_upi_corvane.txt").read_text(encoding="utf-8")
    body = api_client.post("/analyze", data={"text": text}).json()
    community = _community(body)
    assert community["status"] == "fail"
    assert ("This UPI ID (careerd•••@ybl) has been flagged in 6 reports from VIT Pune students"
            " (simulated demo data).") in community["details"]
    assert "careerdesk.fees" not in community["details"]                   # masked, never raw
    assert (body["overall_risk_score"], body["risk_band"]) == (100.0, "high risk")
    dashboard = api_client.get("/placement-cell/dashboard").json()
    # The same sender, in the same masked form, is on the placement-cell page and in the report flow.
    assert "careerd•••@ybl" in {s["indicator"] for s in dashboard["top_senders"]}
    assert any(i["masked"] == "careerd•••@ybl" for i in body["reportable_indicators"])


def test_gmail_placement_desk_letter_gives_the_exact_email_warning(seeded, api_client):
    text = (DEMO_LETTERS / "scam_gmail_placement_desk.txt").read_text(encoding="utf-8")
    body = api_client.post("/analyze", data={"text": text}).json()
    community = _community(body)
    assert community["status"] == "fail"
    assert ("This email address (pl•••@gmail.com) has been flagged in 12 reports from VIT Pune students"
            " (simulated demo data).") in community["details"]
    assert "placement.desk.vit" not in community["details"]
    assert (body["overall_risk_score"], body["risk_band"]) == (100.0, "high risk")


def test_disputed_seeded_domain_says_so(seeded):
    sender = _sender("disputed_domain")
    item = {"indicator_type": "domain", "normalized_value": cr.normalize("domain", sender["value"]),
            "masked": cr.masked("domain", sender["value"])}
    match = cr.lookup_community(seeded, [item], cr.minhash_signature("Unrelated incoming letter text for this test."))
    assert match["details"] == ("This domain (nimbuslearn-hiring.example) has been flagged in 4 reports from VIT Pune "
                                "students (simulated demo data). The company has disputed this, under review.")
    assert match["risk_points"] == 25                                       # an unverified dispute keeps scoring


def test_phone_warning_uses_the_same_pattern(seeded):
    sender = _sender("phone_recruiter")
    item = {"indicator_type": "phone", "normalized_value": cr.normalize("phone", sender["value"]),
            "masked": cr.masked("phone", sender["value"])}
    match = cr.lookup_community(seeded, [item], cr.minhash_signature("Unrelated incoming letter text for this test."))
    assert match["details"] == ("This phone number (+91 ••••••3210) has been flagged in 4 reports from VIT Pune "
                                "students (simulated demo data).")


def test_simulated_rows_are_always_labelled_wherever_they_are_shown(seeded, api_client):
    """Whenever is_demo rows are part of a response, the banner flag and the suffix are present."""
    body = api_client.get("/placement-cell/dashboard").json()
    assert body["top_senders"] and all(s["simulated"] for s in body["top_senders"])
    assert body["simulated"] is True
    for sender in demo_seed.load_senders():
        if sender["reports"] < 3:
            continue
        item = {"indicator_type": sender["indicator_type"],
                "normalized_value": cr.normalize(sender["indicator_type"], sender["value"]),
                "masked": cr.masked(sender["indicator_type"], sender["value"])}
        match = cr.lookup_community(seeded, [item], cr.minhash_signature("Unrelated incoming letter text here."))
        assert match["simulated"] is True and cr.SIMULATED_SUFFIX in match["details"], sender["key"]


def test_scoring_buckets_are_unchanged_by_the_exact_wording():
    base = [{"check_name": "domain_verification", "status": "insufficient_information"},
            {"check_name": "gstin_verification", "status": "insufficient_information", "identifier_present": False},
            {"check_name": "payment_detection", "status": "pass"},
            {"check_name": "sender_authentication", "status": "not_applicable"}]
    for points, bucket in ((25, "3+"), (40, "10+")):
        result = calculate_risk_score([*base, {"check_name": "community_reports", "status": "fail",
                                               "risk_points": points, "indicator_points": points,
                                               "details": "This UPI ID (x•••@ybl) has been flagged in 6 reports."}])
        assert any(f"Reported in {bucket} separate reports" in r["text"] for r in result["reasons"]), result["reasons"]
    # Community evidence alone never forces high risk, whatever the count.
    capped = calculate_risk_score([*base, {"check_name": "community_reports", "status": "fail", "risk_points": 40,
                                           "indicator_points": 40, "details": "flagged in 99 reports"}])
    assert capped["risk_band"] != "high risk"
