# 06 — Frontend Expectations, Portability & Acceptance Criteria

## 6.1 Frontend Expectations (Computer 2 / `frontend` Branch)
- **Map View:** Render an interactive Leaflet.js map with OpenStreetMap tiles displaying pilot/ward zones color-coded by heat risk/temperature.
- **Cause & Zone Inspection:** Display zone metrics, `cause_breakdown` percentages, `schools_hospitals` count, and `recommended_actions` when a zone is selected.
- **Cooling Simulator Controls:** Provide sliders/inputs for **+Tree Cover (`tree_pct`)**, **Cool Roofs (`cool_roof_pct`)**, and **Shade Structures (`shade_pct`)** connected to `/simulate` (or `/compare`).
- **Before vs. After Display:** Clearly present baseline/current temperature, simulated temperature, temperature drop (`-°C`), updated hotspot score, and estimated electricity savings (`%`).

## 6.2 Integration & Sync Acceptance Criteria
1. **Unit & API Tests:** Backend test suite runs cleanly in `.venv` without unhandled import or runtime failures.
2. **API Contract Check:** `GET /health`, `GET /zones`, and `POST /simulate` return HTTP `200` with expected keys; unknown `zone_id` returns `404`.
3. **`sync-check` Integration:** Merging `origin/backend` and `origin/frontend` into `sync-check` succeeds without unresolved conflicts, and running the backend + frontend together produces no console or CORS errors.
4. **Promotion & Branch Sync:** Verified `sync-check` changes are merged into `main` and pushed to `origin/main`, then synced back into `backend` and `frontend`.
