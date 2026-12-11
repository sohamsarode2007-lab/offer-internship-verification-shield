"""Privacy-preserving community indicator extraction, tokens, and matching."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, joinedload

from app.models.models import (CommunityDispute, CommunityIndicator, CommunityReport,
    CommunityTemplateBand, CommunityToken)
from app.services import payment_detection
from app.services import upi_payment
from app.utils.email_domains import is_free_mailbox, is_upi_handle

CONSENT_VERSION = 5  # v5: details appear in masked form on the VIT Pune placement cell page (v4 named a public page)
INSTITUTION_NAME = "VIT Pune"
INDICATOR_LABELS = {"upi": "UPI ID", "email": "email address", "domain": "domain", "phone": "phone number",
                    "telegram": "Telegram handle", "bank": "bank account"}
SIMULATED_SUFFIX = " (simulated demo data)"
DISPUTED_SENTENCE = "The company has disputed this, under review."
# Reports for the same indicator must span at least this many different UTC days before they count.
MIN_DISTINCT_DAYS = 2
DISPUTE_ACTIVE_DAYS = 90        # an unresolved dispute affects results for this long, then lapses
DISPUTE_KEEP_DAYS = 180         # and is deleted (with its contact email) after this long
ANALYSIS_RETENTION_DAYS = 365   # stored analysis results (and their per-check rows) are deleted after this long
LINK_MIN_SEED_REPORTS = 2       # an indicator needs this many live reports of its own before a link counts
LINK_MIN_CLUSTER_REPORTS = 4    # distinct live reports in the seed reports plus the reports sharing one of their other indicators
LINK_MAX_BRIDGES = 30           # other indicators followed from the seed reports (one hop only)
LINKED_POINTS = 15
MAX_ACTIVE_DISPUTES_PER_EMAIL = 3
MAX_ACTIVE_DISPUTES_PER_INDICATOR = 5
MINHASH_SIZE = 128
LAST_SEEN_REFRESH_HOURS = 24
BAND_SIZE = 8
TELEGRAM_LINK_RE = re.compile(r"(?<![\w.-])(?:https?://)?(?:t\.me|telegram\.me)/(?!joinchat\b|\+)([A-Za-z][A-Za-z0-9_]{4,31})\b", re.I)
TELEGRAM_HANDLE_RE = re.compile(r"(?<![\w@.])@([A-Za-z][A-Za-z0-9_]{4,31})\b")
PHONE_RE = re.compile(r"(?<![\w.])(?:\+?91[\s().-]{0,2})?[6-9](?:[\s.-]?\d){9}(?![\w])")
VPA_RE = re.compile(r"\b[A-Za-z0-9._-]{2,}@[A-Za-z0-9.-]+\b")
ACCOUNT_RE = re.compile(r"\b\d{9,18}\b")
IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", re.I)
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
CONTACT_RE = re.compile(r"\b(?:call|whats\s?app|telegram|contact|reach|hr|phone|mobile|email)\b", re.I)
RECIPIENT_RE = re.compile(r"^\s*(?:to|cc|bcc)\s*:|^\s*dear\b", re.I)
PAYMENT_CONTEXT_RE = re.compile(r"\b(?:pay|payment|transfer|send|deposit|fee|account|upi|remit|beneficiary)\b", re.I)


def _utcnow():
    return datetime.now(timezone.utc)


def include_demo() -> bool:
    """Simulated (is_demo) rows count only when DEMO_MODE=1; otherwise they are invisible everywhere."""
    return os.getenv("DEMO_MODE") == "1"


def flagged_sentence(kind: str, display: str, count: int, simulated: bool, disputed: bool) -> str:
    """Plain-language warning with the exact report count. `display` must already be the masked form."""
    sentence = (f"This {INDICATOR_LABELS.get(kind, kind)} ({display}) has been flagged in {count} reports "
                f"from {INSTITUTION_NAME} students{SIMULATED_SUFFIX if simulated else ''}.")
    return sentence + (" " + DISPUTED_SENTENCE if disputed else "")


def spans_enough_days(created_times) -> bool:
    """True when the reports were made on at least MIN_DISTINCT_DAYS different UTC days."""
    return len({t.date() for t in created_times if t is not None}) >= MIN_DISTINCT_DAYS


def active_dispute_cutoff(now: datetime | None = None) -> datetime:
    return (now or _utcnow()) - timedelta(days=DISPUTE_ACTIVE_DAYS)


def _pepper_config():
    current = os.getenv("INDICATOR_PEPPER")
    if not current:
        return None, {}
    version = int(os.getenv("INDICATOR_KEY_VERSION", "1"))
    old = {}
    for part in os.getenv("INDICATOR_PEPPER_PREVIOUS", "").split(","):
        if ":" in part:
            ver, secret = part.split(":", 1)
            if ver.isdigit() and secret:
                old[int(ver)] = secret
    return (version, current), old


def _digest(kind: str, value: str, pepper: str) -> str:
    normalized = normalize(kind, value)
    return hmac.new(pepper.encode(), f"indicator:{kind}:{normalized}".encode(), hashlib.sha256).hexdigest()


def normalize(kind: str, value: str) -> str:
    value = value.strip().casefold()
    if kind in {"upi", "email", "domain"}:
        return value.rstrip(".")
    if kind == "telegram":
        return value.lstrip("@")
    if kind == "phone":
        digits = re.sub(r"\D", "", value)
        if len(digits) == 10:
            digits = "91" + digits
        return "+" + digits
    if kind == "bank":
        account, ifsc = value.split("|", 1)
        return re.sub(r"\D", "", account) + "|" + re.sub(r"\s", "", ifsc).upper()
    return value


def _visible_prefix(local: str, cap: int) -> str:
    """The first `cap` characters (as in the report flow), but always hide at least one,
    so a short local part is never shown in full."""
    return local[:max(1, min(cap, len(local) - 1))]


def masked(kind: str, value: str) -> str:
    """Display form shown in the report flow, the community warning and the placement-cell page.

    Never the full value, except a sender domain: domain indicators are only
    extracted for non-free-mail domains, and those are shown in full."""
    if kind == "upi":
        local, handle = value.split("@", 1)
        return _visible_prefix(local, 7) + "•••@" + handle
    if kind == "email":
        local, domain = value.split("@", 1)
        return _visible_prefix(local, 2) + "•••@" + domain.casefold()
    if kind == "phone":
        digits = re.sub(r"\D", "", value)
        return "+91 ••••••" + digits[-4:]
    if kind == "telegram":
        return "@" + _visible_prefix(value.lstrip("@"), 3) + "•••"
    if kind == "bank":
        account, ifsc = value.split("|", 1)
        return "••••" + account[-4:] + " + " + ifsc.upper()
    return value.strip().casefold().rstrip(".")


def _about_candidate(line: str) -> bool:
    return bool(RECIPIENT_RE.search(line)) or bool(re.search(
        r"\b(?:candidate|applicant|student|my details|your details|personal details)\b", line, re.I))


def _contact_line(line: str) -> bool:
    return bool(CONTACT_RE.search(line)) and not _about_candidate(line)


def extract_indicators(text: str, parsed_email: dict | None, payment_check: dict) -> list[dict]:
    """Only return scammer-role addresses, demand payment destinations, and contact phones."""
    found: dict[tuple[str, str], str] = {}
    def add(kind, value):
        value = value.strip().rstrip(".,;:")
        if kind == "upi" and not is_upi_handle(value.rsplit("@", 1)[-1].lower()):
            return
        if kind == "domain" and is_free_mailbox(value):
            return
        key = (kind, normalize(kind, value))
        found[key] = value

    if parsed_email:
        sender_email = parsed_email.get("sender_email")
        sender_domain = parsed_email.get("sender_domain")
        if sender_email:
            add("email", sender_email)
        if sender_domain:
            add("domain", sender_domain)
    else:
        for line in text.splitlines():
            if not _contact_line(line):
                continue
            for m in EMAIL_RE.finditer(line):
                address = m.group(0)
                if not is_upi_handle(address.rsplit("@", 1)[-1].lower()):
                    add("email", address)
                    add("domain", address.rsplit("@", 1)[-1])

    if payment_check.get("status") == "fail":
        spans = payment_detection.sentence_spans(text)
        demand_spans = payment_detection._find_phrase_demands(text, spans)
        demand_spans += payment_detection._find_upi_demands(text, spans)
        for match in VPA_RE.finditer(text):
            if not is_upi_handle(match.group(0).rsplit("@", 1)[-1].lower()):
                continue
            if any(max(d["start"] - match.end(), match.start() - d["end"], 0) <= 200 for d in demand_spans):
                add("upi", match.group(0))
        for request in upi_payment.find_upi_requests(text):
            if request["vpa"]:  # a upi:// payload is a payment destination whatever the handle
                found[("upi", normalize("upi", request["vpa"]))] = request["vpa"]
        for line in text.splitlines():
            if not PAYMENT_CONTEXT_RE.search(line):
                continue
            ifscs = list(IFSC_RE.finditer(line))
            accounts = list(ACCOUNT_RE.finditer(line))
            for account in accounts:
                matching_ifsc = next((i for i in ifscs if abs(i.start() - account.end()) <= 100), None)
                if matching_ifsc:
                    add("bank", account.group(0) + "|" + matching_ifsc.group(0))

    for line in text.splitlines():
        if not _about_candidate(line):
            for link in TELEGRAM_LINK_RE.finditer(line):
                add("telegram", link.group(1))
        if not _contact_line(line):
            continue
        for phone in PHONE_RE.finditer(line):
            add("phone", phone.group(0))
        if re.search(r"telegram", line, re.I):
            for handle in TELEGRAM_HANDLE_RE.finditer(line):
                add("telegram", handle.group(1))

    current, _ = _pepper_config()
    if not current:
        return []
    version, pepper = current
    return [{"indicator_type": kind, "digest": _digest(kind, value, pepper),
             "key_version": version, "masked": masked(kind, value), "normalized_value": normalize(kind, value)}
            for (kind, _), value in found.items()]


def redact_text(text: str) -> str:
    text = re.sub(r"(?im)(\b(?:candidate|applicant|student)?\s*name\s*[:=-]\s*)[^\n,;]+", r"\1<NAME>", text)
    text = re.sub(r"(?im)^\s*dear\s+[^,\n]+", "Dear <NAME>", text)
    text = upi_payment.UPI_URI_RE.sub("<UPI_LINK>", text)
    text = EMAIL_RE.sub("<EMAIL>", text)
    text = VPA_RE.sub("<UPI>", text)
    text = IFSC_RE.sub("<IFSC>", text)
    text = ACCOUNT_RE.sub("<ACCOUNT>", text)
    text = PHONE_RE.sub("<PHONE>", text)
    text = re.sub(r"(?i)(?:₹|INR|Rs\.?)\s*[\d,]+(?:\.\d{1,2})?", "<AMOUNT>", text)
    text = re.sub(r"(?i)\b(?:salary|stipend|amount|fee|deposit|pay|paid|cost|compensation)(?:\s*(?:is|of|:|=))?\s*[\d,]+(?:\.\d{1,2})?\b", "<AMOUNT>", text)
    text = re.sub(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b", "<DATE>", text)
    text = re.sub(r"(?im)\b(?:candidate|applicant|student)\b[^\n]{0,60}", "<CANDIDATE>", text)
    return text


def minhash_signature(text: str) -> list[int]:
    words = re.findall(r"[a-z0-9<>]+", redact_text(text).casefold())
    shingles = [" ".join(words[i:i + 5]) for i in range(max(0, len(words) - 4))]
    if not shingles:
        return []
    hashes = [int.from_bytes(hashlib.sha256(s.encode()).digest()[:8], "big") for s in shingles]
    return [min((h ^ ((i + 1) * 0x9E3779B97F4A7C15)) & 0xFFFFFFFFFFFFFFFF for h in hashes)
            for i in range(MINHASH_SIZE)]


def _signature_bands(signature: list[int]):
    if len(signature) != MINHASH_SIZE:
        return []
    return [(band, hashlib.sha256(",".join(map(str, signature[band * BAND_SIZE:(band + 1) * BAND_SIZE])).encode()).hexdigest())
            for band in range(MINHASH_SIZE // BAND_SIZE)]


def similarity(left: list[int], right: list[int]) -> float:
    if len(left) != MINHASH_SIZE or len(right) != MINHASH_SIZE:
        return 0.0
    return sum(a == b for a, b in zip(left, right)) / MINHASH_SIZE


def _sign_payload(payload: dict, pepper: str) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()).decode().rstrip("=")
    signature = hmac.new(pepper.encode(), ("report-token:" + body).encode(), hashlib.sha256).hexdigest()
    return body + "." + signature


def _decode_token(token: str, pepper: str) -> dict:
    try:
        body, signature = token.split(".", 1)
        expected = hmac.new(pepper.encode(), ("report-token:" + body).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise ValueError
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return payload
    except Exception as exc:
        raise ValueError("invalid report token") from exc


def issue_report_token(db: Session, indicators: list[dict], signature: list[int],
                       band: str | None = None, scam_category: str | None = None):
    """Signed, single-use token. band/scam_category (rule outputs, no text) let a consented
    report be counted on the placement-cell dashboard."""
    current, _ = _pepper_config()
    if not current or (not signature and not indicators):
        return None, []
    version, pepper = current
    jti = str(uuid.uuid4())
    expires = _utcnow() + timedelta(hours=24)
    token_indicators = [{k: item[k] for k in ("indicator_type", "digest", "key_version", "masked")}
                        for item in indicators]
    payload = {"jti": jti, "exp": int(expires.timestamp()), "consent_version": CONSENT_VERSION,
               "indicators": token_indicators, "signature": signature,
               "band": band, "scam_category": scam_category}
    db.add(CommunityToken(jti=jti, expires_at=expires))
    db.flush()
    return _sign_payload(payload, pepper), [{"id": x["indicator_type"] + ":" + x["digest"], "indicator_type": x["indicator_type"], "masked": x["masked"]} for x in indicators]


def accept_report(db: Session, token: str, selected: list[str], consent: bool, consent_version: int):
    if not consent or consent_version != CONSENT_VERSION:
        raise ValueError("current consent is required")
    current, _ = _pepper_config()
    if not current:
        raise ValueError("community reports are unavailable")
    payload = _decode_token(token, current[1])
    now = _utcnow()
    if payload.get("consent_version") != CONSENT_VERSION or payload.get("exp", 0) <= now.timestamp():
        raise ValueError("report token expired or invalid")
    consumed = db.query(CommunityToken).filter(CommunityToken.jti == payload["jti"],
        CommunityToken.consumed_at.is_(None), CommunityToken.expires_at > now).update(
            {"consumed_at": now}, synchronize_session=False)
    if consumed != 1:
        raise ValueError("report token expired or already used")
    by_id = {x["indicator_type"] + ":" + x["digest"]: x for x in payload["indicators"]}
    if not set(selected).issubset(by_id):
        raise ValueError("selected indicators were not offered by this analysis")
    code = secrets.token_urlsafe(24)
    report_id = str(uuid.uuid4())
    signature = payload["signature"]
    report = CommunityReport(id=report_id, consent_version=CONSENT_VERSION,
        signature=json.dumps(signature), created_at=now, last_seen_at=now,
        withdrawal_code_hash=hashlib.sha256(code.encode()).hexdigest(), is_demo=False)
    db.add(report)
    from app.services.institution_dashboard import current_iso_week
    week = current_iso_week(now.date())
    category = payload.get("scam_category") or "other"
    for digest in set(selected):
        item = by_id[digest]
        # The token carries only the masked display form, never the raw value.
        db.add(CommunityIndicator(report_id=report_id, indicator_type=item["indicator_type"],
            digest=item["digest"], key_version=item["key_version"], created_at=now, last_seen_at=now,
            masked_display=item.get("masked"), iso_week=week, scam_category=category))
    for band, bucket in _signature_bands(signature):
        db.add(CommunityTemplateBand(report_id=report_id, band=band, bucket=bucket))
    # The check behind this report was already counted once by /analyze; no second trend row.
    db.commit()
    return {"status": "reported", "withdrawal_code": code}


def withdraw_report(db: Session, code: str):
    digest = hashlib.sha256(code.encode()).hexdigest()
    report = db.query(CommunityReport).filter_by(withdrawal_code_hash=digest, withdrawn=False).first()
    if not report:
        raise ValueError("invalid or already-used withdrawal code")
    report.withdrawn = True
    db.delete(report)
    db.commit()
    return {"status": "withdrawn"}


def _campaign_linked(db: Session, seed_reports: set, seed_type: str, seed_digests: list, now: datetime) -> bool:
    """True when the seed reports, plus the live reports sharing any other indicator they hold, reach
    LINK_MIN_CLUSTER_REPORTS distinct reports across at least MIN_DISTINCT_DAYS days. One hop; reads existing
    columns only."""
    bridges = db.query(CommunityIndicator.indicator_type, CommunityIndicator.digest, CommunityIndicator.key_version).filter(
        CommunityIndicator.report_id.in_(seed_reports)).distinct().all()
    bridges = [b for b in bridges if not (b.indicator_type == seed_type and b.digest in seed_digests)]
    if not bridges or len(bridges) > LINK_MAX_BRIDGES:
        return False
    disputed = {(d.indicator_type, d.digest, d.key_version) for d in db.query(CommunityDispute).filter(
        CommunityDispute.digest.in_([b.digest for b in bridges]),
        CommunityDispute.resolved_at.is_(None),
        CommunityDispute.created_at > active_dispute_cutoff(now)).all()}
    bridges = [b for b in bridges if (b.indicator_type, b.digest, b.key_version) not in disputed]
    if not bridges:
        return False
    demo_filter = [] if include_demo() else [CommunityReport.is_demo.is_(False)]
    rows = db.query(CommunityIndicator.report_id, CommunityReport.created_at).join(CommunityReport).filter(
        CommunityReport.withdrawn.is_(False), *demo_filter,
        CommunityReport.consent_version == CONSENT_VERSION,
        or_(*[and_(CommunityIndicator.indicator_type == b.indicator_type, CommunityIndicator.digest == b.digest,
                   CommunityIndicator.key_version == b.key_version) for b in bridges])).all()
    cluster = {report_id: created for report_id, created in rows}
    for report_id in seed_reports:
        cluster.setdefault(report_id, None)
    if len(cluster) < LINK_MIN_CLUSTER_REPORTS:
        return False
    seed_times = {r.created_at for r in db.query(CommunityReport.created_at).filter(CommunityReport.id.in_(seed_reports)).all()}
    return spans_enough_days([*cluster.values(), *seed_times])


def lookup_community(db: Session, indicators: list[dict], signature: list[int]):
    current, previous = _pepper_config()
    if not current:
        return {"check_name": "community_reports", "status": "not_applicable", "score": 0,
                "details": "Community report matching is unavailable until INDICATOR_PEPPER is configured."}
    peppers = {current[0]: current[1], **previous}
    indicator_bucket_points = 0
    template_points = 0
    notes = []
    simulated_used = False
    demo = include_demo()
    now = _utcnow()
    for item in indicators:
        wanted = [(version, _digest(item["indicator_type"], item["normalized_value"], pepper))
                  for version, pepper in peppers.items()]
        # One query per indicator, with each match's report loaded in the same query (not one query per match).
        matches = db.query(CommunityIndicator).options(joinedload(CommunityIndicator.report)).filter(
            CommunityIndicator.indicator_type == item["indicator_type"],
            or_(*[and_(CommunityIndicator.digest == d, CommunityIndicator.key_version == v) for v, d in wanted]),
        ).all()
        live = [m for m in matches if (demo or not m.report.is_demo) and not m.report.withdrawn
                and m.report.consent_version == CONSENT_VERSION]
        reports = {m.report_id for m in live}
        if not reports:
            continue
        if not spans_enough_days([m.report.created_at for m in live]):
            continue                      # a single day's reports are not counted; see MIN_DISTINCT_DAYS
        disputes = db.query(CommunityDispute).filter(
            CommunityDispute.indicator_type == item["indicator_type"],
            or_(*[and_(CommunityDispute.digest == d, CommunityDispute.key_version == v) for v, d in wanted]),
            CommunityDispute.resolved_at.is_(None),
            CommunityDispute.created_at > active_dispute_cutoff(now)).all()
        if item["indicator_type"] == "domain" and any(x.domain_verified for x in disputes):
            continue
        disputed = bool(disputes)
        count = len(reports)
        simulated = any(m.report.is_demo for m in live)
        display = item.get("masked") or masked(item["indicator_type"], item["normalized_value"])
        if count >= 3:
            # Points use the 3+ / 10+ buckets; only the wording carries the exact count.
            indicator_bucket_points = max(indicator_bucket_points, 40 if count >= 10 else 25)
            notes.append(flagged_sentence(item["indicator_type"], display, count, simulated, disputed))
            simulated_used = simulated_used or simulated
        elif disputed:
            notes.append("An indicator match is disputed by the company, under review.")
        digests = [d for _, d in wanted]
        if LINK_MIN_SEED_REPORTS <= count < 3 and _campaign_linked(db, reports, item["indicator_type"], digests, now):
            indicator_bucket_points = max(indicator_bucket_points, LINKED_POINTS)
            notes.append(f"This {item['indicator_type']} appears in reports linked to a wider set of reports.")
        touched_before = now - timedelta(hours=LAST_SEEN_REFRESH_HOURS)
        db.query(CommunityReport).filter(CommunityReport.id.in_(reports),
                                         CommunityReport.last_seen_at < touched_before).update(
            {"last_seen_at": now}, synchronize_session=False)
        db.query(CommunityIndicator).filter(
            CommunityIndicator.report_id.in_(reports),
            CommunityIndicator.indicator_type == item["indicator_type"],
            CommunityIndicator.digest.in_(digests),
            CommunityIndicator.last_seen_at < touched_before,
        ).update({"last_seen_at": now}, synchronize_session=False)

    bands = _signature_bands(signature)
    candidate_ids = {
        row.report_id for row in db.query(CommunityTemplateBand.report_id).filter(
            or_(*[and_(CommunityTemplateBand.band == b, CommunityTemplateBand.bucket == k) for b, k in bands])
        ).all()
    } if bands else set()
    for report in db.query(CommunityReport).filter(CommunityReport.id.in_(candidate_ids), CommunityReport.withdrawn.is_(False)).all() if candidate_ids else []:
        if (report.is_demo and not demo) or report.consent_version != CONSENT_VERSION:
            continue
        old_signature = json.loads(report.signature)
        score = similarity(signature, old_signature)
        if score >= 0.8:
            template_points = 25
            notes.append("This letter wording is similar to a reported scam template"
                         + (SIMULATED_SUFFIX if report.is_demo else "") + ".")
            simulated_used = simulated_used or report.is_demo
            report.last_seen_at = now
            break
    db.commit()
    total_points = min(40, indicator_bucket_points + template_points)
    return {"check_name": "community_reports", "status": "fail" if total_points else "pass",
            "score": total_points, "risk_points": total_points,
            "indicator_points": indicator_bucket_points, "simulated": simulated_used,
            "details": " ".join(dict.fromkeys(notes)) if notes else "No matching community scam reports were found."}


def purge_expired(db: Session, now: datetime | None = None):
    now = now or _utcnow()
    cutoff = now - timedelta(days=730)
    db.query(CommunityToken).filter(CommunityToken.expires_at < now - timedelta(hours=48)).delete(synchronize_session=False)
    stale = db.query(CommunityReport).filter(CommunityReport.last_seen_at < cutoff).all()
    for report in stale:
        db.delete(report)
    db.query(CommunityDispute).filter(CommunityDispute.resolved_at.is_not(None),
        CommunityDispute.resolved_at < now - timedelta(days=365)).delete(synchronize_session=False)
    db.query(CommunityDispute).filter(CommunityDispute.resolved_at.is_(None),
        CommunityDispute.created_at < now - timedelta(days=DISPUTE_KEEP_DAYS)).delete(synchronize_session=False)
    # Stored analysis results (score and per-check outcome; never offer text) are not kept forever.
    from app.models.models import Offer
    # ORM delete (not a bulk delete) so the per-check rows go too, whether or not the database enforces foreign keys.
    for old in db.query(Offer).filter(Offer.created_at < now - timedelta(days=ANALYSIS_RETENTION_DAYS)).limit(1000).all():
        db.delete(old)
    from app.services.institution_dashboard import purge_old_observations
    purge_old_observations(db, now.date())
    db.commit()


_LAST_PURGE_MONOTONIC: float | None = None
_PURGE_INTERVAL_SECONDS = 900.0


def purge_if_due(db: Session):
    """Run purge_expired at most once every 15 minutes per worker process."""
    global _LAST_PURGE_MONOTONIC
    now = time.monotonic()
    if _LAST_PURGE_MONOTONIC is not None and now - _LAST_PURGE_MONOTONIC < _PURGE_INTERVAL_SECONDS:
        return
    _LAST_PURGE_MONOTONIC = now
    purge_expired(db)


def stats(db: Session):
    query = db.query(CommunityIndicator.indicator_type, CommunityIndicator.report_id, CommunityReport.created_at).join(
        CommunityReport).filter(CommunityReport.withdrawn.is_(False))
    if not include_demo():
        query = query.filter(CommunityReport.is_demo.is_(False))
    by_kind: dict = {}
    for kind, report_id, created in query.all():
        entry = by_kind.setdefault(kind, {"ids": set(), "times": []})
        entry["ids"].add(report_id)
        entry["times"].append(created)
    out = []
    for kind, entry in by_kind.items():
        count = len(entry["ids"])
        shown = count >= 5 and spans_enough_days(entry["times"])
        out.append({"indicator_type": kind, "reports": count if shown else None, "suppressed": not shown})
    return {"indicators": out}
