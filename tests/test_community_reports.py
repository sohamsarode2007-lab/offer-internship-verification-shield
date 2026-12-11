import json
import re
from datetime import timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.database import Base
from app.models.models import (CommunityDispute, CommunityIndicator, CommunityReport,
    CommunityToken)
from app.services import community_reports as cr


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setenv("INDICATOR_PEPPER", "test-secret-pepper")
    monkeypatch.setenv("INDICATOR_KEY_VERSION", "7")
    monkeypatch.delenv("INDICATOR_PEPPER_PREVIOUS", raising=False)
    monkeypatch.setenv("DEMO_MODE", "0")
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def candidate(kind="upi", value="rky.verma@ybl"):
    return {"indicator_type": kind, "digest": cr._digest(kind, value, "test-secret-pepper"),
            "key_version": 7, "masked": cr.masked(kind, value), "normalized_value": cr.normalize(kind, value)}


def backdate(db, result, days):
    import hashlib
    row = db.query(CommunityReport).filter_by(
        withdrawal_code_hash=hashlib.sha256(result["withdrawal_code"].encode()).hexdigest()).one()
    row.created_at = cr._utcnow() - timedelta(days=days)
    db.commit()


def store_report(db, item=None, text="Acme offers a role and asks candidates to submit fees.", same_day=False):
    """Reports alternate between today and yesterday so they meet the two-day gate, unless same_day is set."""
    token, preview = cr.issue_report_token(db, [item] if item else [], cr.minhash_signature(text))
    result = cr.accept_report(db, token, [item["indicator_type"] + ":" + item["digest"]] if item else [], True, cr.CONSENT_VERSION)
    backdate(db, result, 0 if same_day else db.query(CommunityReport).count() % 2)
    return result, preview


def test_hmac_normalization_matches_vpa_case_insensitively(monkeypatch):
    monkeypatch.setenv("INDICATOR_PEPPER", "test-secret-pepper")
    assert cr._digest("upi", "Rky.Verma@YBL", "test-secret-pepper") == cr._digest("upi", "rky.verma@ybl", "test-secret-pepper")


def test_candidate_email_and_phone_are_never_scammer_indicators(monkeypatch):
    monkeypatch.setenv("INDICATOR_PEPPER", "test-secret-pepper")
    text = ("To: student@candidate.example\nDear Student\nCandidate phone: +91 9876543210\n"
            "Pay processing fee Rs 500 to rky.verma@ybl. Contact HR at +91 9123456789.")
    payment = {"status": "fail"}
    found = cr.extract_indicators(text, None, payment)
    assert all("student@candidate.example" not in str(x) and "9876543210" not in str(x) for x in found)
    assert any(x["indicator_type"] == "phone" and x["normalized_value"] == "+919123456789" for x in found)
    assert any(x["indicator_type"] == "upi" for x in found)


def test_authenticated_sender_is_extractable_but_to_and_cc_are_not(monkeypatch):
    monkeypatch.setenv("INDICATOR_PEPPER", "test-secret-pepper")
    text = "To: victim@candidate.example\nCc: copy@candidate.example\nDear Victim\nNo payment fee."
    parsed = {"sender_email": "hr@corp.example", "sender_domain": "corp.example"}
    found = cr.extract_indicators(text, parsed, {"status": "pass"})
    values = {x["normalized_value"] for x in found}
    assert values == {"hr@corp.example", "corp.example"}


def test_masked_preview_and_deselected_indicator_is_not_stored(db):
    upi, phone = candidate(), candidate("phone", "+91 9123456789")
    token, preview = cr.issue_report_token(db, [upi, phone], cr.minhash_signature("Pay a fee for this role."))
    assert any(x["masked"] == "rky.ver•••@ybl" for x in preview)
    selected = ["upi:" + upi["digest"]]
    cr.accept_report(db, token, selected, True, cr.CONSENT_VERSION)
    rows = db.query(CommunityIndicator).all()
    assert len(rows) == 1
    assert rows[0].indicator_type == "upi"
    assert db.query(CommunityIndicator).filter_by(digest=phone["digest"]).count() == 0


