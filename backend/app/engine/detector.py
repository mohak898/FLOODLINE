from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from app.config import settings


@dataclass
class DetectorConfig:
    z_watch: float = settings.Z_WATCH
    z_warn: float = settings.Z_WARN
    z_clear: float = settings.Z_CLEAR
    persist_s: float = settings.PERSIST_S
    clear_hold_s: float = settings.CLEAR_HOLD_S
    sigma_min_cm: float = settings.SIGMA_MIN_CM
    constriction_full_scale_cm: float = settings.CONSTRICTION_FULL_SCALE_CM
    c_warn: float = settings.C_WARN
    c_crit: float = settings.C_CRIT
    spike_cm: float = settings.SPIKE_CM
    ema_alpha: float = settings.EMA_ALPHA
    h_crit_frac: float = settings.H_CRIT_FRAC
    rapid_rise_cm_per_min: float = settings.RAPID_RISE_CM_PER_MIN
    rapid_rise_min_fill_frac: float = settings.RAPID_RISE_MIN_FILL_FRAC
    stale_s: float = settings.STALE_S
    sensor_fault_s: float = settings.SENSOR_FAULT_S


@dataclass
class ReadingInput:
    ts: datetime
    h1_cm: Optional[float]
    h2_cm: Optional[float]
    q1_lpm: Optional[float] = None
    q2_lpm: Optional[float] = None
    us1_status: str = "OK"
    us2_status: str = "OK"
    flow1_status: str = "OK"
    flow2_status: str = "OK"


@dataclass
class BaselineParams:
    a: float = 1.0
    b: float = 0.0
    sigma: float = 0.4


@dataclass
class DetectionOutput:
    node_id: str
    ts: datetime
    state: str  # normal, rain_surge, watch, warning, critical, sensor_fault, offline
    alert_kind: Optional[str] = None  # blockage, rapid_rise, sensor_fault, offline
    alert_level: Optional[str] = None  # watch, warning, critical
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
    learning_active: bool = False


@dataclass
class _NodeState:
    history: deque = field(default_factory=deque)  # (ts, h1s, h2s) up to 180s
    h1_accepted: Optional[float] = None
    h2_accepted: Optional[float] = None
    h1_spike_count: int = 0
    h2_spike_count: int = 0
    h1s: Optional[float] = None
    h2s: Optional[float] = None

    fault_start_ts: Optional[datetime] = None
    watch_start_ts: Optional[datetime] = None
    warn_start_ts: Optional[datetime] = None
    crit_start_ts: Optional[datetime] = None
    clear_start_ts: Optional[datetime] = None

    blockage_level: Optional[str] = None  # None, watch, warning, critical
    last_ts: Optional[datetime] = None
    last_output: Optional[DetectionOutput] = None


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _slope_cm_per_min(points: list[tuple[datetime, float]]) -> float:
    if len(points) < 2:
        return 0.0
    t0 = points[0][0]
    xs = [(p[0] - t0).total_seconds() for p in points]
    ys = [p[1] for p in points]
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den = sum((x - mean_x) ** 2 for x in xs)
    if den <= 1e-9:
        return 0.0
    return (num / den) * 60.0


