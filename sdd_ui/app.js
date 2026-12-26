const AUTO_REFRESH_INTERVAL_MS = 60000;

function stripTrailingSlash(value) {
  return String(value || "").trim().replace(/\/+$/, "");
}

function resolveApiBase() {
  const params = new URLSearchParams(window.location.search);
  const queryApi = params.get("api");
  if (queryApi) {
    const normalized = queryApi.trim().toLowerCase();
    if (normalized === "reset" || normalized === "local") {
      try {
        localStorage.removeItem("uhi_api_base");
      } catch (err) {
        // Storage may be unavailable for file:// or privacy-restricted browsers.
      }
    } else {
      const url = stripTrailingSlash(queryApi);
      if (/^https?:\/\//i.test(url)) {
        try {
          localStorage.setItem("uhi_api_base", url);
        } catch (err) {
          // Storage may be unavailable for file:// or privacy-restricted browsers.
        }
        return url;
      }
    }
  }

  let stored = "";
  try {
    stored = stripTrailingSlash(localStorage.getItem("uhi_api_base"));
  } catch (err) {
    // Storage may be unavailable for file:// or privacy-restricted browsers.
  }
  if (/^https?:\/\//i.test(stored)) return stored;

  const metaApi = stripTrailingSlash(
    document.querySelector('meta[name="uhi-api-base"]')?.content
  );
  if (/^https?:\/\//i.test(metaApi)) return metaApi;

  const globalApi = stripTrailingSlash(window.UHI_API_BASE);
  if (/^https?:\/\//i.test(globalApi)) return globalApi;

  const protocol = window.location.protocol;
  const hostname = window.location.hostname;
  if (protocol === "file:" || hostname === "localhost" || hostname === "127.0.0.1") {
    return "http://127.0.0.1:8000";
  }
  return window.location.origin;
}

const API_BASE = resolveApiBase();

let map;
let zoneLayer;
let candidateLayer;
let zonesData = [];
let interventionLayer;
const customZones = new Map();
const zoneGeometryCache = new Map();
const geometryRequests = new Map();
let activeZoneId = null;
let isSyncing = false;
let initialLoadComplete = false;
let isComparing = false;
let comparisonLoaded = false;
let pinnedScenarios = [];

let detailZoneId = null;
let wardCaps = null;
let candidateSites = [];
let selectedCandidateId = null;
const candidateMarkers = new Map();
let mapMode = "before";
let lastSim = null;
let lastSimZoneId = null;
let capFlags = null;
let simSeq = 0;
let activeScenarioKey = null;

const byId = (id) => document.getElementById(id);
const els = {};
[
  "apiStatus", "apiStatusText", "lastUpdated", "refreshNowBtn", "zoneSelect", "zoneSummary",
  "hotspotScore", "uhiUplift", "currentTemp", "sensitiveCount", "primaryCause", "causeBuilding",
  "causeRoad", "causeGreen", "treeSlider", "roofSlider", "shadeSlider", "treeVal", "roofVal",
  "shadeVal", "resetBtn", "beforeTemp", "beforeScore", "afterTemp", "afterScore", "tempDrop",
  "elecSavings", "wardRankingBody", "comparePresetsBtn", "pinScenarioBtn", "scenarioStatus",
  "scenarioTableBody", "driverBreakdown", "treeCap", "roofCap", "shadeCap", "siteBanner",
  "siteBannerText", "wardWideBtn", "siteExplain", "diffStrip", "weatherWidget", "weatherBtn",
  "weatherTemp", "weatherPlace", "weatherCondition", "quickMenu", "quickRefreshBtn", "quickToggleBtn", "interventionLegend", "placeForm",
  "placeUrl", "placeName", "analyzeBtn", "placeStatus",
].forEach((id) => { els[id] = byId(id); });

const SLIDERS = [
  { el: els.treeSlider, val: els.treeVal, badge: els.treeCap, key: "tree_pct", capKey: "max_tree_pct" },
  { el: els.roofSlider, val: els.roofVal, badge: els.roofCap, key: "cool_roof_pct", capKey: "max_cool_roof_pct" },
  { el: els.shadeSlider, val: els.shadeVal, badge: els.shadeCap, key: "shade_pct", capKey: "max_shade_pct" },
];

const TYPE_INFO = {
  tree_planting: {
    label: "Tree planting", glyph: "T", cause: "green_deficit_pct", causeLabel: "Canopy deficit",
    role: "Exposed ground and roadsides lack shading canopy and absorb direct sun.",
  },
  cool_roof: {
    label: "Cool roof", glyph: "R", cause: "building_mass_pct", causeLabel: "Building mass",
    role: "Dense rooftops absorb solar radiation and release it as heat.",
  },
  shade_structure: {
    label: "Shade structure", glyph: "S", cause: "road_asphalt_pct", causeLabel: "Road / impervious",
    role: "Paved walkways and transit stops leave people and surfaces highly exposed.",
  },
};

els.apiStatus.title = `Connected to ${API_BASE}`;

// Fixed severity bands, matching the legend and Spec 05.
function getRelativeTier(score) {
  const parsedScore = Number(score);
  const numericScore = Number.isFinite(parsedScore) ? parsedScore : 0;
  return numericScore >= 70
    ? { label: "Critical", cssClass: "risk-critical", color: "#d62828" }
    : numericScore >= 56
      ? { label: "High", cssClass: "risk-high", color: "#f77f00" }
      : numericScore >= 40
        ? { label: "Moderate", cssClass: "risk-moderate", color: "#fcbf49" }
        : { label: "Low", cssClass: "risk-low", color: "#2a9d8f" };
}

function getRiskLevel(score) {
  const { label, cssClass } = getRelativeTier(score);
  return { label, cssClass };
}

function setStatusState(state, text) {
  if (!els.apiStatus || !els.apiStatusText) return;
  els.apiStatus.classList.remove("live", "cached", "offline", "syncing");
  if (state) els.apiStatus.classList.add(state);
  els.apiStatusText.textContent = text;
}

function heatColor(score) {
  return getRelativeTier(score).color;
}

function formatDrop(value) {
  const drop = Math.abs(Number(value) || 0);
  return drop < 0.005 ? "0\u00b0C" : `-${drop.toFixed(2)}\u00b0C`;
}

function formatScoreChange(reduction) {
  const value = Number(reduction) || 0;
  return Math.abs(value) < 0.005 ? "0" : `-${Math.abs(value).toFixed(1)}`;
}

function getZoneCenterLatLng(zone) {
  if (
    zone.center &&
    typeof zone.center.lat === "number" &&
    typeof zone.center.lon === "number"
  ) {
    return [zone.center.lat, zone.center.lon];
  }
  const b = zone.bbox;
  return [
    (Number(b.south) + Number(b.north)) / 2,
    (Number(b.west) + Number(b.east)) / 2,
  ];
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function getZoneSpatialInfo(zone) {
  const bbox = zone?.bbox || {};
  const south = Number(bbox.south);
  const north = Number(bbox.north);
  const west = Number(bbox.west);
  const east = Number(bbox.east);
  const hasLatitudeBounds = Number.isFinite(south) && Number.isFinite(north);
  const hasLongitudeBounds = Number.isFinite(west) && Number.isFinite(east);
  const hasCenter =
    typeof zone?.center?.lat === "number" &&
    typeof zone?.center?.lon === "number";
  const lat = hasCenter
    ? zone.center.lat
    : hasLatitudeBounds
      ? (south + north) / 2
      : 0;
  const lon = hasCenter
    ? zone.center.lon
    : hasLongitudeBounds
      ? (west + east) / 2
      : 0;
  const latKm = hasLatitudeBounds ? Math.abs(north - south) * 111.32 : 0;
  const lonKm =
    hasLongitudeBounds
      ? Math.abs(east - west) * 111.32 * Math.cos((lat * Math.PI) / 180)
      : 0;
  const score = Math.max(0, Math.min(100, Number(zone?.hotspot_score) || 0));
  const radiusMeters = 220 + (score / 100) * 420;
  const outerRadiusMeters = Math.round(radiusMeters * 1.45);

  return {
    lat,
    lon,
    latKm,
    lonKm,
    radiusMeters,
    outerRadiusMeters,
    centerLabel: `${lat.toFixed(4)}, ${lon.toFixed(4)}`,
    spanLabel: `${latKm.toFixed(1)} x ${lonKm.toFixed(1)} km`,
  };
}

function buildPopupHtml(zone) {
  const risk = getRiskLevel(zone.hotspot_score);
  const spatial = getZoneSpatialInfo(zone);
  const score = Number(zone.hotspot_score) || 0;
  const temperature = Number(zone.current_temp_c);
  const uplift = Number(zone.uhi_uplift_c) || 0;
  const sensitiveSites = Number(zone.sensitive_sites?.schools_hospitals) || 0;
  const cacheStatus = zone.data_sources?.cache_status;
  const weatherLabel = cacheStatus === "fresh-live"
    ? "Live weather"
    : cacheStatus === "seeded-baseline"
      ? "Seeded baseline"
      : "Cached weather";
  const causes = [
    ["Building Mass", Number(zone.cause_breakdown?.building_mass_pct) || 0, "#d95d39"],
    ["Road / Impervious", Number(zone.cause_breakdown?.road_asphalt_pct) || 0, "#f77f00"],
    ["Canopy Deficit", Number(zone.cause_breakdown?.green_deficit_pct) || 0, "#2a9d8f"],
  ];
  const causeRows = causes.map(([label, value, color]) => {
    const percent = Math.min(100, Math.max(0, Number(value)));
    return `
      <div class="hl-popup-cause">
        <div class="hl-popup-cause-label"><span>${label}</span><strong>${percent.toFixed(1)}%</strong></div>
        <div class="hl-popup-bar"><span style="width:${percent}%;background:${color}"></span></div>
      </div>`;
  }).join("");

  return `
    <article class="hl-popup-card">
      <header class="hl-popup-header">
        <div>
          <p class="hl-popup-eyebrow">BENGALURU WARD</p>
          <h3 class="hl-popup-title">${escapeHtml(zone.zone_name)}</h3>
        </div>
        <span class="risk-badge ${risk.cssClass} hl-popup-risk">${risk.label}</span>
      </header>
      <div class="hl-popup-score">
        <span>Hotspot score</span>
        <strong>${score.toFixed(1)}<small> / 100</small></strong>
      </div>
      <div class="hl-popup-metrics">
        <div class="hl-popup-metric">
          <span>Local temperature</span>
          <strong>${Number.isFinite(temperature) ? `${temperature.toFixed(1)}\u00b0C` : "--"}</strong>
        </div>
        <div class="hl-popup-metric">
          <span>UHI uplift</span>
          <strong>+${uplift.toFixed(1)}\u00b0C</strong>
        </div>
        <div class="hl-popup-metric">
          <span>Schools / hospitals</span>
          <strong>${sensitiveSites}</strong>
        </div>
        <div class="hl-popup-metric">
          <span>Weather source</span>
          <strong>${weatherLabel}</strong>
        </div>
      </div>
      <div class="hl-popup-spatial">
        <h4>Spatial context</h4>
        <p><span>Center</span><strong>${spatial.centerLabel}</strong></p>
        <p><span>Ward span</span><strong>~${spatial.spanLabel}</strong></p>
        <p><span>Outer heat halo</span><strong>~${spatial.outerRadiusMeters} m</strong></p>
      </div>
      <div class="hl-popup-causes">
        <h4>Heat drivers</h4>
        ${causeRows}
      </div>
      <div class="hl-popup-preview" data-preview-zone="${escapeHtml(zone.zone_id)}">
        <h4>Quick cooling preview</h4>
        <p class="hl-popup-preview-preset">+30% Trees, +30% Roofs, +20% Shade</p>
        <p><span>Estimated change</span><strong class="preview-change">Loading...</strong></p>
        <p><span>Projected result</span><strong class="preview-result">--</strong></p>
      </div>
      <button class="hl-popup-focus" type="button" data-focus-zone="${escapeHtml(zone.zone_id)}">
        Focus &amp; Simulate Zone
      </button>
    </article>`;
}

async function fillPopupPreview(popupElement) {
  const box = popupElement?.querySelector("[data-preview-zone]");
  if (!box) return;
  const change = box.querySelector(".preview-change");
  const result = box.querySelector(".preview-result");
  try {
    const sim = await requestSimulation({
      zone_id: box.dataset.previewZone,
      tree_pct: 30,
      cool_roof_pct: 30,
      shade_pct: 20,
      candidate_id: null,
    });
    change.textContent = `${formatDrop(sim.temp_drop_c)}, ${formatScoreChange(sim.score_reduction)} score`;
    result.textContent = `${sim.simulated_temp_c}\u00b0C, ${sim.simulated_hotspot_score}/100`;
  } catch (err) {
    change.textContent = "Unavailable";
  }
}

function buildTooltipHtml(zone) {
  const spatial = getZoneSpatialInfo(zone);
  return `
    <div class="hl-tooltip-card">
      <strong class="hl-tooltip-title">${escapeHtml(zone.zone_name)}</strong>
      <span>Center ${spatial.centerLabel}</span>
      <span>Spread ~${spatial.spanLabel}, halo ~${spatial.outerRadiusMeters} m</span>
      <strong class="hl-tooltip-cooling">Click for details and cooling preview</strong>
    </div>`;
}

function initMap() {
  map = L.map("map").setView([12.8675, 77.439], 14);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
  zoneLayer = L.layerGroup().addTo(map);
  candidateLayer = L.layerGroup().addTo(map);
  map.createPane("interventions").style.zIndex = 450;
  interventionLayer = L.layerGroup().addTo(map);
  map.on("popupopen", (event) => {
    const popupElement = event.popup.getElement();
    setTimeout(() => {
      if (!popupElement?.isConnected) return;
      const popupBounds = popupElement.getBoundingClientRect();
      const mapBounds = map.getContainer().getBoundingClientRect();
      const padding = 8;
      const verticalPan = popupBounds.top < mapBounds.top + padding
        ? mapBounds.top + padding - popupBounds.top
        : popupBounds.bottom > mapBounds.bottom - padding
          ? mapBounds.bottom - padding - popupBounds.bottom
          : 0;
      if (verticalPan) map.panBy([0, -verticalPan], { animate: false });
    }, 300);
    fillPopupPreview(popupElement);
    const focusButton = popupElement?.querySelector(".hl-popup-focus");
    if (!focusButton) return;
    focusButton.addEventListener("click", (clickEvent) => {
      L.DomEvent.stopPropagation(clickEvent);
      const zoneId = focusButton.getAttribute("data-focus-zone");
      if (zoneId) selectZone(zoneId, true, true);
    });
  });
}

function renderMapZones() {
  zoneLayer.clearLayers();
  zonesData.forEach((zone) => {
    const b = zone.bbox;
    const center = getZoneCenterLatLng(zone);
    const spatial = getZoneSpatialInfo(zone);
    const color = heatColor(zone.hotspot_score);
    const score = Number(zone.hotspot_score) || 0;
    const haloRadius = spatial.radiusMeters;
    const intensity = Math.min(1, Math.max(0.35, score / 100));
    const rect = L.rectangle(
      [[b.south, b.west], [b.north, b.east]],
      { color, weight: 1.5, fillColor: color, fillOpacity: 0.22 }
    );
    rect._hlZoneId = zone.zone_id;
    rect.bindPopup(buildPopupHtml(zone), {
      className: "hl-popup-shell",
      maxWidth: 360,
      maxHeight: 280,
      minWidth: 280,
    });
    rect.bindTooltip(buildTooltipHtml(zone), {
      className: "hl-map-tooltip",
      direction: "top",
      sticky: true,
      opacity: 0.98,
      offset: [0, -4],
    });
    rect.on("click", async () => {
      activeZoneId = zone.zone_id;
      els.zoneSelect.value = zone.zone_id;
      renderZoneDetails(zone);
      renderWardRanking();
      map.panTo(center);
      await activateZone(zone.zone_id);
    });
    rect.addTo(zoneLayer);

    [
      { radius: spatial.outerRadiusMeters, opacity: 0.035 },
      { radius: haloRadius, opacity: 0.075 },
      { radius: haloRadius * 0.55, opacity: 0.14 },
    ].forEach((halo) => {
      const circle = L.circle(center, {
        radius: halo.radius,
        stroke: false,
        fillColor: color,
        fillOpacity: halo.opacity * intensity,
        interactive: false,
        bubblingMouseEvents: false,
      });
      circle._hlHaloZoneId = zone.zone_id;
      circle.addTo(zoneLayer);
    });
  });
  renderWardRanking();
  paintMap();
}

function currentSim() {
  return lastSim && lastSimZoneId === activeZoneId ? lastSim : null;
}

function paintMap() {
  if (!zoneLayer) return;
  const sim = currentSim();
  zoneLayer.eachLayer((layer) => {
    const zoneId = layer._hlZoneId || layer._hlHaloZoneId;
    const zone = zonesData.find((item) => item.zone_id === zoneId);
    if (!zone) return;
    const isActive = zoneId === activeZoneId;
    const simulated = isActive && mapMode !== "before" && sim;
    const color = heatColor(simulated ? sim.simulated_hotspot_score : zone.hotspot_score);
    if (layer._hlHaloZoneId) {
      layer.setStyle({ fillColor: color });
      return;
    }
    const cooled = simulated && Number(sim.temp_drop_c) >= 0.005;
    layer.setStyle({
      color: cooled && mapMode === "diff" ? "#0b7285" : color,
      fillColor: color,
      weight: isActive ? (simulated ? 4 : 3) : 1.5,
      dashArray: cooled ? "8 6" : null,
      fillOpacity: simulated ? 0.32 : 0.22,
    });
  });
  map.getContainer().classList.toggle("show-simulated", mapMode !== "before");
  renderInterventions();
}

// Illustrative placement only: scaled from the API's sim.applied, no scoring here.
function renderInterventions() {
  interventionLayer.clearLayers();
  const sim = currentSim();
  const applied = mapMode !== "before" ? sim?.applied : null;
  els.interventionLegend.hidden = !applied;
  const geometry = zoneGeometryCache.get(activeZoneId);
  if (!applied || !geometry) return;

  const caps = activeCaps();
  const site = selectedSite();
  const lonScale = site ? Math.cos((site.lat * Math.PI) / 180) : 1;
  const distance = ([lat, lon]) => Math.hypot(lat - site.lat, (lon - site.lon) * lonScale);
  // Takes the share of items matching applied / cap, nearest to the selected site first.
  const pick = (items, pct, capKey, distanceOf) => {
    const cap = Number(caps?.[capKey]) || 100;
    if (!(pct > 0)) return [];
    const ordered = site ? [...items].sort((a, b) => distanceOf(a) - distanceOf(b)) : items;
    return ordered.slice(0, Math.ceil(ordered.length * Math.min(1, pct / cap)));
  };
  const note = geometry.source === "overpass-live" ? "" : " \u00b7 approximate placement";
  const add = (layer, text) => layer.bindTooltip(text + note, { sticky: true }).addTo(interventionLayer);
  const pane = "interventions";
  const toLatLng = (item) => [item.lat, item.lon];
  const pointDistance = (point) => distance(point);

  const shade = Number(applied.shade_pct) || 0;
  const roadDistance = (line) => Math.min(...line.map(distance));
  pick(geometry.roads, shade, "max_shade_pct", roadDistance).forEach((line) => {
    const text = `Shade Corridor (+${shade}%)`;
    add(L.polyline(line, { pane, color: "#7b3fa0", weight: 9, opacity: 0.7 }), text);
    add(L.polyline(line, { pane, color: "#e9d8fd", weight: 2, dashArray: "6 8" }), text);
  });

  const roof = Number(applied.cool_roof_pct) || 0;
  pick(geometry.buildings.map(toLatLng), roof, "max_cool_roof_pct", pointDistance).forEach((point) => {
    add(L.circleMarker(point, { pane, radius: 6, color: "#0288d1", weight: 2, fillColor: "#e0f7fa", fillOpacity: 0.9 }),
      `Cool Roof Coating (+${roof}%)`);
  });

  const tree = Number(applied.tree_pct) || 0;
  let spots = geometry.open_spaces.map(toLatLng);
  if (spots.length < 12) {
    // Few mapped parks or trees here: add verge points about 7 m off real street vertices.
    const edges = geometry.roads.flatMap((line) => line.map(([lat, lon], i) => {
      const [aLat, aLon] = line[Math.max(0, i - 1)];
      const [bLat, bLon] = line[Math.min(line.length - 1, i + 1)];
      const scale = Math.cos((lat * Math.PI) / 180);
      const dy = bLat - aLat;
      const dx = (bLon - aLon) * scale;
      const step = 0.000063 / (Math.hypot(dx, dy) || 1);
      return [lat + dx * step, lon - (dy * step) / scale];
    }));
    const stride = Math.ceil(edges.length / (35 - spots.length));
    spots = spots.concat(edges.filter((_, i) => i % stride === 0));
  }
  pick(spots, tree, "max_tree_pct", pointDistance).forEach(([lat, lon]) => {
    [[0, 0, 6], [0.00011, 0.00009, 4], [-0.00008, 0.00012, 4]].forEach(([dLat, dLon, radius]) => {
      add(L.circleMarker([lat + dLat, lon + dLon], { pane, radius, color: "#1b7f4b", weight: 1.5, fillColor: "#2ecc71", fillOpacity: 0.65 }),
        `Added Tree Canopy (+${tree}%)`);
    });
  });
}

function renderDiff() {
  els.diffStrip.hidden = mapMode !== "diff";
  if (els.diffStrip.hidden) return;
  const sim = currentSim();
  if (!sim) {
    els.diffStrip.textContent = "Simulation not available yet.";
    return;
  }
  const savings = Number(sim.estimated_electricity_savings_pct) || 0;
  const cells = [
    ["Baseline", `${sim.before_after.before.temp_c}\u00b0C, score ${sim.before_after.before.hotspot_score}`],
    ["Simulated", `${sim.before_after.after.temp_c}\u00b0C, score ${sim.before_after.after.hotspot_score}`],
    ["Temperature drop", formatDrop(sim.temp_drop_c)],
    ["Score shift", `${sim.baseline_hotspot_score} -> ${sim.simulated_hotspot_score}`],
    ["Electricity savings", `+${savings.toFixed(1)}%`],
  ];
  els.diffStrip.innerHTML = cells
    .map(([label, value]) => `<div><span>${label}</span><strong>${escapeHtml(value)}</strong></div>`)
    .join("");
}

function setMapMode(mode) {
  mapMode = mode;
  document.querySelectorAll("[data-map-mode]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.mapMode === mode));
  });
  paintMap();
  renderDiff();
}

function selectedSite() {
  return candidateSites.find((site) => site.id === selectedCandidateId) || null;
}

function activeCaps() {
  return selectedSite()?.feasibility_caps || wardCaps;
}

function applyCaps() {
  const caps = activeCaps();
  SLIDERS.forEach(({ el, capKey }) => {
    const cap = Number(caps?.[capKey]);
    el.max = caps && Number.isFinite(cap) ? cap : 100;
  });
  updateSliderFeedback();
}

function updateSliderFeedback() {
  const hasCaps = Boolean(activeCaps());
  SLIDERS.forEach(({ el, val, badge, key }) => {
    val.textContent = hasCaps ? `${el.value}% / ${el.max}% max` : `${el.value}%`;
    const atMax = hasCaps && Number(el.value) >= Number(el.max);
    badge.hidden = !(capFlags?.[key] === true || atMax);
  });
}

function capsText(caps) {
  return `Trees ${caps?.max_tree_pct ?? "--"}%, roofs ${caps?.max_cool_roof_pct ?? "--"}%, shade ${caps?.max_shade_pct ?? "--"}%`;
}

function updateSiteContext() {
  const site = selectedSite();
  const zone = zonesData.find((item) => item.zone_id === activeZoneId);
  const info = site ? TYPE_INFO[site.type] : null;
  els.siteBanner.hidden = !site;
  els.siteBannerText.textContent = site ? `Target Site: ${site.name}` : "";
  els.siteExplain.hidden = !site;
  els.siteExplain.textContent = site && info
    ? `${site.name}: ${info.role} ${info.causeLabel} accounts for ${zone?.cause_breakdown?.[info.cause] ?? "--"}% of this ward's breakdown.`
    : "";
  document.querySelectorAll("[data-cause]").forEach((row) => {
    row.classList.toggle("cause-focus", row.dataset.cause === info?.cause);
  });
  candidateMarkers.forEach((marker, id) => {
    marker.getElement()?.classList.toggle("is-selected", id === selectedCandidateId);
  });
}

function renderCandidates() {
  candidateLayer.clearLayers();
  candidateMarkers.clear();
  const zone = zonesData.find((item) => item.zone_id === activeZoneId);
  candidateSites.forEach((site) => {
    const info = TYPE_INFO[site.type];
    if (!info || !Number.isFinite(site.lat) || !Number.isFinite(site.lon)) return;
    const marker = L.marker([site.lat, site.lon], {
      title: `${info.label}: ${site.name}`,
      zIndexOffset: 500,
      icon: L.divIcon({
        className: `candidate-marker candidate-${site.type}`,
        html: `<span><b>${info.glyph}</b></span>`,
        iconSize: [28, 28],
        iconAnchor: [14, 14],
      }),
    });
    marker.bindPopup(
      `<div class="candidate-popup">
        <strong>${escapeHtml(site.name)}</strong>
        <p>${info.label}</p>
        <p>${info.role}</p>
        <p>${info.causeLabel}: ${escapeHtml(zone?.cause_breakdown?.[info.cause] ?? "--")}%</p>
        <p>Eligible caps: ${escapeHtml(capsText(site.feasibility_caps))}</p>
      </div>`,
      { maxWidth: 240 }
    );
    marker.on("click", () => selectCandidate(site.id));
    marker.addTo(candidateLayer);
    candidateMarkers.set(site.id, marker);
  });
  updateSiteContext();
}

function selectCandidate(id) {
  selectedCandidateId = id;
  capFlags = null;
  activeScenarioKey = null;
  applyCaps();
  updateSiteContext();
  runSimulation();
}

// Never rejects and is never awaited by the UI. Failures are not cached, so they retry.
function loadZoneGeometry(zoneId) {
  if (zoneGeometryCache.has(zoneId)) return Promise.resolve(zoneGeometryCache.get(zoneId));
  if (geometryRequests.has(zoneId)) return geometryRequests.get(zoneId);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 20000);
  const request = fetch(`${API_BASE}/zones/${encodeURIComponent(zoneId)}/geometry`, { signal: controller.signal })
    .then((res) => {
      if (!res.ok) throw new Error("Zone geometry unavailable");
      return res.json();
    })
    .then((geometry) => {
      if (![geometry.buildings, geometry.roads, geometry.open_spaces].every(Array.isArray)) {
        throw new Error("Incomplete zone geometry");
      }
      zoneGeometryCache.set(zoneId, geometry);
      if (zoneId === activeZoneId) renderInterventions();
      return geometry;
    })
    .catch(() => null)
    .finally(() => {
      clearTimeout(timer);
      geometryRequests.delete(zoneId);
    });
  geometryRequests.set(zoneId, request);
  return request;
}

async function loadZoneDetail(zoneId, force = false) {
  loadZoneGeometry(zoneId);
  if (zoneId !== detailZoneId) {
    detailZoneId = null;
    selectedCandidateId = null;
    wardCaps = null;
    candidateSites = [];
    lastSim = null;
    capFlags = null;
    applyCaps();
    renderCandidates();
    paintMap();
    renderDiff();
  } else if (!force) {
    return;
  }

  let detail;
  let fetched = false;
  try {
    const res = await fetch(`${API_BASE}/zones/${encodeURIComponent(zoneId)}`);
    if (!res.ok) throw new Error("Zone detail unavailable");
    detail = await res.json();
    fetched = true;
  } catch (err) {
    detail = zonesData.find((zone) => zone.zone_id === zoneId);
    fetched = customZones.has(zoneId);
  }
  if (zoneId !== activeZoneId || !detail) return;
  if (!fetched && zoneId === detailZoneId) return;

  detailZoneId = fetched ? zoneId : null;
  wardCaps = detail.feasibility_caps || null;
  const sites = detail.candidate_sites || [];
  if (JSON.stringify(sites) !== JSON.stringify(candidateSites)) {
    candidateSites = sites;
    renderCandidates();
  }
  applyCaps();
}

async function activateZone(zoneId) {
  updateSiteContext();
  paintMap();
  await loadZoneDetail(zoneId);
  if (zoneId !== activeZoneId) return;
  await runSimulation();
  if (comparisonLoaded) await compareScenarios(false);
}

function renderWardRanking() {
  if (!els.wardRankingBody) return;
  const sorted = [...zonesData].sort((a, b) => b.hotspot_score - a.hotspot_score);
  els.wardRankingBody.innerHTML = "";
  sorted.forEach((zone) => {
    const tr = document.createElement("tr");
    if (zone.zone_id === activeZoneId) tr.className = "selected";
    const risk = getRiskLevel(zone.hotspot_score);
    tr.innerHTML =
      `<td><strong>${escapeHtml(zone.zone_name)}</strong></td>` +
      `<td>${zone.hotspot_score} / 100 <span class="risk-badge ${risk.cssClass}">${risk.label}</span></td>` +
      `<td>${zone.current_temp_c}\u00b0C</td>` +
      `<td>+${zone.uhi_uplift_c}\u00b0C</td>` +
      `<td>${escapeHtml(zone.primary_cause)}</td>` +
      `<td>${escapeHtml(zone.data_sources?.cache_status || "unknown")}</td>`;
    tr.addEventListener("click", () => selectZone(zone.zone_id, true, true));
    els.wardRankingBody.appendChild(tr);
  });
}

function renderZoneDetails(zone) {
  els.zoneSummary.textContent = zone.summary;
  const risk = getRiskLevel(zone.hotspot_score);
  els.hotspotScore.innerHTML =
    `${zone.hotspot_score} / 100 ` +
    `<span class="risk-badge ${risk.cssClass}">${risk.label}</span>`;
  els.uhiUplift.textContent = `+${zone.uhi_uplift_c}\u00b0C`;
  els.currentTemp.textContent = `${zone.current_temp_c}\u00b0C`;
  els.sensitiveCount.textContent = zone.sensitive_sites?.schools_hospitals ?? 0;
  els.primaryCause.textContent = `Primary driver: ${zone.primary_cause}`;
  els.causeBuilding.textContent = `${zone.cause_breakdown.building_mass_pct}%`;
  els.causeRoad.textContent = `${zone.cause_breakdown.road_asphalt_pct}%`;
  els.causeGreen.textContent = `${zone.cause_breakdown.green_deficit_pct}%`;
  renderDriverBreakdown(zone);
  renderWeather(zone);
  const { lat, lon } = getZoneSpatialInfo(zone);
  document.querySelectorAll(".gmaps-link").forEach((link) => {
    link.href = `https://www.google.com/maps/@${lat},${lon},15z`;
  });
}

function renderWeather(zone) {
  const weather = zone.current_weather || zone.weather || zone.baseline_weather || {};
  const temp = Number(zone.current_temp_c ?? weather.temperature_c);
  const radiation = Number(weather.shortwave_radiation_wm2);
  const wind = Number(weather.wind_speed_kmh);
  const cloud = Number(weather.cloud_cover_pct);
  let kind = "sunny";
  let label = "Sunny / clear";
  if (!Number.isFinite(temp)) {
    kind = "unknown";
    label = "Weather unavailable";
  } else if (temp >= 34 || radiation >= 750) {
    kind = "heat";
    label = "High heat";
  } else if (wind >= 18) {
    kind = "windy";
    label = "Windy";
  } else if (cloud >= 70) {
    kind = "cloudy";
    label = "Overcast";
  } else if (cloud >= 30 || (radiation > 0 && radiation < 300)) {
    kind = "cloudy";
    label = "Partly cloudy";
  } else if (radiation === 0) {
    label = "Clear";
  }
  els.weatherWidget.className = `weather-widget weather-${kind}`;
  els.weatherTemp.textContent = Number.isFinite(temp) ? `${temp.toFixed(1)}\u00b0C` : "--\u00b0C";
  els.weatherPlace.textContent = zone.zone_name;
  els.weatherCondition.textContent = label;
}

function renderDriverBreakdown(zone) {
  if (!els.driverBreakdown) return;
  const causes = zone.cause_breakdown || {};
  const weather = zone.baseline_weather || {};
  const drivers = [
    { label: "Building Mass", value: Number(causes.building_mass_pct) || 0, color: "#d95d39" },
    { label: "Road / Impervious", value: Number(causes.road_asphalt_pct) || 0, color: "#f77f00" },
    { label: "Canopy Deficit", value: Number(causes.green_deficit_pct) || 0, color: "#2a9d8f" },
    {
      label: "Ambient Heat",
      value: Math.min(100, Math.max(0, (Number(weather.temperature_c) || 0) * 2.5)),
      color: "#d62828",
    },
  ];
  els.driverBreakdown.innerHTML = "";
  drivers.forEach((driver) => {
    const row = document.createElement("div");
    row.className = "driver-row";
    row.innerHTML =
      `<span>${driver.label}</span>` +
      `<div class="driver-bar-track"><div class="driver-bar-fill" style="background:${driver.color}"></div></div>` +
      `<strong>${driver.value.toFixed(1)}%</strong>`;
    els.driverBreakdown.appendChild(row);
    requestAnimationFrame(() => {
      const fill = row.querySelector(".driver-bar-fill");
      if (fill) fill.style.width = `${Math.min(100, Math.max(0, driver.value))}%`;
    });
  });
}

async function requestSimulation(body) {
  const res = await fetch(`${API_BASE}/simulate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error("Simulation unavailable");
  return res.json();
}

async function runSimulation() {
  if (!activeZoneId) return;
  const zoneId = activeZoneId;
  const seq = ++simSeq;
  capFlags = null;
  updateSliderFeedback();

  try {
    const sim = await requestSimulation({
      zone_id: zoneId,
      tree_pct: Number(els.treeSlider.value),
      cool_roof_pct: Number(els.roofSlider.value),
      shade_pct: Number(els.shadeSlider.value),
      candidate_id: selectedCandidateId,
    });
    if (seq !== simSeq || zoneId !== activeZoneId) return;
    lastSim = sim;
    lastSimZoneId = zoneId;
    capFlags = sim.cap_reached || null;
    els.beforeTemp.textContent = `${sim.before_after.before.temp_c}\u00b0C`;
    els.beforeScore.textContent = `${sim.before_after.before.hotspot_score}`;
    els.afterTemp.textContent = `${sim.before_after.after.temp_c}\u00b0C`;
    els.afterScore.textContent = `${sim.before_after.after.hotspot_score}`;
    els.tempDrop.textContent = formatDrop(sim.temp_drop_c);
    els.elecSavings.textContent = `${sim.estimated_electricity_savings_pct}%`;
  } catch (err) {
    if (seq !== simSeq) return;
    lastSim = null;
    [els.beforeTemp, els.beforeScore, els.afterTemp, els.afterScore, els.tempDrop, els.elecSavings]
      .forEach((element) => { element.textContent = "--"; });
    els.scenarioStatus.textContent = "Simulation unavailable while the API is waking up.";
  }
  updateSliderFeedback();
  paintMap();
  renderDiff();
}

async function selectZone(zoneId, panMap = false, fitMap = false) {
  activeZoneId = zoneId;
  els.zoneSelect.value = zoneId;
  const zone = zonesData.find((z) => z.zone_id === zoneId);
  if (zone) {
    renderZoneDetails(zone);
    renderMapZones();
    if (panMap && zone.center) map.panTo([zone.center.lat, zone.center.lon]);
    if (fitMap && zone.bbox) {
      map.fitBounds([
        [zone.bbox.south, zone.bbox.west],
        [zone.bbox.north, zone.bbox.east],
      ], { padding: [20, 20] });
    }
  }
  await activateZone(zoneId);
}

function updateLastUpdated(timestamp) {
  if (!timestamp) {
    els.lastUpdated.textContent = "Updated: unavailable";
    return;
  }
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) {
    els.lastUpdated.textContent = "Updated: unavailable";
    return;
  }
  const localTime = date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  els.lastUpdated.textContent = `Updated ${localTime} \u00b7 Auto-sync 60s`;
}

function presetScenarios() {
  return [
    { name: "Baseline", tree_pct: 0, cool_roof_pct: 0, shade_pct: 0 },
    {
      name: "Current Slider Mix",
      tree_pct: Number(els.treeSlider.value),
      cool_roof_pct: Number(els.roofSlider.value),
      shade_pct: Number(els.shadeSlider.value),
    },
    { name: "Green Canopy Push", tree_pct: 40, cool_roof_pct: 10, shade_pct: 10 },
    { name: "Cool Roof Mandate", tree_pct: 10, cool_roof_pct: 45, shade_pct: 10 },
    { name: "Balanced Ward Package", tree_pct: 30, cool_roof_pct: 30, shade_pct: 25 },
  ];
}

function applyScenario(scenario, row) {
  activeScenarioKey = scenario.name;
  els.scenarioTableBody.querySelectorAll("tr").forEach((tr) => {
    tr.classList.toggle("selected", tr === row);
  });
  els.treeSlider.value = scenario.tree_pct;
  els.roofSlider.value = scenario.cool_roof_pct;
  els.shadeSlider.value = scenario.shade_pct;
  runSimulation();
}

async function compareScenarios(usePinned = false, animateRows = false) {
  if (isComparing || !activeZoneId) return;
  isComparing = true;
  comparisonLoaded = true;
  const zoneId = activeZoneId;
  els.comparePresetsBtn.disabled = true;
  els.pinScenarioBtn.disabled = true;
  els.scenarioStatus.textContent = "Comparing scenarios...";

  const scenarios = usePinned && pinnedScenarios.length
    ? pinnedScenarios
    : presetScenarios();

  try {
    const res = await fetch(`${API_BASE}/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        zone_id: zoneId,
        scenarios: scenarios.map(({ tree_pct, cool_roof_pct, shade_pct }) => ({
          tree_pct,
          cool_roof_pct,
          shade_pct,
        })),
      }),
    });
    if (!res.ok) throw new Error("Comparison unavailable");
    const payload = await res.json();
    const results = payload.scenarios || [];
    if (!results.length) throw new Error("No comparison results");

    const ranked = results.map((result, index) => ({
      result,
      scenario: scenarios[index],
    })).sort((a, b) =>
      a.result.simulated_hotspot_score - b.result.simulated_hotspot_score
    );
    const bestScore = ranked[0].result.simulated_hotspot_score;
    const bestTempDrop = Math.max(
      0,
      ...ranked.map(({ result }) => Number(result.temp_drop_c) || 0)
    );
    els.scenarioTableBody.innerHTML = "";

    ranked.forEach(({ result, scenario }) => {
      const tr = document.createElement("tr");
      if (animateRows) tr.classList.add("compare-row-enter");
      if (scenario.name === activeScenarioKey) tr.classList.add("selected");
      tr.tabIndex = 0;
      const mix = result.interventions;
      const isTop = result.simulated_hotspot_score === bestScore;
      const tempDrop = Number(result.temp_drop_c) || 0;
      const barWidth = bestTempDrop > 0
        ? Math.round((tempDrop / bestTempDrop) * 100)
        : 0;
      tr.innerHTML =
        `<td><strong>${scenario.name}</strong>${isTop ? '<span class="top-cooling-badge">Top Cooling</span>' : ""}</td>` +
        `<td>${mix.tree_pct}% / ${mix.cool_roof_pct}% / ${mix.shade_pct}%</td>` +
        `<td>${result.simulated_hotspot_score} (${formatScoreChange(result.score_reduction)})</td>` +
        `<td>${result.simulated_temp_c}\u00b0C (${formatDrop(tempDrop)})` +
        `<div class="compare-bar-track" aria-label="Temperature change ${formatDrop(tempDrop)}"><div class="compare-bar-fill"></div></div></td>`;
      tr.addEventListener("click", () => applyScenario(scenario, tr));
      tr.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          applyScenario(scenario, tr);
        }
      });
      els.scenarioTableBody.appendChild(tr);
      requestAnimationFrame(() => {
        const fill = tr.querySelector(".compare-bar-fill");
        if (fill) fill.style.width = `${barWidth}%`;
      });
    });
    els.scenarioStatus.textContent = `Compared ${ranked.length} ward-wide scenarios for ${payload.zone_name}. Select a row to show it on the map.`;
  } catch (err) {
    els.scenarioStatus.textContent = "Comparison unavailable while the API is waking up.";
  } finally {
    isComparing = false;
    els.comparePresetsBtn.disabled = false;
    els.pinScenarioBtn.disabled = false;
  }
  if (zoneId !== activeZoneId) await compareScenarios(usePinned);
}

