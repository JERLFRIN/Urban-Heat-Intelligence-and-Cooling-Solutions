# Project Requirements: Urban Heat Intelligence & Cooling Solutions

## 1. Free APIs & Open Data Sources

| Purpose | API / Data Source | Data Provided | Access & Limits |
| :--- | :--- | :--- | :--- |
| **Live & Forecast Weather** | [Open-Meteo API](https://open-meteo.com/) | Real-time air temperature, humidity, solar radiation, and wind speed by coordinates. | Free, no API key required for non-commercial use. |
| **Satellite Heat & Greenery** | [Google Earth Engine](https://earthengine.google.com/) / [USGS EarthExplorer](https://earthexplorer.usgs.gov/) | Landsat 8/9 thermal bands (surface temperature) and Sentinel-2 imagery (NDVI vegetation index). | Free for students, researchers, and prototypes. |
| **Buildings, Roads & Parks** | [OpenStreetMap (Overpass API)](https://overpass-turbo.eu/) | Building footprints, road networks, parking lots, schools, hospitals, and park boundaries. | Free, open-source, no API key required. |
| **Interactive Base Map** | [Leaflet.js](https://leafletjs.com/) + OpenStreetMap Tiles | Zoomable web map for heat overlays and clickable neighborhood zones. | Free and open-source. |
| **Ground Sensor Context** | [OpenAQ API](https://openaq.org/) | Local ground-station environmental readings to cross-check neighborhood conditions. | Free with a free API key. |

---

## 2. Software & Tech Stack

### Backend & Geospatial Processing
- **Language:** Python 3.10+
- **Libraries:**
  - `requests` — fetch live weather and OpenStreetMap feature data
  - `geopandas` & `shapely` — process neighborhood boundaries, buildings, and green spaces
  - `rasterio` — extract temperature values from satellite thermal GeoTIFF files
  - `pandas` & `numpy` — calculate heat scores and cooling simulation formulas
- **Web Framework:** FastAPI or Flask (serves processed map data and simulation endpoints)

### Frontend (Web Dashboard)
- **Mapping:** Leaflet.js (with `Leaflet.draw` for selecting custom zones)
- **UI & Charts:** HTML/CSS/JavaScript (or React) + Chart.js for *Before vs. After* comparisons

---

## 3. Functional Requirements

1. **Heat Map Visualization:** Display neighborhood zones color-coded from cool (blue/green) to hot (orange/red).
2. **Live Weather Integration:** Pull real-time ambient temperature and solar radiation from Open-Meteo for the selected location.
3. **Hotspot Cause Breakdown:** Clicking a zone shows:
   - Percentage of built-up/impervious area (buildings and roads)
   - Percentage of green cover (parks, grass, tree canopy)
   - Estimated temperature uplift above the city baseline (e.g., `+3.5°C`)
4. **Interactive "What-If" Simulator:** Allow users to adjust sliders for:
   - **Tree Planting (% canopy increase)**
   - **Cool Roofs (% reflective roof coverage)**
   - **Shade Structures (area covered)**
5. **Before & After Impact Card:** Calculate and display the predicted temperature drop (`-°C`) and estimated cooling energy savings (`%`).

---

## 4. Environment & Hosting

- **Local Development:** Windows, Linux, or macOS with 8 GB+ RAM and ~2–5 GB free disk space for pilot city map extracts.
- **Deployment (Free Tiers):**
  - **Frontend:** GitHub Pages, Vercel, or Netlify
  - **Backend:** Render, Railway, or Hugging Face Spaces
