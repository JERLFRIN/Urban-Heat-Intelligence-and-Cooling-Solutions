# Spec 01: Domain, Google Maps Link Resolution & Live Data Pipeline (`fetch_data.py`)

## 1. Purpose
Define how **HeatLens BLR** resolves user-supplied locations, builds `2 km × 2 km` custom analysis areas, retrieves live weather and spatial features, auto-initializes SQLite, and handles errors safely without scraping Google Maps.

## 2. Pre-Loaded Bengaluru Wards & Fallback Data
- Supported pre-loaded wards:
  - **Kengeri**
  - **Indiranagar**
  - **Jayanagar**
  - **Whitefield**
  - **Malleshwaram**
- Local data files in `backend/data/`:
  - `backend/data/pilot_zone.json` (committed fallback/baseline JSON)
  - `backend/data/*.geojson` (pre-built ward spatial/parcel datasets)
- All file paths must use `pathlib.Path` relative to project modules, and all JSON/GeoJSON/text reads/writes must support `encoding="utf-8-sig"`.

## 3. Google Maps Link Parsing & Resolution (No Scraping)
- Input accepts pasted Google Maps URLs, including standard URLs (`@lat,lng`, `/place/...`, query params like `q=`) and short share URLs (`https://maps.app.goo.gl/...`).
- Follow HTTP redirects when required (with explicit timeout and safe URL/scheme checks) to reveal the destination URL.
- Extract **explicit coordinates** (`lat`, `lng`) or **explicit `q=` / `place=` text**.
- **Strict Non-Scraping Rule:** Never scrape, parse proprietary map tiles/listings, or extract data from Google Maps pages.
- **Error Handling:** If the URL is empty/malformed, lacks usable coordinates or `q=`/`place=` info, fails redirect resolution, or times out, return a clear, descriptive error message (and appropriate HTTP error status in the API) without crashing.

## 4. `2 km × 2 km` Custom Area Bounding Box
- For custom coordinates `(lat, lng)`, construct a **`2 km × 2 km`** bounding box (`±1 km` north/south and `±1 km` east/west around `(lat, lng)`).
- Compute latitude delta and longitude delta accurately using Earth radius / cosine of latitude so the box spans approximately `2 km` north-to-south and `2 km` east-to-west.

## 5. Live Weather & Targeted Overpass Spatial Queries
- **Primary Live Weather:** **WeatherAPI.com** (`current.json`) returning:
  - `temperature_c`
  - `relative_humidity_pct`
  - `shortwave_radiation_wm2`
  - `wind_speed_kmh`
- **Dev/Fallback Weather:** **Open-Meteo** forecast/current endpoint returning equivalent weather & solar radiation metrics.
- **Live Spatial Features (`2 km × 2 km` box):** Query **OpenStreetMap Overpass API** for only the needed categories:
  - `buildings`
  - `roads`
  - `green_spaces`
  - `schools_hospitals`
- Keep Overpass queries fast and lean: target only needed tags, request compact JSON output, use a short explicit timeout, and reuse a `requests.Session` (do not add multi-mirror retry loops or heavy fallback chains).

## 6. SQLite Auto-Initialization & Numerical Guardrails
- SQLite database at `backend/urban_heat.db` must **auto-initialize** required tables on startup if the database file or tables are missing or empty (such as on fresh deploys or container restarts).
- Guard against missing keys, `None`, zero `green_spaces`, zero `schools_hospitals`, `0 km/h` wind speed, division by zero, and `NaN` or `Infinity`.