def test_report_consent_is_required_and_only_version_five_is_valid(db):
    token, _ = cr.issue_report_token(db, [], cr.minhash_signature("A template text has sufficient words to compare."))
    with pytest.raises(ValueError, match="consent"):
        cr.accept_report(db, token, [], False, cr.CONSENT_VERSION)
    for obsolete in (1, 2, 3, 4):  # v4 named the public scam-trends page; v5 names the VIT Pune placement cell
        with pytest.raises(ValueError, match="consent"):
            cr.accept_report(db, token, [], True, obsolete)
    assert cr.CONSENT_VERSION == 5
    cr.accept_report(db, token, [], True, 5)


def test_report_token_tamper_reuse_and_expiry_are_rejected(db):
    token, _ = cr.issue_report_token(db, [], cr.minhash_signature("A sufficiently long synthetic letter template."))
    tampered = token[:-1] + ("0" if token[-1] != "0" else "1")
    with pytest.raises(ValueError, match="invalid report token"):
        cr.accept_report(db, tampered, [], True, cr.CONSENT_VERSION)
    cr.accept_report(db, token, [], True, cr.CONSENT_VERSION)
    with pytest.raises(ValueError, match="already used"):
        cr.accept_report(db, token, [], True, cr.CONSENT_VERSION)

    expired, _ = cr.issue_report_token(db, [], cr.minhash_signature("A second synthetic letter template."))
    payload = cr._decode_token(expired, "test-secret-pepper")
    payload["exp"] = int((cr._utcnow() - timedelta(hours=1)).timestamp())
    state = db.get(CommunityToken, payload["jti"])
    state.expires_at = cr._utcnow() - timedelta(hours=1)
    import base64, hmac, hashlib
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()).decode().rstrip("=")
    sig = hmac.new(b"test-secret-pepper", ("report-token:" + body).encode(), hashlib.sha256).hexdigest()
    with pytest.raises(ValueError, match="expired"):
        cr.accept_report(db, body + "." + sig, [], True, cr.CONSENT_VERSION)


def test_indicator_thresholds_are_three_then_ten_reports(db):
    item = candidate()
    for _ in range(2):
        store_report(db, item)
    match = cr.lookup_community(db, [item], cr.minhash_signature("A unique incoming letter without enough common words."))
    assert match["risk_points"] == 0
    store_report(db, item)
    match = cr.lookup_community(db, [item], cr.minhash_signature("An incoming letter that does not resemble template."))
    assert match["risk_points"] == 25
    assert match["details"] == "This UPI ID (rky.ver•••@ybl) has been flagged in 3 reports from VIT Pune students."
    assert "rky.verma" not in match["details"]                          # masked form only, never the raw value
    for _ in range(6):
        store_report(db, item)
    match = cr.lookup_community(db, [item], cr.minhash_signature("An incoming letter that does not resemble template."))
    assert match["risk_points"] == 25                                    # 9 reports: still the 3-9 bucket
    assert "flagged in 9 reports" in match["details"]
    store_report(db, item)
    match = cr.lookup_community(db, [item], cr.minhash_signature("An incoming letter that does not resemble template."))
    assert match["risk_points"] == 40
    assert match["details"] == "This UPI ID (rky.ver•••@ybl) has been flagged in 10 reports from VIT Pune students."
    for _ in range(5):
        store_report(db, item)
    match = cr.lookup_community(db, [item], cr.minhash_signature("An incoming letter that does not resemble template."))
    assert match["risk_points"] == 40 and "flagged in 15 reports" in match["details"]   # capped bucket, exact wording


def test_correlated_indicator_and_template_evidence_caps_at_forty(db):
    items = [candidate(), candidate("email", "hr@fraud.example"), candidate("domain", "fraud.example")]
    text = "A reported synthetic recruitment letter with a fee request and contact instructions."
    signature = cr.minhash_signature(text)
    for day in range(3):
        token, _ = cr.issue_report_token(db, items, signature)
        selected = [x["indicator_type"] + ":" + x["digest"] for x in items]
        backdate(db, cr.accept_report(db, token, selected, True, cr.CONSENT_VERSION), day)
    incoming = [dict(x) for x in items]
    match = cr.lookup_community(db, incoming, signature)
    assert match["risk_points"] == 40


