# Project Requirements: Urban Heat Intelligence & Cooling Solutions

## 1. Free APIs & Open Data Sources

| Purpose | API / Data Source | Data Provided | Access & Limits |
| :--- | :--- | :--- | :--- |
| **Live & Forecast Weather** | [Open-Meteo API](https://open-meteo.com/) | Real-time air temperature (`temperature_c`), relative humidity (`relative_humidity_pct`), solar radiation (`shortwave_radiation_wm2`), and wind speed (`wind_speed_kmh`) by coordinates. | Free, no API key required for non-commercial use. |
| **Buildings, Roads & Parks** | [OpenStreetMap (Overpass API / Turbo)](https://overpass-turbo.eu/) | Building footprints/counts, road networks, green spaces (parks, grass, wooded areas), and sensitive sites (schools, hospitals). | Free, open-source, no API key required. |
| **Interactive Base Map** | [Leaflet.js](https://leafletjs.com/) + OpenStreetMap Tiles | Zoomable web map for heat zones, clickable cause-breakdown details, and intervention previews. | Free and open-source. |
| **Optional Phase 2: Satellite Heat & Greenery** | [Google Earth Engine](https://earthengine.google.com/) / [USGS EarthExplorer](https://earthexplorer.usgs.gov/) | Landsat 8/9 thermal bands (surface temperature) and Sentinel-2 imagery (NDVI vegetation index). | Optional future expansion; free for students, researchers, and prototypes. |
| **Optional Phase 2: Ground Sensor Context** | [OpenAQ API](https://openaq.org/) | Local ground-station environmental readings to cross-check neighborhood conditions. | Optional future expansion; free with a free API key. |

---

## 2. Software & Tech Stack

### Backend & Data Processing
- **Language & Runtime:** Python `3.10+` (`3.14.5` in the primary development environment) inside a virtual environment (`.venv`) with relative `pathlib.Path` handling and UTF-8 without BOM support (`encoding="utf-8-sig"`).
- **Libraries & Framework:**
  - **FastAPI** + **Uvicorn** — REST API server (`GET /health`, `GET /zones`, `GET /zones/{zone_id}`, `POST /simulate`, `GET /simulate`, `POST /compare`) with Pydantic validation and `CORSMiddleware` enabled.
  - **Pandas** & **Requests** — data fetching (`fetch_data.py`), tabular inspection, and zone normalization.
  - **Python Standard Library (`json`, `pathlib`, `math`, `unittest`)** — hotspot scoring, diminishing-returns cooling simulation (`scoring.py`), and unit tests (`test_backend.py`), alongside `httpx` / `pytest` for endpoint testing.
- **Baseline Data:** `backend/data/pilot_zone.json` committed for offline/fallback reliability and deterministic testing.

### Frontend (Web Dashboard)
- **Core Stack:** HTML5, CSS3, and vanilla JavaScript served locally (e.g., via VS Code **Live Server** or a static server) against `http://127.0.0.1:8000`.
- **Interactive Mapping:** **Leaflet.js** + OpenStreetMap raster tiles for color-coded heat zones and clickable zone details.
- **Simulator & Comparison UI:** Interactive sliders (**+Tree Cover**, **Cool Roofs**, **Shade Structures**), cause-breakdown cards, and *Before vs. After* temperature and electricity-savings displays.

---

## 3. Functional Requirements

1. **Heat Map Visualization:** Display neighborhood/pilot zones color-coded by heat risk/temperature.
2. **Weather & Feature Integration:** Support baseline weather metrics (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`) and urban features (`buildings`, `roads`, `green_spaces`, `schools_hospitals`) via `pilot_zone.json`, Open-Meteo, and Overpass.
3. **Hotspot Cause Breakdown:** Provide a `0–100` hotspot score, UHI temperature uplift (`+°C`), cause-driver percentage shares, sensitive facility counts (`schools_hospitals`), and recommended actions.
4. **Interactive "What-If" Simulator:** Allow users to adjust sliders for:
   - **Tree Planting (`tree_pct`)**
   - **Cool Roofs (`cool_roof_pct`)**
   - **Shade Structures (`shade_pct`)**
5. **Before & After Impact View:** Return and display simulated temperature (`°C`), temperature drop (`-°C`), updated hotspot score, and estimated electricity savings (`%`) with diminishing returns.

---

## 4. Environment & Hosting

- **Local Development:** Windows, Linux, or macOS with Python `3.10+` in `.venv`, VS Code, and Git/GitHub (`main`, `backend`, `frontend`, `sdd-specs`, `sync-check`).
- **Deployment (Optional / Free Tiers):**
  - **Frontend:** GitHub Pages, Vercel, or Netlify
  - **Backend:** Render, Railway, or Hugging Face Spaces
