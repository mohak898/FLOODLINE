import logging
import time
import httpx

logger = logging.getLogger("floodline.weather")

_cache: dict[str, tuple[float, float]] = {}  # tile_key -> (ts, precip_24h_mm)
_TTL_S = 15 * 60.0


def get_next_24h_precip_mm(lat: float, lng: float) -> tuple[float, str]:
    key = f"{round(lat, 1):.1f},{round(lng, 1):.1f}"
    now = time.monotonic()
    cached = _cache.get(key)
    if cached and (now - cached[0]) < _TTL_S:
        return cached[1], "ok"

    try:
        resp = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": round(lat, 2),
                "longitude": round(lng, 2),
                "hourly": "precipitation",
                "forecast_days": 2,
            },
            timeout=3.0,
        )
        resp.raise_for_status()
        precip = resp.json().get("hourly", {}).get("precipitation", [])
        total_24h = float(sum(precip[:24])) if precip else 0.0
        _cache[key] = (now, total_24h)
        return total_24h, "ok"
    except Exception as exc:
        logger.warning("Open-Meteo forecast failed: %s", exc)
        if cached:
            return cached[1], "stale"
        return 0.0, "unavailable"
