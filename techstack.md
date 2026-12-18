# Tech Stack Specification: HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

This document defines the locked, consistent technology stack for **HeatLens BLR** across the **~10–14 day MVP** and planned post-MVP evolution. Keep this stack consistent across code, tests, documentation, and deployment configurations unless a change is explicitly approved and recorded here.

---

## 1. Core Stack Summary

| Layer | Selected Technology | Role in HeatLens BLR |
| :--- | :--- | :--- |
| **Runtime & Environment** | Python `3.10+` (`3.14.5` dev baseline) in `.venv` | Executes backend services, scoring/simulation logic, data pipelines, and tests. |
| **Backend API Framework** | **FastAPI** + **Uvicorn** + **Pydantic** | Serves REST endpoints (`GET /health`, `GET /zones`, `GET /zones/{zone_id}`, `POST /simulate`, `GET /simulate`, `POST /compare`), validates payloads, and configures `CORSMiddleware`. |
| **Data & Numeric Processing** | **Pandas** + Python standard library (`json`, `pathlib`, `math`, `unittest`) | Handles tabular/feature aggregations, parcel candidate processing, safe math (`NaN`/`Infinity` and zero guards), and BOM-safe (`utf-8-sig`) file loading. |
| **Persistence & Caching** | **SQLite** (`backend/urban_heat.db`) + static **JSON / GeoJSON** (`backend/data/`) | Stores TTL-cached weather (`900s` default) and history fallbacks, plus cached custom-area lookups alongside static Bengaluru ward GeoJSONs and `pilot_zone.json`. |
| **Weather & Geospatial Sources** | **WeatherAPI.com** (primary weather) + **Open-Meteo** (dev/fallback weather) + **OpenStreetMap Overpass** (features/parcels) + **Google Maps URL input** (location shortcut only) | Supplies baseline weather (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`), ward/custom-area features (`buildings`, `roads`, `green_spaces`, `schools_hospitals`), and coordinate/place resolution from pasted Google Maps links without scraping Google Maps data. |
| **Frontend UI & Map** | **HTML5**, **CSS3**, **Vanilla JavaScript**, **Leaflet.js** + OpenStreetMap tiles | Renders severity-coded maps (`< 40` Low, `40–55.9` Moderate, `56–69.9` High, `>= 70` Critical), parcel overlays, feasibility sliders, Google Maps link input, cause breakdowns, and before/after comparisons. |
| **Testing** | **`unittest`** (`test_backend.py`) + **`pytest`** + **`httpx`** | Runs unit tests on scoring, feasibility caps, parcel sync, caching, and link parsing, plus API integration tests against FastAPI routes. |
| **Deployment Targets (Free Tiers)** | Frontend: **GitHub Pages**, **Vercel**, or **Netlify**; Backend: **Render**, **Railway**, or **Hugging Face Spaces** | Hosts the static frontend dashboard and Python/FastAPI backend service on free-tier platforms. |

---

## 2. Layer-by-Layer Standards & Rules

### Runtime, Paths & Encoding
- **Virtual Environment:** Develop and run commands inside `.venv` on Python `3.10+` (matching the `3.14.5` primary development setup).
- **File Paths:** Always construct file paths relative to project modules using `pathlib.Path` rather than fragile hardcoded drive/working-directory assumptions.
- **Text & JSON Encoding:** Read and write JSON/GeoJSON/text files using UTF-8 with BOM tolerance (`encoding="utf-8-sig"`) where appropriate so files saved by Windows editors never fail parsing.

### Backend & Simulation (`fetch_data.py`, `scoring.py`, API app)
- **API & Validation:** Use **FastAPI** with **Pydantic** models for strict request/response schemas and `CORSMiddleware` for frontend connectivity.
- **SQLite Caching:** Use SQLite (`backend/urban_heat.db`) with TTL expiration (`900s` default) and historical fallback for WeatherAPI calls, and cache custom bounding-box/Overpass results so repeated queries do not hit external rate limits.
- **Numerical Guardrails:** Explicitly guard against `None`, missing keys, zero green space, zero `schools_hospitals`, `0 km/h` wind speed, division by zero, and `NaN` or `Infinity` values before serializing responses.
- **Feasibility & Diminishing Returns:** Keep `tree_pct`, `cool_roof_pct`, and `shade_pct` bounded by physical caps and parcel selection, apply diminishing returns, and ensure cooling interventions never increase temperature above baseline.

### Custom Area via Google Maps Link
- **Input-Only Role:** Treat pasted Google Maps URLs (standard URLs with `@lat,lng` or `/place/...`, query parameters, or short share links like `maps.app.goo.gl/...`) strictly as a user location shortcut to obtain coordinates or a place query.
- **No Scraping:** Never scrape, tile-rip, or extract proprietary map datasets from Google Maps; derive local features/parcels from open/licensed sources (**OpenStreetMap Overpass** and pre-loaded ward GeoJSON/fallback files) and weather from **WeatherAPI.com** / **Open-Meteo**.

### Frontend (`Leaflet.js` + Vanilla JS/HTML/CSS)
- **Lightweight & Dependency-Controlled:** Keep the frontend in clean HTML5, CSS3, and vanilla JavaScript with **Leaflet.js** and OpenStreetMap tiles—avoiding heavy frontend frameworks or build toolchains that slow down the ~10–14 day MVP.
- **State Synchronization:** Keep map clicks, candidate parcel selections, feasibility-capped sliders, Google Maps link custom-area inputs, cause cards, and before/after simulation summaries synchronized.

### Testing & Verification
- **Single Source of Truth in Tests:** Maintain `test_backend.py` using `unittest` and compatible with `pytest` and `httpx` (FastAPI `TestClient` / `ASGITransport`), covering healthy/error status codes (`200`, `404`, validation/timeout cases), feasibility caps, parcel-to-slider sync, diminishing returns, caching, and link/custom-area handling.

---

## 3. Planned Post-MVP Additions (Do Not Block MVP)

Once the ~10–14 day MVP is complete and verified, additional capabilities may be layered onto this same stack without replacing core components:
- **Cost & Payback Calculations:** Rupee CapEx (`₹/m²` or `₹/unit`) and payback estimates in Python (`scoring.py` / API).
- **Equity Weighting, Time-of-Day/Heatwave Modes & Exports:** Additional scoring dimensions, scenario modes, and CSV/JSON/printable outputs in the API and frontend.
- **Phase 2 Remote Sensing & Air Data:** Optional ingestion from **Google Earth Engine** / **USGS EarthExplorer** (Landsat 8/9 thermal bands, Sentinel-2 NDVI) and **OpenAQ** ground stations.

---

## 4. Stack Change Policy

- **Default Rule:** Do not swap FastAPI, SQLite, Leaflet.js, OpenStreetMap/Overpass, WeatherAPI/Open-Meteo, or `unittest`/`pytest` mid-MVP unless a technical blocker prevents delivery.
- **If a Change Is Needed:** Document the reason, trade-offs, and affected files/tests here before updating code or specs.
