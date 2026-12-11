import logging
from typing import Optional
import httpx
from sqlalchemy.orm import Session

from app.engine.geo import fit_plane_bearing, offset_lat_lng
from app.models import ElevationCache

logger = logging.getLogger("floodline.elevation")


def _cache_key(lat: float, lng: float) -> str:
    return f"{round(lat, 5):.5f},{round(lng, 5):.5f}"


def get_downhill_bearing(db: Session, lat: float, lng: float) -> tuple[Optional[float], float]:
    grid_offsets = [-240.0, -120.0, 0.0, 120.0, 240.0]
    pts: list[tuple[float, float, float, float, str]] = []
    missing: list[tuple[float, float, str]] = []

    for dy in grid_offsets:
        for dx in grid_offsets:
            plat, plng = offset_lat_lng(lat, lng, dy, dx)
            key = _cache_key(plat, plng)
            pts.append((dx, dy, plat, plng, key))

    keys = [p[4] for p in pts]
    cached_rows = db.query(ElevationCache).filter(ElevationCache.key.in_(keys)).all()
    cache_map = {r.key: r.elevation_m for r in cached_rows}

    for _, _, plat, plng, key in pts:
        if key not in cache_map:
            missing.append((plat, plng, key))

    if missing:
        try:
            lats = ",".join(f"{m[0]:.6f}" for m in missing)
            lngs = ",".join(f"{m[1]:.6f}" for m in missing)
            resp = httpx.get(
                "https://api.open-meteo.com/v1/elevation",
                params={"latitude": lats, "longitude": lngs},
                timeout=3.0,
            )
            resp.raise_for_status()
            elevs = resp.json().get("elevation", [])
            if len(elevs) == len(missing):
                for (plat, plng, key), elev in zip(missing, elevs):
                    val = float(elev)
                    cache_map[key] = val
                    db.merge(ElevationCache(key=key, elevation_m=val))
                db.commit()
        except Exception as exc:
            logger.warning("Open-Meteo elevation fetch failed: %s", exc)
            return None, 0.0

    xyz = []
    for dx, dy, _, _, key in pts:
        if key not in cache_map:
            return None, 0.0
        xyz.append((dx, dy, cache_map[key]))

    return fit_plane_bearing(xyz)
