# Urban Heat Intelligence & Cooling Solutions

A web-based prototype for mapping Urban Heat Island (UHI) hotspots, diagnosing local heat drivers, and simulating cooling interventions for city planners, schools, hospitals, and communities.

## Problem Statement
Map neighbourhood heat hotspots, identify their underlying causes (such as dense buildings, road/asphalt exposure, and limited green cover), and simulate "What-If" cooling interventions (**+Tree Cover**, **Cool Roofs**, and **Shade Structures**) with diminishing returns to estimate temperature drops and electricity savings.

## Team
- **Jerlfrin J G** — **Backend, Data Pipeline & Scoring Engine:** Built the UHI hotspot scoring model, diminishing-returns cooling simulation math, dataset normalization (`pilot_zone.json`), FastAPI REST endpoints (`api.py`), and automated test suite.
- **Gunti Aswini** — **Frontend, Interactive Map & UI:** Developed the Leaflet.js heat map visualization, zone inspection views, and responsive user interface components.
- **Tejaswini Chunduri** — **Frontend, Simulation Controls & UX Flow:** Built the interactive cooling intervention sliders, cause-breakdown cards, and *Before vs. After* impact comparison workflow.

## Collaboration & Branching Workflow
- **`main`**: Verified shared branch holding integrated, tested code and specifications.
- **`backend`**: Backend data loading, normalization, scoring/simulation logic (`backend/scoring.py`), FastAPI endpoints (`backend/api.py`), and tests (`backend/test_backend.py`).
- **`frontend`**: Interactive Leaflet.js map, hotspot cause cards, cooling sliders, and comparison UI.
- **`sdd-specs`**: Specification-driven development docs under `spec/`.
- **`sync-check` (temporary)**: Integration branch used to merge `backend` and `frontend` and verify compatibility before updating `main`.

## Project Structure
- `README.md` — Project overview, team roles, structure, and local setup guide
- `techstack.md` — Project technology stack, tools, and portability guardrails
- `requirements.md` — Functional and technical requirements
- `datasets.md` — Free weather, map, and geospatial data sources
- `topic-analysis.md` — Problem context, target users, and core features
- `spec/` — Specification-driven development files (`01-system-overview.md` through `06-frontend-and-acceptance.md`)
- `backend/` — FastAPI app (`api.py`), scoring and simulation engine (`scoring.py`), data fetch helper (`fetch_data.py`), dataset viewer (`view_dataset.py`), tests (`test_backend.py`), and baseline data (`data/pilot_zone.json`)

## How to Run Locally

### Backend (FastAPI + Uvicorn)
1. Create and activate a virtual environment (`.venv`) and install dependencies (`fastapi`, `uvicorn`, `pandas`, `requests`, and `httpx`/`pytest` for testing).
2. Start the API server from the repository root:
   ```bash
   uvicorn backend.api:app --reload
