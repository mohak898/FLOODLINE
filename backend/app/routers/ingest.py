import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.engine.baseline import BaselineManager
from app.engine.clock import Clock, SystemClock
from app.engine.detector import BaselineParams, DetectionOutput, Detector, ReadingInput
from app.models import Alert, AlertEvent, Node, Reading
from app.schemas import DetectionResultOut, IngestPayload, to_iso_z
from app.security import require_ingest_key
from app.services.notifier import notify_alert

logger = logging.getLogger("floodline.ingest")

router = APIRouter(prefix="/api", tags=["ingest"])

detector = Detector()
baseline_manager = BaselineManager()
clock: Clock = SystemClock()

_LEVEL_RANK = {"watch": 1, "warning": 2, "critical": 3}


def _sync_alerts(db: Session, node: Node, out: DetectionOutput) -> None:
    now = out.ts

    # Resolve any open offline alert when data arrives
    offline_alert = (
        db.query(Alert)
        .filter(Alert.node_id == node.id, Alert.kind == "offline", Alert.status != "resolved")
        .first()
    )
    if offline_alert:
        offline_alert.status = "resolved"
        offline_alert.resolved_at = now
        db.add(
            AlertEvent(
                alert_id=offline_alert.id,
                ts=now,
                from_level=offline_alert.level,
                to_level="resolved",
                note="Node resumed reporting.",
            )
        )
        logger.info("Alert resolved: node=%s kind=offline", node.id)

    # Handle active alert kind from detector
    if out.alert_kind and out.alert_level:
        active = (
            db.query(Alert)
            .filter(Alert.node_id == node.id, Alert.kind == out.alert_kind, Alert.status != "resolved")
            .first()
        )
        detail = {
            "z": out.z,
            "constriction": out.constriction,
            "eta_s": out.eta_s,
            "explanation": out.explanation,
        }
        if active is None:
            alert = Alert(
                node_id=node.id,
                kind=out.alert_kind,
                level=out.alert_level,
                max_level=out.alert_level,
                status="active",
                title=f"{node.name}: {out.alert_kind.replace('_', ' ').title()} ({out.alert_level})",
                detail=detail,
                created_at=now,
                updated_at=now,
            )
            db.add(alert)
            db.flush()
            db.add(
                AlertEvent(
                    alert_id=alert.id,
                    ts=now,
                    from_level=None,
                    to_level=out.alert_level,
                    note=out.explanation,
                )
            )
            logger.info("Alert created: node=%s kind=%s level=%s", node.id, out.alert_kind, out.alert_level)
            notify_alert(
                node_id=node.id,
                node_name=node.name,
                lat=node.lat,
                lng=node.lng,
                is_simulated=node.is_simulated,
                level=out.alert_level,
                explanation=out.explanation,
                constriction=out.constriction,
                eta_s=out.eta_s,
                event_type="created",
                is_escalation=True,
            )
        else:
            old_level = active.level
            active.level = out.alert_level
            if _LEVEL_RANK.get(out.alert_level, 0) > _LEVEL_RANK.get(active.max_level, 0):
                active.max_level = out.alert_level
            active.detail = detail
            active.updated_at = now
            if old_level != out.alert_level:
                db.add(
                    AlertEvent(
                        alert_id=active.id,
                        ts=now,
                        from_level=old_level,
                        to_level=out.alert_level,
                        note=out.explanation,
                    )
                )
                logger.info(
                    "Alert level change: node=%s kind=%s %s->%s",
                    node.id,
                    out.alert_kind,
                    old_level,
                    out.alert_level,
                )
    else:
        # Resolve open blockage/sensor_fault/rapid_rise alerts when condition clears
        open_alerts = (
            db.query(Alert)
            .filter(
                Alert.node_id == node.id,
                Alert.kind.in_(["blockage", "sensor_fault", "rapid_rise"]),
                Alert.status != "resolved",
            )
            .all()
        )
        for al in open_alerts:
            al.status = "resolved"
            al.resolved_at = now
            db.add(
                AlertEvent(
                    alert_id=al.id,
                    ts=now,
                    from_level=al.level,
                    to_level="resolved",
                    note=out.explanation,
                )
            )
            logger.info("Alert resolved: node=%s kind=%s", node.id, al.kind)


