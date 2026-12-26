# 03 — UHI Scoring, Diminishing Returns & Feasibility Caps

## 1. Single Source of Truth
All Urban Heat Island (UHI) scoring, cause-driver percentages, cooling simulation math, and electricity-savings estimates must be computed exclusively in `backend/scoring.py` and exposed through `backend/api.py`. The frontend must never re-implement divergent scoring formulas.

## 2. Hotspot Severity Classification (`0–100` Scale)
| Severity Band | Score Range | Map Indicator |
| :--- | :--- | :--- |
| **Low** | `< 40` | Cool / Green |
| **Moderate** | `40 – 55.9` | Yellow / Amber |
| **High** | `56 – 69.9` | Orange |
| **Critical** | `>= 70` | Red |

## 3. Hotspot Cause Breakdown
For each ward, compute and return normalized percentage shares for the three primary heat contributors:
- **Building Mass:** Dense concrete footprints and dark/heat-absorbing roofs.
- **Road & Asphalt:** Heat-retaining paved surfaces and road density.
- **Green Deficit:** Lack of tree canopy and vegetative cooling.
Also return sensitive facility counts (`schools_hospitals`), UHI temperature uplift (`+°C`), and concise, human-readable recommended actions.

## 4. Cooling Interventions & Diminishing Returns
Users simulate three intervention parameters (`0–100` percentage scale prior to capping):
- **`tree_pct` (+Tree Cover):** Shade and natural evapotranspiration cooling.
- **`cool_roof_pct` (Cool Roofs):** High-albedo reflective roof coatings.
- **`shade_pct` (Shade Structures):** Instant localized shade for walkways, markets, schools, hospitals, and transit stops.

**Diminishing Returns Rule:**
- Each additional unit of intervention yields a progressively smaller marginal temperature drop so combined interventions cannot produce unrealistic unbounded cooling.
- Zero-change inputs must format cleanly as `0°C` (never `-0°C` or `-0.0°C`).

## 5. Physical Feasibility Caps (Enhancement)
To prevent unrealistic `100%` simulations:
- Every ward (and selected candidate site) defines maximum physically feasible ceilings:
  - `max_tree_pct` — bounded by plantable open/unpaved/roadside area.
  - `max_cool_roof_pct` — bounded by eligible building rooftop area.
  - `max_shade_pct` — bounded by eligible walkway, transit, market, school, and hospital frontage.
- When a request supplies a value above a cap, the engine must **clamp** it to the cap and return:
  - `requested` values
  - `applied` (clamped) values
  - `caps` (ward/site limits)
  - `cap_reached` boolean flags per intervention

## 6. Simulation Output Metrics
- `baseline_temp_c` and `simulated_temp_c`
- `temp_drop_c` (`>= 0`, cleanly rounded)
- `baseline_score` and `simulated_score` (with updated severity band)
- `estimated_energy_savings_pct`