def test_community_only_high_score_is_capped_to_manual_review():
    from app.services.risk_scoring import calculate_risk_score
    result = calculate_risk_score([
        {"check_name": "domain_verification", "status": "insufficient_information"},
        {"check_name": "gstin_verification", "status": "insufficient_information", "identifier_present": False},
        {"check_name": "payment_detection", "status": "pass"},
        {"check_name": "sender_authentication", "status": "not_applicable"},
        {"check_name": "community_reports", "status": "fail", "risk_points": 100},
    ])
    assert result["overall_risk_score"] == 60
    assert result["risk_band"] == "insufficient evidence, verify manually"
    assert "Reported by other job seekers; not enough independent evidence to call this high risk." in result["risk_factors"]


def test_payment_demand_still_allows_high_risk_with_community_evidence():
    from app.services.risk_scoring import calculate_risk_score
    result = calculate_risk_score([
        {"check_name": "domain_verification", "status": "pass"},
        {"check_name": "gstin_verification", "status": "pass", "identifier_present": True},
        {"check_name": "payment_detection", "status": "fail", "demands": ["processing fee"]},
        {"check_name": "community_reports", "status": "fail", "risk_points": 40},
    ])
    assert result["risk_band"] == "high risk"
    assert not any("not enough independent evidence to call this high risk" in x for x in result["risk_factors"])


def test_community_match_does_not_satisfy_external_verification_guard():
    from app.services.risk_scoring import calculate_risk_score
    result = calculate_risk_score([
        {"check_name": "domain_verification", "status": "pass"},
        {"check_name": "gstin_verification", "status": "pass", "identifier_present": True},
        {"check_name": "payment_detection", "status": "pass"},
        {"check_name": "community_reports", "status": "fail", "risk_points": 25,
         "details": "This upi was reported in 3+ separate reports."},
    ])
    assert result["risk_band"] == "insufficient evidence, verify manually"
    assert any("no externally verified registry match" in x
               for x in result["risk_factors"])


def test_redacted_template_match_ignores_candidate_name_and_amount():
    left = "Dear Alice,\nCandidate name: Alice\nPay Rs 5000 to join. Reply with your availability by 12/03/2026."
    right = "Dear Priya,\nCandidate name: Priya\nPay Rs 9000 to join. Reply with your availability by 22/04/2026."
    assert cr.similarity(cr.minhash_signature(left), cr.minhash_signature(right)) >= 0.8


def test_redacted_min_hash_template_match_scores_a_lightly_edited_copy(db):
    original = ("Dear Alice,\nCandidate name: Alice\nWe are pleased to offer the analyst internship. "
                "Please confirm your joining date and reply to the recruitment team. The role includes "
                "training, weekly meetings, and project work with our engineering group. Pay Rs 5000 "
                "for the required onboarding kit before you start.")
    edited = ("Dear Priya,\nCandidate name: Priya\nWe are pleased to offer the analyst internship. "
              "Please confirm your joining date and reply to the recruitment team. The role includes "
              "training, weekly meetings, and project work with our engineering group. Pay Rs 9000 "
              "for the required onboarding kit before you start.")
    original_sig = cr.minhash_signature(original)
    edited_sig = cr.minhash_signature(edited)
    assert cr.similarity(original_sig, edited_sig) >= 0.8
    token, _ = cr.issue_report_token(db, [], original_sig)
    cr.accept_report(db, token, [], True, cr.CONSENT_VERSION)
    match = cr.lookup_community(db, [], edited_sig)
    assert match["risk_points"] == 25
    assert "similar to a reported scam template" in match["details"]


def test_dispute_keeps_indicator_scoring_with_review_note(db):
    item = candidate()
    for _ in range(3):
        store_report(db, item)
    db.add(CommunityDispute(indicator_type="upi", digest=item["digest"], key_version=7,
        contact_email="legal@acme.example", reason="This is our payment address.", domain_verified=False))
    db.commit()
    match = cr.lookup_community(db, [item], cr.minhash_signature("No matching letter wording in this document."))
    assert match["risk_points"] == 25
    assert match["details"] == ("This UPI ID (rky.ver•••@ybl) has been flagged in 3 reports from VIT Pune students. "
                                "The company has disputed this, under review.")