def process_reading(db: Session, node: Node, payload: IngestPayload, now: datetime) -> DetectionOutput:
    ts = now
    if payload.ts is not None:
        pts = payload.ts if payload.ts.tzinfo else payload.ts.replace(tzinfo=timezone.utc)
        if abs((now - pts).total_seconds()) <= 300.0:
            ts = pts

    # Baseline learning check
    fit_res = baseline_manager.add_sample(
        node.id, ts, payload.h1_cm, payload.h2_cm, payload.us1_status, payload.us2_status
    )
    if fit_res and fit_res.success:
        node.baseline_a = fit_res.a
        node.baseline_b = fit_res.b
        node.baseline_sigma = fit_res.sigma
        node.baseline_source = "learned"
        node.baseline_n = fit_res.n
        node.baseline_learned_at = ts

    baseline = BaselineParams(a=node.baseline_a, b=node.baseline_b, sigma=node.baseline_sigma)
    out = detector.process(
        node_id=node.id,
        reading=ReadingInput(
            ts=ts,
            h1_cm=payload.h1_cm,
            h2_cm=payload.h2_cm,
            q1_lpm=payload.q1_lpm,
            q2_lpm=payload.q2_lpm,
            us1_status=payload.us1_status,
            us2_status=payload.us2_status,
            flow1_status=payload.flow1_status,
            flow2_status=payload.flow2_status,
        ),
        baseline=baseline,
        pipe_diameter_cm=node.pipe_diameter_cm,
        ch1_is_upstream=node.ch1_is_upstream,
        learning_active=baseline_manager.is_learning(node.id),
    )

    node.last_seen_at = ts

    reading_row = Reading(
        node_id=node.id,
        ts=ts,
        h1_cm=payload.h1_cm,
        h2_cm=payload.h2_cm,
        q1_lpm=payload.q1_lpm,
        q2_lpm=payload.q2_lpm,
        us1_status=payload.us1_status,
        us2_status=payload.us2_status,
        flow1_status=payload.flow1_status,
        flow2_status=payload.flow2_status,
        rssi_dbm=payload.rssi_dbm,
        z=out.z,
        residual_cm=out.residual_cm,
        constriction=out.constriction,
        state=out.state,
    )
    db.add(reading_row)
    _sync_alerts(db, node, out)
    db.commit()
    return out


@router.post("/ingest", response_model=DetectionResultOut)
def ingest_reading(
    payload: IngestPayload,
    _: str = Depends(require_ingest_key),
    db: Session = Depends(get_db),
):
    now = clock.now()
    node = db.query(Node).filter(Node.id == payload.device_id).first()
    if node is None:
        node = Node(
            id=payload.device_id,
            name=settings.REAL_NODE_NAME if payload.device_id == settings.REAL_NODE_ID else payload.device_id,
            lat=settings.REAL_NODE_LAT,
            lng=settings.REAL_NODE_LNG,
            is_simulated=False,
        )
        db.add(node)
        db.commit()
        db.refresh(node)

    out = process_reading(db, node, payload, now)
    return DetectionResultOut(
        node_id=out.node_id,
        ts=to_iso_z(out.ts) or "",
        state=out.state,
        alert_kind=out.alert_kind,
        alert_level=out.alert_level,
        h1_cm=out.h1_cm,
        h2_cm=out.h2_cm,
        h1s_cm=out.h1s_cm,
        h2s_cm=out.h2s_cm,
        residual_cm=out.residual_cm,
        z=out.z,
        constriction=out.constriction,
        h1_slope_cm_min=out.h1_slope_cm_min,
        h2_slope_cm_min=out.h2_slope_cm_min,
        eta_s=out.eta_s,
        flow_ratio=out.flow_ratio,
        explanation=out.explanation,
    )
