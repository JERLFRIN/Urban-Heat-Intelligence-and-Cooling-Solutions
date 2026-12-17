# HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

An interactive urban heat monitoring and cooling simulation dashboard for Bengaluru wards. It pairs live weather data cached in SQLite with a Leaflet.js map, local heat-driver breakdowns, cooling intervention sliders, and side-by-side scenario comparisons for city planners, schools, hospitals, and communities.

---

## Live Deployment

| Service | URL | Notes |
| :--- | :--- | :--- |
| **Live Dashboard** | [https://heatlens-ui-team-six.onrender.com/?api=https://430275d760620f.app.lhr.life](https://heatlens-ui-team-six.onrender.com/?api=https://430275d760620f.app.lhr.life) | Connects the Render static frontend to the tunneled local FastAPI backend for live Open-Meteo data |
| **Backend API Health** | [https://430275d760620f.app.lhr.life/health](https://430275d760620f.app.lhr.life/health) | Returns service status, cached zone count, and cache timestamp |

> **Browser & Tunnel Notes:**
> * **Local Tunnel Session:** The `https://430275d760620f.app.lhr.life` URL is backed by a local `localhost.run` tunnel—keep your local FastAPI backend and tunnel terminal running (and your laptop awake) while using or sharing the live link.
> * **Render Fallback Note:** If you switch `?api=` back to `https://heatlens-blr.onrender.com`, Render's free backend can spin down after ~15 minutes of inactivity (~30–60s cold start) and may fall back to cached data when Open-Meteo rate-limits Render's shared IP.
> * **Brave Browser:** If Brave Shields blocks cross-origin requests and shows an **Offline** badge, toggle **Shields DOWN** for the site and refresh.

---

## Problem Statement & Core Capabilities

Urban neighborhoods experience elevated local temperatures due to dense building mass, heat-retaining road/asphalt surfaces, and limited tree canopy. **HeatLens BLR** helps evaluate where heat risk is highest and how targeted cooling measures perform:

- **Ward Heat Monitoring:** Tracks Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**) using Open-Meteo weather data with SQLite WAL caching.
- **Interactive Hotspot Map:** Visualizes ward risk on a Leaflet.js map with a floating severity legend:
  - **Low:** `< 40`
  - **Moderate:** `40 – 55.9`
  - **High:** `56 – 69.9`
  - **Critical:** `>= 70`
- **Hotspot Cause Breakdown:** Highlights primary heat contributors (**Building Mass**, **Road & Asphalt**, and **Green Deficit**) for the selected zone.
- **Cooling Intervention Simulator:** Simulates **+Tree Cover**, **Cool Roofs**, and **Shade Structures** with diminishing returns to estimate temperature drops and cooling impact.
- **Cooling Scenario Comparison:** Compares cooling presets and pinned scenarios side by side below the ward overview table.

---

## Team

| Member | Focus Area | Responsibilities |
| :--- | :--- | :--- |
| **Jerlfrin J G** | Backend & Scoring | UHI scoring, cooling simulation, zone/baseline data handling, FastAPI endpoints, and backend tests |
| **Gunti Aswini** | Frontend & Map | Leaflet.js heat map, zone views, and UI layout |
| **Tejaswini Chunduri** | Frontend & Simulator | Cooling sliders, cause cards, and before/after comparisons |

---

## Branches & Workflow

| Branch | Purpose |
| :--- | :--- |
| **`sdd-specs`** | Active branch holding SDD specs (`spec/`), full-stack implementation, and live Render deployment source |
| **`main`** | Baseline repository branch |

*(Earlier feature and prototype branches—`backend`, `frontend`, and `sdd-prototype`—have been consolidated and cleaned up.)*

---

## Repository Structure

| Path | Description |
| :--- | :--- |
| `README.md` | Project overview, live links, team roles, architecture, and setup guide |
| `DEPLOYMENT_AND_TESTING.md` | Deployment and testing notes |
| `Procfile` / `render.yaml` | Process and Render service deployment configuration |
| `requirements.txt` | Python dependencies for the backend service |
| `techstack.md` | Technology stack, tools, and portability guardrails |
| `requirements.md` | Functional and technical requirements |
| `datasets.md` | Weather, map, and geospatial data sources |
| `topic-analysis.md` | Problem context, target users, and core features |
| `spec/` | Specification-driven development docs (`01-system-overview.md` through `06-frontend-and-acceptance.md`) |
| `backend/` | FastAPI app (`api.py`), scoring/simulation engine (`scoring.py`), weather fetch helper (`fetch_data.py`), dataset viewer (`view_dataset.py`), unit tests (`test_backend.py`), and baseline data (`data/pilot_zone.json`) |
| `sdd_ui/` | Static web frontend (`index.html`, `app.js`, `styles.css`) |

---

## Running Locally

### 1. Start the Backend (FastAPI + Uvicorn)
From the repository root in PowerShell:

```powershell
cd D:\Urban-Heat-Intelligence-and-Cooling-Solutions
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH = "."
uvicorn backend.api:app --reload --host 127.0.0.1 --port 8000