def test_verified_same_domain_dispute_suppresses_domain_while_unverified_does_not(db):
    item = candidate("domain", "acme.example")
    for _ in range(3):
        store_report(db, item)
    dispute = CommunityDispute(indicator_type="domain", digest=item["digest"], key_version=7,
        contact_email="legal@acme.example", reason="We dispute this.", domain_verified=False)
    db.add(dispute)
    db.commit()
    signature = cr.minhash_signature("An unrelated letter text with no shared template shingles.")
    assert cr.lookup_community(db, [item], signature)["risk_points"] == 25
    dispute.domain_verified = True
    db.commit()
    assert cr.lookup_community(db, [item], signature)["risk_points"] == 0


def test_withdrawal_deletes_report_contributions_and_code_is_single_use(db):
    item = candidate()
    result, _ = store_report(db, item)
    assert db.query(CommunityIndicator).count() == 1
    assert cr.withdraw_report(db, result["withdrawal_code"])["status"] == "withdrawn"
    assert db.query(CommunityIndicator).count() == 0
    with pytest.raises(ValueError, match="invalid"):
        cr.withdraw_report(db, result["withdrawal_code"])


def test_retention_purges_inactive_report_tokens_and_resolved_dispute_contacts(db):
    item = candidate()
    store_report(db, item)
    report = db.query(CommunityReport).first()
    report.last_seen_at = cr._utcnow() - timedelta(days=731)
    token = db.query(CommunityToken).first()
    token.expires_at = cr._utcnow() - timedelta(hours=49)
    db.add(CommunityDispute(indicator_type="upi", digest=item["digest"], key_version=7,
        contact_email="legal@acme.example", reason="Resolved.", resolved_at=cr._utcnow() - timedelta(days=366)))
    db.commit()
    cr.purge_expired(db)
    assert db.query(CommunityReport).count() == 0
    assert db.query(CommunityToken).count() == 0
    assert db.query(CommunityDispute).count() == 0


def test_database_contains_no_raw_indicator_or_offer_text(db):
    value = "rky.verma@ybl"
    text = "Dear Alice. Pay Rs 5000 to join this fictional internship."
    store_report(db, candidate("upi", value), text)
    from sqlalchemy import text as sql_text
    for table in ("community_reports", "community_indicators", "community_template_bands", "community_tokens"):
        rows = db.execute(sql_text(f"SELECT * FROM {table}")).fetchall()
        serialized = repr(rows)
        assert value not in serialized
        assert "Dear Alice" not in serialized
        # A whole-word match: the bare digits "5000" can occur by chance inside a timestamp's microseconds or a hash
        # (this test failed about one run in a hundred before), which says nothing about leaked text.
        assert not re.search(r"\b5000\b", serialized)


def test_key_rotation_keeps_prior_hash_matchable(monkeypatch, db):
    item = candidate()
    store_report(db, item)
    monkeypatch.setenv("INDICATOR_PEPPER", "new-secret-pepper")
    monkeypatch.setenv("INDICATOR_KEY_VERSION", "8")
    monkeypatch.setenv("INDICATOR_PEPPER_PREVIOUS", "7:test-secret-pepper")
    incoming = candidate()
    incoming["key_version"] = 8
    incoming["digest"] = cr._digest("upi", incoming["normalized_value"], "new-secret-pepper")
    match = cr.lookup_community(db, [incoming], cr.minhash_signature("Unrelated incoming text with other words."))
    assert match["risk_points"] == 0  # one prior report is below the scoring threshold
    for _ in range(2):
        store_report(db, item)
    match = cr.lookup_community(db, [incoming], cr.minhash_signature("Unrelated incoming text with other words."))
    assert match["risk_points"] == 25


def test_aggregate_stats_suppress_cells_below_five(db):
    item = candidate()
    for _ in range(4):
        store_report(db, item)
    assert cr.stats(db)["indicators"] == [{"indicator_type": "upi", "reports": None, "suppressed": True}]
    store_report(db, item)
    assert cr.stats(db)["indicators"] == [{"indicator_type": "upi", "reports": 5, "suppressed": False}]


