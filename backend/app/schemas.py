import math
from datetime import datetime, timezone
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


def to_iso_z(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def clean_nan(v: Optional[float]) -> Optional[float]:
    if v is not None and (math.isnan(v) or math.isinf(v)):
        return None
    return v


USStatus = Literal["OK", "NO_ECHO", "BLIND_ZONE_NEAR_FULL", "OUT_OF_RANGE", "BEYOND_PIPE"]
FlowStatus = Literal["OK", "UNCALIBRATED", "OVER_RANGE"]


class IngestPayload(BaseModel):
    v: int = Field(..., ge=2, le=2)
    device_id: str = Field(..., min_length=1, max_length=64)
    ts: Optional[datetime] = None
    h1_cm: Optional[float] = None
    h2_cm: Optional[float] = None
    q1_lpm: Optional[float] = None
    q2_lpm: Optional[float] = None
    us1_status: USStatus = "OK"
    us2_status: USStatus = "OK"
    flow1_status: FlowStatus = "OK"
    flow2_status: FlowStatus = "OK"
    rssi_dbm: Optional[float] = None
    uptime_s: Optional[int] = None
    battery_v: Optional[float] = None
    raw: Optional[dict[str, Any]] = None

    @field_validator("h1_cm", "h2_cm", "q1_lpm", "q2_lpm", "rssi_dbm", "battery_v", mode="before")
    @classmethod
    def _clean_float(cls, v):
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            return None
        return v


class DetectionResultOut(BaseModel):
    node_id: str
    ts: str
    state: str
    alert_kind: Optional[str] = None
    alert_level: Optional[str] = None
    h1_cm: Optional[float] = None
    h2_cm: Optional[float] = None
    h1s_cm: Optional[float] = None
    h2s_cm: Optional[float] = None
    residual_cm: Optional[float] = None
    z: Optional[float] = None
    constriction: float = 0.0
    h1_slope_cm_min: float = 0.0
    h2_slope_cm_min: float = 0.0
    eta_s: Optional[float] = None
    flow_ratio: Optional[float] = None
    explanation: str = ""
