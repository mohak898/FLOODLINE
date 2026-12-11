import random
from datetime import datetime, timezone

from app.engine.baseline import fit_baseline
from app.engine.clock import ManualClock
from app.engine.detector import BaselineParams, Detector, ReadingInput


def _run_stream(detector, clock, node_id, baseline, steps, pipe_d=8.0):
    outputs = []
    for h1, h2, us1, us2 in steps:
        out = detector.process(
            node_id,
            ReadingInput(ts=clock.now(), h1_cm=h1, h2_cm=h2, us1_status=us1, us2_status=us2),
            baseline,
            pipe_diameter_cm=pipe_d,
        )
        outputs.append(out)
        clock.advance(1)
    return outputs


def test_t1_normal_data_no_alerts():
    det = Detector()
    clk = ManualClock()
    rng = random.Random(42)
    base = BaselineParams(a=1.0, b=0.0, sigma=0.4)
    steps = [(1.2 + rng.gauss(0, 0.05), 1.2 + rng.gauss(0, 0.05), "OK", "OK") for _ in range(120)]
    outs = _run_stream(det, clk, "N1", base, steps)
    assert all(o.alert_kind is None for o in outs)
    assert outs[-1].state == "normal"


def test_t2_rain_surge_zero_alerts():
    det = Detector()
    clk = ManualClock()
    rng = random.Random(42)
    base = BaselineParams(a=1.0, b=0.0, sigma=0.4)
    steps = []
    for i in range(60):
        lvl = 1.0 + (4.0 * i / 59.0)
        steps.append((lvl + rng.gauss(0, 0.04), lvl + rng.gauss(0, 0.04), "OK", "OK"))
    outs = _run_stream(det, clk, "N2", base, steps)
    assert all(o.alert_kind is None for o in outs)
    assert any(o.state == "rain_surge" for o in outs)


def test_t3_t4_blockage_escalation_and_clear():
    det = Detector()
    clk = ManualClock()
    base = BaselineParams(a=1.0, b=0.0, sigma=0.4)

    # 10s normal
    steps = [(1.5, 1.5, "OK", "OK") for _ in range(10)]
    # 40s blockage: h1 up by 2.5, h2 down by 0.5 -> residual ~3.0 cm -> z ~7.5, C=100%
    for i in range(40):
        frac = min(1.0, i / 20.0)
        steps.append((1.5 + 2.5 * frac, 1.5 - 0.5 * frac, "OK", "OK"))
    outs_block = _run_stream(det, clk, "N3", base, steps)

    # Should reach warning/critical within 40s of blockage start
    assert any(o.alert_level in ("warning", "critical") for o in outs_block[10:])

    # T4: clear for 40s (needs 30s hold below Z_CLEAR)
    clear_steps = [(1.5, 1.5, "OK", "OK") for _ in range(40)]
    outs_clear = _run_stream(det, clk, "N3", base, clear_steps)
    assert outs_clear[-1].alert_kind is None
    assert outs_clear[-1].state == "normal"


def test_t5_sensor_fault_on_null():
    det = Detector()
    clk = ManualClock()
    base = BaselineParams()
    steps = [(1.5, None, "OK", "NO_ECHO") for _ in range(8)]
    outs = _run_stream(det, clk, "N5", base, steps)
    assert outs[-1].state == "sensor_fault"
    assert outs[-1].alert_kind == "sensor_fault"


def test_t6_single_spike_ignored():
    det = Detector()
    clk = ManualClock()
    base = BaselineParams()
    steps = [(1.5, 1.5, "OK", "OK") for _ in range(5)]
    steps.append((7.5, 1.5, "OK", "OK"))  # 6 cm spike
    steps.extend([(1.5, 1.5, "OK", "OK") for _ in range(5)])
    outs = _run_stream(det, clk, "N6", base, steps)
    assert all(o.alert_kind is None for o in outs)
    assert outs[5].h1s_cm < 2.0


def test_t7_blind_zone_near_full_critical():
    det = Detector()
    clk = ManualClock()
    base = BaselineParams()
    outs = _run_stream(det, clk, "N7", base, [(None, 2.0, "BLIND_ZONE_NEAR_FULL", "OK")])
    assert outs[0].state == "critical"
    assert outs[0].alert_level == "critical"


def test_t9_baseline_learning():
    rng = random.Random(42)
    h2 = [1.0 + 3.0 * (i / 100.0) for i in range(100)]
    h1 = [1.1 * v + 0.2 + rng.gauss(0, 0.05) for v in h2]
    res = fit_baseline(h1, h2)
    assert res.success is True
    assert abs(res.a - 1.1) / 1.1 < 0.05
    assert abs(res.b - 0.2) / 0.2 < 0.05


def test_t10_rapid_rise_warning():
    det = Detector()
    clk = ManualClock()
    base = BaselineParams(a=1.0, b=0.0, sigma=0.4)
    # Pipe diameter 8.0 -> 50% fill is 4.0 cm. Rise at 3 cm/min = 0.05 cm/s
    steps = []
    for i in range(30):
        lvl = 4.0 + 0.05 * i
        steps.append((lvl, lvl, "OK", "OK"))
    outs = _run_stream(det, clk, "N10", base, steps, pipe_d=8.0)
    assert any(o.alert_kind == "rapid_rise" and o.alert_level == "warning" for o in outs)
