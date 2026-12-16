# 03 — UHI Hotspot Scoring & Cause Breakdown Specification

## 3.1 Scoring Outputs
For a normalized zone, `score_zone(zone)` must produce:
- `baseline_temp_c` (`float`): Baseline ambient temperature (`°C`).
- `uhi_uplift_c` (`float`, `>= 0.0`): Additional local heat (`+°C`) caused by urban surfaces and microclimate factors.
- `current_temp_c` (`float`): Effective local temperature `round(baseline_temp_c + uhi_uplift_c, 2)`.
- `hotspot_score` (`float`, clamped to `[0.0, 100.0]`, rounded to 1 decimal): Composite heat-risk score combining baseline heat, UHI uplift, built-up vs. green balance, and sensitive facility count (`schools_hospitals`).
- `risk_level` (`string`): Clear severity tier derived from `hotspot_score` (e.g., `"Low"`, `"Moderate"`, `"High"`, `"Critical"`).

## 3.2 Cause Breakdown Rules
- Calculate relative percentage shares across the three core physical heat drivers:
  1. `building_mass_pct`: Share driven by `buildings` density/count.
  2. `road_asphalt_pct`: Share driven by `roads` count and solar radiation trapping (`shortwave_radiation_wm2`).
  3. `green_deficit_pct`: Share driven by lack of `green_spaces` relative to built-up features (`buildings + roads`).
- **Sum Invariant:** The three percentages must sum to `100.0` (after rounding to 1 decimal place, adjusting the largest share by any rounding remainder so the total is exact).
- **Driver Summary:** Include `primary_cause` (the top-weighted driver label), `sensitive_sites` (`{"schools_hospitals": <int>}`), `recommended_actions` (2–3 concrete actions tied to the zone's causes and sensitive facilities), and `summary` (concise plain-language explanation).
