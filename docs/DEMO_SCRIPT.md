# FLOODLINE 3-Minute Demo Script

1. **Normal flow:** Open Command Center (`/`). All nodes are green (`normal`); upstream (`h1`) and downstream (`h2`) agree.
2. **Rain surge (no false alert):** On `/admin`, trigger `rain_surge`. Both `h1` and `h2` rise together. State becomes `rain_surge` ("Rain-driven rise, no blockage signature") with zero blockage alerts.
3. **Blockage & alert:** Trigger `blockage` (or restrict the real node). Residual opens, `z` crosses `Z_WARN`, an alert fires, Telegram notifies (if configured), and the map draws a red core + orange impact zone with affected neighbourhoods and ETA.
4. **Work order & clear:** Create/open a work order on `/workorders`, click **Mark Cleared**, and trigger `clear` (or clear the physical restriction).
5. **Hydraulic verification:** Within the verification window, `z` stays below `Z_CLEAR`, the order flips to `verified` (`hydraulic`), and the alert resolves. Zoom out to city view and trigger `cloudburst` to show multi-node patches and clean-first ranking.
