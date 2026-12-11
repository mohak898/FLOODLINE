from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Node
from app.security import require_admin_token
from app.services.simulator import simulator
from app.services.telegram import is_telegram_configured, send_telegram_message

router = APIRouter(prefix="/api/demo", tags=["demo"])

VALID_SCENARIOS = {"rain_surge", "blockage", "cloudburst", "clear", "reset"}


class ScenarioRequest(BaseModel):
    scenario: str
    node_id: Optional[str] = None


@router.post("/scenario")
def trigger_scenario(
    body: ScenarioRequest,
    _: str = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    if body.scenario not in VALID_SCENARIOS:
        raise HTTPException(status_code=422, detail=f"Unknown scenario: {body.scenario}")
    sim_ids = [n.id for n in db.query(Node).filter(Node.is_simulated.is_(True)).all()]
    return simulator.set_scenario(body.scenario, body.node_id, sim_ids)


@router.get("/status")
def get_demo_status():
    return simulator.status()


@router.post("/telegram/test")
def test_telegram(_: str = Depends(require_admin_token)):
    if not is_telegram_configured():
        return {"sent": False, "reason": "Telegram not configured"}
    ok = send_telegram_message("FLOODLINE test alert: Telegram integration is working.")
    return {"sent": ok}
