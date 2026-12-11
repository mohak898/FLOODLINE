import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import CitizenReport
from app.schemas import to_iso_z
from app.security import require_admin_token

router = APIRouter(prefix="/api/reports", tags=["reports"])

UPLOADS_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
ALLOWED_MIME = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_BYTES = 5 * 1024 * 1024


def _serialize_report(r: CitizenReport) -> dict:
    return {
        "id": r.id,
        "lat": r.lat,
        "lng": r.lng,
        "description": r.description,
        "photo_path": r.photo_path,
        "status": r.status,
        "created_at": to_iso_z(r.created_at),
        "resolved_at": to_iso_z(r.resolved_at),
        "reopened_count": r.reopened_count,
        "is_simulated": r.is_simulated,
    }


@router.get("")
def list_reports(db: Session = Depends(get_db)):
    rows = db.query(CitizenReport).order_by(CitizenReport.created_at.desc()).limit(100).all()
    return [_serialize_report(r) for r in rows]


@router.post("")
async def create_report(
    lat: float = Form(...),
    lng: float = Form(...),
    description: str = Form(...),
    photo: Optional[UploadFile] = File(default=None),
    db: Session = Depends(get_db),
):
    photo_path = None
    if photo is not None and photo.filename:
        if photo.content_type not in ALLOWED_MIME:
            raise HTTPException(status_code=422, detail="Only jpeg, png, webp allowed")
        data = await photo.read()
        if len(data) > MAX_BYTES:
            raise HTTPException(status_code=422, detail="File exceeds 5 MB limit")
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        fname = f"{uuid.uuid4().hex}{ALLOWED_MIME[photo.content_type]}"
        (UPLOADS_DIR / fname).write_bytes(data)
        photo_path = f"/uploads/{fname}"

    rep = CitizenReport(lat=lat, lng=lng, description=description, photo_path=photo_path, is_simulated=False)
    db.add(rep)
    db.commit()
    db.refresh(rep)
    return _serialize_report(rep)


@router.post("/{report_id}/resolve")
def resolve_report(
    report_id: int,
    _: str = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    rep = db.query(CitizenReport).filter(CitizenReport.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found")
    rep.status = "resolved"
    rep.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return _serialize_report(rep)


@router.post("/{report_id}/reopen")
def reopen_report(report_id: int, db: Session = Depends(get_db)):
    rep = db.query(CitizenReport).filter(CitizenReport.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found")
    rep.status = "reopened"
    rep.reopened_count += 1
    db.commit()
    return _serialize_report(rep)