@pytest.mark.parametrize("demo_mode", [None, "0"])
def test_simulated_rows_are_invisible_outside_demo_mode(monkeypatch, db, demo_mode):
    item = candidate()
    for _ in range(5):
        store_report(db, item)
    db.query(cr.CommunityReport).update({"is_demo": True})
    db.commit()
    if demo_mode is None:
        monkeypatch.delenv("DEMO_MODE", raising=False)
    else:
        monkeypatch.setenv("DEMO_MODE", demo_mode)
    match_signature = cr.minhash_signature("This unrelated text does not resemble any template.")
    match = cr.lookup_community(db, [item], match_signature)
    assert match["risk_points"] == 0 and match["simulated"] is False
    assert "simulated" not in match["details"]
    assert cr.stats(db)["indicators"] == []


def test_simulated_rows_count_in_demo_mode_and_are_always_labelled(monkeypatch, db):
    item = candidate()
    for _ in range(5):
        store_report(db, item)
    db.query(cr.CommunityReport).update({"is_demo": True})
    db.commit()
    monkeypatch.setenv("DEMO_MODE", "1")
    match = cr.lookup_community(db, [item], cr.minhash_signature("This unrelated text does not resemble any template."))
    assert match["risk_points"] == 25 and match["simulated"] is True
    assert match["details"] == ("This UPI ID (rky.ver•••@ybl) has been flagged in 5 reports from VIT Pune students"
                                " (simulated demo data).")
    assert cr.stats(db)["indicators"] == [{"indicator_type": "upi", "reports": 5, "suppressed": False}]


def test_real_and_simulated_reports_both_count_in_demo_mode(monkeypatch, db):
    item = candidate()
    for _ in range(4):
        store_report(db, item)
    first_two = [r.id for r in db.query(cr.CommunityReport).order_by(cr.CommunityReport.id).limit(2)]
    db.query(cr.CommunityReport).filter(cr.CommunityReport.id.in_(first_two)).update(
        {"is_demo": True}, synchronize_session=False)
    db.commit()
    signature = cr.minhash_signature("This unrelated text does not resemble any template.")
    monkeypatch.setenv("DEMO_MODE", "1")
    demo = cr.lookup_community(db, [item], signature)
    assert "flagged in 4 reports" in demo["details"] and demo["details"].endswith("(simulated demo data).")
    monkeypatch.delenv("DEMO_MODE")
    real_only = cr.lookup_community(db, [item], signature)
    assert real_only["risk_points"] == 0                     # 2 real reports: below the threshold
    assert "simulated" not in real_only["details"]


def test_one_days_reports_never_count_even_at_ten(db):
    """Non-trigger for the two-day gate: a burst in one sitting adds no points and no public count."""
    item = candidate()
    for _ in range(10):
        store_report(db, item, same_day=True)
    match = cr.lookup_community(db, [item], cr.minhash_signature("An unrelated incoming letter about something else."))
    assert match["risk_points"] == 0
    assert cr.stats(db)["indicators"] == [{"indicator_type": "upi", "reports": None, "suppressed": True}]


def test_reports_across_two_days_count(db):
    item = candidate()
    store_report(db, item, same_day=True)
    store_report(db, item, same_day=True)
    r, _ = store_report(db, item, same_day=True)
    backdate(db, r, 2)
    match = cr.lookup_community(db, [item], cr.minhash_signature("An unrelated incoming letter about something else."))
    assert match["risk_points"] == 25


def test_disputes_lapse_after_ninety_days_and_are_deleted_later(db):
    item = candidate("domain", "lapse.example")
    for _ in range(3):
        store_report(db, item)
    row = CommunityDispute(indicator_type="domain", digest=item["digest"], key_version=7,
        contact_email="a@lapse.example", reason="reported_in_error", domain_verified=True)
    db.add(row)
    db.commit()
    other = cr.minhash_signature("An unrelated incoming letter about something else.")
    assert cr.lookup_community(db, [item], other)["risk_points"] == 0     # verified dispute suppresses the domain
    row.created_at = cr._utcnow() - timedelta(days=cr.DISPUTE_ACTIVE_DAYS + 1)
    db.commit()
    assert cr.lookup_community(db, [item], other)["risk_points"] == 25    # lapsed: warning counts again
    row.created_at = cr._utcnow() - timedelta(days=cr.DISPUTE_KEEP_DAYS + 1)
    db.commit()
    cr.purge_expired(db)
    assert db.query(CommunityDispute).count() == 0


