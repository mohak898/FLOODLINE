import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    port = free_port()
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "smoke.db"
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
        env["ADMIN_TOKEN"] = "smoke-admin"
        env["INGEST_API_KEY"] = "smoke-ingest"
        env["SIMULATOR_ENABLED"] = "true"

        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
            cwd=str(ROOT / "backend"),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        base = f"http://127.0.0.1:{port}"
        try:
            with httpx.Client(timeout=3.0) as client:
                for _ in range(30):
                    try:
                        if client.get(f"{base}/api/health").status_code == 200:
                            break
                    except Exception:
                        pass
                    time.sleep(0.5)
                else:
                    print("FAIL: backend did not become healthy")
                    return 1

                r = client.post(
                    f"{base}/api/demo/scenario",
                    headers={"X-Admin-Token": "smoke-admin"},
                    json={"scenario": "blockage", "node_id": "SIM-SILK"},
                )
                r.raise_for_status()

                alert_seen = False
                for _ in range(45):
                    alerts = client.get(f"{base}/api/alerts?status=active").json()
                    if any(a["node_id"] == "SIM-SILK" for a in alerts):
                        alert_seen = True
                        break
                    time.sleep(1.0)
                if not alert_seen:
                    print("FAIL: blockage alert did not appear")
                    return 1

                client.post(
                    f"{base}/api/demo/scenario",
                    headers={"X-Admin-Token": "smoke-admin"},
                    json={"scenario": "clear"},
                ).raise_for_status()

                resolved = False
                for _ in range(60):
                    alerts = client.get(f"{base}/api/alerts?status=active").json()
                    if not any(a["node_id"] == "SIM-SILK" for a in alerts):
                        resolved = True
                        break
                    time.sleep(1.0)
                if not resolved:
                    print("FAIL: blockage alert did not resolve after clear")
                    return 1

                print("E2E SMOKE PASSED")
                return 0
        finally:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    sys.exit(main())
