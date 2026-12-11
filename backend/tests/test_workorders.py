import asyncio
from datetime import datetime, timezone
from unittest.mock import patch

from app.db import SessionLocal, init_db
from app.engine.detector import DetectionOutput
from app.models import WorkOrder
from app.services.verification import run_hydraulic_verification


def test_t11_verification_pass_and_fail():
    init_db()
    with SessionLocal() as db:
        wo_pass = WorkOrder(node_id="SIM-SILK", title="Test Pass", status="cleared", is_simulated=True)
        wo_fail = WorkOrder(node_id="SIM-BELL", title="Test Fail", status="cleared", is_simulated=True)
        db.add_all([wo_pass, wo_fail])
        db.commit()
        db.refresh(wo_pass)
        db.refresh(wo_fail)
        pass_id, fail_id = wo_pass.id, wo_fail.id

    now = datetime.now(timezone.utc)

    async def _noop_sleep(_):
        return None

    with patch("app.services.verification.asyncio.sleep", side_effect=_noop_sleep):
        # Pass case: z = 0.5 < Z_CLEAR (1.5)
        with patch(
            "app.services.verification.detector.get_last_output",
            return_value=DetectionOutput(node_id="SIM-SILK", ts=now, state="normal", z=0.5),
        ):
            asyncio.run(run_hydraulic_verification(pass_id, window_s=5, hold_s=3))

        # Fail case: z = 6.0 >= Z_CLEAR
        with patch(
            "app.services.verification.detector.get_last_output",
            return_value=DetectionOutput(node_id="SIM-BELL", ts=now, state="warning", z=6.0),
        ):
            asyncio.run(run_hydraulic_verification(fail_id, window_s=4, hold_s=3))

    with SessionLocal() as db:
        p = db.query(WorkOrder).filter(WorkOrder.id == pass_id).first()
        f = db.query(WorkOrder).filter(WorkOrder.id == fail_id).first()
        assert p.status == "verified"
        assert p.verification["method"] == "hydraulic"
        assert f.status == "failed_verification"
