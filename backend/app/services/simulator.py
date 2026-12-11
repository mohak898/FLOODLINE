import asyncio
import logging
import random
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import Node
from app.routers.ingest import process_reading
from app.schemas import IngestPayload

logger = logging.getLogger("floodline.simulator")


class Simulator:
    def __init__(self, seed: int = settings.SIM_SEED):
        self.rng = random.Random(seed)
        self.rain_R: float = 0.0
        self.scenario: str = "calm"
        self._scenario_t: float = 0.0
        self.targets_B: dict[str, float] = {}
        self.current_b: dict[str, float] = {}
        self._rain_offsets: dict[str, float] = {}
        self._cloudburst_nodes: list[str] = []

    def _ensure_node(self, node_id: str) -> None:
        if node_id not in self.targets_B:
            self.targets_B[node_id] = 0.0
            self.current_b[node_id] = 0.0
            self._rain_offsets[node_id] = self.rng.uniform(-0.05, 0.05)

    def set_scenario(self, scenario: str, node_id: Optional[str], sim_node_ids: list[str]) -> dict:
        for nid in sim_node_ids:
            self._ensure_node(nid)

        self.scenario = scenario
        self._scenario_t = 0.0

        if scenario == "rain_surge":
            for nid in sim_node_ids:
                self.targets_B[nid] = 0.0
        elif scenario == "blockage":
            target = node_id if (node_id and node_id in sim_node_ids) else (sim_node_ids[0] if sim_node_ids else None)
            if target:
                self.targets_B[target] = 2.8
        elif scenario == "cloudburst":
            chosen = sim_node_ids[:4]
            self._cloudburst_nodes = chosen
        elif scenario == "clear":
            for nid in sim_node_ids:
                self.targets_B[nid] = 0.0
            self.rain_R = 0.1
        elif scenario == "reset":
            for nid in sim_node_ids:
                self.targets_B[nid] = 0.0
                self.current_b[nid] = 0.0
            self.rain_R = 0.0

        return self.status()

    def status(self) -> dict:
        return {
            "scenario": self.scenario,
            "rain_R": round(self.rain_R, 3),
            "targets_B": dict(self.targets_B),
            "current_b": {k: round(v, 3) for k, v in self.current_b.items()},
        }

    def step(self, db: Session, now: datetime, dt_s: float = 1.0) -> list[dict]:
        sim_nodes = db.query(Node).filter(Node.is_simulated.is_(True)).all()
        for n in sim_nodes:
            self._ensure_node(n.id)

        self._scenario_t += dt_s

        if self.scenario == "rain_surge":
            t = self._scenario_t
            if t <= 30.0:
                self.rain_R = 0.8 * (t / 30.0)
            elif t <= 90.0:
                self.rain_R = 0.8
            elif t <= 120.0:
                self.rain_R = 0.8 - 0.7 * ((t - 90.0) / 30.0)
            else:
                self.rain_R = 0.1
        elif self.scenario == "cloudburst":
            self.rain_R = min(1.0, self._scenario_t / 40.0)
            for idx, nid in enumerate(self._cloudburst_nodes):
                if self._scenario_t >= idx * 10.0:
                    self.targets_B[nid] = 2.6 + 0.1 * idx

        results = []
        for n in sim_nodes:
            target_b = self.targets_B.get(n.id, 0.0)
            cur_b = self.current_b.get(n.id, 0.0)
            step_b = 0.12 * dt_s
            if cur_b < target_b:
                cur_b = min(target_b, cur_b + step_b)
            elif cur_b > target_b:
                cur_b = max(target_b, cur_b - step_b)
            self.current_b[n.id] = cur_b

            r_eff = max(0.0, min(1.0, self.rain_R + self._rain_offsets.get(n.id, 0.0)))
            h2 = 0.8 + 3.2 * r_eff - 0.3 * cur_b + self.rng.gauss(0, 0.08)
            h1 = h2 + 0.15 + 1.0 * cur_b + self.rng.gauss(0, 0.08)
            q1 = 3.0 + 17.0 * r_eff
            q2 = q1 * (1.0 - 0.45 * cur_b / 3.0)

            payload = IngestPayload(
                v=2,
                device_id=n.id,
                ts=now,
                h1_cm=round(max(0.0, h1), 3),
                h2_cm=round(max(0.0, h2), 3),
                q1_lpm=round(max(0.0, q1), 2),
                q2_lpm=round(max(0.0, q2), 2),
                us1_status="OK",
                us2_status="OK",
                flow1_status="OK",
                flow2_status="OK",
            )
            out = process_reading(db, n, payload, now)
            results.append({"node_id": n.id, "state": out.state, "z": out.z, "alert_level": out.alert_level})
        return results


simulator = Simulator()


async def simulator_loop():
    logger.info("Simulator loop started (SIM_NODE_COUNT=%d).", settings.SIM_NODE_COUNT)
    while True:
        try:
            with SessionLocal() as db:
                simulator.step(db, datetime.now(timezone.utc), dt_s=1.0)
        except Exception as exc:
            logger.exception("Simulator step failed: %s", exc)
        await asyncio.sleep(1.0)
