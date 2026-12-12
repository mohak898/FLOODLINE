# FLOODLINE (PS10 'The Floodline' — METANOIA 2026)

Early drain-blockage detection, hydraulic cleaning verification, and city-wide flood risk monitoring for Bengaluru.

---

## 1. How It Works

A low-cost sensor node (ESP32, two ultrasonic level sensors, two flow sensors) sits on a drain pipe:
- **Channel 1 (`h1_cm`, `q1_lpm`)** is upstream.
- **Channel 2 (`h2_cm`, `q2_lpm`)** is downstream.

Rain raises both levels together. A blockage between the sensors backs water up on the upstream side and starves the downstream side. FLOODLINE learns each node's normal upstream/downstream relationship (`h1 = a * h2 + b`), computes the residual `r` and z-score `z`, flags deviations that rain cannot explain, estimates time-to-overflow, alerts authorities (dashboard + Telegram), draws indicative flood patches on a city map, issues work orders, and **verifies cleaning by checking that the node's hydraulic signature returns to baseline**.

---

## 2. Tech Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, SQLAlchemy 2.x (sync) on SQLite (WAL mode), Pydantic v2, httpx, numpy, pytest, ruff.
- **Frontend:** Vite + React 18 (JavaScript), React Router, Tailwind CSS, Leaflet + react-leaflet (OpenStreetMap tiles), Recharts, Lucide React, Vitest.
- **Gateway:** Python (`httpx`, `python-dotenv`) polling ESP32 `GET /data` at 1 Hz.

---

## 3. Repository Structure

```
FLOODLINE/
├── .env.example              # Root environment template
├── .gitignore
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── uploads/              # Uploaded citizen & work-order photos
│   ├── app/
│   │   ├── main.py           # FastAPI app, lifespan, CORS, static /uploads
│   │   ├── config.py         # Pydantic-settings configuration
│   │   ├── db.py             # SQLite WAL engine & session management
│   │   ├── models.py         # SQLAlchemy 2.x models
│   │   ├── schemas.py        # Pydantic v2 request/response schemas
│   │   ├── security.py       # X-API-Key & X-Admin-Token dependencies
│   │   ├── seed.py           # Idempotent Bengaluru seed (12 sim nodes, 40 drains, 20 areas)
│   │   ├── engine/
│   │   │   ├── clock.py      # Injectable clock for deterministic tests
│   │   │   ├── detector.py   # Pure-Python residual/z-score/ETA/hysteresis engine
│   │   │   ├── baseline.py   # OLS / offset baseline learning
│   │   │   ├── geo.py        # Metres-to-degrees, polygons, point-in-polygon, plane fit
│   │   │   ├── impact.py     # GeoJSON flood patch & affected-area generator
│   │   │   └── risk.py       # Heuristic drain risk ranking
│   │   ├── services/
│   │   │   ├── simulator.py  # 1 Hz deterministic city simulator & scenarios
│   │   │   ├── elevation.py  # Open-Meteo 5x5 elevation grid + SQLite cache
│   │   │   ├── weather.py    # Open-Meteo 24h precipitation forecast + 15m cache
│   │   │   ├── telegram.py   # Plain-text Telegram Bot API sender
│   │   │   ├── notifier.py   # Alert fan-out with 60s per-node cooldown
│   │   │   └── verification.py # Background hydraulic verification task
│   │   └── routers/
│   │       ├── ingest.py     # POST /api/ingest
│   │       ├── nodes.py      # GET /api/nodes, readings, baseline learn/reset
│   │       ├── alerts.py     # GET /api/alerts, POST /api/alerts/{id}/ack
│   │       ├── map.py        # GET /api/map/state
│   │       ├── workorders.py # Work orders CRUD, photo upload, mark-cleared
│   │       ├── risk.py       # GET /api/drains/risk
│   │       ├── reports.py    # Citizen reports CRUD + reopen
│   │       ├── public.py     # GET /api/public/stats
│   │       └── demo.py       # Scenario triggers & Telegram test
│   └── tests/                # Pytest suite (detector T1-T11, ingest, geo, sim, etc.)
├── frontend/
│   ├── package.json
│   ├── vite.config.js        # Proxies /api, /ws, /uploads to localhost:8000
│   └── src/
│       ├── App.jsx
│       ├── main.jsx
│       ├── lib/              # Pure helpers & vitest unit tests
│       ├── components/       # StatusPill, SimBadge
│       └── pages/            # CommandCenter, NodeDetail, WorkOrders, Reports, Public, Admin
├── gateway/
│   ├── esp32_gateway.py      # ESP32 poller + --mock / --record / --replay
│   └── requirements.txt
├── scripts/
│   ├── dev.ps1 / dev.sh      # Start backend (8000) + frontend (5173)
│   ├── verify_all.ps1 / .sh  # Run pytest, vite build, vitest
│   └── e2e_smoke.py          # End-to-end backend smoke test
└── docs/
    ├── ASSUMPTIONS.md
    ├── DEBUG_LOG.md
    ├── DEMO_SCRIPT.md
    └── MANUAL_QA.md
```