def test_old_analysis_results_and_their_check_rows_are_deleted(db):
    from app.models.models import CheckResult, Offer, VerificationResult
    now = cr._utcnow()
    for age, label in ((cr.ANALYSIS_RETENTION_DAYS + 1, "old"), (5, "recent")):
        offer = Offer(title=None, created_at=now - timedelta(days=age))
        offer.verifications.append(VerificationResult(overall_risk_score=10, completeness_percentage=50,
            check_results=[CheckResult(check_name=label, status="pass")]))
        db.add(offer)
    db.commit()
    cr.purge_expired(db)
    assert [c.check_name for c in db.query(CheckResult).all()] == ["recent"]
    assert db.query(Offer).count() == 1 and db.query(VerificationResult).count() == 1


def test_short_offers_under_five_words_do_not_collide_on_empty_minhash(db):
    short_scam = "Pay fee rky.verma@ybl"
    short_legit = "Short offer note"
    sig_scam = cr.minhash_signature(short_scam)
    sig_legit = cr.minhash_signature(short_legit)
    assert sig_scam == []
    assert sig_legit == []
    item = candidate()
    token, _ = cr.issue_report_token(db, [item], sig_scam)
    assert token is not None
    cr.accept_report(db, token, [f"{item['indicator_type']}:{item['digest']}"], True, cr.CONSENT_VERSION)
    assert cr.lookup_community(db, [], sig_legit)["risk_points"] == 0
    assert cr.issue_report_token(db, [], sig_legit) == (None, [])



def store_linked(db, items, days_ago):
    token, _ = cr.issue_report_token(db, items, cr.minhash_signature("Synthetic letter text used only by this test."))
    selected = [x["indicator_type"] + ":" + x["digest"] for x in items]
    result = cr.accept_report(db, token, selected, True, cr.CONSENT_VERSION)
    backdate(db, result, days_ago)
    return result


LINK_SIG = cr.minhash_signature("An unrelated incoming letter about something else entirely.")


def campaign(db, extra_reports=2, seed_days=(0, 1)):
    """Two reports hold phone + upi; `extra_reports` more hold the upi only. Returns (phone, upi)."""
    phone, upi = candidate("phone", "+919876500001"), candidate("upi", "campaign.one@ybl")
    for days in seed_days:
        store_linked(db, [phone, upi], days)
    for n in range(extra_reports):
        store_linked(db, [upi], n % 2)
    return phone, upi


def test_two_reports_tied_to_a_wider_cluster_add_linked_points(db):
    phone, _ = campaign(db, extra_reports=2)
    match = cr.lookup_community(db, [phone], LINK_SIG)
    assert match["risk_points"] == 15
    assert "linked to a wider set of reports" in match["details"]


def test_older_consent_bridge_reports_do_not_expand_campaign(db):
    phone, upi = campaign(db, extra_reports=2)
    bridge_rows = db.query(CommunityIndicator).filter_by(
        indicator_type="upi", digest=upi["digest"], key_version=upi["key_version"]).all()
    bridge_only_ids = [row.report_id for row in bridge_rows
                       if db.query(CommunityIndicator).filter_by(report_id=row.report_id).count() == 1]
    assert len(bridge_only_ids) == 2
    db.query(CommunityReport).filter(CommunityReport.id.in_(bridge_only_ids)).update(
        {CommunityReport.consent_version: cr.CONSENT_VERSION - 1}, synchronize_session=False)
    db.commit()
    assert cr.lookup_community(db, [phone], LINK_SIG)["risk_points"] == 0


def test_cluster_below_four_reports_adds_nothing(db):
    phone, _ = campaign(db, extra_reports=1)
    assert cr.lookup_community(db, [phone], LINK_SIG)["risk_points"] == 0


def test_a_single_report_never_links_even_to_a_large_cluster(db):
    phone, upi = candidate("phone", "+919876500002"), candidate("upi", "campaign.two@ybl")
    store_linked(db, [phone, upi], 0)
    for n in range(6):
        store_linked(db, [upi], n % 2)
    assert cr.lookup_community(db, [phone], LINK_SIG)["risk_points"] == 0


