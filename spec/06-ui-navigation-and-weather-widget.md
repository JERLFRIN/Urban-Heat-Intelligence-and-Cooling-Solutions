# 06 — Floating Animated Weather Widget & Smooth Navigation

## 1. Floating Animated Weather Icon
- A compact, non-blocking floating widget anchored cleanly in a viewport corner away from Leaflet zoom controls and legend.
- Displays an animated weather icon matched to the active ward's current conditions (e.g., sunny/clear, high heat, partly cloudy, windy, overcast) alongside the current temperature (`°C`).
- Clicking/expanding the floating widget reveals a lightweight quick-action menu.

## 2. Smooth-Scroll Navigation Shortcuts
The quick-action menu and top navigation bar support smooth scrolling directly to every core section:
1. **Hotspot Map**
2. **Ward Overview Table**
3. **Hotspot Cause Breakdown**
4. **Cooling Intervention Simulator**
5. **Scenario Comparisons**
6. **Jump to Top**

## 3. Quick Actions
- **Refresh Live Data:** Re-fetches ward weather and updates cache timestamp.
- **Toggle Before/After Map View:** Switches the Leaflet map between baseline and simulated states without scrolling away from the map.

## 4. Browser Compatibility & UI Guardrails
- **Slider Feedback:** Show current value, max feasibility cap (`e.g., 28% / 35% max`), and a subtle badge when a physical cap is reached.
- **Zero-Drop Formatting:** Format zero temperature change as `0°C` (never `-0°C`).
- **Storage Guards:** Wrap all `localStorage` reads/writes in `try/catch` so strict privacy modes do not crash the UI.
- **Status Badges:** Clearly indicate `Live`, `Cached`, `Syncing / Cold Start`, or `Offline` (e.g., if Brave Shields blocks cross-origin requests).
- **Performance:** Keep CSS/SVG animations lightweight and GPU-friendly so map panning/zooming and slider dragging stay responsive on laptop hardware.