---

## 4. Local Setup

### Prerequisites
- **Python 3.11+**
- **Node.js 20+** and **npm**

### 1. Clone & Configure `.env`
```powershell
copy .env.example .env
```
Edit `.env` and set at minimum:
- `INGEST_API_KEY`: shared secret for the ESP32 gateway (`X-API-Key`).
- `ADMIN_TOKEN`: shared secret for `/admin`, work orders, and baseline controls (`X-Admin-Token`).
- `REAL_NODE_LAT`, `REAL_NODE_LNG`: coordinates where your physical node should appear on the map.
- *(Optional)* `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`: leave blank to disable Telegram.
- *(Optional)* `GEMINI_API_KEY`: leave blank to disable AI photo check.

### 2. Install Dependencies
```powershell
# Backend
python -m pip install -r backend\requirements.txt

# Frontend
cd frontend
npm install
cd ..

# Gateway (if running ESP32 gateway)
python -m pip install -r gateway\requirements.txt
```

---

## 5. Running the App

### Windows (PowerShell)
```powershell
.\scripts\dev.ps1
```

### Linux / macOS
```bash
./scripts/dev.sh
```

Open:
- **Frontend:** http://localhost:5173
- **Backend API Docs (OpenAPI):** http://localhost:8000/docs

Vite automatically proxies `/api`, `/ws`, and `/uploads` to port `8000`.

---

## 6. ESP32 Hardware Gateway

The gateway (`gateway/esp32_gateway.py`) polls the ESP32's `GET /data` endpoint every 1 second and posts to `POST /api/ingest`.

### Expected ESP32 `GET /data` JSON Format
```json
{
  "ultrasonic": {
    "ch1": { "water_height_cm": 1.45, "status": "OK" },
    "ch2": { "water_height_cm": 1.42, "status": "OK" }
  },
  "flow_sensor_method": {
    "flow1_lpm": 4.5,
    "flow2_lpm": 4.4,
    "flow1_status": "OK",
    "flow2_status": "OK"
  },
  "esp32": { "rssi_dbm": -62, "uptime_s": 120 }
}
```

### Running with Real Hardware
Create `gateway/.env`:
```env
ESP32_URL=http://<ESP32_IP>/data
BACKEND_URL=http://localhost:8000
INGEST_API_KEY=<same as root .env INGEST_API_KEY>
DEVICE_ID=FLOODLINE-001
```
Then run:
```powershell
python gateway\esp32_gateway.py
```

### Running Without Hardware (Mock / Record / Replay)
```powershell
# Synthetic normal-flow stream to FLOODLINE-001
python gateway\esp32_gateway.py --mock

# Record live stream to JSONL
python gateway\esp32_gateway.py --record capture.jsonl

# Replay a recorded stream at 2x speed
python gateway\esp32_gateway.py --replay capture.jsonl --speed 2.0
```

---

## 7. Testing & Verification

Run all backend tests, frontend production build, and frontend unit tests:
```powershell
.\scripts\verify_all.ps1
```
*(Linux/macOS: `./scripts/verify_all.sh`)*

Run the end-to-end backend smoke test (starts a temporary server, triggers `blockage`, verifies alert creation, triggers `clear`, verifies resolution):
```powershell
python scripts\e2e_smoke.py
```

---

## 8. Demo Walkthrough

See [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for the 3-minute live demo flow (`normal` -> `rain_surge` -> `blockage` -> `work order` -> `clear` -> `verified`).

---

## 9. Known Limitations

- Flood patches and drain risk scores are indicative heuristics, not trained or hydrodynamic inundation forecasts.
- Baseline learning requires normal flow without active blockages.
- Channel 1 is assumed upstream of Channel 2 (configurable per node via `ch1_is_upstream`).
- A leak between the two sensors can resemble a blockage signature.
- Simulated nodes, readings, drains, reports, and work orders are explicitly labelled `SIMULATED`.
