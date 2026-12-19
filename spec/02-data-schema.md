# Spec 02: Hotspot Scoring, Feasibility Caps, Parcel Sync & Feature-Driven Ranges (`scoring.py`)

## 1. Purpose
Define deterministic hotspot diagnostics, physical cooling ceilings, candidate parcel ranking and slider synchronization, diminishing-returns cooling math, and feature-driven low–high ranges.

## 2. Hotspot Score, Severity Tiers & UHI Uplift
- Compute a deterministic **`0–100` hotspot score** from urban features (`buildings`, `roads`, `green_spaces`, `schools_hospitals`) and live weather (`temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh`).
- Classify into four exact severity tiers:
  - **Low:** `< 40`
  - **Moderate:** `40–55.9`
  - **High:** `56–69.9`
  - **Critical:** `>= 70`
- Compute **Urban Heat Island (UHI) temperature uplift (`+°C`)**.
- Compute percentage shares for heat drivers—explicitly including **Building Mass**, **Road & Asphalt**, and **Green Deficit**, along with weather/solar contributions—summing to `100%` within standard rounding tolerance (`±0.1%` or exact normalized sum).
- Return `schools_hospitals` count and tailored cooling recommendations based on dominant heat drivers.

## 3. Cooling Levers, Physical Feasibility Caps & Blocked Capacity
- Three cooling levers:
  - **Tree Planting (`tree_pct`)**
  - **Cool Roofs (`cool_roof_pct`)**
  - **Shade Structures (`shade_pct`)**
- Compute physical surface ceilings from real area/land constraints:
  - `tree_pct` ceiling from available non-building, non-carriageway pervious land and canopy allowance.
  - `cool_roof_pct` ceiling from eligible roof area.
  - `shade_pct` ceiling from walkways, transit stops, and frontages.
- Clamp or cap requested percentages to feasible ceilings and explicitly report **blocked capacity** (requested/unconstrained capacity above the physical cap).

## 4. Candidate Parcels & Two-Way Synchronization
- Score and rank candidate parcels (such as parks, verges, medians, eligible roofs, walkways, and transit stops) using:
  1. **Parcel area**
  2. **Proximity to `schools_hospitals`**
  3. **Encroachment risk**
- **Slider -> Parcels:** Dragging/setting a lever slider up to its feasible ceiling auto-selects top-ranked matching candidate parcels.
- **Parcels -> Slider/Metrics:** Selecting or deselecting candidate parcels updates active parcels and recomputes achievable lever percentages, physical caps, blocked capacity, and cooling outputs.

## 5. Diminishing Returns, Monotonic Non-Warming & Feature-Driven Ranges
- Apply **diminishing returns** across lever percentages so marginal cooling decreases as coverage increases.
- Guarantee that cooling interventions **never raise (worsen) simulated temperature** above baseline (`simulated_temp_c <= baseline_temp_c`, and `temp_drop_c >= 0`).
- Compute **feature-driven low–high ranges** (not fixed/hardcoded static bands) for:
  - **Temperature drop (`-°C`)** (`low`, `expected`/`point`, `high`)
  - **Electricity savings (`%`)** (`low`, `expected`/`point`, `high`)
- Range width/asymmetry must respond to that specific area's actual features and conditions: building density, road density, green space coverage, `wind_speed_kmh`, `shortwave_radiation_wm2`, `relative_humidity_pct`, feasibility ceilings, and active parcels/levers.
- Ensure no `NaN` or `Infinity` values can ever be emitted.