def test_two_seed_reports_from_one_day_do_not_link(db):
    phone, _ = campaign(db, extra_reports=3, seed_days=(0, 0))
    assert cr.lookup_community(db, [phone], LINK_SIG)["risk_points"] == 0


def test_withdrawn_and_demo_reports_do_not_grow_the_cluster(db):
    import hashlib
    phone, upi = campaign(db, extra_reports=1)
    withdrawn = store_linked(db, [upi], 1)
    cr.withdraw_report(db, withdrawn["withdrawal_code"])
    demo = store_linked(db, [upi], 0)
    db.query(CommunityReport).filter_by(
        withdrawal_code_hash=hashlib.sha256(demo["withdrawal_code"].encode()).hexdigest()).update({"is_demo": True})
    db.commit()
    assert cr.lookup_community(db, [phone], LINK_SIG)["risk_points"] == 0


def test_a_disputed_bridge_indicator_is_not_followed(db):
    phone, upi = campaign(db, extra_reports=2)
    db.add(CommunityDispute(indicator_type="upi", digest=upi["digest"], key_version=7,
        contact_email="legal@acme.example", reason="This is our payment address.", domain_verified=False))
    db.commit()
    assert cr.lookup_community(db, [phone], LINK_SIG)["risk_points"] == 0


def test_linked_points_do_not_stack_with_direct_points(db):
    phone, upi = candidate("phone", "+919876500003"), candidate("upi", "campaign.three@ybl")
    for n in range(3):
        store_linked(db, [phone, upi], n % 2)
    assert cr.lookup_community(db, [phone], LINK_SIG)["risk_points"] == 25


def test_linked_points_alone_never_produce_high_risk():
    from app.services.risk_scoring import calculate_risk_score
    result = calculate_risk_score([
        {"check_name": "domain_verification", "status": "fail"},
        {"check_name": "gstin_verification", "status": "insufficient_information", "identifier_present": False},
        {"check_name": "payment_detection", "status": "pass"},
        {"check_name": "sender_authentication", "status": "not_applicable"},
        {"check_name": "community_reports", "status": "fail", "risk_points": 15,
         "details": "This phone appears in reports linked to a wider set of reports."},
    ])
    with_community = result["overall_risk_score"]
    without = calculate_risk_score([
        {"check_name": "domain_verification", "status": "fail"},
        {"check_name": "gstin_verification", "status": "insufficient_information", "identifier_present": False},
        {"check_name": "payment_detection", "status": "pass"},
        {"check_name": "sender_authentication", "status": "not_applicable"},
    ])["overall_risk_score"]
    assert with_community - without == 15
    assert any("linked to a wider set of reports" in x for x in result["risk_factors"])


def _extract(text):
    return {(x["indicator_type"], x["normalized_value"]): x["masked"]
            for x in cr.extract_indicators(text, None, {"status": "pass"})}


def test_telegram_link_and_labelled_handle_are_extracted_and_masked(db):
    found = _extract("Telegram: @Priya_HR_2026\nTo apply, message t.me/Offer_Desk_Team today.")
    assert found[("telegram", "priya_hr_2026")] == "@Pri•••"
    assert ("telegram", "offer_desk_team") in found


def test_email_local_parts_and_unlabelled_handles_are_not_telegram(db):
    assert not any(kind == "telegram" for kind, _ in _extract("Contact: hr@acme.example"))
    assert not any(kind == "telegram" for kind, _ in _extract("Contact us on Instagram @acme_careers"))
    assert not any(kind == "telegram" for kind, _ in _extract("Join the group: t.me/joinchat/abc12345"))
    assert not any(kind == "telegram" for kind, _ in _extract("Telegram: @abc"))


def test_telegram_handle_links_two_reports_to_a_wider_cluster(db):
    handle, upi = candidate("telegram", "@Priya_HR_2026"), candidate("upi", "campaign.four@ybl")
    assert handle["normalized_value"] == "priya_hr_2026"
    for days in (0, 1):
        store_linked(db, [handle, upi], days)
    for n in range(2):
        store_linked(db, [upi], n % 2)
    assert cr.lookup_community(db, [handle], LINK_SIG)["risk_points"] == 15


# --- Indian numbers written with spaces or hyphens ---------------------------------

