# Topic Analysis: HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

## 1. Domain & Problem Space

Urban areas absorb and retain more heat than surrounding rural or vegetated areas—a phenomenon known as the **Urban Heat Island (UHI)** effect. Dense building mass, dark asphalt road networks, low-albedo roofs, and insufficient tree canopy trap incoming solar radiation during the day and release stored heat slowly after sunset.

In rapidly growing Indian cities such as Bengaluru, high building density, commercial/residential cooling loads, and changing land cover intensify daytime and evening heat stress. Vulnerable groups—including children near schools, patients and staff around hospitals, elderly residents, outdoor workers, and lower-income households with limited mechanical cooling—bear disproportionate health and economic impacts.

### Core Gaps in Conventional Heat Dashboards & Simulators
1. **Unconstrained "100% Fix" Sliders:** Basic what-if tools often let users drag tree cover, cool roofs, or shade sliders to `100%` across an entire ward or neighborhood, implicitly assuming building demolition, planting on active carriageways, or placing interventions on ineligible surfaces.
2. **Lack of Parcel-Level Grounding:** Abstract percentage sliders do not show *where* on the ground trees, cool roofs, or shade structures can actually go or which candidate parcels are being selected.
3. **Rigid Ward-Only Scope vs. Real User Needs:** Pre-loaded city wards (such as **Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**) provide fast, deterministic baselines, but real users also want to inspect a specific neighborhood, campus, or street they find on Google Maps.
4. **External API Fragility on Free/Shared Hosting:** Live weather and geospatial APIs can experience rate limits (`429`), transient timeouts, or variable response times when hit repeatedly by multiple users.

---

## 2. Project Concept & Solution Design (HeatLens BLR)

**HeatLens BLR** addresses these gaps through a **feasibility-aware urban heat intelligence and cooling simulation platform** built around three core ideas:

1. **Diagnose Before Prescribing:** Quantify heat risk on a `0–100` hotspot scale with severity tiers (**Low** `< 40`, **Moderate** `40–55.9`, **High** `56–69.9`, **Critical** `>= 70`), calculate UHI temperature uplift (`+°C`), and attribute heat stress to structural and environmental drivers (**Building Mass**, **Road & Asphalt**, **Green Deficit**, and weather/solar exposure) alongside nearby `schools_hospitals` counts.
2. **Enforce Physical Surface Ceilings & Candidate Parcels:** Bound **Tree Planting (`tree_pct`)**, **Cool Roofs (`cool_roof_pct`)**, and **Shade Structures (`shade_pct`)** by realistic surface budgets and ranked candidate parcels (parks, verges, medians, eligible roofs, walkways, transit stops, and sensitive frontages), explicitly reporting blocked or unfeasible capacity.
3. **Bridge Pre-Loaded Wards & Pasted Google Maps Links:** Combine fast, deterministic data for Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**) with a custom-area workflow where users paste a Google Maps URL (full or short share link) to resolve coordinates/place text and analyze a local bounding box using open geospatial and cached weather sources—without scraping Google Maps data.

---

## 3. Target Personas & Use Cases

| User Group | Primary Needs | How HeatLens BLR Helps |
| :--- | :--- | :--- |
| **City Planners & Municipal Engineers** | Compare ward heat drivers and allocate cooling budgets across realistic spaces without demolitions or traffic disruptions. | Displays ward hotspot scores, driver shares, feasibility caps, ranked parcels, and before/after temperature and electricity-savings estimates. |
| **Schools, Hospitals & Campuses** | Protect heat-sensitive populations and outdoor/entry paths near high-exposure facilities. | Highlights `schools_hospitals` counts, nearby shade/canopy/roof candidates, and localized cooling impacts. |
| **Community & Environmental Groups** | Advocate for equitable, evidence-backed neighborhood cooling interventions. | Provides transparent physical feasibility limits, parcel selection counts, blocked capacity metrics, and scenario comparisons (`POST /compare`). |
| **General Users Anywhere** | Evaluate heat conditions and cooling possibilities for a specific place they already found on Google Maps. | Accepts pasted Google Maps links to define a local analysis area, fetch cached/live weather and OSM features, and run what-if simulations. |

