import secrets
from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from ..auth import current_owner
from ..db import get_db
from ..models import MarketReport, Notification
from ..services.reports import create_report

router = APIRouter(tags=["reports"])


@router.get("/api/reports")
def reports(owner=Depends(current_owner), db=Depends(get_db)):
    records = db.execute(
        select(MarketReport, Notification.status)
        .outerjoin(Notification, Notification.event_key == "report:" + MarketReport.period_key)
        .order_by(MarketReport.created_at.desc(), MarketReport.id.desc())
        .limit(60)
    ).all()
    return [
        {**jsonable_encoder(report), "status": status or "unavailable"}
        for report, status in records
    ]


@router.post("/api/reports")
def report(owner=Depends(current_owner), db=Depends(get_db)):
    return jsonable_encoder(create_report(db, "demand", f"demand:{secrets.token_hex(12)}"))
