import math
from typing import Optional
import numpy as np


def meters_to_dlat(m: float) -> float:
    return m / 111320.0


def meters_to_dlng(m: float, lat_deg: float) -> float:
    cos_lat = max(0.01, math.cos(math.radians(lat_deg)))
    return m / (111320.0 * cos_lat)


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def offset_lat_lng(lat: float, lng: float, north_m: float, east_m: float) -> tuple[float, float]:
    return lat + meters_to_dlat(north_m), lng + meters_to_dlng(east_m, lat)


def circle_polygon(lat: float, lng: float, radius_m: float, n: int = 48) -> list[list[float]]:
    coords = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        n_m = radius_m * math.cos(ang)
        e_m = radius_m * math.sin(ang)
        plat, plng = offset_lat_lng(lat, lng, n_m, e_m)
        coords.append([plng, plat])
    coords.append(coords[0])
    return coords


def ellipse_polygon(
    center_lat: float,
    center_lng: float,
    semi_major_m: float,
    semi_minor_m: float,
    bearing_deg: float,
    n: int = 48,
) -> list[list[float]]:
    rad = math.radians(bearing_deg)
    sin_b, cos_b = math.sin(rad), math.cos(rad)
    coords = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        u = semi_major_m * math.cos(t)  # along bearing
        v = semi_minor_m * math.sin(t)  # perpendicular
        north_m = u * cos_b - v * sin_b
        east_m = u * sin_b + v * cos_b
        plat, plng = offset_lat_lng(center_lat, center_lng, north_m, east_m)
        coords.append([plng, plat])
    coords.append(coords[0])
    return coords


def point_in_polygon(lat: float, lng: float, ring: list[list[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (lng < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def fit_plane_bearing(points_xy_z: list[tuple[float, float, float]]) -> tuple[Optional[float], float]:
    """Fit z = c0 + gx*x + gy*y. Returns (downhill_bearing_deg, slope)."""
    if len(points_xy_z) < 3:
        return None, 0.0
    xs = np.array([p[0] for p in points_xy_z], dtype=float)
    ys = np.array([p[1] for p in points_xy_z], dtype=float)
    zs = np.array([p[2] for p in points_xy_z], dtype=float)
    if float(np.ptp(zs)) < 1e-6:
        return None, 0.0
    A = np.column_stack([np.ones_like(xs), xs, ys])
    coeffs, _, _, _ = np.linalg.lstsq(A, zs, rcond=None)
    gx, gy = float(coeffs[1]), float(coeffs[2])
    slope = math.hypot(gx, gy)
    if slope < 1e-6:
        return None, 0.0
    bearing = (math.degrees(math.atan2(-gx, -gy)) + 360.0) % 360.0
    return bearing, slope
