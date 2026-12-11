"""Simulated VIT Pune community reports for the demo (DEMO_MODE=1 only).

Reads fixtures/demo/simulated_senders.csv: FICTIONAL senders (.example domains and made-up
local parts, plus one made-up gmail.com "placement desk" address, made-up UPI IDs and an
obviously fake phone number). Each simulated report is a consented-report row exactly like a
real one (HMAC digest, masked display form, ISO week, scam category, VIT Pune trend
observation), flagged is_demo so it is visible only in DEMO_MODE. Raw values are hashed and
masked in memory; they are never stored.

Reports are spread over the last 12 ISO weeks in campaign-like waves. Report IDs are uuid5
values, so seeding is idempotent: running it again adds nothing. Migration
010_delete_demo_rows only removed rows that existed when it ran; rows seeded afterwards stay.
"""
import csv
import hashlib
import json
import os
import uuid
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.models import CommunityDispute, CommunityIndicator, CommunityReport, CommunityTemplateBand
from app.services import community_reports as cr
from app.services.domain_verification import registrable_domain
from app.services.institution_dashboard import record_check_observation

SENDERS_CSV = Path(__file__).resolve().parents[2] / "fixtures" / "demo" / "simulated_senders.csv"
SEED_NAMESPACE = uuid.UUID("6f1d2b4e-9a57-4c1e-8f0b-5a3e2d7c9b10")
# Reports per ISO week, oldest first (12 weeks; total must equal the CSV report total).
WEEKLY_REPORTS = (1, 0, 2, 6, 2, 3, 8, 2, 3, 9, 7, 10)
BAND_HIGH, BAND_MANUAL = "high risk", "insufficient evidence, verify manually"
# Dispute reason codes are fixed since migration 008 (see app/api/routes/community.py DisputeReason).
SEED_DISPUTE_REASON = "our_business_detail"
SEED_DISPUTE_CONTACT = "legal@company.example"


def load_senders() -> list[dict]:
    with SENDERS_CSV.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    for row in rows:
        row["reports"] = int(row["reports"])
        row["high_risk_reports"] = int(row["high_risk_reports"])
        row["disputed"] = row["disputed"].strip().lower() == "true"
        if row["indicator_type"] == "domain" and registrable_domain(row["value"])[0] != row["value"]:
            # A letter's sender domain is matched by exact digest, so a seeded domain must be registrable.
            raise ValueError(f"Seeded domain {row['value']!r} is not a registrable domain")
    return rows


def _week_start(today: date, weeks_ago: int) -> date:
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(weeks=weeks_ago)


def _schedule(senders: list[dict]) -> list[tuple[dict, int, int]]:
    """Assign every report a weeks-ago offset: round-robin across senders so each spreads out."""
    queue = []
    remaining = {s["key"]: s["reports"] for s in senders}
    while any(remaining.values()):
        for sender in senders:
            if remaining[sender["key"]]:
                index = sender["reports"] - remaining[sender["key"]]
                queue.append((sender, index))
                remaining[sender["key"]] -= 1
    slots = [weeks_ago for weeks_ago, n in zip(range(len(WEEKLY_REPORTS) - 1, -1, -1), WEEKLY_REPORTS)
             for _ in range(n)]
    if len(slots) != len(queue):
        raise ValueError(f"WEEKLY_REPORTS totals {len(slots)} but the CSV lists {len(queue)} reports")
    return [(sender, index, weeks_ago) for (sender, index), weeks_ago in zip(queue, slots)]


def seed_report_id(sender_key: str, index: int) -> str:
    return str(uuid.uuid5(SEED_NAMESPACE, f"{sender_key}:{index}"))


