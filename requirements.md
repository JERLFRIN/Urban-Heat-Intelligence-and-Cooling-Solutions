# Requirements Specification: HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

## 1. Purpose & Scope

This document defines the functional, data, simulation, API, UI, quality, and scope boundaries for the **~10–14 day MVP** of **HeatLens BLR**. HeatLens BLR upgrades the existing repository in place to provide feasibility-aware urban heat diagnostics and cooling simulations across pre-loaded Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**) as well as custom areas supplied via pasted **Google Maps links**.

---

## 2. Functional Requirements

### FR-1: Interactive Hotspot Map & Zone Inspection
- The web UI shall render an interactive map (**Leaflet.js** + OpenStreetMap tiles) displaying areas color-coded across four heat risk tiers:
  - **Low:** `< 40`
  - **Moderate:** `40–55.9`
  - **High:** `56–69.9`
  - **Critical:** `>= 70`
- The application shall provide pre-loaded data for **Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram** so users can select and inspect them immediately.
- Clicking a zone or candidate parcel on the map shall synchronize the zone details panel, cause breakdown, feasibility caps, parcel selection, and simulation outputs.

### FR-2: Custom-Area Analysis via Pasted Google Maps Link
- The web UI and backend shall allow a user to paste a Google Maps URL—including standard URLs containing `@lat,lng` or `/place/...`, query parameter links, or short share URLs such as `https://maps.app.goo.gl/...`—to analyze a custom area outside the pre-loaded Bengaluru wards.
- The link resolver/parser shall follow redirects when needed to resolve short share links, extract latitude and longitude when present, and fall back to geocoding when only a place name/query is present.
- Given resolved coordinates `(lat, lng)`, the system shall define a local analysis area/bounding box around that location and query weather and **OpenStreetMap Overpass** features/parcels without scraping or extracting Google Maps content.
- If a URL is malformed, unresolvable, missing location data, or causes an upstream timeout, the system shall return a clear, non-crashing error message to the user.

### FR-3: Weather & Urban Feature Data Pipeline
- The backend shall retrieve baseline weather metrics (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`) from **WeatherAPI.com** through a SQLite TTL cache (`urban_heat.db`, default `900s`) with historical fallback to avoid rate-limit (`429`) failures, using **Open-Meteo** as a local/development fallback.
- The backend shall combine pre-built ward GeoJSON files (`backend/data/*.geojson`), committed fallback data (`backend/data/pilot_zone.json`), and **OpenStreetMap Overpass** lookups (with caching) for custom areas to obtain `buildings`, `roads`, `green_spaces`, and `schools_hospitals`.
- Data loaders shall use relative `pathlib.Path` paths, read JSON/GeoJSON safely with `encoding="utf-8-sig"`, and guard against zero values, missing fields, `NaN`/`Infinity`, and division-by-zero.

### FR-4: Hotspot Cause Diagnosis & Recommendations
- For any pre-loaded ward or resolved custom area, the scoring engine shall compute:
  - A deterministic **`0–100` hotspot score** and corresponding risk tier.
  - **Urban Heat Island (UHI) temperature uplift (`+°C`)** relative to baseline/ambient reference conditions.
  - Percentage shares of heat drivers—including **Building Mass**, **Road & Asphalt**, and **Green Deficit** (alongside solar/weather contributions)—summing to `100%` within standard rounding tolerance.
  - Nearby `schools_hospitals` count and actionable cooling suggestions tailored to the dominant heat drivers.

### FR-5: Feasibility-Capped Simulation & Parcel Synchronization
- The simulation engine shall evaluate three cooling levers:
  - **Tree Planting (`tree_pct`)**
  - **Cool Roofs (`cool_roof_pct`)**
  - **Shade Structures (`shade
