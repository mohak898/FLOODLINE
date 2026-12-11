import argparse
import json
import math
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()


def map_esp32_payload(raw: dict, device_id: str) -> dict:
    us = raw.get("ultrasonic", {})
    ch1 = us.get("ch1", {})
    ch2 = us.get("ch2", {})
    flow = raw.get("flow_sensor_method", {})
    esp = raw.get("esp32", {})
    return {
        "v": 2,
        "device_id": device_id,
        "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "h1_cm": ch1.get("water_height_cm"),
        "h2_cm": ch2.get("water_height_cm"),
        "us1_status": ch1.get("status", "OK"),
        "us2_status": ch2.get("status", "OK"),
        "q1_lpm": flow.get("flow1_lpm"),
        "q2_lpm": flow.get("flow2_lpm"),
        "flow1_status": flow.get("flow1_status", "OK"),
        "flow2_status": flow.get("flow2_status", "OK"),
        "rssi_dbm": esp.get("rssi_dbm"),
        "uptime_s": esp.get("uptime_s"),
        "raw": raw,
    }


def mock_esp32_raw(t: float, rng: random.Random) -> dict:
    base = 1.4 + 0.3 * math.sin(t / 20.0)
    h1 = round(base + rng.gauss(0, 0.05), 2)
    h2 = round(base + rng.gauss(0, 0.05), 2)
    return {
        "ultrasonic": {
            "ch1": {"water_height_cm": h1, "status": "OK"},
            "ch2": {"water_height_cm": h2, "status": "OK"},
        },
        "flow_sensor_method": {
            "flow1_lpm": round(4.5 + rng.gauss(0, 0.2), 2),
            "flow2_lpm": round(4.4 + rng.gauss(0, 0.2), 2),
            "flow1_status": "OK",
            "flow2_status": "OK",
        },
        "esp32": {"rssi_dbm": -62, "uptime_s": int(t)},
    }


def main():
    parser = argparse.ArgumentParser(description="FLOODLINE ESP32 Gateway")
    parser.add_argument("--mock", action="store_true", help="Send synthetic sensor stream")
    parser.add_argument("--record", type=str, default=None, help="Record raw payloads to JSONL")
    parser.add_argument("--replay", type=str, default=None, help="Replay payloads from JSONL")
    parser.add_argument("--speed", type=float, default=1.0, help="Replay speed multiplier")
    parser.add_argument("--device-id", type=str, default=os.getenv("DEVICE_ID", "FLOODLINE-001"))
    args = parser.parse_args()

    esp32_url = os.getenv("ESP32_URL", "http://floodline.local/data")
    backend_url = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
    api_key = os.getenv("INGEST_API_KEY", "change-me-ingest-key")

    rng = random.Random(42)
    backoff = 1.0
    t = 0.0

    replay_lines = []
    if args.replay:
        replay_lines = Path(args.replay).read_text(encoding="utf-8").splitlines()

    replay_idx = 0
    with httpx.Client(timeout=2.0) as client:
        while True:
            try:
                if args.replay:
                    if replay_idx >= len(replay_lines):
                        break
                    raw = json.loads(replay_lines[replay_idx])
                    replay_idx += 1
                elif args.mock:
                    raw = mock_esp32_raw(t, rng)
                else:
                    r = client.get(esp32_url)
                    r.raise_for_status()
                    raw = r.json()

                if args.record:
                    with open(args.record, "a", encoding="utf-8") as f:
                        f.write(json.dumps(raw) + "\n")

                payload = map_esp32_payload(raw, args.device_id)
                resp = client.post(
                    f"{backend_url}/api/ingest",
                    headers={"X-API-Key": api_key},
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                print(
                    f"ok h1={payload['h1_cm']} h2={payload['h2_cm']} state={data.get('state')}",
                    flush=True,
                )
                backoff = 1.0
            except Exception as exc:
                print(f"fail err={exc}", flush=True)
                time.sleep(backoff)
                backoff = min(5.0, backoff * 1.5)
                continue

            t += 1.0
            time.sleep(1.0 / max(0.1, args.speed) if args.replay else 1.0)


if __name__ == "__main__":
    main()