def seed_vit_simulation(db: Session, today: date | None = None) -> int:
    """Insert the simulated reports that are missing. Returns how many reports were added."""
    if os.getenv("DEMO_MODE") != "1":
        raise RuntimeError("Simulated VIT Pune reports can only be seeded with DEMO_MODE=1.")
    current, _ = cr._pepper_config()
    if not current:
        raise RuntimeError("Set INDICATOR_PEPPER; no default pepper is used.")
    version, pepper = current
    today = today or datetime.now(timezone.utc).date()
    senders = load_senders()
    added = 0
    for sender, index, weeks_ago in _schedule(senders):
        report_id = seed_report_id(sender["key"], index)
        if db.get(CommunityReport, report_id):
            continue
        day = _week_start(today, weeks_ago) + timedelta(days=index % 5)
        when = datetime.combine(min(day, today), time(10, 0), tzinfo=timezone.utc)
        year, week, _ = when.date().isocalendar()
        iso_week = f"{year}-W{week:02d}"
        # A sender's first reports were less clear-cut; the later (busier) ones demanded money.
        band = BAND_MANUAL if index < sender["reports"] - sender["high_risk_reports"] else BAND_HIGH
        kind, value = sender["indicator_type"], sender["value"]
        signature = cr.minhash_signature(f"{sender['template']} Reference {index + 1}.")
        db.add(CommunityReport(
            id=report_id, consent_version=cr.CONSENT_VERSION, signature=json.dumps(signature),
            created_at=when, last_seen_at=datetime.now(timezone.utc),
            withdrawal_code_hash=hashlib.sha256(f"demo-seed:{report_id}".encode()).hexdigest(), is_demo=True))
        db.add(CommunityIndicator(
            report_id=report_id, indicator_type=kind, digest=cr._digest(kind, value, pepper), key_version=version,
            created_at=when, last_seen_at=when, masked_display=cr.masked(kind, value),
            iso_week=iso_week, scam_category=sender["category"]))
        for template_band, bucket in cr._signature_bands(signature):
            db.add(CommunityTemplateBand(report_id=report_id, band=template_band, bucket=bucket))
        db.flush()
        record_check_observation(db, band, sender["category"], iso_week, report_id=report_id,
                                 is_demo=True, is_simulated=True)
        added += 1

    for sender in senders:
        if not sender["disputed"]:
            continue
        digest = cr._digest(sender["indicator_type"], sender["value"], pepper)
        exists = db.query(CommunityDispute).filter_by(indicator_type=sender["indicator_type"], digest=digest,
                                                      key_version=version, resolved_at=None).first()
        if not exists:
            # domain_verified stays False: a simulated dispute is shown as "under review" but never suppresses scoring.
            db.add(CommunityDispute(
                indicator_type=sender["indicator_type"], digest=digest, key_version=version,
                contact_email=SEED_DISPUTE_CONTACT, reason=SEED_DISPUTE_REASON, domain_verified=False))
    db.commit()
    return added


# ── Simulated CHECKS (demo only) ─────────────────────────────────────────────
# In DEMO_MODE these simulated checks (week, band, category; no report, no text, no indicators)
# fill the 12-week chart and category table. They are deterministic, flagged is_demo and
# is_simulated (report_id NULL); is_simulated is how they are recognised for idempotency.
BAND_LEGIT = "likely legitimate"
# Two cells are deliberately kept below five to show the "<5" rule:
#   likely legitimate in the oldest week, high risk in the second week.
DELIBERATE_SMALL = {(0, BAND_LEGIT): 3, (1, BAND_HIGH): 4}


def _weekly_check_plan(week_index: int) -> dict[str, dict[str, int]]:
    """Checks for one week (0 = oldest of 12) as {band: {category: count}}."""
    wobble = (0, 2, -1, 1, 3, -2, 0, 2, 1, -1, 2, 0)[week_index]
    legit = DELIBERATE_SMALL.get((week_index, BAND_LEGIT), 8 + wobble)
    manual = 23 + (wobble // 2)
    high = DELIBERATE_SMALL.get((week_index, BAND_HIGH), round(6 + week_index * 0.85))   # rises 6 -> 15
    plan = {BAND_LEGIT: {"no_red_flags": legit}}
    spoof = week_index % 3 == 0 and 2 or 1
    plan[BAND_MANUAL] = {"sender_spoofing": spoof, "lookalike_domain": 5, "free_mailbox_impersonation": 5,
                         "task_or_chat_scam": 5}
    plan[BAND_MANUAL]["other"] = manual - sum(plan[BAND_MANUAL].values())
    reg = max(1, round(high * 0.40))
    dep = max(1, round(high * 0.35))
    gov = max(0, round(high * 0.15))
    plan[BAND_HIGH] = {"registration_fee": reg, "security_deposit": dep, "fake_government_scheme": gov,
                       "training_or_kit_fee": max(0, high - reg - dep - gov)}
    return plan


def seed_vit_checks(db: Session, today: date | None = None) -> int:
    """Insert the simulated checks once. Returns how many were added (0 if already seeded)."""
    from app.models.models import InstitutionObservation
    from app.services.institution_dashboard import get_institution

    if os.getenv("DEMO_MODE") != "1":
        raise RuntimeError("Simulated VIT Pune checks can only be seeded with DEMO_MODE=1.")
    already = db.query(InstitutionObservation).filter(InstitutionObservation.is_simulated.is_(True),
                                                      InstitutionObservation.report_id.is_(None)).first()
    if already:
        return 0
    today = today or datetime.now(timezone.utc).date()
    institution = get_institution(db)
    added = 0
    for week_index in range(12):
        year, week, _ = _week_start(today, 11 - week_index).isocalendar()
        iso_week = f"{year}-W{week:02d}"
        for band, categories in _weekly_check_plan(week_index).items():
            for category, count in categories.items():
                for _ in range(count):
                    db.add(InstitutionObservation(institution_id=institution.id, report_id=None, iso_week=iso_week,
                                                  band=band, scam_category=category, is_demo=True,
                                                  is_simulated=True))
                    added += 1
    db.commit()
    return added
