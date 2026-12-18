# Project Ideation: HeatLens BLR — Urban Heat Intelligence & Cooling Solutions

## 1. What Is This Project About?
Cities trap solar heat in dense building mass, dark asphalt roads, and low-albedo roofs while lacking enough canopy cover—driving the Urban Heat Island (UHI) effect. **HeatLens BLR** is a feasibility-aware urban heat intelligence platform for Bengaluru wards (**Kengeri**, **Indiranagar**, **Jayanagar**, **Whitefield**, and **Malleshwaram**) that moves beyond abstract "what-if" sliders into physically grounded planning:

* **Find the Hotspots:** Pinpoint which wards, streets, and school/hospital zones face acute heat stress using live weather telemetry paired with SQLite WAL caching.
* **Diagnose Real Causes:** Separate ambient weather from structural drivers—**Building Mass**, **Road & Asphalt**, and **Green Deficit**—for every ward.
* **Simulate Feasible Fixes on Real Places:** Detect actual candidate parcels (parks, verges, medians, eligible rooftops, walkways, and transit stops) inside each ward, cap every intervention at its **physical maximum**, let users select specific parcels or presets, and render a live **Before vs. After** map comparison with temperature reductions and estimated electricity savings.

---

## 2. The Problems We Are Solving (Including Feasibility Gaps)

* **Health Risks & Vulnerable Populations:** Elevated daytime and night-time heat strains children, elderly residents, outdoor workers, and patients near schools and hospitals.
* **High Electricity Bills:** Peak cooling demand spikes residential and commercial power loads during warm spells.
* **Guesswork in City Planning:** Traditional dashboards lack spatial cost-benefit context.
* **Unrealistic "100% Intervention" Simulations (Solved):** Earlier prototypes allowed unbounded slider increases (e.g., 100% tree cover or cool roofs) that implicitly assumed demolishing entire neighborhoods or planting on active roadways. HeatLens BLR now enforces **land-use-constrained caps** and **parcel-level selection** so every simulated fix is physically plausible.

---

## 3. Who Will Use This?

* **City Planners & Municipal Engineers:** Prioritize ward budgets across verified open spaces, medians, and eligible roofs without proposing impossible demolitions.
* **Schools, Hospitals & Campuses:** Identify nearby shade corridors, courtyard canopies, and cool-roof candidates to protect high-exposure populations.
* **Community & Environmental Groups:** Back advocacy for equitable cooling with transparent feasibility limits, parcel counts, and measurable UHI deltas.

---

## 4. How It Works (End-to-End Architecture)

### Step 1: Ingest & Cache (Resilient Public Data Pipeline)
* **Live Weather (Key-Authenticated + Cached):** Fetch current ward conditions via **WeatherAPI.com** behind a SQLite TTL cache (`urban_heat.db`, e.g., 900s) with `weather_history` fallback so cloud hosts avoid shared-IP `429` outages and traffic spikes. (Keep **Open-Meteo** as a local/dev fallback only.)
* **Candidate Parcels & Caps (Build-Time / Offline GeoJSON):** Pre-extract ward building footprints, parks, open plots, and transit/walkway corridors using **OpenStreetMap Overpass API** into static `backend/data/*.geojson` files. Never query Overpass live on public page loads.

### Step 2: Constrain & Score (Feasibility Engine)
* Compute each ward's **physical ceiling** from actual surface budgets:
  * **Tree Cover Cap:** Derived from non-building, non-carriageway pervious land (parks, verges, medians, institutional setbacks) plus street-tree allowances.
  * **Cool Roofs Cap:** Derived from eligible roof footprint area (respecting structural/heritage/ownership exclusions—never 100% of total ward area).
  * **Shade Structures Cap:** Derived from walkways, bus stops, markets, and school/hospital frontages.
* Score and tag candidate parcels by area, proximity to heat-sensitive POIs, and encroachment risk.

### Step 3: Select, Compare & Verify (Interactive Map Loop)
* **Parcel-to-Slider Sync:** Users can either drag a slider up to its **Max Feasible %** (auto-selecting top-ranked parcels) **or** click specific parcels directly on the Leaflet.js map to recompute the achievable cap, UHI reduction (with diminishing returns), and electricity-bill savings.
* **Live Before/After Diff:** Toggle or split-compare baseline ward heat against overlaid candidate parcels (canopy polygons, reflective roof highlights, shade strips) plus a guardrail summary (e.g., *Feasible impact: -0.9°C • 18/25 parcels selected • Blocked by existing buildings: 74%*).

---

## 5. Key Features for MVP & Next-Stage Upgrades

### Core MVP
* **Interactive Hotspot Map & Parcel Picker:** Leaflet.js map with severity legend (**Low** `< 40`, **Moderate** `40–55.9`, **High** `56–69.9`, **Critical** `>= 70`) and clickable candidate intervention polygons.
* **Feasibility-Capped "What-If" Simulator:** Sliders locked to ward-specific maximums with clear indicators of unfeasible/blocked capacity.
* **Hotspot Breakdown & Scenario Cards:** Driver percentages, cooling deltas, pinned scenario comparisons, and estimated energy savings.
* **Live Before & After Comparison:** Visual map overlay + side-by-side metrics showing exact parcel trade-offs.

### High-Value Upgrades (Making It Better)
* **Cost & Payback Estimator:** Pair each selected parcel mix with estimated CapEx (₹/m² or ₹/unit) and payback years from avoided cooling electricity.
* **Equity / Vulnerability Weighting:** Highlight wards and parcels serving low-income housing, government schools, and clinics so equity rankings are explicit.
* **Time-of-Day & Heatwave Modes:** Compare afternoon peak solar stress vs. night-time heat retention (where tree canopy and roof albedo behave differently).
* **Exportable Ward Briefs:** One-click CSV/JSON or printable summary of selected parcels, feasibility caps, and expected °C drop for presentations or municipal pitches.