async function syncZones(forceRefresh = false) {
  if (isSyncing) return;
  isSyncing = true;
  const selectedZoneId = activeZoneId;
  if (forceRefresh) {
    els.refreshNowBtn.disabled = true;
    els.quickRefreshBtn.disabled = true;
    els.refreshNowBtn.textContent = "Refreshing...";
  }
  if (forceRefresh || !initialLoadComplete) {
    setStatusState("syncing", "Syncing / Cold Start");
  }

  try {
    const healthRes = await fetch(`${API_BASE}/health`);
    if (!healthRes.ok) throw new Error("Health check failed");
    els.apiStatus.title = `Connected to ${API_BASE}`;

    const url = forceRefresh ? `${API_BASE}/refresh` : `${API_BASE}/zones`;
    const zonesRes = await fetch(url, { method: forceRefresh ? "POST" : "GET" });
    if (!zonesRes.ok) throw new Error("Zone sync failed");
    const payload = await zonesRes.json();
    zonesData = payload.zones || [];

    const priorSelection = activeZoneId || selectedZoneId || els.zoneSelect.value;
    customZones.forEach((zone, id) => {
      if (!zonesData.some((item) => item.zone_id === id)) zonesData.push(zone);
    });
    fillZoneSelect();

    if (zonesData.length > 0) {
      const retained = zonesData.find((zone) => zone.zone_id === priorSelection);
      activeZoneId = retained ? priorSelection : zonesData[0].zone_id;
      els.zoneSelect.value = activeZoneId;
      renderMapZones();
      const zone = zonesData.find((item) => item.zone_id === activeZoneId);
      if (zone) renderZoneDetails(zone);
      const cacheStatus = zone?.data_sources?.cache_status;
      if (cacheStatus === "fresh-live") {
        setStatusState("live", "Live Open-Meteo");
      } else {
        setStatusState("cached", "Cached");
      }
      await loadZoneDetail(activeZoneId, forceRefresh);
      await runSimulation();
      if (comparisonLoaded) await compareScenarios(pinnedScenarios.length > 0);
      if (!initialLoadComplete) {
        const center = zonesData.find((item) => item.zone_id === activeZoneId)?.center;
        if (center) map.setView([center.lat, center.lon], 14);
        initialLoadComplete = true;
      }
    } else {
      setStatusState("cached", "Cached");
    }
    updateLastUpdated(payload.last_updated_utc);
  } catch (err) {
    setStatusState("offline", "Offline");
    els.apiStatus.title = `Unable to reach ${API_BASE}`;
    els.lastUpdated.textContent = "Cache unavailable";
  } finally {
    isSyncing = false;
    if (forceRefresh) {
      els.refreshNowBtn.disabled = false;
      els.quickRefreshBtn.disabled = false;
      els.refreshNowBtn.textContent = "Refresh";
    }
  }
}

