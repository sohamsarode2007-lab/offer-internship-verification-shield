import base64
import json

import numpy as np
import pytest

from app.services import cloud_vision_ocr, ingestion


def test_cloud_vision_sends_document_with_key_header_only(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, limit): return b'{"responses":[{"fullTextAnnotation":{"text":"Offer text"}}]}'

    def open_request(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setenv("CLOUD_VISION_API_KEY", "test-key")
    monkeypatch.setattr(cloud_vision_ocr.urllib.request, "urlopen", open_request)
    assert cloud_vision_ocr.extract_text(b"image-bytes") == "Offer text"
    request = captured["request"]
    assert request.get_header("X-goog-api-key") == "test-key"
    assert "key=" not in request.full_url
    payload = json.loads(request.data)
    assert base64.b64decode(payload["requests"][0]["image"]["content"]) == b"image-bytes"
    assert payload["requests"][0]["features"][0]["type"] == "DOCUMENT_TEXT_DETECTION"


def test_vision_is_only_used_after_explicit_consent_and_when_configured(monkeypatch):
    seen = []
    monkeypatch.setattr(cloud_vision_ocr, "enabled", lambda: True)
    monkeypatch.setattr(cloud_vision_ocr, "extract_text", lambda image, **kwargs: seen.append(image) or "Cloud text")
    monkeypatch.setattr(ingestion, "_run_ocr_engines", lambda *_: "Local text")
    image = np.full((8, 8, 3), 255, dtype=np.uint8)
    assert ingestion.run_ocr_on_image(image) == "Local text"
    with ingestion.cloud_ocr_consent(True):
        assert ingestion.run_ocr_on_image(image) == "Cloud text"
    assert len(seen) == 1


def test_cloud_vision_failure_falls_back_to_local_ocr(monkeypatch):
    monkeypatch.setattr(cloud_vision_ocr, "enabled", lambda: True)
    monkeypatch.setattr(cloud_vision_ocr, "extract_text", lambda *_args, **_kwargs: (_ for _ in ()).throw(ValueError("provider unavailable")))
    monkeypatch.setattr(ingestion, "_run_ocr_engines", lambda *_: "Local fallback text")
    image = np.full((8, 8, 3), 255, dtype=np.uint8)
    with ingestion.cloud_ocr_consent(True):
        assert ingestion.run_ocr_on_image(image) == "Local fallback text"


def test_cloud_vision_timeout_is_bounded_by_shared_ocr_deadline(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, limit): return b'{"responses":[{"fullTextAnnotation":{"text":"Cloud text"}}]}'

    def open_request(request, timeout):
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setenv("CLOUD_VISION_API_KEY", "test-key")
    monkeypatch.setattr(cloud_vision_ocr.request_budget, "try_spend", lambda *_: True)
    monkeypatch.setattr(cloud_vision_ocr.urllib.request, "urlopen", open_request)
    monkeypatch.setattr(ingestion, "_run_ocr_engines", lambda *_: "Local fallback")
    image = np.full((8, 8, 3), 255, dtype=np.uint8)
    with ingestion.shared_ocr_budget(seconds=2.0), ingestion.cloud_ocr_consent(True):
        assert ingestion.run_ocr_on_image(image, cloud_image_bytes=b"image") == "Cloud text"
    assert 0 < captured["timeout"] <= 2.0


def test_local_ocr_is_used_when_cloud_call_exhausts_its_budget(monkeypatch):
    monkeypatch.setattr(cloud_vision_ocr, "enabled", lambda: True)
    monkeypatch.setattr(cloud_vision_ocr, "extract_text",
                        lambda *_args, **_kwargs: (_ for _ in ()).throw(cloud_vision_ocr.DailyBudgetExhausted("spent")))
    monkeypatch.setattr(ingestion, "_run_ocr_engines", lambda *_: "Local OCR despite cloud budget")
    image = np.full((8, 8, 3), 255, dtype=np.uint8)
    with ingestion.cloud_ocr_consent(True):
        assert ingestion.run_ocr_on_image(image) == "Local OCR despite cloud budget"


def test_local_tesseract_timeout_uses_remaining_shared_budget(monkeypatch):
    import sys
    import types

    captured = {}
    def fake_image_to_string(*args, **kwargs):
        captured["timeout"] = kwargs["timeout"]
        return "offer text"

    fake = types.SimpleNamespace(image_to_string=fake_image_to_string)
    monkeypatch.setitem(sys.modules, "pytesseract", fake)
    monkeypatch.setattr(ingestion, "_get_easyocr_reader", lambda: None)
    monkeypatch.setattr(ingestion.shutil, "which", lambda _: "tesseract")
    image = np.full((8, 8, 3), 255, dtype=np.uint8)
    with ingestion.shared_ocr_budget(seconds=2.0):
        ingestion.run_ocr_on_image(image)
    assert 0 < captured["timeout"] <= 2.0


def test_vision_is_disabled_without_key(monkeypatch):
    monkeypatch.delenv("CLOUD_VISION_API_KEY", raising=False)
    assert not cloud_vision_ocr.enabled()


@pytest.mark.parametrize("value", ["0", "false", "off", "no", "FALSE"])
def test_cloud_vision_flag_accepts_false_spellings(monkeypatch, value):
    monkeypatch.setenv("CLOUD_VISION_API_KEY", "test-key")
    monkeypatch.setenv("CLOUD_VISION_OCR", value)
    assert not cloud_vision_ocr.enabled()


def test_cloud_vision_response_is_bounded(monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, limit): return b"x" * (limit + 1)

    monkeypatch.setenv("CLOUD_VISION_API_KEY", "test-key")
    monkeypatch.setattr(cloud_vision_ocr.request_budget, "try_spend", lambda *_: True)
    monkeypatch.setattr(cloud_vision_ocr.urllib.request, "urlopen", lambda *a, **k: Response())
    with pytest.raises(ValueError, match="oversized response"):
        cloud_vision_ocr.extract_text(b"image-bytes")


def test_cloud_vision_rejects_invalid_response_shape(monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, limit): return b'{"responses":[null]}'

    monkeypatch.setenv("CLOUD_VISION_API_KEY", "test-key")
    monkeypatch.setattr(cloud_vision_ocr.request_budget, "try_spend", lambda *_: True)
    monkeypatch.setattr(cloud_vision_ocr.urllib.request, "urlopen", lambda *a, **k: Response())
    with pytest.raises(ValueError, match="invalid response"):
        cloud_vision_ocr.extract_text(b"image-bytes")


def test_cloud_vision_daily_budget_stops_request_before_network(monkeypatch):
    from app.services import request_budget

    monkeypatch.setenv("CLOUD_VISION_API_KEY", "test-key")
    monkeypatch.setenv("CLOUD_VISION_DAILY_BUDGET", "0")
    monkeypatch.setattr(request_budget, "_state", {})
    monkeypatch.setattr(cloud_vision_ocr.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network called")))
    try:
        cloud_vision_ocr.extract_text(b"image-bytes")
    except cloud_vision_ocr.DailyBudgetExhausted:
        pass
    else:
        raise AssertionError("expected daily OCR budget to stop the request")
