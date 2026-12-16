# 04 — Cooling Intervention Simulation Specification

## 4.1 Simulation Inputs & Clamping
`simulate_cooling(zone, tree_pct=0.0, cool_roof_pct=0.0, shade_pct=0.0)` accepts three intervention percentages:
- `tree_pct`: Tree planting / canopy intervention (`0.0` to `100.0`).
- `cool_roof_pct`: Reflective / cool-roof intervention (`0.0` to `100.0`).
- `shade_pct`: Shade structure intervention (`0.0` to `100.0`).

Every input must be converted to `float` and clamped strictly to `[0.0, 100.0]` before calculating results.

## 4.2 Diminishing Returns & Physical Bounds
- **Zero-Intervention Baseline:** When `tree_pct == 0.0`, `cool_roof_pct == 0.0`, and `shade_pct == 0.0`:
  - `temp_drop_c == 0.0`
  - `simulated_temp_c == current_temp_c`
  - `simulated_hotspot_score == baseline_hotspot_score`
  - `score_reduction == 0.0`
  - `estimated_electricity_savings_pct == 0.0`
- **Diminishing Returns:** Each intervention lever must follow a saturating curve (e.g., exponential saturation) so equal step increases (such as `0% -> 25% -> 50% -> 100%`) yield non-increasing marginal gains (`gain(25..50) <= gain(0..25)` and `gain(50..100) <= gain(25..50)`).
- **Temperature & Score Bounds:**
  - `temp_drop_c >= 0.0` for non-negative inputs, and capped so simulated temperature stays realistic relative to baseline weather.
  - `simulated_temp_c = round(current_temp_c - temp_drop_c, 2)`.
  - `simulated_hotspot_score` stays in `[0.0, 100.0]` and `<= baseline_hotspot_score` for non-negative inputs.
  - `estimated_electricity_savings_pct` stays in `[0.0, 45.0]` (rounded to 1 decimal), driven primarily by `cool_roof_pct` alongside `tree_pct` and `shade_pct`.

## 4.3 Expected Output Structure
Return `zone_id`, `zone_name`, `interventions`, `baseline_temp_c`, `current_temp_c`, `simulated_temp_c`, `temp_drop_c`, `baseline_hotspot_score`, `simulated_hotspot_score`, `score_reduction`, `estimated_electricity_savings_pct`, `breakdown_by_intervention` (`trees_c`, `cool_roofs_c`, `shade_c`), and `before_after`.
