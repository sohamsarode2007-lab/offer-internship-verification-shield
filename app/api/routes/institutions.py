"""VIT Pune placement-cell dashboard (single-college simulation).

Served under /placement-cell/*; /trends/* answers the same handlers so existing links keep working.
There is no staff login yet (future scope): the page shows only aggregate weekly
counts with cells below five suppressed, and masked senders with 3+ reports.
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.limiter import limiter
from app.db.database import get_db
from app.services.institution_dashboard import dashboard, senders_csv, weekly_csv

router = APIRouter(tags=["placement-cell"])
PREFIXES = ("/placement-cell", "/trends")


@limiter.limit("30/minute")
def placement_cell_dashboard(request: Request, db: Session = Depends(get_db)):
    return dashboard(db)


@limiter.limit("30/minute")
def placement_cell_senders_csv(request: Request, db: Session = Depends(get_db)):
    """Warning list export: masked senders with 3+ reports only (same fields as the page)."""
    return Response(content=senders_csv(db), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="vit-pune-warning-list.csv"',
                             "Cache-Control": "no-store"})


@limiter.limit("30/minute")
def placement_cell_weekly_csv(request: Request, db: Session = Depends(get_db)):
    """Full 12-week data (week x band and week x category), counts below five shown as '<5'."""
    return Response(content=weekly_csv(db), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="vit-pune-weekly-data.csv"',
                             "Cache-Control": "no-store"})


for _prefix in PREFIXES:
    router.add_api_route(f"{_prefix}/dashboard", placement_cell_dashboard, methods=["GET"],
                         include_in_schema=_prefix == PREFIXES[0])
    router.add_api_route(f"{_prefix}/senders.csv", placement_cell_senders_csv, methods=["GET"],
                         include_in_schema=_prefix == PREFIXES[0])
    router.add_api_route(f"{_prefix}/weekly.csv", placement_cell_weekly_csv, methods=["GET"],
                         include_in_schema=_prefix == PREFIXES[0])
