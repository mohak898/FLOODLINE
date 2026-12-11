import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db import SessionLocal, init_db, prune_old_readings
from app.routers import alerts, demo, ingest, map as map_router, nodes, public, reports, risk, workorders
from app.seed import seed_all
from app.services.simulator import simulator_loop

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("floodline")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    prune_old_readings(7)
    with SessionLocal() as db:
        seed_all(db)
    if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_CHAT_ID:
        logger.info("Telegram notifications disabled (TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID blank).")
    if not settings.GEMINI_API_KEY:
        logger.info("Gemini AI photo check disabled (GEMINI_API_KEY blank).")
    sim_task = None
    if settings.SIMULATOR_ENABLED:
        sim_task = asyncio.create_task(simulator_loop())
    yield
    if sim_task:
        sim_task.cancel()


app = FastAPI(
    title="FLOODLINE API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest.router)
app.include_router(nodes.router)
app.include_router(alerts.router)
app.include_router(demo.router)
app.include_router(map_router.router)
app.include_router(workorders.router)
app.include_router(risk.router)
app.include_router(reports.router)
app.include_router(public.router)

uploads_dir = Path(__file__).resolve().parent.parent / "uploads"
uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")


@app.get("/api/health")
def get_health():
    return {
        "status": "ok",
        "version": "0.1.0",
        "db": "ok",
        "simulator": "enabled" if settings.SIMULATOR_ENABLED else "disabled",
        "telegram": "enabled" if (settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID) else "disabled",
        "weather_status": "unknown",
        "time": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    tick = 0
    try:
        while True:
            tick += 1
            await websocket.send_json(
                {
                    "type": "tick",
                    "tick": tick,
                    "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                }
            )
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.debug("WebSocket closed: %s", exc)
