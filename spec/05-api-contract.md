# 05 — FastAPI Backend API Contract

## 5.1 Service & CORS Configuration
- FastAPI application exposed at `http://127.0.0.1:8000` (with OpenAPI docs at `/docs`).
- `CORSMiddleware` enabled with permissive local development defaults so browser frontends on separate ports/origins do not encounter CORS blocks.

## 5.2 Endpoint Specifications
1. `GET /health`
   - **Status `200`:** Returns health status metadata (`{"status": "ok", ...}`).
2. `GET /zones`
   - **Status `200`:** Returns `{"count": <int>, "zones": [<zone_with_score>, ...]}` where each zone includes metadata (`zone_id`, `zone_name`, `bbox`, `center`, `baseline_weather`, `urban_features`, `data_sources`) and scoring outputs (`hotspot_score`, `uhi_uplift_c`, `current_temp_c`, `risk_level`, `cause_breakdown`, `primary_cause`, `sensitive_sites`, `recommended_actions`, `summary`).
3. `GET /zones/{zone_id}`
   - **Status `200`:** Returns the matching enriched zone object.
   - **Status `404`:** Returned when `zone_id` does not match any known zone.
4. `POST /simulate`
   - **Request Body:** `{"zone_id": string | null, "tree_pct": number, "cool_roof_pct": number, "shade_pct": number}` (percentages validated within `0.0` to `100.0`).
   - **Status `200`:** Returns the simulation result dictionary from `simulate_cooling()`.
   - **Status `404`:** Returned when an explicit non-null `zone_id` is not found.
   - **Status `422`:** Returned on invalid types or out-of-range Pydantic fields.
5. `GET /simulate`
   - Query-parameter variant supporting `zone_id`, `tree_pct`, `cool_roof_pct`, and `shade_pct`.
6. `POST /compare`
   - Accepts `zone_id` (optional) and a list of scenarios, returning baseline and simulated scenario outcomes for side-by-side comparison.
