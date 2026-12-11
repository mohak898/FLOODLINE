import time
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.engine.impact import compute_map_patches
from app.routers.nodes import list_nodes

router = APIRouter(prefix="/api/map", tags=["map"])

_cache: dict = {"ts": 0.0, "patches": None, "affected": None}


@router.get("/state")
def get_map_state(db: Session = Depends(get_db)):
    now = time.monotonic()
    if _cache["patches"] is None or (now - _cache["ts"]) > 5.0:
        patches, affected = compute_map_patches(db)
        _cache["patches"] = patches
        _cache["affected"] = affected
        _cache["ts"] = now
    return {
        "nodes": list_nodes(db),
        "patches": _cache["patches"],
        "affected": _cache["affected"],
    }
