# Tech Stack — Urban Heat Intelligence & Cooling Solutions

## 1. Architecture & Collaboration Workflow
- **Parallel Multi-Computer Development:** Work is split across two machines using dedicated Git branches (`backend` for Computer 1, `frontend` for Computer 2) and `main` as the verified shared branch[cite: 3].
- **Periodic Integration Syncs:** `backend` and `frontend` are merged and tested together on a temporary `sync-check` branch before promoting verified updates into `main` and syncing both branches back to `origin`.
- **Free-First & Deterministic Design:** Built around free APIs/datasets and deterministic local scoring/simulation logic so demos and automated tests run reliably offline or under API rate limits[cite: 2, 4].

## 2. Backend & Data Processing Stack
- **Language & Runtime:** Python (`3.14.5` in the primary development environment; `3.10+` target for cross-device compatibility)[cite: 4].
- **Environment & Dependency Management:** Python virtual environment (`.venv`) on Windows PowerShell, with a root `requirements.txt` for reproducible installation across machines (`Windows`, `macOS`, `Linux`)[cite: 4].
- **Web API Framework:** **FastAPI** with Pydantic request/response models and `CORSMiddleware` enabled for browser/frontend communication (`GET /health`, `GET /zones`, `GET /zones/{zone_id}`, `POST /simulate`, `GET /simulate`, `POST /compare`)[cite: 4].
- **ASGI Server:** **Uvicorn** (`uvicorn backend.api:app --reload` on `http://127.0.0.1:8000` during local development).
- **Data, HTTP & Math Libraries:**
  - **Pandas** for structured tabular inspection and dataset summaries[cite: 2, 4].
  - **Requests** for querying external weather and map feature APIs (`backend/fetch_data.py`)[cite: 2, 4].
  - **Python Standard Library (`json`, `pathlib`, `math`, `unittest`)** for UTF-8 JSON handling (`encoding="utf-8-sig"`), zone normalization, `0–100` hotspot scoring, diminishing-returns cooling simulation, and automated tests.
- **Testing & Verification Dependencies:** `unittest` (standard library) alongside `httpx` / `pytest` for FastAPI `TestClient` endpoint verification.
- **Baseline Local Dataset:** `backend/data/pilot_zone.json` storing pilot zone bounding box (`bbox`), baseline weather metrics, urban feature counts (`buildings`, `roads`, `green_spaces`, `schools_hospitals`), and source references[cite: 2, 5].

## 3. Frontend & Visualization Stack (Computer 2)
- **Core Web Technologies:** HTML5, CSS3, and vanilla JavaScript (`index.html` / static frontend assets) for fast, zero-build-step execution across devices[cite: 3, 4].
- **Interactive Mapping:** **Leaflet.js** + OpenStreetMap raster tiles for color-coded heat zones, clickable hotspot popups, and neighborhood bounding-box views[cite: 2, 4, 5].
- **UI Controls & Charts:** Interactive simulation sliders (`+Tree Cover`, `Cool Roofs`, `Shade Structures`), cause-breakdown cards, and lightweight charts (e.g., Chart.js or native HTML/CSS comparison bars) for *Before vs. After* temperature and electricity-savings comparisons[cite: 2, 3, 4, 5].
- **Local Serving:** VS Code **Live Server** (or Python `http.server`) connecting to the FastAPI backend at `http://127.0.0.1:8000`[cite: 3].

## 4. Data Sources & Optional Phase 2 Expansions
- **Weather Data Source:** **Open-Meteo API** (`https://open-meteo.com/`) for ambient temperature (`temperature_c`), relative humidity (`relative_humidity_pct`), shortwave solar radiation (`shortwave_radiation_wm2`), and wind speed (`wind_speed_kmh`)[cite: 2, 4].
- **Urban Feature Data Source:** **OpenStreetMap Overpass API / Turbo** (`https://overpass-turbo.eu/`) for buildings, road networks, green spaces, and sensitive facilities (`schools_hospitals`)[cite: 2, 4].
- **Optional Future / Phase 2 Sources:** Google Earth Engine (`Landsat 8/9` thermal bands, `Sentinel-2` NDVI), USGS EarthExplorer, and OpenAQ ground-sensor readings (kept optional so core functionality remains self-contained and free)[cite: 2, 4].

## 5. Developer Tools & Version Control
- **Code Editor:** **Visual Studio Code** (with integrated terminal, `.venv` Python interpreter, and Live Server)[cite: 3].
- **AI Coding Assistant:** **GitHub Copilot (Student)** for generating and refining backend logic, API endpoints, and test suites (with flexibility to use other tools such as Claude as needed).
- **Version Control & Hosting:** **Git** and **GitHub** (`JERLFRIN/Urban-Heat-Intelligence-and-Cooling-Solutions`), enforcing UTF-8 without BOM across repository files.

## 6. Cross-Device Portability & Consistency Guardrails
- **Single Source of Truth:** All hotspot scores (`0–100`), UHI temperature uplifts (`+°C`), cause-breakdown percentages, temperature drops (`-°C`), and estimated electricity savings (`%`) are computed in `backend/scoring.py` and served through `backend/api.py`[cite: 3, 4, 5].
- **Machine-Independent Paths:** Application code uses relative `pathlib.Path` references rather than hardcoded local drive letters, keeps `backend/data/pilot_zone.json` committed for immediate offline runs after `git clone`, and excludes `.venv` and cache files via `.gitignore`.
- **Deployment-Ready Architecture:** Designed to run locally on any machine with Python `3.10+` or deploy cleanly on free hosting tiers (such as GitHub Pages/Vercel/Netlify for frontend and Render/Railway/Hugging Face Spaces for backend)[cite: 4].
