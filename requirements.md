# Requirements Specification: HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

## 1. Document Purpose & Scope

This specification defines every functional, data, simulation, API, frontend, non-functional, edge-case, and scope requirement for **HeatLens BLR** based on `topic-analysis.md` and the user's confirmed design choices.

HeatLens BLR is a feasibility-aware urban heat intelligence and cooling simulation platform built in two phases:
1. **Backend-First Phase:** Remove the placeholder `index.html` and build/verify `fetch_data.py`, `scoring.py`, the FastAPI application, and `test_backend.py` using Python `3.10+` (`3.14.5` primary dev environment) in `.venv`.
2. **Animated Frontend & Public Multi-Device Deployment Phase:** Build a brand-new animated frontend featuring a **flying weather-resembling structure** that transitions into the main workspace when clicked or scrolled down, and deploy both frontend and backend publicly so the app runs on every device (phones, tablets, laptops, desktops)—not just `localhost`—using live actual data.

---

## 2. Functional Requirements

### FR-1: Interactive Hotspot Map, Tiers & Pre-Loaded Bengaluru Wards
- The application shall display an interactive **Leaflet.js** map with **OpenStreetMap** tiles.
- Areas shall be color-coded across four heat risk severity tiers based on their `0–100` hotspot score:
  - **Low:** `< 40`
  - **Moderate:** `40–55.9`
  - **High:** `56–69.9`
  - **Critical:** `>= 70`
- The system shall support pre-loaded Bengaluru wards:
  - **Kengeri**
  - **Indiranagar**
  - **Jayanagar**
  - **Whitefield**
  - **Malleshwaram**
- Selecting a ward, custom area, or candidate parcel on the map shall synchronize the zone overview, cause breakdown, feasibility caps, parcel selection, and simulation outputs.

### FR-2: Custom `2 km × 2 km` Area Lookup via Pasted Google Maps Link & New-Tab Button
- The system shall allow users to paste a Google Maps URL—including standard URLs containing `@lat,lng`, `/place/...`, query parameters (`q=`, etc.), or short share URLs such as `https://maps.app.goo.gl/...`—to analyze a custom area.
- The backend link parser/resolver shall:
  - Follow HTTP redirects when needed (for example, on short share links) without scraping or extracting Google Maps data.
  - Extract explicit coordinates or explicit `q=` / `place=` text.
  - Return a clear, descriptive error message (without crashing) if the URL is malformed, lacks usable coordinates/place information, cannot be resolved, or times out.
- For a resolved custom location, the system shall define a **`2 km × 2 km`** analysis box (`±1 km` north/south and east/west around the resolved point) and query live spatial features and live weather for that area.
- In the frontend, directly alongside the Google Maps link paste input, there shall be a GUI **"Open Google Maps"** button that opens Google Maps in a new browser tab (`target="_blank" rel="noopener noreferrer"`).

### FR-3: Live Weather, Spatial Features & SQLite Auto-Initialization
- The backend shall retrieve live weather metrics:
  - `temperature_c`
  - `relative_humidity_pct`
  - `shortwave_radiation_wm2`
  - `wind_speed_kmh`
- Weather retrieval shall use **WeatherAPI.com** as primary live weather source, with **Open-Meteo** available as a local/development fallback when configured/needed.
- Spatial/feature data shall provide `buildings`, `roads`, `green_spaces`, and `schools_hospitals` using ward GeoJSON files (`backend/data/*.geojson`), committed fallback/baseline data (`backend/data/pilot_zone.json`), and targeted live **OpenStreetMap Overpass** queries over the `2 km × 2 km` box for custom areas.
- To keep `2 km × 2 km` Overpass lookups as fast as possible without multi-mirror loops or heavy fallback chains, Overpass queries shall target only the needed OSM tags (`buildings`, `roads`, `green_spaces`, `schools_hospitals`) with compact output, a reused `requests.Session`, and a clear timeout.
- SQLite (`backend/urban_heat.db`) shall auto-initialize required tables on startup if the database file or tables are missing/empty on a fresh start or container/host restart.

### FR-4: Hotspot Cause Diagnosis & Recommendations
- For any pre-loaded ward or resolved `2 km × 2 km` custom area, `scoring.py` shall compute:
  - A deterministic **`0–100` hotspot score** and its corresponding severity tier (**Low**, **Moderate**, **High**, **Critical**).
  - **Urban Heat Island (UHI) temperature uplift (`+°C`)**.
  - Percentage shares for heat drivers—explicitly including **Building Mass**, **Road & Asphalt**, and **Green Deficit**, plus weather/solar contributions—summing to `100%` within standard rounding tolerance.
  - Nearby **`schools_hospitals`** count.
  - Actionable cooling recommendations tailored to the dominant heat drivers.

### FR-5: Feasibility-Capped Simulation, Parcel Synchronization & Feature-Driven Ranges
- The simulation engine shall evaluate three cooling levers:
  - **Tree Planting (`tree_pct`)**
  - **Cool Roofs (`cool_roof_pct`)**
  - **Shade Structures (`shade_pct`)**
