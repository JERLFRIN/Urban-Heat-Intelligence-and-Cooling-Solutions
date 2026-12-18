# HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

**HeatLens BLR** is a feasibility-aware urban heat intelligence and cooling simulation web platform. It starts with pre-loaded Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**) and also lets users anywhere paste a **Google Maps link** to analyze a custom surrounding area—without relying on unrealistic "100% everywhere" cooling sliders or scraping Google Maps data.

---

## What HeatLens BLR Does (MVP Scope — ~10–14 Days)

- **Interactive Hotspot Map:** Displays a zoomable **Leaflet.js** + OpenStreetMap view color-coded by heat risk severity (**Low** `< 40`, **Moderate** `40–55.9`, **High** `56–69.9`, **Critical** `>= 70`), with pre-loaded Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, **Malleshwaram**) and clickable zones/parcels synced to the details and simulator panels.
- **Custom-Area Analysis via Google Maps Link:** Lets users from anywhere search a place on Google Maps, copy the URL (full links or short share links like `maps.app.goo.gl/...`), and paste it into the web interface to extract coordinates or place text, build a local surrounding area/bounding box, fetch weather and OpenStreetMap Overpass features/parcels (without scraping Google Maps data), and show clear errors on invalid links or timeouts.
- **Resilient Weather & Urban Feature Pipeline:** Fetches baseline weather (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`) via **WeatherAPI.com** behind a local SQLite TTL cache (`urban_heat.db`, e.g., `900s`) with history fallback (and **Open-Meteo** as a local/dev fallback), alongside static ward GeoJSON files (`backend/data/*.geojson`), committed fallback data (`backend/data/pilot_zone.json`), and OpenStreetMap Overpass data for `buildings`, `roads`, `green_spaces`, and `schools_hospitals` with safe handling for missing/zero values and UTF-8 BOM (`encoding="utf-8-sig"`).
- **Hotspot Cause Diagnosis:** Computes a deterministic `0–100` hotspot score, Urban Heat Island (UHI) temperature uplift (`+°C`), driver percentage shares (such as **Building Mass**, **Road & Asphalt**, and **Green Deficit**), `schools_hospitals` counts, and tailored cooling recommendations.
- **Feasibility-Capped What-If Simulator & Parcel Selection:** Constrains **Tree Planting (`tree_pct`)**, **Cool Roofs (`cool_roof_pct`)**, and **Shade Structures (`shade_pct`)** to physical surface caps derived from real land/surface budgets, surfaces blocked capacity, syncs slider limits with ranked candidate parcels (parks, verges, medians, eligible roofs, walkways, transit stops) and map parcel clicks, and applies diminishing returns without worsening temperature when cooling increases.
- **Before vs. After & Scenario Comparison:** Shows baseline vs. simulated temperature (`°C`), temperature drop (`-°C`), baseline vs. updated hotspot score (`0–100`), estimated electricity savings (`%`), map overlays of selected parcels, and multi-scenario comparison (`POST /compare`).

---

## Who Uses HeatLens BLR

- **City Planners & Municipal Engineers:** Compare ward heat drivers and test cooling mixes constrained by real open space, medians, and eligible rooftops rather than impossible demolitions.
- **Schools, Hospitals & Campuses:** Identify nearby shade corridors, courtyard canopies, and cool-roof opportunities around sensitive facilities.
- **Community & Environmental Groups:** Back neighborhood cooling proposals with transparent physical caps, parcel counts, and estimated temperature/energy reductions.
- **General Users Anywhere:** Paste a Google Maps link for any location to inspect local heat stress, drivers, and feasible cooling options.

---

## Architecture & Data Flow

1. **Ingest & Cache (`fetch_data.py` + `urban_heat.db`):** Fetches **WeatherAPI.com** data through a SQLite TTL cache (`900s` default) with history fallback (with **Open-Meteo** as a local/dev fallback), reads pre-built static GeoJSON files (`backend/data/*.geojson`) and `backend/data/pilot_zone.json`, and queries **OpenStreetMap Overpass** (with caching) when analyzing pasted Google Maps locations.
2. **Constrain, Score & Simulate (`scoring.py`):** Computes area/ward physical ceilings, ranks candidate parcels by area, proximity to `schools_hospitals`, and encroachment risk, and calculates `0–100` hotspot scores, UHI `+°C` uplift, driver shares, diminishing-returns `-°C` cooling deltas, updated scores, and electricity savings (`%`).
3. **API & Dashboard (FastAPI + Leaflet.js):** Serves REST endpoints with **Pydantic** validation and `CORSMiddleware`, connecting the Leaflet map, parcel picker, feasibility sliders, Google Maps link input, cause breakdown, and before/after comparison view.

---

## Tech Stack

- **Backend & Data:** Python `3.10+` (`3.14.5` in primary dev environment) in `.venv` with relative `pathlib.Path` paths and `encoding="utf-8-sig"`, **FastAPI**, **Uvicorn**, **Pydantic**, **Pandas**, **Requests**, SQLite (`urban_heat.db`), and standard library (`json`, `pathlib`, `math`, `unittest`).
- **Testing:** `unittest` (`test_backend.py`), `pytest`, and `httpx`.
- **Frontend:** HTML5, CSS3, vanilla JavaScript, and **Leaflet.js** + OpenStreetMap tiles.

---

## Repository Structure

```text
.
├── backend/
│   ├── urban_heat.db            # Local SQLite cache for weather & lookup data
│   └── data/
│       ├── pilot_zone.json      # Committed baseline/fallback dataset (UTF-8 / BOM safe)
│       └── *.geojson            # Static candidate parcel datasets for Bengaluru wards
├── fetch_data.py                # WeatherAPI / Open-Meteo / Overpass / GeoJSON & Google link parsing
├── scoring.py                   # Hotspot scoring, UHI uplift, feasibility caps, parcels & simulation
├── test_backend.py              # Unit and API test suite
├── requirements.md              # Detailed functional, technical & acceptance requirements
└── README.md                    # Project overview, setup & usage documentation
