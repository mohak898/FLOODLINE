import asyncio
import logging
from datetime import datetime, timezone

from app.config import settings
from app.db import SessionLocal
from app.models import Alert, WorkOrder
from app.routers.ingest import detector

logger = logging.getLogger("floodline.verification")


async def run_hydraulic_verification(
    work_order_id: int,
    window_s: int = settings.VERIFY_WINDOW_S,
    hold_s: int = settings.VERIFY_HOLD_S,
) -> None:
    logger.info("Starting hydraulic verification for work_order=%d", work_order_id)
    z_peak = 0.0
    series: list[float] = []
    clear_streak = 0
    elapsed = 0

    while elapsed < window_s:
        with SessionLocal() as db:
            wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
            if not wo or not wo.node_id:
                return
            last = detector.get_last_output(wo.node_id)
            z_val = last.z if (last and last.z is not None) else 0.0
            z_peak = max(z_peak, z_val)
            series.append(round(z_val, 2))

            if z_val < settings.Z_CLEAR:
                clear_streak += 1
            else:
                clear_streak = 0

            if clear_streak >= hold_s:
                now = datetime.now(timezone.utc)
                wo.status = "verified"
                wo.verified_at = now
                wo.verification = {
                    "method": "hydraulic",
                    "z_peak": round(z_peak, 2),
                    "z_after": round(z_val, 2),
                    "window_s": window_s,
                    "series": series[-60:],
                }
                if wo.alert_id:
                    al = db.query(Alert).filter(Alert.id == wo.alert_id).first()
                    if al and al.status != "resolved":
                        al.status = "resolved"
                        al.resolved_at = now
                db.commit()
                logger.info("Work order %d verified (hydraulic).", work_order_id)
                return

        await asyncio.sleep(1.0)
        elapsed += 1

    with SessionLocal() as db:
        wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
        if wo:
            wo.status = "failed_verification"
            wo.verification = {
                "method": "hydraulic",
                "z_peak": round(z_peak, 2),
                "z_after": series[-1] if series else None,
                "window_s": window_s,
                "series": series[-60:],
            }
            db.commit()
            logger.info("Work order %d failed hydraulic verification.", work_order_id)