---

## 4. Technical & Architectural Themes

### Data Ingestion, Caching & Fallback Strategy
- **Weather Telemetry:** Uses **WeatherAPI.com** for baseline weather metrics (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`) behind a SQLite TTL cache (`urban_heat.db`, e.g., `900s`) with history fallback to mitigate shared-IP rate limits (`429`), while keeping **Open-Meteo** as a local/dev fallback.
- **Spatial & Parcel Data:** Pairs pre-built ward GeoJSON files (`backend/data/*.geojson`) and committed baseline fallback data (`backend/data/pilot_zone.json`) with **OpenStreetMap Overpass** lookups (with caching) for custom areas to extract `buildings`, `roads`, `green_spaces`, and `schools_hospitals`.
- **Reliability & Hygiene:** Uses relative `pathlib.Path` paths, `encoding="utf-8-sig"` BOM tolerance, guards against zero/missing values and `NaN`/`Infinity`, and surfaces clear errors on bad links or upstream timeouts.

### Feasibility, Scoring & Diminishing-Returns Modeling
- **Physical Caps & Parcel Ranking:** Computes ceiling percentages from land/surface constraints, reports blocked capacity, ranks candidate parcels by area, proximity to `schools_hospitals`, and encroachment risk, and synchronizes slider limits with parcel selection and map clicks.
- **Diminishing Returns:** Models tapering marginal cooling as intervention coverage grows, ensuring adding cooling never worsens simulated temperature and outputting before/after `°C`, `-°C` drop, updated `0–100` score, and estimated electricity savings (`%`).

### Application Layer & Delivery
- **Backend API:** **FastAPI** + **Uvicorn** with **Pydantic** validation and `CORSMiddleware` across `GET /health`, `GET /zones`, `GET /zones/{zone_id}`, `POST /simulate`, `GET /simulate`, and `POST /compare`, verified via `test_backend.py` (`unittest` / `pytest` / `httpx`).
- **Frontend UI:** HTML5, CSS3, vanilla JavaScript, and **Leaflet.js** + OpenStreetMap tiles for color-coded heat zones, parcel overlays, sliders, cause cards, link input, and before/after comparisons.
- **Deployment Targets:** Designed to run locally in a Python `3.10+` `.venv` (e.g., `3.14.5`) and deploy on free-tier hosting (GitHub Pages, Vercel, or Netlify for frontend; Render, Railway, or Hugging Face Spaces for backend).

---

## 5. Scope Boundaries, Risks & Evolution

### MVP Scope (~10–14 Days) vs. Later Upgrades
- **In MVP:** Interactive Leaflet map, pre-loaded Bengaluru wards, pasted Google Maps link custom-area lookup, SQLite TTL weather caching + OSM/GeoJSON/fallback data, `0–100` hotspot scoring and UHI `+°C` / driver attribution, feasibility-capped `tree_pct` / `cool_roof_pct` / `shade_pct` simulation with parcel sync and diminishing returns, before/after comparison, scenario comparison, and automated backend tests.
- **Deferred Beyond MVP:** Rupee CapEx/payback estimation (`₹/m²` or `₹/unit`), equity/vulnerability weighting, time-of-day/heatwave modes, one-click CSV/JSON/printable exports, and Phase 2 satellite (Landsat 8/9, Sentinel-2 via Google Earth Engine / USGS EarthExplorer) and ground-sensor (OpenAQ) integrations.

### Key Technical Risks to Monitor
- **Google Maps URL Variations:** Links may contain `@lat,lng`, query parameters, place slugs, or short redirects (`maps.app.goo.gl/...`)—requiring layered parsing, geocoding fallback, and graceful validation messages when coordinates cannot be resolved.
- **Overpass Latency & Rate Limits on Custom Areas:** Live Overpass queries for arbitrary pasted locations can be slower or throttled compared to pre-built ward GeoJSONs—making local SQLite caching, bounded search radii, and fallback handling essential.
- **Physical Realism of Cooling Estimates:** Simplified empirical/diminishing-returns models provide planning estimates rather than full microclimate CFD simulations, so documentation and UI labels should frame outputs as feasibility-bounded planning estimates.
