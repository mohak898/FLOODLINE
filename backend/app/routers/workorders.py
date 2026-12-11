import asyncio
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Node, WorkOrder
from app.schemas import to_iso_z
from app.security import require_admin_token
from app.services.verification import run_hydraulic_verification

router = APIRouter(prefix="/api/workorders", tags=["workorders"])

UPLOADS_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
ALLOWED_MIME = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_BYTES = 5 * 1024 * 1024


def _serialize_wo(w: WorkOrder) -> dict:
    return {
        "id": w.id,
        "alert_id": w.alert_id,
        "node_id": w.node_id,
        "drain_id": w.drain_id,
        "report_id": w.report_id,
        "title": w.title,
        "status": w.status,
        "assignee": w.assignee,
        "notes": w.notes,
        "before_photo": w.before_photo,
        "after_photo": w.after_photo,
        "created_at": to_iso_z(w.created_at),
        "cleared_at": to_iso_z(w.cleared_at),
        "verified_at": to_iso_z(w.verified_at),
        "verification": w.verification,
        "is_simulated": w.is_simulated,
    }


@router.get("")
def list_workorders(db: Session = Depends(get_db)):
    rows = db.query(WorkOrder).order_by(WorkOrder.created_at.desc()).limit(100).all()
    return [_serialize_wo(w) for w in rows]


class CreateWorkOrder(BaseModel):
    title: str
    alert_id: Optional[int] = None
    node_id: Optional[str] = None
    drain_id: Optional[str] = None
    report_id: Optional[int] = None
    assignee: Optional[str] = None
    notes: str = ""


@router.post("")
def create_workorder(
    body: CreateWorkOrder,
    _: str = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    is_sim = False
    if body.node_id:
        n = db.query(Node).filter(Node.id == body.node_id).first()
        if n:
            is_sim = n.is_simulated
    wo = WorkOrder(
        title=body.title,
        alert_id=body.alert_id,
        node_id=body.node_id,
        drain_id=body.drain_id,
        report_id=body.report_id,
        assignee=body.assignee,
        notes=body.notes,
        is_simulated=is_sim,
    )
    db.add(wo)
    db.commit()
    db.refresh(wo)
    return _serialize_wo(wo)


class PatchWorkOrder(BaseModel):
    status: Optional[str] = None
    assignee: Optional[str] = None
    notes: Optional[str] = None


@router.patch("/{wo_id}")
def patch_workorder(
    wo_id: int,
    body: PatchWorkOrder,
    _: str = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    if body.status is not None:
        wo.status = body.status
    if body.assignee is not None:
        wo.assignee = body.assignee
    if body.notes is not None:
        wo.notes = body.notes
    db.commit()
    return _serialize_wo(wo)


@router.post("/{wo_id}/photos")
async def upload_photo(
    wo_id: int,
    kind: str = Query(..., pattern="^(before|after)$"),
    file: UploadFile = File(...),
    _: str = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=422, detail="Only jpeg, png, webp allowed")
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=422, detail="File exceeds 5 MB limit")
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"{uuid.uuid4().hex}{ALLOWED_MIME[file.content_type]}"
    (UPLOADS_DIR / fname).write_bytes(data)
    url = f"/uploads/{fname}"
    if kind == "before":
        wo.before_photo = url
    else:
        wo.after_photo = url
    db.commit()
    return _serialize_wo(wo)


@router.post("/{wo_id}/mark-cleared")
async def mark_cleared(
    wo_id: int,
    _: str = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    now = datetime.now(timezone.utc)
    wo.status = "cleared"
    wo.cleared_at = now
    db.commit()
    if wo.node_id:
        asyncio.create_task(run_hydraulic_verification(wo.id))
    return _serialize_wo(wo)
