from datetime import datetime, timezone
from app.engine.geo import haversine_m
from app.models import Alert, CitizenReport, Drain, Node


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def compute_drain_risk(
    drain: Drain,
    precip_24h_mm: float,
    open_reports: list[CitizenReport],
    active_warn_nodes: list[Node],
    now: datetime | None = None,
) -> dict:
    now = now or datetime.now(timezone.utc)
    cleaned = drain.last_cleaned_at
    if cleaned.tzinfo is None:
        cleaned = cleaned.replace(tzinfo=timezone.utc)
    days_since = max(0.0, (now - cleaned).total_seconds() / 86400.0)

    f_rain = _clamp01(precip_24h_mm / 50.0)
    f_stale = _clamp01(days_since / 90.0)
    f_repeat = _clamp01(drain.repeat_blockages / 5.0)
    f_waste = _clamp01(drain.waste_hotspot)

    rep_count = sum(
        1
        for r in open_reports
        if r.status in ("open", "reopened") and haversine_m(drain.lat, drain.lng, r.lat, r.lng) <= 300.0
    )
    f_reports = _clamp01(rep_count / 3.0)

    f_sensor = (
        1.0
        if any(haversine_m(drain.lat, drain.lng, n.lat, n.lng) <= 500.0 for n in active_warn_nodes)
        else 0.0
    )

    contributions = [
        ("Heavy rain forecast", 0.25 * f_rain),
        ("Long time since last cleaning", 0.20 * f_stale),
        ("Repeat historical blockages", 0.20 * f_repeat),
        ("Waste dumping hotspot", 0.15 * f_waste),
        ("Nearby citizen reports", 0.10 * f_reports),
        ("Nearby active sensor alert", 0.10 * f_sensor),
    ]
    risk = round(100.0 * sum(c[1] for c in contributions), 1)
    band = "low" if risk < 35 else ("medium" if risk < 60 else ("high" if risk < 80 else "severe"))
    top2 = [c[0] for c in sorted(contributions, key=lambda x: x[1], reverse=True)[:2] if c[1] > 0]

    return {
        "id": drain.id,
        "name": drain.name,
        "ward": drain.ward,
        "lat": drain.lat,
        "lng": drain.lng,
        "risk": risk,
        "band": band,
        "top_factors": top2,
        "is_simulated": drain.is_simulated,
    }
