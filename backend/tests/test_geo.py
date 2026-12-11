import math
from unittest.mock import patch

from app.db import SessionLocal, init_db
from app.engine.geo import (
    circle_polygon,
    ellipse_polygon,
    fit_plane_bearing,
    haversine_m,
    offset_lat_lng,
    point_in_polygon,
)
from app.services.elevation import get_downhill_bearing


def test_meters_to_degrees_within_1pct():
    lat, lng = 12.9716, 77.5946
    lat2, lng2 = offset_lat_lng(lat, lng, 200.0, 0.0)
    d_north = haversine_m(lat, lng, lat2, lng2)
    assert abs(d_north - 200.0) / 200.0 < 0.01

    lat3, lng3 = offset_lat_lng(lat, lng, 0.0, 200.0)
    d_east = haversine_m(lat, lng, lat3, lng3)
    assert abs(d_east - 200.0) / 200.0 < 0.01


def test_point_in_polygon_convex_and_concave():
    # Convex square
    sq = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0], [0.0, 0.0]]
    assert point_in_polygon(0.5, 0.5, sq) is True
    assert point_in_polygon(1.5, 0.5, sq) is False

    # Concave L-shape
    l_shape = [[0.0, 0.0], [2.0, 0.0], [2.0, 1.0], [1.0, 1.0], [1.0, 2.0], [0.0, 2.0], [0.0, 0.0]]
    assert point_in_polygon(0.5, 0.5, l_shape) is True
    assert point_in_polygon(1.5, 1.5, l_shape) is False


def test_plane_fit_bearing():
    # Slope downwards toward East (+x): z = 100 - 0.05*x
    pts = [(x, y, 100.0 - 0.05 * x) for x in (-100, 0, 100) for y in (-100, 0, 100)]
    bearing, slope = fit_plane_bearing(pts)
    assert bearing is not None
    assert abs(bearing - 90.0) < 1.0
    assert abs(slope - 0.05) < 1e-4


def test_ellipse_contains_core():
    lat, lng = 12.9716, 77.5946
    rc = 120.0
    a = 2.5 * rc * 1.5
    b = 1.6 * rc
    shift = 0.6 * a
    clat, clng = offset_lat_lng(lat, lng, shift, 0.0)  # bearing 0 (North)
    ell = ellipse_polygon(clat, clng, a, b, 0.0)
    core = circle_polygon(lat, lng, rc)
    for pt in core[:-1]:
        assert point_in_polygon(pt[1], pt[0], ell) is True


def test_elevation_failure_fallback():
    init_db()
    with SessionLocal() as db:
        with patch("app.services.elevation.httpx.get", side_effect=RuntimeError("network down")):
            bearing, slope = get_downhill_bearing(db, 12.91, 77.61)
            assert bearing is None
            assert slope == 0.0
