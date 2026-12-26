# HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

**HeatLens BLR** is a live, full-stack urban heat island (UHI) intelligence and cooling simulation platform built for Bengaluru wards—and extendable to any location via Google Maps links. It combines real-time weather data, OpenStreetMap urban geometry, and dynamic physical feasibility caps to help planners and citizens visualize heat drivers and simulate realistic cooling interventions.

---

## Live Public Deployment

| Service | Platform | Live URL |
| :--- | :--- | :--- |
| **Web Application (Frontend)** | Cloudflare Workers (Static Assets) | [https://urban-heat-intelligence-and-cooling-solutions.jerlfrinjg.workers.dev](https://urban-heat-intelligence-and-cooling-solutions.jerlfrinjg.workers.dev) |
| **FastAPI Backend** | Vercel (Serverless Python) | [https://urban-heat-intelligence-and-cooling.vercel.app](https://urban-heat-intelligence-and-cooling.vercel.app) |
| **Interactive API Docs** | Swagger UI (OpenAPI 3.1) | [https://urban-heat-intelligence-and-cooling.vercel.app/docs](https://urban-heat-intelligence-and-cooling.vercel.app/docs) |
| **API Health Check** | FastAPI `/health` | [https://urban-heat-intelligence-and-cooling.vercel.app/health](https://urban-heat-intelligence-and-cooling.vercel.app/health) |

*Works seamlessly across desktop, Android, and iOS browsers over automatic HTTPS with strict CORS protection.*

---

## Key Features

* **Full-Screen Map & Frosted-Glass Floating Workspace:** Interactive Leaflet.js map with a glassmorphic floating dock, slide-in drawers, condition-reactive animated weather widget, and mobile-optimized bottom dock (`100dvh` viewport support).
* **Live Open-Meteo Weather & SQLite TTL Caching:** Fetches real-time temperature, humidity, shortwave radiation, and wind speed for 5 pilot Bengaluru wards (**Kengeri, Indiranagar, Jayanagar, Whitefield, and Malleshwaram**) with automatic 15-minute SQLite TTL caching and graceful offline fallbacks.
* **Accurate Heat Cause Breakdown:** Quantifies each ward's heat drivers (**Building Mass**, **Road & Asphalt**, and **Green/Canopy Deficit**) as normalized percentages summing to 100%, alongside sensitive site counts (schools & hospitals).
* **Dynamic Area-Based Feasibility Caps:** Automatically computes realistic physical upper limits (`max_tree_pct`, `max_cool_roof_pct`, `max_shade_pct`) per ward and custom location based on urban density and bounding box area, with live **Cap Reached** badges on sliders.
* **Real OpenStreetMap Cooling Overlays:** Queries and caches real building footprints, road networks, and open spaces via the Overpass API (`GET /zones/{zone_id}/geometry`) so simulated Cool Roofs, Shade Corridors, and Tree Canopies render along actual streets and structures (with deterministic seeded fallback on Overpass timeouts).
* **Candidate Site Targeting (`T` / `R` / `S`):** Clickable on-map markers for **Tree Planting**, **Cool Roof**, and **Shade Structure** target sites with site-specific feasibility caps and one-click **Reset to Ward-Wide**.
* **Before / After / Diff Map Modes & Scenario Comparison:** Toggle between baseline heat, simulated cooling, and a numeric **Diff View** strip. Compare preset packages or pin up to 5 custom intervention mixes side by side.
* **Analyze Any Location via Google Maps Link:** Paste a full Google Maps URL, short link, or raw `lat, lon` coordinates (`POST /zones/from-link`) to fetch live weather, calculate custom feasibility caps, and simulate cooling anywhere.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.12+, FastAPI, Uvicorn, Pydantic v2, SQLite (WAL / TTL cache) |
| **Frontend** | Vanilla HTML5, CSS3 (Glassmorphism, GPU-composited animations), JavaScript (ES6+), Leaflet.js |
| **External APIs** | Open-Meteo Forecast API (weather), OpenStreetMap Overpass API (urban geometry), Nominatim (geocoding) |
| **Testing** | Python `unittest`, FastAPI `TestClient` (24 passing unit tests) |
| **Hosting** | Vercel Hobby (FastAPI Serverless) + Cloudflare Workers Static Assets (`sdd_ui/`) |

---

## Project Structure

```text
Urban-Heat-Intelligence-and-Cooling-Solutions/
├── main.py                      # Zero-config Vercel FastAPI entrypoint (sets /tmp SQLite path)
├── wrangler.jsonc               # Cloudflare Workers static asset config (serves sdd_ui/ only)
├── requirements.txt             # Python dependencies
├── backend/
│   ├── api.py                   # FastAPI routes, CORS, Google Maps link parser, Overpass geometry cache
│   ├── scoring.py               # UHI scoring, cause breakdown, dynamic feasibility caps, cooling simulation
│   ├── database.py              # SQLite schema, TTL caching, weather history
│   ├── fetch_live_data.py       # Open-Meteo & Overpass data fetchers
│   ├── data/pilot_zone.json     # Seeded data for 5 Bengaluru pilot wards
│   └── test_backend.py          # 24 unit tests (scoring, caching, custom links, OSM geometry)
├── sdd_ui/
│   ├── index.html               # Full-screen map workspace & floating drawers
│   ├── styles.css               # Frosted-glass UI, animations, responsive mobile dock
│   └── app.js                   # Leaflet map, OSM intervention overlays, simulator & API client
└── spec/                        # Specification-Driven Development (SDD) documents (01–07)
