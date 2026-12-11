from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.engine.geo import (
    circle_polygon,
    ellipse_polygon,
    haversine_m,
    offset_lat_lng,
    point_in_polygon,
)
from app.models import Area, Drain, Node
from app.routers.ingest import detector
from app.schemas import to_iso_z
from app.services.elevation import get_downhill_bearing

PATCH_TOOLTIP = (
    "Indicative impact zone from a simple heuristic (level, constriction, terrain slope). "
    "Not an inundation forecast. Terrain data is coarse (~90 m)."
)


def compute_map_patches(db: Session) -> tuple[dict, list[dict]]:
    nodes = db.query(Node).all()
    areas = db.query(Area).all()
    drains = db.query(Drain).all()
    now_str = to_iso_z(datetime.now(timezone.utc))

    features = []
    affected_list = []

    for n in nodes:
        last = detector.get_last_output(n.id)
        if not last or last.state not in ("watch", "warning", "critical"):
            continue

        level = last.state
        C = last.constriction or 0.0

        if level == "watch":
            ring = circle_polygon(n.lat, n.lng, 90.0)
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Polygon", "coordinates": [ring]},
                    "properties": {
                        "node_id": n.id,
                        "kind": "watch",
                        "level": "watch",
                        "is_simulated": n.is_simulated,
                        "tooltip": PATCH_TOOLTIP,
                        "updated_at": now_str,
                    },
                }
            )
            continue

        base_rc = 120.0 if level == "warning" else 220.0
        rc = base_rc * (0.8 + 0.4 * C / 100.0)
        core_ring = circle_polygon(n.lat, n.lng, rc)

        bearing, slope = get_downhill_bearing(db, n.lat, n.lng)
        if bearing is not None:
            elong = max(1.0, min(3.0, 1.0 + 40.0 * slope))
            a = 2.5 * rc * elong
            b = 1.6 * rc
            shift = 0.6 * a
            import math
            rad = math.radians(bearing)
            clat, clng = offset_lat_lng(n.lat, n.lng, shift * math.cos(rad), shift * math.sin(rad))
            impact_ring = ellipse_polygon(clat, clng, a, b, bearing)
        else:
            impact_ring = circle_polygon(n.lat, n.lng, 2.5 * rc)

        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [impact_ring]},
                "properties": {
                    "node_id": n.id,
                    "kind": "impact",
                    "level": level,
                    "is_simulated": n.is_simulated,
                    "tooltip": PATCH_TOOLTIP,
                    "updated_at": now_str,
                },
            }
        )
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [core_ring]},
                "properties": {
                    "node_id": n.id,
                    "kind": "core",
                    "level": level,
                    "is_simulated": n.is_simulated,
                    "tooltip": PATCH_TOOLTIP,
                    "updated_at": now_str,
                },
            }
        )

        # Affected areas
        node_areas = []
        for ar in areas:
            dist = haversine_m(n.lat, n.lng, ar.lat, ar.lng)
            in_core = point_in_polygon(ar.lat, ar.lng, core_ring)
            in_impact = point_in_polygon(ar.lat, ar.lng, impact_ring)
            if in_core or in_impact or dist <= rc + 300.0:
                zone = "in_core" if in_core else ("downstream" if in_impact else "nearby")
                node_areas.append({"id": ar.id, "name": ar.name, "zone": zone, "distance_m": round(dist, 1)})
        node_areas.sort(key=lambda x: x["distance_m"])

        at_risk_drains = []
        for dr in drains:
            if point_in_polygon(dr.lat, dr.lng, impact_ring):
                dist = haversine_m(n.lat, n.lng, dr.lat, dr.lng)
                at_risk_drains.append({"id": dr.id, "name": dr.name, "distance_m": round(dist, 1)})
        at_risk_drains.sort(key=lambda x: x["distance_m"])

        affected_list.append(
            {
                "node_id": n.id,
                "node_name": n.name,
                "level": level,
                "areas": node_areas,
                "at_risk_drains": at_risk_drains,
            }
        )

    return {"type": "FeatureCollection", "features": features}, affected_list
