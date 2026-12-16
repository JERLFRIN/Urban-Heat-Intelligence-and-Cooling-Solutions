# Urban Heat Intelligence & Cooling Solutions (CODE4CLIMATE)

A hackathon web prototype that combines neighbourhood/ward heat and surface conditions with ward-level people and exposure parameters to score heat risk, highlight key causes, and simulate cooling interventions.

## Problem Statement
**#1 — Urban Heat Intelligence and Cooling Solutions:** Map neighbourhood heat hotspots, identify their causes, and simulate the benefits of trees, cool roofs, or shade.

## Team
- **Jerlfrin J G** — Data & Scoring Engine (`wards.json`, hotspot & cooling math)
- **Gunti Aswini , Tejaswini Chunduri** — UI, Sliders & Demo Flow (`index.html` / app interface)

## How It Works
1. **Ward Heat + People Profile:** Combines physical heat/surface metrics (baseline temperature, tree cover %, paved/concrete surface %) with ward-level exposure metrics (outdoor/street exposure, vulnerable age/density indicators).
2. **Continuous Hotspot Score & Cause Breakdown:** Computes a normalized `0–100` Heat Hotspot Score and shows the relative share of key heat drivers for each ward.
3. **Cooling Intervention Simulator:** Lets users adjust sliders (**+Tree Cover**, **Cool Roofs**, **Street Shade**) with diminishing returns to see simulated temperature drops, updated risk scores, and recommended cooling actions.

## Data Note
Ward figures use illustrative/sample values anchored around realistic urban ranges for rapid hackathon simulation and scenario testing.

## Project Structure
- `README.md` — Project overview, setup, and sprint checklist
- `wards.json` — Sample ward dataset (heat, surface, and people/exposure fields)
- `index.html` (or `app.py`) — Scoring logic, sliders, and interactive UI

## How to Run Locally
- **HTML / CSS / JS:** Open `index.html` in a browser, or run VS Code **Live Server**.
- **Python / Streamlit (if chosen):** Install dependencies (`pip install streamlit`) and run `streamlit run app.py`.

## Hackathon Sprint Checklist (7–10 Hours)
- [ ] Create `wards.json` with 6–8 wards
- [ ] Implement continuous hotspot score and cause driver weights
- [ ] Wire up cooling sliders and live temperature/score recalculation
- [ ] Add ward cards/sorting and clear cause-to-solution recommendations
- [ ] Test edge cases and rehearse a 2-minute demo
