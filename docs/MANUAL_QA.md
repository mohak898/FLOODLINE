# FLOODLINE Manual QA Checklist

- [ ] `.\scripts\dev.ps1` starts backend (8000) and frontend (5173) with zero manual wiring.
- [ ] Command Center (`/`) loads CARTO dark tiles, node markers, and layer toggles with zero console errors.
- [ ] Node Detail (`/node/SIM-SILK`) renders live Recharts for `h1`/`h2` and `z`-score.
- [ ] Admin (`/admin`) accepts `ADMIN_TOKEN` and triggers `rain_surge`, `blockage`, `cloudburst`, `clear`, `reset`.
- [ ] Work Orders (`/workorders`) supports Mark Cleared and transitions to `verified` after `clear`.
- [ ] Reports (`/reports`) submits a report and supports Reopen.
- [ ] Public (`/public`) displays transparency stats without admin controls.
