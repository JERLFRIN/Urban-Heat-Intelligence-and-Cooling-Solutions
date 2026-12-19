# Topic Analysis: HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

## 1. Domain & Problem Statement

Rapid urbanization increases surface heat absorption and retention across city neighborhoods, intensifying the **Urban Heat Island (UHI)** effect. Dense building clusters, dark asphalt streets, heat-retaining rooftops, and scarce vegetative canopy elevate daytime and evening temperatures above surrounding cooler areas.

In cities like Bengaluru—and across urban locations users inspect—high heat exposure affects residents, outdoor workers, commuters, and sensitive institutions such as schools and hospitals. However, many heat mapping tools and cooling simulators fall short in practical planning:

1. **Unrealistic "100% Everywhere" Cooling Sliders:** Simulators that let users push tree cover, cool roofs, or shade sliders to `100%` ignore physical ground limits, existing buildings, active roadways, and open-space availability.
2. **Missing Parcel-Level & Feasibility Grounding:** Without linking cooling percentages to real candidate parcels and surface ceilings, users cannot see what is physically achievable or what capacity is blocked.
3. **Rigid Ward-Only Scope vs. Real Place Discovery:** Pre-loaded Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**) provide immediate baseline coverage, but users also want to examine a specific spot they open on Google Maps.
4. **Over-Simplified Single Numbers & Localhost-Only Setups:** Presenting rigid point estimates without feature-driven uncertainty ranges can overstate precision, while running only on `localhost` limits access across phones, tablets, and other devices.

---

## 2. Project Vision & Core Capabilities (HeatLens BLR)

**HeatLens BLR** is a feasibility-aware urban heat intelligence and cooling simulation platform built to run publicly across devices using live weather and open geospatial data, starting with a backend-first build and followed by an animated frontend.

### Key Capabilities
- **Interactive Heat Risk Map & Tiers:** Uses **Leaflet.js** and OpenStreetMap tiles to display areas color-coded into four heat risk severity tiers:
  - **Low:** `< 40`
  - **Moderate:** `40–55.9`
  - **High:** `56–69.9`
  - **Critical:** `>= 70`
  Covers pre-loaded Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**) alongside custom areas.
