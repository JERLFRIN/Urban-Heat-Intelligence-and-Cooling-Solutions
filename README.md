# HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

**HeatLens BLR** is a feasibility-aware urban heat intelligence and cooling simulation platform designed to run publicly across devices and use live weather and open geospatial data. It supports pre-loaded Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**) as well as custom **`2 km × 2 km`** areas resolved from pasted **Google Maps** links—enforcing real physical surface ceilings, parcel synchronization, and feature-driven uncertainty ranges rather than unconstrained "100% everywhere" sliders or scraping Google Maps data.

---

## What HeatLens BLR Will Do

- **Interactive Hotspot Map & Tiers:** Displays an interactive **Leaflet.js** + OpenStreetMap view color-coded across four heat risk severity tiers: **Low** (`< 40`), **Moderate** (`40–55.9`), **High** (`56–69.9`), and **Critical** (`>= 70`), covering **Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram** alongside custom areas.
- **Custom `2 km × 2 km` Area Lookup via Google Maps Link:** Lets users paste a Google Maps URL (including full links or short share links like `maps.app.goo.gl/...`) to extract explicit coordinates or `q=` / `place=` text (following redirects when needed), build a **`2 km × 2 km`** analysis box (`±1 km` around the resolved location), query live **OpenStreetMap Overpass** features (`buildings`, `roads`, `green_spaces`, `schools_hospitals`) and live weather, and return clear error messages on invalid/ambiguous links or timeouts—without scraping Google Maps data. Includes a GUI **"Open Google Maps"** button (`target="_blank" rel="noopener noreferrer"`) next to the link input to launch Google Maps in a new tab.
- **Live Weather & Spatial Data Pipeline:** Pulls live weather (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`) from **WeatherAPI.com** (with **Open-Meteo** available as a local/dev fallback) and live OSM Overpass features for `2 km × 2 km` custom areas, while auto-initializing SQLite tables cleanly when starting on a fresh or restarted environment.
- **Hotspot Cause Diagnosis:** Computes a `0–100` hotspot score, Urban Heat Island (UHI) temperature uplift (`+°C`), percentage shares for heat drivers (**Building Mass**, **Road & Asphalt**, **Green Deficit**, plus weather/solar factors), `schools_hospitals` counts, and tailored cooling recommendations.
- **Feasibility-Capped Simulation, Parcel Sync & Feature-Driven Ranges:** Constrains **Tree Planting (`tree_pct`)**, **Cool Roofs (`cool_roof_pct`)**, and **Shade Structures (`shade_pct`)** to physical surface caps, reports blocked capacity, synchronizes sliders with ranked candidate parcels and map clicks, applies diminishing returns without worsening temperature, and pairs main estimates with a **feature-driven low–high range** shaped by that area's actual land/feature mix, weather/solar/wind conditions, feasibility caps, and selected interventions.
- **Before vs. After & Scenario Comparison:** Reports baseline vs. simulated temperature (`°C`), temperature drop (`-°C`) with its feature-driven range, baseline vs. updated hotspot score (`0–100`), estimated electricity savings (`%`) with its range, parcel map overlays, and multi-scenario comparison (`POST /compare`).
- **Public Multi-Device Access & Phased Frontend:** Deployed publicly (hosted frontend + hosted backend with CORS enabled) so it works on phones, tablets, and desktops rather than `localhost` alone. The initial placeholder `index.html` is removed while building the backend first, followed by a new animated frontend featuring a **flying weather-resembling structure** that transitions into the main workspace on click or scroll.

---

## Who Uses HeatLens BLR

- **City Planners & Municipal Engineers:** Diagnose ward and `2 km × 2 km` area heat drivers and test cooling mixes within physical surface limits and parcel availability.
- **Schools, Hospitals & Campuses:** Identify nearby heat stress, `schools_hospitals` counts, and feasible canopy, cool-roof, and shade opportunities.
- **Community & Environmental Groups:** Back neighborhood cooling ideas with transparent feasibility caps, parcel selections, and feature-driven estimate ranges.
- **Users Anywhere on Any Device:** Open the public web app on mobile or desktop, click **"Open Google Maps"** to pick a spot in a new tab, paste the link back, and inspect live local heat and cooling scenarios.

---

## Architecture & Data Flow

1. **Link Resolution & Live Data Ingest (`fetch_data.py` + SQLite):** Resolves explicit coordinates or `q=` / `place=` text from pasted Google Maps links (following redirects where needed, returning clear errors on failure/timeout without scraping Google Maps), builds a `2 km × 2 km` bounding box for custom locations, queries live **WeatherAPI.com** telemetry and targeted **OpenStreetMap Overpass** tags (`buildings`, `roads`, `green_spaces`, `schools_hospitals`), and auto-initializes SQLite tables on startup.
2. **Feasibility, Scoring & Feature-Driven Ranges (`scoring.py`):** Computes physical surface ceilings, blocked capacity, candidate parcel rankings, `0–100` hotspot scores, UHI `+°C` uplift, driver shares, diminishing-returns `-°C` drops, updated scores, electricity savings (`%`), and low–high ranges derived from each area's actual features and conditions.
3. **API & Public Multi-Device Frontend (FastAPI + Leaflet.js):** Exposes REST endpoints via **FastAPI** and **Uvicorn** with **Pydantic** validation and `CORSMiddleware`, serving the public dashboard (built after the backend phase with the animated flying weather-resembling hero and Leaflet map).

---

## Tech Stack

- **Runtime & Environment:** Python `3.10+` (`3.14.5` in primary dev environment) inside `.venv`, using relative `pathlib.Path` paths and BOM-safe (`encoding="utf-8-sig"`) file handling.
- **Backend & Data:** **FastAPI**, **Uvicorn**, **Pydantic**, **Pandas**, **Requests**, SQLite, and Python standard library (`json`, `pathlib`, `math`, `unittest`).
- **Live Data Sources:** **WeatherAPI.com** (with **Open-Meteo** dev fallback), **OpenStreetMap Overpass** (`2 km × 2 km` area queries), and **Google Maps** URLs as location input only (no scraping).
- **Testing:** `unittest` (`test_backend.py`), `pytest`, and `httpx`.
- **Frontend (Post-Backend Phase):** HTML5, CSS3, vanilla JavaScript, animations (flying weather-resembling structure with click/scroll transition), and **Leaflet.js** + OpenStreetMap tiles.
- **Public Hosting Targets:** Hosted static frontend (GitHub Pages, Vercel, or Netlify) paired with a hosted Python/FastAPI backend (Render, Railway, or Hugging Face Spaces) accessible across devices.

---

## Repository Structure (Backend-First Phase)

```text
.
├── backend/
│   ├── urban_heat.db            # SQLite database (auto-initialized on startup if absent)
│   └── data/
│       ├── pilot_zone.json      # Committed baseline/fallback dataset (UTF-8 / BOM safe)
│       └── *.geojson            # Static candidate parcel datasets for Bengaluru wards
├── fetch_data.py                # Google Maps link parser, 2 km x 2 km Overpass & live weather fetcher
├── scoring.py                   # Hotspot scoring, UHI uplift, feasibility caps, parcels & ranges
├── test_backend.py              # Unit and API test suite
├── README.md                    # Project overview, setup & usage documentation
├── topic-analysis.md            # Domain, problem, architecture & risk analysis
├── requirements.md              # Functional, API, technical & non-functional requirements
└── techstack.md                 # Locked technology stack & implementation standards
