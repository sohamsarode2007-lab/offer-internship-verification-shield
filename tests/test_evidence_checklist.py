from app.services.evidence_checklist import build


def test_checklist_reports_missing_and_available_evidence():
    rows = build({"sender_email": {"value": "hr@quillmere.example"},
                  "company_name": {"value": "Quillmere Analytics Limited"}},
                 "Quillmere Analytics Limited offers an internship. Contact hr@quillmere.example.",
                 [{"check_name": "domain_verification", "status": "pass"}])
    by_id = {row["id"]: row for row in rows}
    assert by_id["sender_email"]["status"] == "present"
    assert by_id["company_name"]["status"] == "present"
    assert by_id["eml_headers"]["status"] == "missing"
    assert by_id["cin"]["status"] == "missing"
    assert all(row["advice"] for row in rows)


def test_supplied_but_unavailable_lookup_is_not_called_missing():
    rows = build({"cin": {"value": "U74999DL2016PTC298345"}}, "CIN U74999DL2016PTC298345",
                 [{"check_name": "gstin_verification", "status": "insufficient_information"}])
    assert next(row for row in rows if row["id"] == "cin")["status"] == "could_not_check"


def test_full_evidence_marks_eml_and_links_present():
    rows = build({"sender_email": {"value": "hr@quillmere.example"}, "company_name": {"value": "Quillmere Analytics"},
                  "gstin": {"value": "27AABCU9603R1ZM"}, "cin": {"value": "U74999DL2016PTC298345"}},
                 "Quillmere Analytics https://quillmere.example/ CIN U74999DL2016PTC298345 9876543210",
                 [{"check_name": "domain_verification", "status": "pass"}], has_eml=True, link_checked=True)
    assert all(row["status"] == "present" for row in rows)


def test_rescan_matches_a_fresh_combined_scan_and_payment_floor(api_client):
    original = "Selected for an internship. "
    added = "Pay a refundable registration fee of Rs 1200 to join."
    rescanned = api_client.post("/analyze", data={"text": original + added}).json()
    fresh = api_client.post("/analyze", data={"text": original + added}).json()
    assert (rescanned["overall_risk_score"], rescanned["risk_band"]) == (fresh["overall_risk_score"], fresh["risk_band"])
    assert rescanned["risk_band"] == "high risk"
    assert rescanned["overall_risk_score"] >= 61


def test_added_input_is_not_persisted(api_client, monkeypatch):
    from app.services import offer_analysis
    sessions = []
    original = offer_analysis.store_result
    def capture(db, *args, **kwargs):
        sessions.append(db)
        return original(db, *args, **kwargs)
    monkeypatch.setattr(offer_analysis, "store_result", capture)
    secret_phrase = "temporary added detail that must never be saved"
    api_client.post("/analyze", data={"text": "Offer details. " + secret_phrase})
    from app.models.models import Offer
    rows = sessions[0].query(Offer).all()
    assert rows and all(row.raw_text is None and row.company_name is None and row.file_path is None for row in rows)
