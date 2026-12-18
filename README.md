# HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

**HeatLens BLR** is a feasibility-aware urban heat intelligence and cooling simulation platform focused on Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**). Rather than allowing unbounded or physically impossible intervention sliders, HeatLens BLR grounds simulations in real surface budgets, candidate parcels, and live-plus-cached weather telemetry.

---

## Key Capabilities

- **Ward Heat Hotspot Mapping:** Visualize wards and heat-sensitive zones across Bengaluru on an interactive **Leaflet.js** + OpenStreetMap view using severity tiers (**Low** `< 40`, **Moderate** `40–55.9`, **High** `56–69.9`, **Critical** `>= 70`).
- **Structural Cause Attribution:** Separate ambient weather conditions from physical heat drivers—**Building Mass**, **Road & Asphalt**, and **Green Deficit**—alongside `0–100` hotspot scores, Urban Heat Island (UHI) temperature uplift (`+°C`), sensitive facility counts (`schools_hospitals`), and tailored cooling actions.
- **Feasibility-Capped What-If Simulator:** Cap **Tree Planting (`tree_pct`)**, **Cool Roofs (`cool_roof_pct`)**, and **Shade Structures (`shade_pct`)** to each ward's physical surface limits (non-building/non-carriageway pervious land, eligible roofs, and walkways/transit/frontage corridors) and surface blocked capacity clearly.
- **Parcel-to-Slider Interactive Loop:** Drag a slider up to its ward ceiling to auto-select top-ranked candidate parcels (parks, verges, medians, eligible rooftops, walkways, transit stops), or click specific parcels directly on the map to recompute achievable cooling, diminishing returns, and electricity savings (`%`).
- **Live Before vs. After Comparison:** Inspect baseline vs. simulated temperature (`°C`), temperature drop (`-°C`), updated hotspot score, estimated electricity savings (`%`), and map overlays showing selected parcels.
- **Resilient Data Pipeline:** Use **WeatherAPI.com** behind a SQLite WAL TTL cache (`urban_heat.db`, e.g., `900s`) with `weather_history` fallback (and **Open-Meteo** for local/dev fallback), paired with pre-extracted static GeoJSON parcel files (`backend/data/*.geojson`) from **OpenStreetMap Overpass** and committed fallback data (`backend/data/pilot_zone.json`).

---

## Target Users

- **City Planners & Municipal Engineers:** Prioritize ward budgets across verified open spaces, medians, and eligible rooftops without proposing demolitions or roadway encroachments.
- **Schools, Hospitals & Campuses:** Pinpoint nearby shade corridors, courtyard canopies, and cool-roof candidates protecting vulnerable groups.
- **Community & Environmental Groups:** Support equitable cooling proposals with transparent feasibility ceilings, parcel counts, and measurable UHI deltas.

---

## Architecture Overview

1. **Ingest & Cache (`fetch_data.py` + `urban_heat.db`):**
   - Queries **WeatherAPI.com** with a SQLite TTL cache (`900s` default) and `weather_history` fallback so cloud deployments avoid shared-IP `429` limits and traffic bursts.
   - Uses **Open-Meteo** as a local/dev fallback and reads pre-built static GeoJSON files (`backend/data/*.geojson`) plus `backend/data/pilot_zone.json` rather than querying Overpass live on public page loads.
2. **Constrain & Score (`scoring.py`):**
   - Computes ward-specific physical caps from land-use budgets and ranks candidate parcels by area, proximity to schools/hospitals, and encroachment risk.
   - Calculates `0–100` hotspot scores, UHI uplift (`+°C`), driver shares, diminishing-returns cooling deltas (`-°C`), updated scores, and estimated electricity savings (`%`).
3. **Select, Compare & Verify (FastAPI + Leaflet.js UI):**
   - Serves REST endpoints via **FastAPI** + **Uvicorn** with **Pydantic** validation and `CORSMiddleware`.
   - Syncs map parcel clicks, feasibility sliders, cause cards, and before/after comparisons in the web dashboard.

---

## Tech Stack

- **Backend & Data:** Python `3.10+` (`3.14.5` in primary dev environment), **FastAPI**, **Uvicorn**, **Pydantic**, **Pandas**, **Requests**, SQLite (`urban_heat.db`), and Python standard library (`json`, `pathlib`, `math`, `unittest`).
- **Testing:** `unittest` (`test_backend.py`), `pytest`, and `httpx`.
- **Frontend:** HTML5, CSS3, vanilla JavaScript, and **Leaflet.js** + OpenStreetMap tiles.

---

## Project Structure

```text
.
├── backend/
│   └── data/
│       ├── pilot_zone.json      # Committed baseline/fallback dataset (UTF-8 / BOM safe)
│       └── *.geojson            # Build-time / offline candidate parcel datasets per ward
├── fetch_data.py                # WeatherAPI / Open-Meteo / GeoJSON ingestion & SQLite caching
├── scoring.py                   # Hotspot scoring, feasibility caps, parcel ranking & simulation
├── test_backend.py              # Unit and API contract test suite
├── requirements.md              # Detailed functional, technical & acceptance requirements
└── README.md                    # Project overview & setup guide
