# Project Requirements: Urban Heat Intelligence & Cooling Solutions

## 1. Overview & Scope

The **Urban Heat Intelligence & Cooling Solutions** system identifies urban heat hotspots, explains their physical and land-use drivers, and models the impact of targeted cooling interventions across neighborhoods or pilot zones.

- **In Scope (Phase 1):** Zone heat risk visualization, weather and urban feature ingestion, `0–100` hotspot scoring and driver attribution, interactive what-if cooling simulation with diminishing returns, before-vs.-after impact comparisons, offline/fallback baseline data, and automated backend testing.
- **Planned Extensions (Phase 2):** Satellite land-surface temperature and vegetation indices (Landsat 8/9, Sentinel-2 via Google Earth Engine / USGS EarthExplorer) and local ground-station environmental cross-checking (OpenAQ).

---

## 2. Free APIs & Open Data Sources

| Purpose | API / Data Source | Data Provided | Access, Limits & Fallback |
| :--- | :--- | :--- | :--- |
| **Live & Forecast Weather** | [Open-Meteo API](https://open-meteo.com/) | Real-time air temperature (`temperature_c`), relative humidity (`relative_humidity_pct`), solar radiation (`shortwave_radiation_wm2`), and wind speed (`wind_speed_kmh`) queried by coordinates. | Free, no API key required for non-commercial use. Must fall back gracefully to `pilot_zone.json` or cached values on timeout/rate-limit/network errors. |
| **Buildings, Roads & Parks** | [OpenStreetMap (Overpass API / Turbo)](https://overpass-turbo.eu/) | Building footprints/counts (`buildings`), road networks (`roads`), green spaces (`green_spaces`: parks, grass, wooded areas), and sensitive sites (`schools_hospitals`). | Free, open-source, no API key required. Must handle query timeouts, rate limits, and incomplete OSM tags without crashing ingestion. |
| **Interactive Base Map** | [Leaflet.js](https://leafletjs.com/) + OpenStreetMap Tiles | Zoomable web map for color-coded heat zones, clickable cause-breakdown details, and intervention previews. | Free and open-source. Must respect OSM tile usage guidelines and display clean states if tiles fail to load. |
| **Phase 2: Satellite Heat & Greenery** | [Google Earth Engine](https://earthengine.google.com/) / [USGS EarthExplorer](https://earthexplorer.usgs.gov/) | Landsat 8/9 thermal bands (land surface temperature) and Sentinel-2 imagery (NDVI vegetation index). | Optional future expansion; free for students, researchers, and prototypes. |
| **Phase 2: Ground Sensor Context** | [OpenAQ API](https://openaq.org/) | Local ground-station environmental readings to cross-check neighborhood conditions. | Optional future expansion; free with a free API key. |

---

## 3. Software & Tech Stack

### Backend & Data Processing
- **Language & Runtime:** Python `3.10+` (`3.14.5` in the primary development environment) inside an isolated virtual environment (`.venv`) using relative `pathlib.Path` resolution and UTF-8 with BOM tolerance (`encoding="utf-8-sig"`).
- **Web Framework & Server:** **FastAPI** + **Uvicorn** exposing REST endpoints with **Pydantic** request/response validation and `CORSMiddleware` configured for local and hosted frontend origins.
- **Data Ingestion & Tabular Processing:** **Pandas** and **Requests** in `fetch_data.py` for external API retrieval, schema normalization, missing-value handling, and tabular inspection.
- **Scoring & Simulation Engine:** Python Standard Library (`json`, `pathlib`, `math`, `unittest`) in `scoring.py` for hotspot scoring (`0–100`), Urban Heat Island (UHI) temperature uplift (`+°C`), driver shares, diminishing-returns cooling simulation, and multi-scenario comparisons.
- **Testing:** `unittest` (`test_backend.py`) alongside `httpx` and `pytest` for unit, simulation, and API contract/endpoint verification.
- **Baseline & Fallback Data:** `backend/data/pilot_zone.json` committed to the repository to guarantee offline execution, deterministic test fixtures, and resilient API fallback.

### Frontend (Web Dashboard)
- **Core Stack:** Semantic HTML5, CSS3, and modular vanilla JavaScript served locally (e.g., via VS Code **Live Server** or a static HTTP server) communicating with the backend API (defaulting to `http://127.0.0.1:8000`).
- **Interactive Mapping:** **Leaflet.js** + OpenStreetMap raster tiles rendering color-coded heat zones, zone selection/click handlers, and intervention preview layers.
- **Simulator & Comparison UI:** Controls for **+Tree Cover** (`tree_pct`), **Cool Roofs** (`cool_roof_pct`), and **Shade Structures** (`shade_pct`), cause-breakdown cards/panels, and **Before vs. After** temperature, hotspot score, and electricity-savings views.

---

## 4. Functional Requirements

### FR-1: Heat Map Visualization
- Render a zoomable Leaflet map with OpenStreetMap tiles displaying pilot/neighborhood zones color-coded by heat risk or temperature.
- Allow users to select or click a zone on the map (or in a zone list) to inspect its baseline metrics, hotspot score, cause breakdown, and simulation results.
- Keep map markers/polygons, cause cards, and simulator outputs synchronized for the active zone.

### FR-2: Weather & Urban Feature Integration
- Support and normalize baseline weather metrics:
  - `temperature_c` (air temperature in `°C`)
  - `relative_humidity_pct` (relative humidity in `%`)
  - `shortwave_radiation_wm2` (solar radiation in `W/m²`)
  - `wind_speed_kmh` (wind speed in `km/h`)
- Support and normalize urban feature metrics:
  - `buildings` (building footprint/count indicators)
  - `roads` (road network density/length/count indicators)
  - `green_spaces` (parks, grass, wooded/vegetated area indicators)
  - `schools_hospitals` (sensitive facility counts/locations)
- Load data from `backend/data/pilot_zone.json` and/or live queries via `fetch_data.py` (Open-Meteo + Overpass), falling back cleanly to `pilot_zone.json` when live endpoints are unreachable or return partial data.

### FR-3: Hotspot Cause Breakdown
- Compute a deterministic `0–100` hotspot score for each zone based on weather and urban heat drivers.
- Calculate and expose the UHI temperature uplift (`+°C`) above baseline/ambient reference conditions.
- Break down percentage shares of primary heat drivers (e.g., impervious surfaces/buildings/roads, low vegetation/green space, solar/weather exposure) summing cleanly to `100%` (within floating-point rounding tolerance).
- Report sensitive facility counts (`schools_hospitals`) and generate actionable, context-aware cooling recommendations tied to the zone's top drivers and features.

### FR-4: Interactive "What-If" Cooling Simulator
- Provide interactive controls/inputs for three intervention levers:
  - **Tree Planting (`tree_pct`)**
  - **Cool Roofs (`cool_roof_pct`)**
  - **Shade Structures (`shade_pct`)**
- Enforce clear parameter bounds (e.g., `0–100%` or physically valid intervention caps) and validate inputs on both client and backend via Pydantic.
- Support instant recalculation as sliders move or when simulation requests are submitted.

### FR-5: Before & After Impact View & Diminishing Returns
- Model cooling interventions with **diminishing returns** so incremental gains taper realistically as intervention coverage increases (and account for interaction/saturation effects rather than unbounded linear cooling).
- Return and display side-by-side or delta **Before vs. After** metrics:
  - Baseline temperature (`°C`) vs. simulated temperature (`°C`)
  - Net temperature drop (`-°C`)
  - Baseline hotspot score (`0–100`) vs. updated hotspot score (`0–100`)
  - Estimated electricity savings (`%`)
- Support comparing multiple intervention scenarios/packages via `POST /compare`.

### FR-6: Backend REST API Contract
Implement and document the following FastAPI endpoints with proper HTTP status codes (`200`, `400`/`422`, `404`, `500`) and Pydantic schemas:
- `GET /health` — Service health and readiness check.
- `GET /zones` — List all available pilot/neighborhood zones with summary heat/feature data.
- `GET /zones/{zone_id}` — Retrieve detailed attributes, baseline weather/features, hotspot score, UHI uplift (`+°C`), driver shares, `schools_hospitals` count, and recommended actions for a specific zone (`404` if not found).
- `POST /simulate` — Run a what-if simulation for a zone/baseline with `tree_pct`, `cool_roof_pct`, and `shade_pct`, returning before/after temperatures, `-°C` drop, updated hotspot score, and electricity savings (`%`).
- `GET /simulate` — Query-parameter simulation endpoint supporting scenario/simulation lookup or quick parameter evaluation.
- `POST /compare` — Compare multiple intervention scenarios/configurations for a zone and return ranked or structured side-by-side outcomes.

---

## 5. Data & Edge-Case Requirements

- **Encoding & Paths:** All file reads/writes must use `pathlib.Path` relative to project/module roots (no hardcoded machine-specific paths) and handle `utf-8-sig` without failing on BOM characters.
- **Missing or Zero Values:** Zones with `0` green space, `0` sensitive facilities, calm wind (`0` km/h), or missing optional fields must not trigger division-by-zero or `NaN`/`Infinity` values in JSON responses.
- **Clamping & Monotonicity:** Increasing any single cooling lever (`tree_pct`, `cool_roof_pct`, `shade_pct`) while holding others constant should non-monotonically worsen cooling (simulated temperature should not rise due to adding cooling interventions), and scores must remain bounded within `0–100`.
- **External API Resilience:** Timeouts, HTTP `429`/`5xx` errors, or malformed responses from Open-Meteo or Overpass must be logged clearly and handled without crashing the FastAPI server.

---

## 6. Non-Functional Requirements

- **Responsiveness:** Local simulation and zone retrieval endpoints should respond in sub-second time for pilot datasets; UI slider adjustments should update feedback smoothly without page reloads.
- **Maintainability & Modularity:** Keep external data fetching (`fetch_data.py`), scoring/simulation math (`scoring.py`), API routes, and frontend UI logic cleanly separated.
- **Testability:** Pure scoring and simulation functions must be deterministic and unit-testable without requiring live internet access; API routes must be testable via `httpx` / `pytest` / `unittest`.
- **Configuration & CORS:** Allow configurable backend base URLs on the frontend and explicit `CORSMiddleware` settings so local static servers and hosted frontends can connect cleanly.

---

## 7. Environment, Repo Structure & Hosting

- **Local Development:**
  - OS: Windows, Linux, or macOS
  - Runtime: Python `3.10+` (`3.14.5` in primary dev environment) inside `.venv`
  - Editor & Version Control: VS Code and Git/GitHub (`main`, `backend`, `frontend`, `sdd-specs`, `sync-check`)
- **Key Project Artifacts:**
  - `backend/data/pilot_zone.json` — Committed baseline pilot zone dataset & offline fallback
  - `fetch_data.py` — Open-Meteo and Overpass ingestion & normalization
  - `scoring.py` — Hotspot scoring, UHI uplift, driver attribution, and diminishing-returns simulation
  - `test_backend.py` — Unit and API test suite (`unittest` / `pytest` / `httpx`)
- **Optional Free-Tier Deployment:**
  - **Frontend:** GitHub Pages, Vercel, or Netlify
  - **Backend:** Render, Railway, or Hugging Face Spaces

---

## 8. Acceptance Criteria

- [ ] `GET /health`, `GET /zones`, `GET /zones/{zone_id}`, `POST /simulate`, `GET /simulate`, and `POST /compare` start cleanly under Uvicorn with Pydantic validation and `CORSMiddleware` enabled.
- [ ] `pilot_zone.json` loads reliably with UTF-8/BOM support (`encoding="utf-8-sig"`) and relative `pathlib.Path` paths even when external APIs are offline.
- [ ] `scoring.py` produces a `0–100` hotspot score, `+°C` UHI uplift, cause-driver percentage breakdown, `schools_hospitals` count, recommended actions, simulated `°C`, `-°C` drop, updated score, and electricity savings (`%`) with diminishing returns.
- [ ] The Leaflet + OpenStreetMap dashboard displays color-coded heat zones, clickable zone details, `tree_pct` / `cool_roof_pct` / `shade_pct` sliders, and before-vs.-after metrics against `http://127.0.0.1:8000`.
- [ ] Automated tests in `test_backend.py` pass locally using `.venv` without external network dependency.
