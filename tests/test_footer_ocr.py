import numpy as np
import pytest
import cv2

from app.services import fact_extraction, ingestion, offer_analysis


@pytest.mark.parametrize(("first", "footer", "field"), [
    ("Website: www.visp.example", "Website: www.vispl.example", "domain"),
    ("CIN U00000ZZ2020PTC000000", "CIN U00000ZZ2021PTC000000", "registration"),
])
def test_footer_ocr_records_only_differing_readings(monkeypatch, first, footer, field):
    monkeypatch.setattr(ingestion, "run_ocr_on_image", lambda *_args, **_kwargs: footer)
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    with ingestion.collect_ocr_conflicts() as conflicts:
        ingestion._compare_footer_ocr(first, image, "<test upload>")
    assert len(conflicts) == 1
    assert conflicts[0]["field"] == field
    assert len(conflicts[0]["candidates"]) == 2


def test_footer_ocr_does_not_prompt_when_readings_match(monkeypatch):
    monkeypatch.setattr(ingestion, "run_ocr_on_image", lambda *_args, **_kwargs: "Website: www.quillmere.example")
    with ingestion.collect_ocr_conflicts() as conflicts:
        ingestion._compare_footer_ocr("Website: www.quillmere.example", np.zeros((100, 100, 3)), "<test upload>")
    assert conflicts == []


def test_footer_reading_prompts_when_full_pass_missed_a_domain(monkeypatch):
    monkeypatch.setattr(ingestion, "run_ocr_on_image", lambda *_args, **_kwargs: "Website: www.quillmere.example")
    with ingestion.collect_ocr_conflicts() as conflicts:
        ingestion._compare_footer_ocr("Offer text with no website", np.zeros((100, 100, 3)), "<test upload>")
    assert conflicts == [{"field": "domain", "candidates": ["quillmere.example"]}]


def _png_upload():
    ok, encoded = cv2.imencode(".png", np.full((100, 100, 3), 255, dtype=np.uint8))
    assert ok
    return {"file": ("offer.png", encoded.tobytes(), "image/png")}


def _use_disagreeing_readings(monkeypatch, first, footer):
    import itertools
    readings = itertools.cycle((first, footer))
    monkeypatch.setattr(ingestion, "run_ocr_on_image", lambda *_args, **_kwargs: next(readings))


def _spy_on_domain_facts(monkeypatch):
    seen = []
    original = offer_analysis.domain_verification.verify_domain
    monkeypatch.setattr(offer_analysis.domain_verification, "verify_domain",
                        lambda facts, *a, **k: seen.append((facts.get("sender_domain") or {}).get("value")) or original(facts, *a, **k))
    return seen


def test_disagreeing_readings_ask_for_confirmation_before_any_check_runs(api_client, monkeypatch):
    _use_disagreeing_readings(monkeypatch, "Offer contact hr@visp.example", "Website www.vispl.example")
    seen = _spy_on_domain_facts(monkeypatch)
    response = api_client.post("/analyze", files=_png_upload())
    assert response.status_code == 200, response.text
    assert response.json() == {"status": "needs_confirmation",
                               "ocr_conflicts": [{"field": "domain", "candidates": ["visp.example", "vispl.example"]}]}
    assert seen == []


def test_confirmed_value_is_used_and_the_checks_then_run(api_client, monkeypatch):
    _use_disagreeing_readings(monkeypatch, "Offer contact hr@visp.example", "Website www.vispl.example")
    seen = _spy_on_domain_facts(monkeypatch)
    response = api_client.post("/analyze", files=_png_upload(), data={"confirmed_domain": "vispl.example"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert "status" not in body and "ocr_conflicts" not in body
    assert body["checks"]
    assert seen == ["vispl.example"]


def test_a_confirmed_domain_does_not_settle_a_pending_registration_number(api_client, monkeypatch):
    _use_disagreeing_readings(monkeypatch, "Offer hr@visp.example CIN U00000ZZ2020PTC000000",
                              "Website www.vispl.example CIN U00000ZZ2021PTC000000")
    response = api_client.post("/analyze", files=_png_upload(), data={"confirmed_domain": "vispl.example"})
    assert response.status_code == 200, response.text
    assert response.json() == {"status": "needs_confirmation", "ocr_conflicts": [
        {"field": "registration", "candidates": ["U00000ZZ2020PTC000000", "U00000ZZ2021PTC000000"]}]}


def test_skipping_confirmation_runs_the_checks_without_the_disputed_value(api_client, monkeypatch):
    _use_disagreeing_readings(monkeypatch, "Offer contact hr@visp.example", "Website www.vispl.example")
    seen = _spy_on_domain_facts(monkeypatch)
    response = api_client.post("/analyze", files=_png_upload(), data={"skip_ocr_confirmation": "true"})
    assert response.status_code == 200, response.text
    assert response.json()["checks"]
    assert seen == [None]


def test_readings_that_agree_go_straight_to_the_result(api_client, monkeypatch):
    _use_disagreeing_readings(monkeypatch, "Offer contact hr@visp.example", "Website www.visp.example")
    response = api_client.post("/analyze", files=_png_upload())
    assert response.status_code == 200, response.text
    assert response.json()["checks"]


def test_disputed_ocr_fields_are_omitted_until_user_confirms_or_corrects_them():
    text = "Website: www.wrong.example CIN U00000ZZ2020PTC000000"
    conflicts = [{"field": "domain", "candidates": ["wrong.example", "right.example"]},
                 {"field": "registration", "candidates": ["U00000ZZ2020PTC000000", "U00000ZZ2021PTC000000"]}]
    facts = fact_extraction.extract_facts(text)
    offer_analysis.apply_evidence_corrections(facts, conflicts)
    assert facts["sender_domain"]["value"] is None
    assert facts["cin"]["value"] is None

    facts = fact_extraction.extract_facts(text)
    offer_analysis.apply_evidence_corrections(facts, conflicts, "https://right.example/careers", "CIN – U00000ZZ2021PTC000000")
    assert facts["sender_domain"]["value"] == "right.example"
    assert facts["cin"]["value"] == "U00000ZZ2021PTC000000"


def test_structured_registration_input_rejects_unrecognized_values():
    facts = fact_extraction.extract_facts("A fictional offer")
    with pytest.raises(offer_analysis.SubmissionError):
        offer_analysis.apply_evidence_corrections(facts, [], registration_input="CIN- not-a-number")
