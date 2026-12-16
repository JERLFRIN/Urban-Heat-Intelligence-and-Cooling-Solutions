# 01 — System Overview, Architecture & Workflow

## 1.1 Product Vision & Problem Context
Urban areas experience elevated temperatures relative to surrounding rural or vegetated areas—the **Urban Heat Island (UHI)** effect—due to heat-retaining surfaces (dark asphalt roads, concrete/metal buildings) and limited cooling canopy/green spaces. This tool helps city planners, researchers, and community stakeholders:
1. **Identify Hotspots:** Highlight neighborhoods or zones with elevated heat risk (`0–100` score) and local temperature uplift (`+°C`) above baseline ambient weather.
2. **Diagnose Root Causes:** Show why a zone is hot using relative shares of heat drivers (`building_mass_pct`, `road_asphalt_pct`, `green_deficit_pct`) and sensitive site counts (`schools_hospitals`).
3. **Simulate Cooling Interventions:** Test "What-If" cooling strategies (**Tree Cover**, **Cool Roofs**, **Shade Structures**) with realistic diminishing returns to estimate temperature reduction (`-°C`), updated hotspot scores, and electricity savings (`%`).

## 1.2 Two-Computer Parallel Workflow & Branching Model
- **`main`**: Protected/verified integration branch holding tested, agreed-upon project code and specifications.
- **`backend` (Computer 1)**: Owns data normalization (`pilot_zone.json`), hotspot scoring, cooling simulation (`backend/scoring.py`), FastAPI endpoints (`backend/api.py`), and automated tests (`backend/test_backend.py`).
- **`frontend` (Computer 2)**: Owns the interactive Leaflet.js map, hotspot cause cards, cooling sliders, and *Before vs. After* comparison UI.
- **`sdd-specs`**: Dedicated branch for authoring and refining specification documents under `spec/`.
- **`sync-check` (temporary)**: Short-lived integration branch created from `main` to merge `origin/backend` and `origin/frontend` together and verify full compatibility before merging into `main`.

## 1.3 Portability & Offline Resilience Rules
- Always use relative paths (`pathlib.Path`) rather than hardcoded machine drive letters or OS-specific absolute paths.
- Keep `backend/data/pilot_zone.json` in version control so local runs, demos, and tests succeed even when external APIs are rate-limited or unreachable.
- Target Python `3.10+` across environments, enforce UTF-8 encoding without BOM on new text/JSON files, and keep `.venv` and cache folders ignored via `.gitignore`.
