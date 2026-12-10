from enum import Enum
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

class CheckStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    NOT_APPLICABLE = "not_applicable"
    INSUFFICIENT_INFORMATION = "insufficient_information"

class CheckResultSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    check_name: str
    status: CheckStatus
    score: Optional[float] = None
    details: Optional[str] = None

class Reason(BaseModel):
    """One plain-language 'Why' row: text for people and its score impact ('+65', '−10' or None)."""
    text: str
    impact: Optional[str] = None


class AnalyzeResponse(BaseModel):
    offer_id: Optional[int] = None
    overall_risk_score: float
    completeness_percentage: float
    checks: List[CheckResultSchema]
    summary: str
    # Additive fields (rule_based_v2). Existing fields above are unchanged.
    risk_band: Optional[str] = None
    risk_factors: List[str] = []
    # Plain-language version of risk_factors for the result screen.
    reasons: List[Reason] = []
    scoring_model: Optional[str] = None
    next_steps: List[str] = []
    complaint_summary: str = ""
    report_token: Optional[str] = None
    reportable_indicators: List[dict] = Field(default_factory=list)
    # Not displayed by the frontend. Which company-master snapshot produced the
    # registry result: "mca_csv", "ogd", or None when no registry record was consulted.
    registry_source: Optional[str] = None
    # Company name extracted from the offer text, shown under the verdict. Returned in
    # the response only; it is never stored.
    company_name: Optional[str] = None
    # What the person could add to strengthen the check: [{id, title, why, how}].
    evidence_hints: List[dict] = Field(default_factory=list)
    # Official look-ups the person can run themselves: [{id, title, number, url, why, steps, caution}].
    self_checks: List[dict] = Field(default_factory=list)
    # A copyable message asking the employer to confirm the offer, or None: see app/services/employer_message.py.
    employer_message: Optional[dict] = None
    # Matched what-to-do-now steps (helpline 1930, cybercrime.gov.in): see app/services/safety_playbook.py.
    safety_actions: List[dict] = Field(default_factory=list)
    # Per-check source, score effect, confidence and freshness (no values): see app/services/evidence_meta.py.
    evidence_meta: List[dict] = Field(default_factory=list)
    evidence_checklist: List[dict] = Field(default_factory=list)


class ConfirmationNeeded(BaseModel):
    """Returned instead of a result when OCR readings of a website/email domain or registration number
    disagree. No check has run and nothing is stored; the client sends the confirmed value back."""
    status: Literal["needs_confirmation"] = "needs_confirmation"
    ocr_conflicts: List[dict] = Field(default_factory=list)
