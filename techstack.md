# Tech Stack Specification: HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

## 1. Purpose & Consistency Rule

This document defines the complete, locked technology stack for **HeatLens BLR** derived from `topic-analysis.md`, `requirements.md`, and `datasets.md`. Every module, endpoint, test, frontend screen, and deployment configuration across the project must stick to this stack so there are no drifting libraries, conflicting schemas, or undocumented tools.

The project is built in two phases:
1. **Backend-First Phase:** Remove placeholder `index.html`, then build and verify `fetch_data.py`, `scoring.py`, FastAPI routes, and `test_backend.py` inside `.venv` on Python `3.10+` (`3.14.5` primary dev environment).
2. **Animated Frontend & Public Multi-Device Deployment Phase:** Build a brand-new animated frontend featuring a **flying weather-resembling structure** that transitions into the main workspace when clicked or scrolled down, and host both frontend and backend publicly so the project runs across every device (phones, tablets, laptops, desktops)—not just `localhost`—using live actual data.

---

## 2. Complete Project Tech Stack Matrix

| Layer / Area | Technology / Tool | Role & Project Rules |
| :--- | :--- | :--- |
| **Language & Runtime** | **Python `3.10+`** (`3.14.5` primary dev baseline) in **`.venv`** | Executes backend data pipelines (`fetch_data.py`), simulation/scoring (`scoring.py`), REST APIs, and automated tests. |
| **Path & File Encoding Standards** | **`pathlib.Path`** + **UTF-8 with BOM tolerance (`encoding="utf-8-sig"`)** | Builds relative module/file paths portably and reads/writes JSON/GeoJSON/text files safely across Windows and Linux hosts. |
| **Backend Web Framework** | **FastAPI** + **Uvicorn** + **Pydantic** + **`CORSMiddleware`** | Exposes REST endpoints (`GET /health`, `GET /zones`, `GET /zones/{zone_id}`, `POST /simulate`, `GET /simulate`, `POST /compare`), validates requests/responses, and allows cross-origin public frontend access. |
| **Data & Numeric Computation** | **Pandas** + Python standard library (`json`, `pathlib`, `math`, `unittest`) | Processes tabular/spatial feature attributes, candidate parcel scoring/ranking, diminishing-returns simulation, feature-driven low–high ranges, and `NaN` / `Infinity` / zero-division guards. |
| **Database & Local Persistence** | **SQLite** (`backend/urban_heat.db`) + **`backend/data/pilot_zone.json`** + **`backend/data/*.geojson`** | Auto-initializes SQLite tables on startup if missing/empty across fresh starts or restarts; pairs with committed GeoJSON/JSON data for **Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**. |
| **Live Weather APIs** | **WeatherAPI.com** (primary) + **Open-Meteo** (local/dev fallback) | Supplies live `temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, and `wind_speed_kmh` for wards and `2 km × 2 km` custom areas. |
| **Live Spatial & Map APIs** | **OpenStreetMap Overpass API** + **OpenStreetMap Tiles** | Queries live `buildings`, `roads`, `green_spaces`, and `schools_hospitals` over a **`2 km × 2 km`** box (`±1 km` around resolved coordinates) with targeted tags, compact output, reused `requests.Session`, and clear timeout; supplies map tiles in the UI. |
| **Location Input & Redirect Resolution** | **Google Maps URLs** (`maps.app.goo.gl/...`, full/place/query URLs) + **GUI "Open Google Maps" Button** | Extracts explicit coordinates or `q=` / `place=` text (following redirects when needed, returning clear error messages on failure/timeout) without scraping Google Maps; UI button (`target="_blank" rel="noopener noreferrer"`) opens Google Maps in a new tab. |
| **Frontend UI & Animation** | **HTML5**, **CSS3**, **Vanilla JavaScript**, **Leaflet.js** + OpenStreetMap tiles | Built after backend completion: animated hero with a **flying weather-resembling structure** transitioning on click or scroll into the main workspace, interactive tier map (`< 40` Low, `40–55.9` Moderate, `56–69.9` High, `>= 70` Critical), link input + new-tab button, feasibility sliders, parcel sync, cause breakdown, feature-driven ranges, and before/after & `POST /compare` views. |
| **Testing Framework** | **`unittest`** (`test_backend.py`) + **`pytest`** + **`httpx`** | Verifies scoring, UHI `+°C`, driver shares, `schools_hospitals` counts, feasibility caps, blocked capacity, parcel-to-slider sync, diminishing returns, feature-driven ranges, SQLite auto-init, link resolution/errors, and FastAPI endpoints (`200`, `404`, error cases). |
| **Public Hosting & Deployment** | Static Frontend Host (**GitHub Pages**, **Vercel**, or **Netlify**) + Backend Host (**Render**, **Railway**, or **Hugging Face Spaces**) | Deploys the project publicly so it runs on every device rather than `localhost` alone. |

---

## 3. Core Engineering & Simulation Rules Tied to the Stack

### A. `2 km × 2 km` Custom Lookup & Link Handling (`fetch_data.py`)
- **Link Parsing:** Extract explicit coordinates or `q=` / `place=` text from pasted Google Maps URLs (following redirects when required), without scraping Google Maps data. Return clear, user-readable error messages on malformed/ambiguous links, resolution failures, or timeouts.
- **`2 km × 2 km` Bounding Box:** Center a `2 km × 2 km` area (`±1 km` north/south and east/west) on resolved coordinates and query Overpass for needed tags (`buildings`, `roads`, `green_spaces`, `schools_hospitals`) using a reused `requests.Session`, compact output, and explicit timeout for fast execution.
- **SQLite Auto-Init:** Automatically create required SQLite tables on startup if `urban_heat.db` or its tables do not yet exist.

### B. Scoring, Feasibility Caps, Parcel Sync & Feature-Driven Ranges (`scoring.py`)
- **Hotspot & UHI Outputs:** Compute `0–100` hotspot score, severity tier (`< 40` Low, `40–55.9` Moderate, `56–69.9` High, `>= 70` Critical), UHI `+°C` uplift, percentage driver shares (**Building Mass**, **Road & Asphalt**, **Green Deficit**, plus weather/solar factors), `schools_hospitals` count, and tailored cooling recommendations.
- **Feasibility & Parcel Sync:** Enforce physical surface ceilings for `tree_pct`, `cool_roof_pct`, and `shade_pct`, report blocked capacity, rank candidate parcels (area, proximity to `schools_hospitals`, encroachment risk), and keep sliders and parcel selections synchronized.
- **Diminishing Returns & Feature-Driven Ranges:** Apply diminishing returns so cooling never worsens (`raises`) simulated temperature, and compute **feature-driven low–high ranges** for `-°C` drop and electricity savings `%` from that specific area's actual features, weather/solar/wind/humidity conditions, caps, and selected interventions—never fixed static ranges.

### C. Deferred / Post-MVP Stack Items
- CapEx (`₹/m²` or `₹/unit`) and payback math, equity weighting, time-of-day/heatwave modes, one-click CSV/JSON/printable exports, and Phase 2 **Google Earth Engine** / **USGS EarthExplorer** (Landsat 8/9, Sentinel-2) + **OpenAQ** integrations remain outside the ~10–14 day MVP unless explicitly scheduled later.

---

## 4. Change Control

Keep all layers above consistent throughout implementation. If a library or service must change due to a technical blocker, update `techstack.md`, `requirements.md`, and `datasets.md` together before modifying affected code or tests.
