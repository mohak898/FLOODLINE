from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.engine.risk import compute_drain_risk
from app.models import Alert, CitizenReport, Drain, Node
from app.services.weather import get_next_24h_precip_mm

router = APIRouter(prefix="/api/drains", tags=["risk"])


@router.get("/risk")
def get_drain_risk(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)):
    drains = db.query(Drain).all()
    open_reports = db.query(CitizenReport).filter(CitizenReport.status.in_(["open", "reopened"])).all()
    warn_node_ids = {
        a.node_id
        for a in db.query(Alert)
        .filter(Alert.status != "resolved", Alert.level.in_(["warning", "critical"]))
        .all()
    }
    warn_nodes = db.query(Node).filter(Node.id.in_(warn_node_ids)).all() if warn_node_ids else []
    precip_mm, weather_status = get_next_24h_precip_mm(settings.MAP_CENTER_LAT, settings.MAP_CENTER_LNG)

    scored = [compute_drain_risk(d, precip_mm, open_reports, warn_nodes) for d in drains]
    scored.sort(key=lambda x: x["risk"], reverse=True)
    return {
        "weather_status": weather_status,
        "precip_24h_mm": round(precip_mm, 1),
        "drains": scored[:limit],
    }
