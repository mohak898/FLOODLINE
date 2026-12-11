import statistics
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Alert, CitizenReport, WorkOrder
from app.schemas import to_iso_z

router = APIRouter(prefix="/api/public", tags=["public"])


@router.get("/stats")
def get_public_stats(db: Session = Depends(get_db)):
    alerts = db.query(Alert).all()
    by_level = {"watch": 0, "warning": 0, "critical": 0}
    for a in alerts:
        if a.level in by_level:
            by_level[a.level] += 1

    wos = db.query(WorkOrder).all()
    wo_by_status: dict[str, int] = {}
    durations_min = []
    for w in wos:
        wo_by_status[w.status] = wo_by_status.get(w.status, 0) + 1
        if w.status == "verified" and w.verified_at and w.created_at:
            durations_min.append((w.verified_at - w.created_at).total_seconds() / 60.0)

    verified_count = wo_by_status.get("verified", 0)
    verified_rate = round(verified_count / len(wos), 3) if wos else 0.0
    median_min = round(statistics.median(durations_min), 1) if durations_min else None

    reopened_reports = db.query(CitizenReport).filter(CitizenReport.reopened_count > 0).count()

    latest_verified = (
        db.query(WorkOrder)
        .filter(WorkOrder.status == "verified")
        .order_by(WorkOrder.verified_at.desc())
        .limit(10)
        .all()
    )

    return {
        "alerts_total": len(alerts),
        "alerts_by_level": by_level,
        "workorders_by_status": wo_by_status,
        "verified_rate": verified_rate,
        "median_minutes_to_verified": median_min,
        "reopened_reports": reopened_reports,
        "latest_verified": [
            {
                "id": w.id,
                "title": w.title,
                "node_id": w.node_id,
                "before_photo": w.before_photo,
                "after_photo": w.after_photo,
                "method": (w.verification or {}).get("method", "none"),
                "verified_at": to_iso_z(w.verified_at),
                "is_simulated": w.is_simulated,
            }
            for w in latest_verified
        ],
    }
