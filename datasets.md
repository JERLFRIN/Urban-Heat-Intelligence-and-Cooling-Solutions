# Datasets & APIs: Low-Effort Stack for Urban Heat Intelligence

## 1. Recommended Core Stack (Minimal Feature Engineering)

To build a clean, working prototype quickly without complex satellite image processing, use these three free sources:

| Role | Source | Link | Why Use It |
| :--- | :--- | :--- | :--- |
| **Live & Historical Weather** | **Open-Meteo API** | [open-meteo.com](https://open-meteo.com/) | Returns clean JSON/CSV weather data (`temperature_2m`, `relative_humidity_2m`, `shortwave_radiation`, `wind_speed_10m`) for any coordinates. No API key required for non-commercial use. |
| **Buildings, Roads & Parks** | **OpenStreetMap (Overpass API / Turbo)** | [overpass-turbo.eu](https://overpass-turbo.eu/) | Provides ready-made counts and geometries for buildings, roads, parks, grass, and wooded areas in any bounding box—ideal for explaining *why* a hotspot is hot. |
| **Interactive Web Map** | **Leaflet.js + OSM Tiles** | [leafletjs.com](https://leafletjs.com/) | Lightweight, open-source map library for plotting color-coded heat zones, clickable breakdown cards, and simulation sliders. |

---

## 2. How Each Source Maps to Project Features

### A. Map the Heat (Baseline + Local Uplift)
- **Open-Meteo** provides the real-time ambient temperature and solar radiation for your pilot neighborhood.
- **OpenStreetMap** density (buildings and roads vs. green spaces) adjusts the baseline temperature to estimate local Urban Heat Island (UHI) hotspots.

### B. Spot the Causes (Hotspot Breakdown Card)
Querying OpenStreetMap for a neighborhood bounding box gives straightforward, explainable metrics without manual image labeling:
- **Built-up / Impervious Features:** `way["building"]`, `way["highway"]`
- **Green / Cooling Features:** `way["leisure"="park"]`, `way["landuse"="grass"]`, `way["natural"="wood"]`
- **Vulnerable Sites:** `amenity="school"`, `amenity="hospital"`

### C. Simulate Cooling Fixes ("What-If" Tool)
Use clean, adjustable formulas on top of the extracted neighborhood stats:
- **Tree Planting (`+X%` canopy):** Reduces local temperature via shade and evapotranspiration.
- **Cool Roofs (`+Y%` building roofs):** Applies solar reflectance cooling proportional to the neighborhood's building count/area.
- **Shade Structures:** Reduces pedestrian heat exposure in high-road/transit zones.

---

## 3. Step-by-Step Build Workflow

1. **Select One Pilot Zone:** Pick a small neighborhood (~1.5 km × 1.5 km bounding box) to keep API queries fast.
2. **Fetch Weather Data:** Request current temperature, humidity, and solar radiation from Open-Meteo using the zone's center latitude and longitude.
3. **Fetch Urban Features:** Query Overpass API for buildings, roads, parks, and vulnerable locations inside the bounding box.
4. **Compute Heat & Simulation Scores:** Combine weather baseline + built-to-green ratio in Python (`requests`, `pandas`) to output current hotspot temperature and simulated post-intervention temperature.
5. **Visualize on Leaflet.js:** Render the neighborhood grid/zones on a Leaflet map with popups and sliders for trees, cool roofs, and shade.

---

## 4. Optional Future Upgrades (Phase 2)

Once the core prototype is running, you can layer in heavier geospatial datasets if needed:
- **Satellite Surface Temperature & Vegetation:** [Google Earth Engine](https://earthengine.google.com/) or [USGS EarthExplorer](https://earthexplorer.usgs.gov/) (Landsat 8/9 thermal bands and Sentinel-2 NDVI composites).
- **Local Air & Station Context:** [OpenAQ API](https://openaq.org/) for nearby ground-station readings.
