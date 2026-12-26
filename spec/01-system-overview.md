# 01 — System Overview & Solo SDD Workflow

## 1. Purpose & Project Identity
- **Project Name:** HeatLens BLR — Urban Heat Intelligence & Cooling Solutions
- **Repository:** `JERLFRIN/Urban-Heat-Intelligence-and-Cooling-Solutions`
- **Active Branch:** `sdd-specs` (holds specs, full-stack code, and Render deployment config)
- **Baseline Branch:** `main` (legacy split branches consolidated and retired)
- **Ownership:** Solo development and maintenance by **Jerlfrin J G** on `LAPTOP-UB2K5HHQ` (Windows PowerShell + Ubuntu WSL, VS Code, `.venv`, GitHub Copilot Student)

## 2. Problem Statement
Dense urban neighborhoods experience elevated temperatures (Urban Heat Island effect) compared to surrounding rural or green areas due to concrete building mass, heat-retaining asphalt roads, dark roofs, and insufficient tree canopy. This creates:
1. **Health risks** for vulnerable populations (schools, hospitals, dense housing, outdoor workers).
2. **Higher electricity bills** from increased cooling demand.
3. **Guesswork in city planning** when allocating budgets for tree planting, cool roofs, and shade structures.

## 3. Target Users
- **City Planners & Local Government:** Prioritize cooling budgets across high-risk wards.
- **Schools, Hospitals & Campuses:** Identify hot playgrounds, walkways, and buildings to improve safety and comfort.
- **Community & Environmental Groups:** Present data-backed evidence of which neighborhoods need urgent cooling intervention.

## 4. Geographic Scope (Baseline Wards)
The system tracks five Bengaluru wards:
1. **Kengeri**
2. **Indiranagar**
3. **Jayanagar**
4. **Whitefield**
5. **Malleshwaram**

## 5. End-to-End Flow
`Collect Live/Cached Data` -> `Score & Diagnose Causes` -> `Select Candidate Sites` -> `Simulate Feasibility-Capped Interventions` -> `Compare Before/After Metrics & Live Map Diffs`

## 6. Repository Layout
- `spec/` — Specification-driven development documents (`01` through `07`)
- `backend/` — FastAPI server (`api.py`), scoring/simulation engine (`scoring.py`), weather fetchers (`fetch_data.py` / `fetch_live_data.py`), SQLite caching (`database.py`), dataset viewer (`view_dataset.py`), unit tests (`test_backend.py`), and baseline data (`data/pilot_zone.json`)
- `sdd_ui/` — Zero-build static web dashboard (`index.html`, `app.js`, `styles.css`)
- Root docs & config — `README.md`, `topic-analysis.md`, `requirements.md`, `techstack.md`, `DEPLOYMENT_AND_TESTING.md`, `requirements.txt`, `Procfile`, `render.yaml`