- Each lever shall be constrained by a physical surface ceiling computed from real area/land constraints (available non-building/non-carriageway pervious land and tree allowances, eligible roof surface area, and walkways/transit stops/frontages), and the output shall report **blocked capacity** (unfeasible/remaining capacity above the physical cap).
- Candidate parcels (parks, verges, medians, eligible roofs, walkways, transit stops, etc.) shall be scored and ranked using parcel area, proximity to `schools_hospitals`, and encroachment risk.
- Moving a slider up to its feasible ceiling shall auto-select top-ranked candidate parcels, and selecting/deselecting candidate parcels on the map or UI shall update active parcels and recompute achievable percentages, caps, and cooling results.
- Cooling math shall enforce **diminishing returns** and guarantee that cooling interventions never raise (worsen) simulated temperature above baseline.
- Instead of fixed or static ranges, the simulation shall compute a **feature-driven low–high range** for cooling metrics (`-°C` temperature drop and electricity savings `%`) based on that specific area's actual features and conditions—including building density, road density, green space coverage, wind speed (`km/h`), solar radiation (`W/m²`), humidity, feasibility ceilings, and selected parcels/interventions—alongside the main point estimate.

### FR-6: Before vs. After & Multi-Scenario Comparison
- Simulation responses and UI panels shall report:
  - Baseline temperature (`°C`) and simulated temperature (`°C`)
  - Temperature drop (`-°C`) and its feature-driven low–high range
  - Baseline hotspot score (`0–100`) and updated hotspot score (`0–100`)
  - Estimated electricity savings (`%`) and its feature-driven low–high range
  - Blocked capacity per lever and selected candidate parcels for map overlay rendering
- The backend shall support comparing multiple intervention scenarios (`POST /compare`) for a selected ward or custom `2 km × 2 km` area.

### FR-7: Phased Frontend Removal & Animated Landing-to-Workspace Experience
- During the backend-first phase, the placeholder `index.html` shall be removed so development focuses on `fetch_data.py`, `scoring.py`, FastAPI routes, and `test_backend.py`.
- After the backend is completed, a new animated frontend shall be built featuring:
  - An **animated landing/hero view** with a **flying weather-resembling structure** that transitions into the main HeatLens BLR simulation workspace when clicked or scrolled down.
  - The interactive Leaflet map, paste-link custom area input + **"Open Google Maps"** new-tab button, feasibility sliders, parcel selection, cause breakdown, feature-driven range displays, and before/after / scenario comparison controls.

---

## 3. API, File & Technical Requirements

### REST API Endpoints (`FastAPI` + `Uvicorn` + `Pydantic` + `CORSMiddleware`)
- `GET /health` — Health and readiness check.
- `GET /zones` — List pre-loaded wards/zones with summary heat and feature metrics.
- `GET /zones/{zone_id}` — Return detailed zone metrics, live weather/features, feasibility caps, blocked capacity, candidate parcels, `0–100` hotspot score, UHI `+°C` uplift, driver shares, `schools_hospitals` count, and recommended actions (`404` when `zone_id` does not exist).
- `POST /simulate` — Compute feasibility-constrained simulation (`tree_pct`, `cool_roof_pct`, `shade_pct`, parcel selections, or custom Google Maps link / `2 km × 2 km` area) returning before/after temperatures, `-°C` drop, feature-driven low–high ranges, blocked capacity, updated score, electricity savings (`%`) + range, and selected parcels.
- `GET /simulate` — Support query-parameter simulation requests.
- `POST /compare` — Evaluate and compare multiple intervention scenarios/packages.

### Runtime, Paths, Encoding & Test Suite
- **Runtime:** Python `3.10+` (`3.14.5` in primary dev environment) inside `.venv`.
- **Paths & Encoding:** Use `pathlib.Path` relative to project modules and read/write JSON/GeoJSON/text files with `encoding="utf-8-sig"` tolerance.
- **Automated Tests:** Maintain `test_backend.py` runnable with both `unittest` and `pytest` + `httpx`, testing scoring, UHI `+°C`, driver shares, physical caps, blocked capacity, parcel-to-slider sync, diminishing returns, feature-driven ranges, SQLite auto-init, link parsing/error handling, and API status codes (`200`, `404`, validation/timeout errors).

---

## 4. Non-Functional & Edge-Case Requirements

- **Public Multi-Device Accessibility:** Both frontend and backend shall be deployable and accessible publicly across devices (mobile, tablet, desktop) via public hosting with `CORSMiddleware` properly configured—not limited to `localhost`.
- **Live Data & Graceful Error Handling:** The system shall use live actual data (WeatherAPI.com with Open-Meteo dev fallback; live Overpass for `2 km × 2 km` custom lookups) and surface clear, user-friendly error messages on invalid/ambiguous Google Maps links, rate limits (`429`), or upstream timeouts without crashing or leaking unhandled tracebacks.
- **Numerical & Zero/Missing-Data Safety:** Zero `green_spaces`, zero `schools_hospitals`, `0 km/h` wind speed, missing optional fields, and `NaN` or `Infinity` values shall be safely guarded and never produce `NaN` in JSON responses or divide-by-zero errors.
- **No Google Maps Scraping:** Google Maps links shall be used strictly as location input/routing shortcuts; the application shall never scrape or extract Google Maps tiles, listings, or proprietary map data.

---

## 5. Out of Scope for ~10–14 Day MVP (Deferred)

The following items are explicitly deferred until after the ~10–14 day MVP:
- Capital cost (`₹/m²` or `₹/unit`) and financial payback period calculations.
- Equity and social vulnerability weighting across wards or parcels.
- Time-of-day (daytime peak vs. nighttime heat retention) and heatwave scenario modes.
- One-click CSV, JSON, or printable ward brief exports.
- Phase 2 satellite imagery/indices (Landsat 8/9 thermal bands and Sentinel-2 NDVI via Google Earth Engine or USGS EarthExplorer) and **OpenAQ** ground-station data.
