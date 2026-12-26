# 04 — Backend API Contracts

## 1. Server & Middleware
- **Framework:** FastAPI + Pydantic models + Uvicorn (`backend.api:app`)
- **CORS:** Enable `CORSMiddleware` so local (`http://127.0.0.1:5500` / Live Server) and hosted frontends can call the API.
- **Configurable Client Endpoint:** The frontend must accept a `?api=<base_url>` query parameter to target local, tunnel, or Render backends without code edits.

## 2. Endpoint Specifications

### `GET /health`
Returns service readiness and cache status:
- `status`: `"ok"`
- `cached_zones`: integer count of cached wards
- `cache_updated_at`: ISO-8601 timestamp or `null`

### `GET /zones`
Returns the ranked list of all Bengaluru wards sorted by hotspot score descending:
- Ward ID, name, coordinates / `bbox`
- `hotspot_score`, `severity_band`, `uhi_uplift_c`, `temperature_c`
- Data source metadata (`live`, `cache`, `baseline`) and timestamp

### `GET /zones/{zone_id}`
Returns detailed data for one ward:
- Current weather metrics (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`)
- Urban features (`buildings`, `roads`, `green_spaces`, `schools_hospitals`)
- Cause breakdown (`building_mass_pct`, `road_asphalt_pct`, `green_deficit_pct`)
- Physical feasibility caps (`max_tree_pct`, `max_cool_roof_pct`, `max_shade_pct`)
- Candidate intervention sites (type, coordinates/footprint, estimated capacity)
- Recommended actions

### `POST /simulate` & `GET /simulate`
Runs a feasibility-capped cooling simulation for a specified `zone_id` (and optional `candidate_id`).
- **Inputs:** `zone_id`, `tree_pct`, `cool_roof_pct`, `shade_pct`, optional `candidate_id`
- **Outputs:** `requested`, `applied`, `caps`, `cap_reached`, `baseline_temp_c`, `simulated_temp_c`, `temp_drop_c`, `baseline_score`, `simulated_score`, `severity_band`, `estimated_energy_savings_pct`

### `POST /compare`
Evaluates multiple cooling presets or pinned user scenarios against the same baseline ward side by side.
- **Inputs:** `zone_id`, list of named scenarios (`label`, `tree_pct`, `cool_roof_pct`, `shade_pct`)
- **Outputs:** Baseline summary plus ranked array of simulation results for each scenario

## 3. Error Handling
- Return `404` for unknown `zone_id`.
- Return `422` via Pydantic for invalid numeric types or negative percentages.
- Never leak unhandled tracebacks on upstream API failures; degrade to cache/baseline per Spec `02`.
