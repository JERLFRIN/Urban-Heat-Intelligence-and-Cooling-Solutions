# Datasets & APIs Specification: HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

## 1. Purpose & Selection Criteria

This document lists every external API, geospatial data source, and local project dataset used by **HeatLens BLR** based on `topic-analysis.md` and `requirements.md`.

Because the project uses **live actual data** and must support repeated queries across wards, `2 km × 2 km` custom areas, and public multi-device traffic, APIs and sources are chosen for:
1. **Live & Current / Up-to-Date Coverage:** Real-time weather conditions and live community-maintained map features.
2. **High / High-Volume Call Suitability:** APIs that support frequent programmatic requests (and/or free non-commercial daily allowances, multi-location batching, or self-hosting options) without requiring manual file downloads for every lookup.
3. **Accuracy & Feasibility Grounding:** Coordinates, weather variables (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`), and physical urban features (`buildings`, `roads`, `green_spaces`, `schools_hospitals`) needed for `2 km × 2 km` analysis and physical feasibility ceilings.

---

## 2. Live & High-Frequency APIs and Websites

### A. Weather Data APIs

#### 1. WeatherAPI.com (Primary Live Weather API)
- **Website & Docs:** [https://www.weatherapi.com/](https://www.weatherapi.com/) | [https://www.weatherapi.com/docs/](https://www.weatherapi.com/docs/)
- **Endpoint Pattern:** `https://api.weatherapi.com/v1/current.json?key=<API_KEY>&q=<lat,lng_or_query>`
- **Role in HeatLens BLR:** Primary live weather provider supplying current temperature (`temperature_c`), relative humidity (`relative_humidity_pct`), wind speed (`wind_speed_kmh`), and solar/radiation or atmospheric inputs (`shortwave_radiation_wm2` / related metrics) for pre-loaded Bengaluru wards and `2 km × 2 km` custom areas.
- **Call Volume & Notes:** Supports programmatic JSON queries with per-minute and per-billing-period limits tied to the selected plan. Requires an API key via environment configuration (`WEATHERAPI_KEY`) and should be paired with sensible request pacing and SQLite auto-initialization on startup.

#### 2. Open-Meteo Forecast & Current Weather API (High-Volume Free/Open-Source Weather API & Fallback)
- **Website & Docs:** [https://open-meteo.com/](https://open-meteo.com/) | [https://open-meteo.com/en/docs](https://open-meteo.com/en/docs)
- **Endpoint Pattern:** `https://api.open-meteo.com/v1/forecast?latitude=<lat>&longitude=<lng>&current=temperature_2m,relative_humidity_2m,wind_speed_10m,shortwave_radiation`
- **Role in HeatLens BLR:** Live weather and solar radiation (`shortwave_radiation`) source used as a local/development fallback or alternative high-frequency weather endpoint without requiring an API key for non-commercial use.
- **Call Volume & Notes:** No API key required; supports up to `10,000` free daily API calls for non-commercial use, comma-separated multi-location coordinate queries in a single call, and self-hosting for unlimited calls under CC BY 4.0 attribution.

---

### B. Live Geospatial & Feature APIs

#### 3. OpenStreetMap Overpass API (Live `2 km × 2 km` Urban Features & Parcels)
- **Website & Docs:** [https://wiki.openstreetmap.org/wiki/Overpass_API](https://wiki.openstreetmap.org/wiki/Overpass_API) | [https://dev.overpass-api.de/overpass-doc/en/full_data/bbox.html](https://dev.overpass-api.de/overpass-doc/en/full_data/bbox.html)
- **Endpoint Pattern:** `https://overpass-api.de/api/interpreter` (HTTP `POST` or `GET` with Overpass QL bounding-box `[out:json][timeout:...]` over the `2 km × 2 km` box around `(lat, lng)`).
- **Role in HeatLens BLR:** Queries live OpenStreetMap features over a **`2 km × 2 km`** box (`±1 km` around the resolved location) specifically for needed tags—`buildings`, `roads`, `green_spaces`, and `schools_hospitals`—using a compact query, reused `requests.Session`, and clear timeout to stay fast without multi-mirror loops.
- **Call Volume & Notes:** Public Overpass instances are shared community services and can throttle (`429`) or time out if overloaded; keeping queries tight to the `2 km × 2 km` box and requested tags only helps keep response times fast.

#### 4. OpenStreetMap Standard Tile Layer (Map Base Tiles for Leaflet.js)
- **Website & Docs:** [https://www.openstreetmap.org/](https://www.openstreetmap.org/) | [https://wiki.openstreetmap.org/wiki/Raster_tile_providers](https://wiki.openstreetmap.org/wiki/Raster_tile_providers)
- **Tile URL Pattern:** `https://tile.openstreetmap.org/{z}/{x}/{y}.png`
- **Role in HeatLens BLR:** Renders interactive map tiles inside **Leaflet.js** across pre-loaded Bengaluru wards and `2 km × 2 km` custom areas, overlaid with heat risk tiers (`< 40` Low, `40–55.9` Moderate, `56–69.9` High, `>= 70` Critical) and candidate parcels.
- **Call Volume & Notes:** Subject to OpenStreetMap tile usage policies (proper `User-Agent`/referrers and reasonable traffic); for public multi-device production traffic, consider a dedicated or commercial tile provider if tile volume grows large.

---

### C. User Location Input & Redirect Resolution

#### 5. Google Maps (User Link Input & New-Tab GUI Button Only — No Scraping)
- **Website:** [https://www.google.com/maps](https://www.google.com/maps)
- **Role in HeatLens BLR:** Users click the GUI **"Open Google Maps"** button (`target="_blank" rel="noopener noreferrer"`) to open Google Maps in a new tab, copy a URL (full link or short share link like `https://maps.app.goo.gl/...`), and paste it into HeatLens BLR. `fetch_data.py` resolves redirects if needed and extracts explicit coordinates or `q=` / `place=` text to form the `2 km × 2 km` lookup box, returning a clear error message if invalid/ambiguous or timed out.
- **Strict Rule:** Google Maps is used strictly as a user location input/routing shortcut—never scraped or extracted for map data.

---

## 3. Repository Datasets & Local Persistence

| Source / Path | Type | Role in HeatLens BLR |
| :--- | :--- | :--- |
| `backend/data/pilot_zone.json` | Static JSON (`utf-8-sig` safe) | Committed baseline/fallback zone dataset in the repository. |
| `backend/data/*.geojson` | Static GeoJSON (`utf-8-sig` safe) | Pre-built spatial/parcel datasets supporting Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, **Malleshwaram**). |
| `backend/urban_heat.db` | Local SQLite database | Auto-initializes required tables on startup if missing or empty across fresh starts or container/host restarts. |

---

## 4. Deferred / Post-MVP Data Sources (Not Used in Core ~10–14 Day MVP)

- **Google Earth Engine** ([https://earthengine.google.com/](https://earthengine.google.com/)) & **USGS EarthExplorer** ([https://earthexplorer.usgs.gov/](https://earthexplorer.usgs.gov/)): Landsat 8/9 thermal bands and Sentinel-2 NDVI (Phase 2).
- **OpenAQ** ([https://openaq.org/](https://openaq.org/)): Ground-level air quality station data (Phase 2).