function fillZoneSelect() {
  els.zoneSelect.innerHTML = "";
  zonesData.forEach((zone) => {
    const opt = document.createElement("option");
    opt.value = zone.zone_id;
    opt.textContent = `${zone.zone_name} (${zone.hotspot_score}/100)`;
    els.zoneSelect.appendChild(opt);
  });
}

function openPanel(id) {
  document.querySelectorAll(".drawer").forEach((panel) => { panel.hidden = panel.id !== id; });
  document.querySelectorAll("[data-panel]").forEach((button) => {
    button.setAttribute("aria-expanded", String(button.dataset.panel === id));
  });
}

async function analyzeLink(event) {
  event.preventDefault();
  const note = els.placeStatus;
  note.className = "";
  note.textContent = "Analyzing area...";
  els.analyzeBtn.disabled = true;
  try {
    const res = await fetch(`${API_BASE}/zones/from-link`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: els.placeUrl.value.trim(), name: els.placeName.value.trim() }),
    });
    const payload = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(typeof payload.detail === "string" ? payload.detail : "That link could not be analyzed. Use a full Google Maps link that shows a location.");
    }
    const zone = payload.zone || payload;
    if (!zone.zone_id || !zone.bbox || !zone.cause_breakdown) throw new Error("The server returned incomplete area data.");
    customZones.set(zone.zone_id, zone);
    const index = zonesData.findIndex((item) => item.zone_id === zone.zone_id);
    if (index < 0) zonesData.push(zone);
    else zonesData[index] = zone;
    fillZoneSelect();
    detailZoneId = null;
    await selectZone(zone.zone_id, false, true);
    note.textContent = "Analyzed custom area \u2014 caps calculated for this location";
  } catch (err) {
    note.className = "error";
    note.textContent = err instanceof TypeError ? "Can\u2019t reach the API. Check the connection and try again." : err.message;
  } finally {
    els.analyzeBtn.disabled = false;
  }
}

