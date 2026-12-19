# Spec 03: REST API & Data Contracts (FastAPI)

## 1. Purpose
Define the HTTP endpoints, request/response schemas, CORS policy, and error handling rules for the **FastAPI** backend served via **Uvicorn** with **Pydantic** validation.

## 2. Middleware & Serialization Rules
- Enable `CORSMiddleware` so the publicly hosted frontend can communicate with the hosted backend across devices and origins.
- Enforce strict JSON serialization safety: never output `NaN`, `Infinity`, or `-Infinity` in JSON payloads.
- Return clear, structured error responses (`400`/`404`/`422`/`502`/`504` as appropriate) with descriptive human-readable messages when a zone ID is unknown, a Google Maps link is invalid/ambiguous/unresolvable, or an upstream live API times out.

## 3. Required Endpoints
1. `GET /health`
   - Returns service health status, readiness, and SQLite/data initialization state.
2. `GET /zones`
   - Returns the list of pre-loaded wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, **Malleshwaram**) with summary hotspot score, tier, UHI `+°C`, and key feature counts.
3. `GET /zones/{zone_id}`
   - Returns full metrics for `zone_id`: live weather (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`), spatial features (`buildings`, `roads`, `green_spaces`, `schools_hospitals`), `0–100` hotspot score, tier, UHI `+°C`, driver shares, `schools_hospitals` count, feasibility caps, blocked capacity, ranked candidate parcels, and recommended actions.
   - Returns `404` when `zone_id` does not exist.
4. `POST /simulate`
   - Accepts `tree_pct`, `cool_roof_pct`, `shade_pct`, optional `zone_id` or pasted `google_maps_url` (resolving to a `2 km × 2 km` custom area), and optional selected/deselected parcel IDs.
   - Returns baseline temperature (`°C`), simulated temperature (`°C`), temperature drop (`-°C`) with **feature-driven low–high range**, baseline and updated `0–100` hotspot scores & tiers, electricity savings (`%`) with **feature-driven low–high range**, feasibility caps, blocked capacity, and active/selected parcels.
5. `GET /simulate`
   - Supports query-parameter simulation requests with equivalent validation and output structure.
6. `POST /compare`
   - Accepts a target ward or custom `2 km × 2 km` area and a list of intervention scenarios/packages, returning side-by-side cooling outcomes, scores, ranges, blocked capacity, and parcel selections for each scenario.