@pytest.mark.parametrize("text", [
    "Call 9876543210 to confirm",
    "Call +91 98765 43210 to confirm",
    "Call 98765-43210 to confirm",
    "WhatsApp +91-9876543210 now",
    "Call 98 7654 3210 to confirm",
    "Call 91 98765 43210 to confirm",
])
def test_phone_numbers_in_common_indian_formats_normalise_to_one_value(text):
    found = [cr.normalize("phone", m.group(0)) for m in cr.PHONE_RE.finditer(text)]
    assert found == ["+919876543210"]


@pytest.mark.parametrize("text", [
    "Stipend Rs 15,000 per month", "Reference 2026-12-04 and 12/04/2026", "Account 123456789012 IFSC",
    "Batch 5 of 10, room 204", "Order 98765432 placed", "Call 5987654321 now",
])
def test_other_digit_runs_are_not_phone_numbers(text):
    assert cr.PHONE_RE.search(text) is None


def test_spaced_numbers_are_removed_from_stored_text():
    out = cr.redact_text("Pay via phone +91 98765 43210 or 98765-43210 today")
    assert "98765" not in out and out.count("<PHONE>") == 2


def test_a_spaced_number_becomes_a_phone_indicator(monkeypatch):
    monkeypatch.setenv("INDICATOR_PEPPER", "test-pepper")
    kinds = [i["indicator_type"] if isinstance(i, dict) else i[0]
             for i in cr.extract_indicators("Call +91 98765 43210 to confirm", None, {"status": "pass"})]
    assert "phone" in kinds


def test_a_lookup_refreshes_last_seen_only_when_it_is_over_a_day_old(db, monkeypatch):
    monkeypatch.setenv("INDICATOR_PEPPER", "test-secret-pepper")
    monkeypatch.setenv("INDICATOR_KEY_VERSION", "7")
    upi = candidate()
    for n in range(3):
        store_linked(db, [upi], n * 2)
    fresh = cr._utcnow() - timedelta(hours=2)
    db.query(cr.CommunityReport).update({"last_seen_at": fresh}); db.commit()
    cr.lookup_community(db, [upi], LINK_SIG)
    assert {r.last_seen_at.replace(tzinfo=None) for r in db.query(cr.CommunityReport)} == {fresh.replace(tzinfo=None)}
    old = cr._utcnow() - timedelta(days=3)
    db.query(cr.CommunityReport).update({"last_seen_at": old}); db.commit()
    cr.lookup_community(db, [upi], LINK_SIG)
    assert all(r.last_seen_at.replace(tzinfo=None) > old.replace(tzinfo=None) for r in db.query(cr.CommunityReport))


def test_a_resolved_dispute_is_kept_for_twelve_months_after_resolution(db):
    now = cr._utcnow()
    def dispute(digest, created_days_ago, resolved_days_ago):
        db.add(CommunityDispute(indicator_type="upi", digest=digest, key_version=7, contact_email="legal@acme.example",
            reason="r", created_at=now - timedelta(days=created_days_ago),
            resolved_at=None if resolved_days_ago is None else now - timedelta(days=resolved_days_ago)))
    dispute("a" * 64, cr.DISPUTE_KEEP_DAYS + 1, 5)        # created long ago, resolved days ago: kept
    dispute("b" * 64, cr.DISPUTE_KEEP_DAYS + 1, None)     # unresolved past the keep period: deleted
    dispute("c" * 64, 500, 366)                           # resolved over 12 months ago: deleted
    db.commit()
    cr.purge_expired(db)
    assert {d.digest for d in db.query(CommunityDispute)} == {"a" * 64}


def test_reports_from_an_older_consent_version_do_not_affect_scores(db):
    text = "Acme offers a role and asks candidates to submit fees before joining the company."
    sig = cr.minhash_signature(text)
    item = candidate()
    for _ in range(3):
        store_report(db, item, text)
    assert cr.lookup_community(db, [item], sig)["risk_points"] > 0
    assert cr.lookup_community(db, [], sig)["risk_points"] == 25                  # template match counts today
    db.query(CommunityReport).update({"consent_version": cr.CONSENT_VERSION - 1}); db.commit()
    assert cr.lookup_community(db, [item], sig)["risk_points"] == 0               # indicator and template matches both ignored
    assert cr.lookup_community(db, [], sig)["risk_points"] == 0
