"""Google Cloud Vision OCR client."""
import base64
import json
import os
import urllib.error
import urllib.request

from app.services import request_budget
from app.services.env_config import flag_on

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
DEFAULT_TIMEOUT_SECONDS = 30.0


class DailyBudgetExhausted(ValueError):
    """Raised before sending an OCR image when the daily page budget is spent."""


def enabled() -> bool:
    return flag_on("CLOUD_VISION_OCR") and bool(os.getenv("CLOUD_VISION_API_KEY", "").strip())


def extract_text(image_bytes: bytes, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> str:
    key = os.getenv("CLOUD_VISION_API_KEY", "").strip()
    if not key or not flag_on("CLOUD_VISION_OCR"):
        raise ValueError("Google Cloud Vision OCR is not configured")
    if not request_budget.try_spend("cloud_vision"):
        raise DailyBudgetExhausted("Google Cloud Vision's daily OCR limit is reached; try again tomorrow or use local OCR")
    payload = json.dumps({"requests": [{"image": {"content": base64.b64encode(image_bytes).decode("ascii")},
        "features": [{"type": "DOCUMENT_TEXT_DETECTION"}]}]}).encode("utf-8")
    request = urllib.request.Request("https://vision.googleapis.com/v1/images:annotate", data=payload,
        headers={"Content-Type": "application/json", "X-Goog-Api-Key": key}, method="POST")
    if timeout <= 0:
        raise ValueError("Google Cloud Vision OCR deadline has expired")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            raise ValueError("Google Cloud Vision OCR returned an oversized response")
        result = json.loads(body)
    except urllib.error.HTTPError as error:
        raise ValueError(f"Google Cloud Vision OCR request failed (HTTP {error.code})") from None
    except (urllib.error.URLError, TimeoutError):
        raise ValueError("Google Cloud Vision OCR service did not respond") from None
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("Google Cloud Vision OCR returned an unreadable response") from None
    if not isinstance(result, dict):
        raise ValueError("Google Cloud Vision OCR returned an invalid response")
    responses = result.get("responses") or []
    if not isinstance(responses, list):
        raise ValueError("Google Cloud Vision OCR returned an invalid response")
    if not responses:
        return ""
    first = responses[0]
    if not isinstance(first, dict):
        raise ValueError("Google Cloud Vision OCR returned an invalid response")
    if first.get("error"):
        raise ValueError("Google Cloud Vision could not read this document")
    annotation = first.get("fullTextAnnotation") or {}
    if not isinstance(annotation, dict) or not isinstance(annotation.get("text", ""), str):
        raise ValueError("Google Cloud Vision OCR returned an invalid response")
    return annotation.get("text", "").strip()
