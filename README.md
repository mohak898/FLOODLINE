# FLOODLINE (PS10 'The Floodline' - METANOIA 2026)

Early drain-blockage detection and city-wide flood risk monitoring for Bengaluru.

## Quick Start

1. Copy `.env.example` to `.env` and set `INGEST_API_KEY` and `ADMIN_TOKEN`.
2. Start backend and frontend:
   - Windows (PowerShell): `.\scripts\dev.ps1`
   - Linux/macOS: `./scripts/dev.sh`
3. Open `http://localhost:5173` in your browser.

## Verification

- Windows (PowerShell): `.\scripts\verify_all.ps1`
- Linux/macOS: `./scripts/verify_all.sh`

## Known Limitations

- Flood patches are indicative heuristics, not an inundation forecast.
- Baseline learning requires normal flow without active blockages.
- Channel 1 is assumed upstream of Channel 2 (configurable per node).
- A leak between the two sensors can resemble a blockage signature.
- Simulated nodes, readings, drains, reports, and photos are explicitly labelled `SIMULATED`.