async function boot() {
  setStatusState("", "Connecting...");
  initMap();
  await syncZones(false);
}

els.zoneSelect.addEventListener("change", (e) => selectZone(e.target.value, true));
SLIDERS.forEach(({ el }) => {
  el.addEventListener("input", () => {
    activeScenarioKey = null;
    els.scenarioTableBody.querySelectorAll("tr.selected").forEach((tr) => tr.classList.remove("selected"));
    runSimulation();
  });
});
els.resetBtn.addEventListener("click", () => {
  SLIDERS.forEach(({ el }) => { el.value = 0; });
  activeScenarioKey = null;
  runSimulation();
});
els.wardWideBtn.addEventListener("click", () => {
  map.closePopup();
  selectCandidate(null);
});
els.refreshNowBtn.addEventListener("click", () => syncZones(true));
els.comparePresetsBtn.addEventListener("click", () => compareScenarios(false, true));
els.pinScenarioBtn.addEventListener("click", () => {
  if (pinnedScenarios.length >= 5) {
    els.scenarioStatus.textContent = "A maximum of 5 pinned scenarios is supported.";
    return;
  }
  pinnedScenarios.push({
    name: `Pinned Mix ${pinnedScenarios.length + 1}`,
    tree_pct: Number(els.treeSlider.value),
    cool_roof_pct: Number(els.roofSlider.value),
    shade_pct: Number(els.shadeSlider.value),
  });
  activeScenarioKey = pinnedScenarios[pinnedScenarios.length - 1].name;
  compareScenarios(true, true);
});

document.querySelectorAll("[data-map-mode]").forEach((button) => {
  button.addEventListener("click", () => setMapMode(button.dataset.mapMode));
});
document.querySelectorAll("[data-panel]").forEach((button) => {
  button.addEventListener("click", () => {
    openPanel(button.getAttribute("aria-expanded") === "true" ? null : button.dataset.panel);
  });
});
document.querySelectorAll(".drawer-close").forEach((button) => {
  button.addEventListener("click", () => openPanel(null));
});
els.placeForm.addEventListener("submit", analyzeLink);
els.quickRefreshBtn.addEventListener("click", () => syncZones(true));
els.quickToggleBtn.addEventListener("click", () => {
  setMapMode(mapMode === "before" ? "after" : "before");
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") openPanel(null);
});

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") syncZones(false);
});

boot();
setInterval(() => syncZones(false), AUTO_REFRESH_INTERVAL_MS);