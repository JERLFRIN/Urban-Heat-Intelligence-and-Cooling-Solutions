# 07 — Verification, Testing & Deployment

## 1. Automated Testing (`backend/test_backend.py`)
Maintain and expand the existing **15 passing unit tests** using `unittest` (plus `pytest` / `httpx` for FastAPI `TestClient` checks):
- **Scoring & Severity Bands:** Verify `0–100` bounds, band thresholds (`<40`, `40–55.9`, `56–69.9`, `>=70`), and cause shares summing properly.
- **Diminishing Returns & Formatting:** Confirm monotonic cooling with diminishing returns and no `-0°C` formatting artifact.
- **Feasibility Caps:** Confirm values above ward/candidate caps are clamped and `cap_reached` flags trigger accurately.
- **Fallback & Caching:** Simulate Overpass/Open-Meteo timeouts and HTTP `502`/`504` responses to verify SQLite cache and `pilot_zone.json` fallback.
- **API Endpoints:** Verify `GET /health`, `GET /zones`, `GET /zones/{zone_id}` (including `404`), `POST /simulate`, `GET /simulate`, and `POST /compare` (`422` on invalid input).

## 2. Local Development Runbook (PowerShell / Ubuntu WSL)
```powershell
cd D:\Urban-Heat-Intelligence-and-Cooling-Solutions
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.api:app --reload --host 0.0.0.0 --port 8000