- **Custom `2 km × 2 km` Area Analysis via Pasted Google Maps Links:** Users paste a Google Maps URL (standard link or short share link such as `maps.app.goo.gl/...`) to extract explicit coordinates or `q=` / `place=` text (following redirects when required without scraping Google Maps data), define a **`2 km × 2 km`** surrounding area (`±1 km` around the resolved point), fetch live **OpenStreetMap Overpass** features (`buildings`, `roads`, `green_spaces`, `schools_hospitals`) and live weather, and receive clear error messages on invalid/ambiguous links or timeouts. A GUI **"Open Google Maps"** button (`target="_blank" rel="noopener noreferrer"`) sits next to the link paste box in the UI so users can open Google Maps in a new tab.
- **Live Weather & Spatial Pipeline:** Fetches live weather metrics (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`) via **WeatherAPI.com** (with **Open-Meteo** available as a local/dev fallback) and live OSM Overpass features for `2 km × 2 km` custom areas, while auto-initializing SQLite tables on startup if starting fresh or restarting.
- **Hotspot Cause Diagnosis:** Calculates a `0–100` hotspot score, UHI temperature uplift (`+°C`), percentage shares for heat drivers (**Building Mass**, **Road & Asphalt**, **Green Deficit**, plus weather/solar factors), `schools_hospitals` counts, and tailored cooling recommendations.
- **Feasibility-Capped Simulation, Parcel Sync & Feature-Driven Ranges:** Enforces physical surface caps on **Tree Planting (`tree_pct`)**, **Cool Roofs (`cool_roof_pct`)**, and **Shade Structures (`shade_pct`)**, reports blocked capacity, syncs sliders with ranked candidate parcels and map clicks, applies diminishing returns without worsening temperature, and provides a **feature-driven low–high range** calculated from that area's actual features, weather/solar/wind conditions, feasibility limits, and selected interventions rather than fixed ranges.
- **Before vs. After & Scenario Comparison:** Compares baseline vs. simulated temperature (`°C`), temperature drop (`-°C`) with its feature-driven range, baseline vs. updated hotspot score (`0–100`), estimated electricity savings (`%`) with its range, selected parcel overlays, and multi-scenario comparisons (`POST /compare`).
- **Public Multi-Device Access & Phased Frontend:** Hosted publicly (frontend + backend with CORS enabled) so it works on any device rather than `localhost` alone. The initial placeholder `index.html` is removed while building the backend first, followed by a new animated frontend featuring a **flying weather-resembling structure** that transitions into the main workspace when clicked or scrolled down.

---

## 3. Target Users & Scenarios

| User / Stakeholder | Goal | How HeatLens BLR Supports Them |
| :--- | :--- | :--- |
| **Urban Planners & Engineers** | Evaluate heat drivers and feasible cooling mixes for wards or `2 km × 2 km` areas. | Provides hotspot scores, driver shares, physical caps, blocked capacity, parcel rankings, before/after metrics, and feature-driven ranges. |
| **Schools, Hospitals & Institutions** | Assess heat exposure near sensitive facilities and identify feasible cooling options. | Surfaces `schools_hospitals` counts and nearby canopy, cool-roof, and shade possibilities. |
| **Community & Civic Advocates** | Ground neighborhood cooling proposals in realistic constraints and live conditions. | Offers transparent feasibility ceilings, scenario comparisons (`POST /compare`), and non-scraping link-based area checks. |
| **Public Users on Any Device** | Check local heat stress and test cooling ideas from phone, tablet, or desktop. | Provides a public web deployment, an **"Open Google Maps"** button opening in a new tab, paste-link custom area analysis, and an animated landing-to-workspace experience. |

---

## 4. Architectural & Design Decisions

### 1. `2 km × 2 km` Custom Area Lookup (Speed-Focused, Targeted Queries)
- Custom locations resolved from Google Maps links span a **`2 km × 2 km`** area (`±1 km` around the resolved location).
- To keep custom queries as fast as possible without multi-mirror loops or heavy fallback chains, Overpass queries target only the needed tags (`buildings`, `roads`, `green_spaces`, `schools_hospitals`) with compact output, a reused `requests.Session`, and a clear timeout.

### 2. Google Maps Link Input + GUI New-Tab Button (No Scraping)
- Google Maps URLs are used solely as location input/routing shortcuts—never scraped for Google Maps data.
- The backend extracts explicit coordinates or `q=` / `place=` text (following redirects when needed) and returns clear, descriptive error messages when a link lacks usable location info, cannot be resolved, or times out.
- In the UI, a GUI **"Open Google Maps"** button (`target="_blank" rel="noopener noreferrer"`) sits right next to the paste input so users can open Google Maps in a new tab, copy a link, and paste it into HeatLens BLR.

### 3. Feature-Driven Low–High Ranges (No Fixed Ranges)
- Alongside primary estimates for temperature drop (`-°C`) and electricity savings (`%`), `scoring.py` computes a **feature-driven low–high range** shaped by the specific area's actual features and conditions (such as building density, road density, green space share, wind speed, solar radiation, humidity, feasibility ceilings, and selected parcels/levers) rather than hardcoded static intervals.
- All cooling calculations preserve diminishing returns and ensure cooling interventions never raise simulated temperature above baseline.

### 4. Public Multi-Device Hosting, Live Data & SQLite Auto-Init
- Deployed publicly across devices (hosted frontend + hosted backend with `CORSMiddleware`) rather than staying restricted to `localhost`.
- Uses **live actual data** (**WeatherAPI.com** for weather, with **Open-Meteo** available as a local/dev fallback, and **OpenStreetMap Overpass** for `2 km × 2 km` custom features) while auto-initializing SQLite tables on startup if `urban_heat.db` is missing or empty on a fresh/restarted environment.

### 5. Backend-First Workflow & Animated Frontend After Core Build
- Removes the placeholder `index.html` upfront so development focuses cleanly on the backend (`fetch_data.py`, `scoring.py`, FastAPI endpoints, and `test_backend.py`).
- Once the backend is ready, builds a new animated frontend featuring a **flying weather-resembling structure** that transitions into the main workspace when the user clicks or scrolls down.

---

## 5. Risks, Trade-Offs & Scope Boundaries

### Key Trade-Offs & Risks
- **`2 km × 2 km` Coverage vs. Overpass Response Time:** A `2 km × 2 km` box covers a substantial urban area, which provides richer local context than a tiny spot but can still experience occasional latency or rate limits (`429`) on public Overpass endpoints during peak traffic.
- **Live Data Dependency on Free/Shared Tiers:** Relying on live external APIs and public cloud free tiers keeps data current and publicly accessible on every device, but requires clear error messages, timeout handling, and auto-initialized SQLite tables across restarts.
- **Google Maps Link Variations:** Shortened links, search queries, or bare links without coordinates or clear place text can fail resolution, so explicit error feedback and the **"Open Google Maps"** button help guide users cleanly.

### MVP vs. Post-MVP Scope
- **In ~10–14 Day MVP:** Pre-loaded Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, **Malleshwaram**), custom `2 km × 2 km` area lookup from pasted Google Maps links + **"Open Google Maps"** button, live weather/Overpass data with SQLite auto-init, `0–100` hotspot score / UHI `+°C` / driver shares / `schools_hospitals` count, feasibility-capped simulation with parcel sync, diminishing returns, feature-driven low–high ranges, before/after & `POST /compare` views, public deployment, and the animated frontend after backend completion.
- **Post-MVP / Phase 2:** CapEx (`₹/m²` or `₹/unit`) and payback estimates, equity/vulnerability weighting, time-of-day/heatwave modes, one-click CSV/JSON/printable exports, and satellite (Landsat 8/9, Sentinel-2 via Google Earth Engine / USGS EarthExplorer) plus **OpenAQ** data.