class Detector:
    def __init__(self, cfg: Optional[DetectorConfig] = None):
        self.cfg = cfg or DetectorConfig()
        self._states: dict[str, _NodeState] = {}

    def get_state(self, node_id: str) -> _NodeState:
        if node_id not in self._states:
            self._states[node_id] = _NodeState()
        return self._states[node_id]

    def get_last_output(self, node_id: str) -> Optional[DetectionOutput]:
        st = self._states.get(node_id)
        return st.last_output if st else None

    def reset_node(self, node_id: str) -> None:
        self._states.pop(node_id, None)

    def _spike_filter(
        self, val: float, accepted: Optional[float], spike_count: int
    ) -> tuple[float, int]:
        if accepted is None:
            return val, 0
        if abs(val - accepted) > self.cfg.spike_cm:
            spike_count += 1
            if spike_count >= 3:
                return val, 0
            return accepted, spike_count
        return val, 0

    def process(
        self,
        node_id: str,
        reading: ReadingInput,
        baseline: BaselineParams,
        pipe_diameter_cm: float = 8.0,
        ch1_is_upstream: bool = True,
        learning_active: bool = False,
    ) -> DetectionOutput:
        st = self.get_state(node_id)
        ts = reading.ts
        st.last_ts = ts

        h1 = reading.h1_cm
        h2 = reading.h2_cm
        q1 = reading.q1_lpm
        q2 = reading.q2_lpm
        us1 = reading.us1_status
        us2 = reading.us2_status
        fl1 = reading.flow1_status
        fl2 = reading.flow2_status

        if not ch1_is_upstream:
            h1, h2 = h2, h1
            q1, q2 = q2, q1
            us1, us2 = us2, us1
            fl1, fl2 = fl2, fl1

        # 1. Validate
        near_full = False
        if us1 == "BLIND_ZONE_NEAR_FULL":
            h1 = 0.95 * pipe_diameter_cm
            near_full = True
        if us2 == "BLIND_ZONE_NEAR_FULL":
            h2 = 0.95 * pipe_diameter_cm
            near_full = True

        bad_1 = (h1 is None) or (us1 not in ("OK", "BLIND_ZONE_NEAR_FULL"))
        bad_2 = (h2 is None) or (us2 not in ("OK", "BLIND_ZONE_NEAR_FULL"))

        if bad_1 or bad_2:
            if st.fault_start_ts is None:
                st.fault_start_ts = ts
            fault_dur = (ts - st.fault_start_ts).total_seconds()
            if fault_dur >= self.cfg.sensor_fault_s:
                out = DetectionOutput(
                    node_id=node_id,
                    ts=ts,
                    state="sensor_fault",
                    alert_kind="sensor_fault",
                    alert_level="warning",
                    h1_cm=h1,
                    h2_cm=h2,
                    explanation=f"Sensor fault for {int(fault_dur)} s (us1={us1}, us2={us2}).",
                    learning_active=learning_active,
                )
                st.last_output = out
                return out
            out = DetectionOutput(
                node_id=node_id,
                ts=ts,
                state=st.last_output.state if st.last_output else "normal",
                h1_cm=h1,
                h2_cm=h2,
                explanation=f"Transient sensor issue (us1={us1}, us2={us2}).",
                learning_active=learning_active,
            )
            st.last_output = out
            return out

        st.fault_start_ts = None

        # 2. Spike filter
        h1_filt, st.h1_spike_count = self._spike_filter(h1, st.h1_accepted, st.h1_spike_count)
        h2_filt, st.h2_spike_count = self._spike_filter(h2, st.h2_accepted, st.h2_spike_count)
        st.h1_accepted = h1_filt
        st.h2_accepted = h2_filt

        # 3. EMA smoothing
        alpha = self.cfg.ema_alpha
        if st.h1s is None:
            st.h1s = h1_filt
            st.h2s = h2_filt
        else:
            st.h1s = alpha * h1_filt + (1.0 - alpha) * st.h1s
            st.h2s = alpha * h2_filt + (1.0 - alpha) * st.h2s

        h1s = st.h1s
        h2s = st.h2s

        # Update 180s history
        st.history.append((ts, h1s, h2s))
        while st.history and (ts - st.history[0][0]).total_seconds() > 180.0:
            st.history.popleft()

        # 4. Residual & z
        r = h1s - (baseline.a * h2s + baseline.b)
        sigma = max(baseline.sigma, self.cfg.sigma_min_cm)
        z = r / sigma

        # 5. Constriction index
        constriction = _clamp(100.0 * r / self.cfg.constriction_full_scale_cm, 0.0, 100.0)

        # 6. Slopes over last 30s
        recent = [(t, v1, v2) for (t, v1, v2) in st.history if (ts - t).total_seconds() <= 30.0]
        h1_slope = _slope_cm_per_min([(t, v1) for (t, v1, _) in recent])
        h2_slope = _slope_cm_per_min([(t, v2) for (t, _, v2) in recent])

        # 7. ETA to overflow
        eta_s: Optional[float] = None
        if h1_slope > 0.3:
            raw_eta = ((self.cfg.h_crit_frac * pipe_diameter_cm - h1s) / h1_slope) * 60.0
            if 0.0 <= raw_eta <= 3600.0:
                eta_s = raw_eta

        # Flow cross-check
        flow_ratio: Optional[float] = None
        flow_note = ""
        if q1 is not None and q2 is not None and fl1 == "OK" and fl2 == "OK" and q1 >= 1.0:
            flow_ratio = q2 / q1
            if flow_ratio < 0.8:
                flow_note = f" Downstream flow is {flow_ratio:.2f}x upstream, supporting blockage."

        # 8. Classify
        if near_full:
            out = DetectionOutput(
                node_id=node_id,
                ts=ts,
                state="critical",
                alert_kind="blockage",
                alert_level="critical",
                h1_cm=h1,
                h2_cm=h2,
                h1s_cm=h1s,
                h2s_cm=h2s,
                residual_cm=r,
                z=z,
                constriction=constriction,
                h1_slope_cm_min=h1_slope,
                h2_slope_cm_min=h2_slope,
                eta_s=eta_s,
                flow_ratio=flow_ratio,
                explanation=f"Sensor in blind zone (near full pipe >= 95% of {pipe_diameter_cm} cm).{flow_note}",
                learning_active=learning_active,
            )
            st.last_output = out
            return out

        # Blockage ladder with persistence & hysteresis
        if not learning_active:
            if z >= self.cfg.z_watch:
                if st.watch_start_ts is None:
                    st.watch_start_ts = ts
            else:
                st.watch_start_ts = None

            if z >= self.cfg.z_warn or constriction >= self.cfg.c_warn:
                if st.warn_start_ts is None:
                    st.warn_start_ts = ts
            else:
                st.warn_start_ts = None

            if constriction >= self.cfg.c_crit:
                if st.crit_start_ts is None:
                    st.crit_start_ts = ts
            else:
                st.crit_start_ts = None

            watch_dur = (ts - st.watch_start_ts).total_seconds() if st.watch_start_ts else 0.0
            warn_dur = (ts - st.warn_start_ts).total_seconds() if st.warn_start_ts else 0.0
            crit_dur = (ts - st.crit_start_ts).total_seconds() if st.crit_start_ts else 0.0

            if crit_dur >= self.cfg.persist_s:
                st.blockage_level = "critical"
                st.clear_start_ts = None
            elif warn_dur >= self.cfg.persist_s:
                if st.blockage_level != "critical":
                    st.blockage_level = "warning"
                st.clear_start_ts = None
            elif watch_dur >= self.cfg.persist_s:
                if st.blockage_level not in ("warning", "critical"):
                    st.blockage_level = "watch"
                st.clear_start_ts = None

            # Hysteresis de-escalation
            if st.blockage_level is not None:
                if z < self.cfg.z_clear:
                    if st.clear_start_ts is None:
                        st.clear_start_ts = ts
                    elif (ts - st.clear_start_ts).total_seconds() >= self.cfg.clear_hold_s:
                        st.blockage_level = None
                        st.clear_start_ts = None
                else:
                    st.clear_start_ts = None

        if st.blockage_level is not None:
            dur = int(
                (ts - (st.crit_start_ts or st.warn_start_ts or st.watch_start_ts or ts)).total_seconds()
            )
            explanation = (
                f"Upstream is {r:.1f} cm above the level expected from downstream (z={z:.1f}) "
                f"for {dur} s while both are not rising together: likely blockage between the sensors.{flow_note}"
            )
            out = DetectionOutput(
                node_id=node_id,
                ts=ts,
                state=st.blockage_level,
                alert_kind="blockage",
                alert_level=st.blockage_level,
                h1_cm=h1,
                h2_cm=h2,
                h1s_cm=h1s,
                h2s_cm=h2s,
                residual_cm=r,
                z=z,
                constriction=constriction,
                h1_slope_cm_min=h1_slope,
                h2_slope_cm_min=h2_slope,
                eta_s=eta_s,
                flow_ratio=flow_ratio,
                explanation=explanation,
                learning_active=learning_active,
            )
            st.last_output = out
            return out

        # Rapid rise
        if (
            not learning_active
            and h1_slope >= self.cfg.rapid_rise_cm_per_min
            and h1s >= self.cfg.rapid_rise_min_fill_frac * pipe_diameter_cm
        ):
            out = DetectionOutput(
                node_id=node_id,
                ts=ts,
                state="warning",
                alert_kind="rapid_rise",
                alert_level="warning",
                h1_cm=h1,
                h2_cm=h2,
                h1s_cm=h1s,
                h2s_cm=h2s,
                residual_cm=r,
                z=z,
                constriction=constriction,
                h1_slope_cm_min=h1_slope,
                h2_slope_cm_min=h2_slope,
                eta_s=eta_s,
                flow_ratio=flow_ratio,
                explanation=f"Rapid rise ({h1_slope:.1f} cm/min) above 50% pipe fill: capacity-driven overflow risk.",
                learning_active=learning_active,
            )
            st.last_output = out
            return out

        # Rain surge (informational, no alert)
        if h1_slope >= 0.6 and h2_slope >= 0.6 and z < self.cfg.z_watch:
            out = DetectionOutput(
                node_id=node_id,
                ts=ts,
                state="rain_surge",
                h1_cm=h1,
                h2_cm=h2,
                h1s_cm=h1s,
                h2s_cm=h2s,
                residual_cm=r,
                z=z,
                constriction=constriction,
                h1_slope_cm_min=h1_slope,
                h2_slope_cm_min=h2_slope,
                eta_s=eta_s,
                flow_ratio=flow_ratio,
                explanation="Rain-driven rise, no blockage signature.",
                learning_active=learning_active,
            )
            st.last_output = out
            return out

        # Normal
        out = DetectionOutput(
            node_id=node_id,
            ts=ts,
            state="normal",
            h1_cm=h1,
            h2_cm=h2,
            h1s_cm=h1s,
            h2s_cm=h2s,
            residual_cm=r,
            z=z,
            constriction=constriction,
            h1_slope_cm_min=h1_slope,
            h2_slope_cm_min=h2_slope,
            eta_s=eta_s,
            flow_ratio=flow_ratio,
            explanation=f"Normal flow: upstream and downstream agree (z={z:.1f}).",
            learning_active=learning_active,
        )
        st.last_output = out
        return out
