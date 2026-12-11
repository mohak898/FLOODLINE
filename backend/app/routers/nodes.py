from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Node, Reading
from app.routers.ingest import baseline_manager, detector
from app.schemas import to_iso_z
from app.security import require_admin_token

router = APIRouter(prefix="/api/nodes", tags=["nodes"])


def _serialize_node(n: Node) -> dict:
    last = detector.get_last_output(n.id)
    return {
        "id": n.id,
        "name": n.name,
        "lat": n.lat,
        "lng": n.lng,
        "is_simulated": n.is_simulated,
        "pipe_diameter_cm": n.pipe_diameter_cm,
        "ch1_is_upstream": n.ch1_is_upstream,
        "baseline": {
            "a": n.baseline_a,
            "b": n.baseline_b,
            "sigma": n.baseline_sigma,
            "source": n.baseline_source,
            "n": n.baseline_n,
            "learned_at": to_iso_z(n.baseline_learned_at),
        },
        "last_seen_at": to_iso_z(n.last_seen_at),
        "state": last.state if last else "no_data",
        "z": last.z if last else None,
        "constriction": last.constriction if last else 0.0,
        "eta_s": last.eta_s if last else None,
        "flow_ratio": last.flow_ratio if last else None,
        "explanation": last.explanation if last else "No data received yet.",
        "learning_active": baseline_manager.is_learning(n.id),
    }


@router.get("")
def list_nodes(db: Session = Depends(get_db)):
    nodes = db.query(Node).order_by(Node.is_simulated.asc(), Node.id.asc()).all()
    return [_serialize_node(n) for n in nodes]


@router.get("/{node_id}")
def get_node(node_id: str, db: Session = Depends(get_db)):
    n = db.query(Node).filter(Node.id == node_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Node not found")
    return _serialize_node(n)


@router.get("/{node_id}/readings")
def get_node_readings(
    node_id: str,
    minutes: int = Query(default=30, ge=1, le=1440),
    db: Session = Depends(get_db),
):
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    rows = (
        db.query(Reading)
        .filter(Reading.node_id == node_id, Reading.ts >= cutoff)
        .order_by(Reading.ts.asc())
        .all()
    )
    if len(rows) > 600:
        step = len(rows) / 600.0
        rows = [rows[int(i * step)] for i in range(600)]
    return [
        {
            "ts": to_iso_z(r.ts),
            "h1_cm": r.h1_cm,
            "h2_cm": r.h2_cm,
            "q1_lpm": r.q1_lpm,
            "q2_lpm": r.q2_lpm,
            "z": r.z,
            "residual_cm": r.residual_cm,
            "constriction": r.constriction,
            "state": r.state,
        }
        for r in rows
    ]


class LearnRequest(BaseModel):
    duration_s: int = 120


@router.post("/{node_id}/baseline/learn")
def start_baseline_learn(
    node_id: str,
    body: LearnRequest = LearnRequest(),
    _: str = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    n = db.query(Node).filter(Node.id == node_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Node not found")
    sess = baseline_manager.start(node_id, datetime.now(timezone.utc), body.duration_s)
    return {"status": "learning", "node_id": node_id, "ends_at": to_iso_z(sess.ends_at)}


@router.post("/{node_id}/baseline/reset")
def reset_baseline(
    node_id: str,
    _: str = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    n = db.query(Node).filter(Node.id == node_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Node not found")
    n.baseline_a = 1.0
    n.baseline_b = 0.0
    n.baseline_sigma = 0.4
    n.baseline_source = "default"
    n.baseline_n = 0
    n.baseline_learned_at = None
    db.commit()
    return {"status": "reset", "node_id": node_id}
