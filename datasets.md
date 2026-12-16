# Datasets & APIs: Low-Effort Stack for Urban Heat Intelligence

## 1. Recommended Core Stack (Minimal Feature Engineering)

To build a clean, working prototype quickly without complex satellite image processing, use these free sources alongside the committed baseline dataset (`backend/data/pilot_zone.json`):

| Role | Source | Link | Why Use It |
| :--- | :--- | :--- | :--- |
| **Live & Historical Weather** | **Open-Meteo API** | [open-meteo.com](https://open-meteo.com/) | Returns clean weather data (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`) for coordinates. No API key required for non-commercial use. |
| **Buildings, Roads & Parks** | **OpenStreetMap (Overpass API / Turbo)** | [overpass-turbo.eu](https://overpass-turbo.eu/) | Provides feature counts and geometries for buildings, roads, parks, grass, wooded areas, and sensitive sites in a bounding box to explain *why* a hotspot is hot. |
| **Interactive Web Map** | **Leaflet.js + OSM Tiles** | [leafletjs.com](https://leafletjs.com/) | Lightweight, open-source map library for plotting color-coded heat zones, clickable breakdown cards, and simulation sliders. |

---

## 2. How Each Source Maps to Project Features

### A. Map the Heat (Baseline + Local Uplift)
- **Open-Meteo** (or baseline values in `backend/data/pilot_zone.json`) provides ambient temperature and solar radiation for the zone.
- **Urban features** (buildings, roads, and green spaces) adjust the baseline temperature to estimate local Urban Heat Island (UHI) uplift (`+°C`) and a `0–100` hotspot score.

### B. Spot the Causes (Hotspot Breakdown Card)
Querying OpenStreetMap (or reading normalized `urban_features` from `pilot_zone.json`) gives straightforward, explainable metrics without manual image labeling:
- **Built-up / Impervious Features:** `buildings`, `roads` (`way["building"]`, `way["highway"]`)
- **Green / Cooling Features:** `green_spaces` (`way["leisure"="park"]`, `way["landuse"="grass"]`, `way["natural"="wood"]`)
- **Vulnerable Sites:** `schools_hospitals` (`amenity="school"`, `amenity="hospital"`)

### C. Simulate Cooling Fixes ("What-If" Tool)
Use deterministic, bounded formulas with diminishing returns on top of the zone's baseline and urban features:
- **Tree Planting (`tree_pct`):** Reduces local heat via canopy shade and cooling effects.
- **Cool Roofs (`cool_roof_pct`):** Applies solar reflectance cooling and supports cooling energy savings.
- **Shade Structures (`shade_pct`):** Mitigates heat exposure along streets, walkways, and exposed areas.

---

## 3. Step-by-Step Build Workflow

1. **Start With the Committed Pilot Dataset:** Use `backend/data/pilot_zone.json` (read with UTF-8 BOM tolerance) so normalization, scoring (`scoring.py`), FastAPI endpoints (`api.py`), and tests (`test_backend.py`) run immediately and reliably offline.
2. **Fetch Weather Data (`fetch_data.py`):** Query Open-Meteo for temperature, humidity, solar radiation, and wind speed using the zone's center coordinates.
3. **Fetch Urban Features (`fetch_data.py`):** Query Overpass API for buildings, roads, green spaces, and schools/hospitals inside the zone bounding box (`bbox`).
4. **Compute Heat & Simulation Scores:** Run scoring and diminishing-returns cooling simulation in Python (`requests`, `pandas`, and standard library) and expose results via FastAPI.
5. **Visualize on Leaflet.js:** Render the zone(s) on a Leaflet map with cause-breakdown details and interactive sliders for trees, cool roofs, and shade.

---

## 4. Optional Future Upgrades (Phase 2)

Once the core prototype is running, you can optionally layer in additional sources without blocking core functionality:
- **Satellite Surface Temperature & Vegetation:** [Google Earth Engine](https://earthengine.google.com/) or [USGS EarthExplorer](https://earthexplorer.usgs.gov/) (Landsat 8/9 thermal bands and Sentinel-2 NDVI composites).
- **Local Air & Station Context:** [OpenAQ API](https://openaq.org/) for nearby ground-station readings.
