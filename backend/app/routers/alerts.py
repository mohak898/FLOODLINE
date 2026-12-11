from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Alert, AlertEvent
from app.schemas import to_iso_z
from app.security import require_admin_token

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


def _serialize_alert(a: Alert) -> dict:
    return {
        "id": a.id,
        "node_id": a.node_id,
        "kind": a.kind,
        "level": a.level,
        "max_level": a.max_level,
        "status": a.status,
        "title": a.title,
        "detail": a.detail,
        "created_at": to_iso_z(a.created_at),
        "updated_at": to_iso_z(a.updated_at),
        "acked_at": to_iso_z(a.acked_at),
        "acked_by": a.acked_by,
        "resolved_at": to_iso_z(a.resolved_at),
    }


@router.get("")
def list_alerts(status: str = Query(default="active"), db: Session = Depends(get_db)):
    q = db.query(Alert)
    if status == "active":
        q = q.filter(Alert.status != "resolved")
    rows = q.order_by(Alert.created_at.desc()).limit(200).all()
    return [_serialize_alert(a) for a in rows]


class AckRequest(BaseModel):
    acked_by: str = "operator"


@router.post("/{alert_id}/ack")
def ack_alert(
    alert_id: int,
    body: AckRequest = AckRequest(),
    _: str = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    a = db.query(Alert).filter(Alert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found")
    now = datetime.now(timezone.utc)
    a.status = "acked"
    a.acked_at = now
    a.acked_by = body.acked_by
    db.add(AlertEvent(alert_id=a.id, ts=now, from_level=a.level, to_level=a.level, note=f"Acked by {body.acked_by}"))
    db.commit()
    return _serialize_alert(a)
