# 05 — Spatial Candidate Selection & Before/After Map Diffing

## 1. Interactive Base Map
- Built with **Leaflet.js** + OpenStreetMap raster tiles.
- Displays ward markers/boundaries color-coded by severity band (`Low`, `Moderate`, `High`, `Critical`).
- Includes a floating severity legend positioned so it does not overlap primary zoom controls.
- Clicking a ward updates the active selection across the cause cards, overview table, simulator sliders, and weather widget.

## 2. Candidate Space Identification
For the active ward, overlay selectable candidate spaces grouped by intervention eligibility:
- **Tree Planting:** Open/unpaved lots, park edges, and wide roadside corridors.
- **Cool Roofs:** Eligible commercial, institutional, and dense residential building rooftops.
- **Shade Structures:** High-exposure walkways, markets, schools, hospitals, and transit stops.

## 3. Spatial Selection Flow
1. User clicks a candidate marker or footprint on the map.
2. Map highlights the selected site and opens a compact summary popup (site type, current heat driver, eligible capacity).
3. Cause breakdown cards update to explain why that specific spot contributes to local heat.
4. Simulator sliders adjust their maximum bounds (`max_*_pct`) to match the selected site's physical capacity (or revert to ward-wide caps when deselected).

## 4. Before-and-After Live Map Diffing
- Users can toggle between **Before (Baseline)**, **After (Simulated)**, and **Diff View** directly on the map.
- Switching or pinning scenarios in the comparison table below the ward overview table must visibly update:
  - Ward/zone severity shading on the Leaflet map
  - Highlighted candidate intervention layers
  - Numeric deltas (`-°C` drop, score shift, electricity savings `%`)
