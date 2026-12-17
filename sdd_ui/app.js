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
let zonesData = [];
let activeZoneId = null;
let isSyncing = false;
let initialLoadComplete = false;
let isComparing = false;
let comparisonLoaded = false;
let pinnedScenarios = [];

const els = {
  apiStatus: document.getElementById("apiStatus"),
  apiStatusText: document.getElementById("apiStatusText"),
  lastUpdated: document.getElementById("lastUpdated"),
  refreshNowBtn: document.getElementById("refreshNowBtn"),
  zoneSelect: document.getElementById("zoneSelect"),
  zoneSummary: document.getElementById("zoneSummary"),
  hotspotScore: document.getElementById("hotspotScore"),
  uhiUplift: document.getElementById("uhiUplift"),
  currentTemp: document.getElementById("currentTemp"),
  sensitiveCount: document.getElementById("sensitiveCount"),
  primaryCause: document.getElementById("primaryCause"),
  causeBuilding: document.getElementById("causeBuilding"),
  causeRoad: document.getElementById("causeRoad"),
  causeGreen: document.getElementById("causeGreen"),
  treeSlider: document.getElementById("treeSlider"),
  roofSlider: document.getElementById("roofSlider"),
  shadeSlider: document.getElementById("shadeSlider"),
  treeVal: document.getElementById("treeVal"),
  roofVal: document.getElementById("roofVal"),
  shadeVal: document.getElementById("shadeVal"),
  resetBtn: document.getElementById("resetBtn"),
  beforeTemp: document.getElementById("beforeTemp"),
  beforeScore: document.getElementById("beforeScore"),
  afterTemp: document.getElementById("afterTemp"),
  afterScore: document.getElementById("afterScore"),
  tempDrop: document.getElementById("tempDrop"),
  elecSavings: document.getElementById("elecSavings"),
  wardRankingBody: document.getElementById("wardRankingBody"),
  comparePresetsBtn: document.getElementById("comparePresetsBtn"),
  pinScenarioBtn: document.getElementById("pinScenarioBtn"),
  scenarioStatus: document.getElementById("scenarioStatus"),
  scenarioTableBody: document.getElementById("scenarioTableBody"),
  driverBreakdown: document.getElementById("driverBreakdown"),
};

els.apiStatus.title = `Connected to ${API_BASE}`;

function getRelativeTier(score) {
  const parsedScore = Number(score);
  const numericScore = Number.isFinite(parsedScore) ? parsedScore : 0;
  const fallbackTier = numericScore >= 70
    ? { label: "Critical", cssClass: "risk-critical", color: "#d62828" }
    : numericScore >= 56
      ? { label: "High", cssClass: "risk-high", color: "#f77f00" }
      : numericScore >= 40
        ? { label: "Moderate", cssClass: "risk-moderate", color: "#fcbf49" }
        : { label: "Low", cssClass: "risk-low", color: "#2a9d8f" };
  const batchScores = zonesData
    .map((zone) => Number(zone?.hotspot_score))
    .filter(Number.isFinite);

  if (batchScores.length === 0) return fallbackTier;

  const minimum = Math.min(...batchScores);
  const maximum = Math.max(...batchScores);
  const spread = maximum - minimum;
  if (spread < 1.5) return fallbackTier;

  const relativeScore = (numericScore - minimum) / spread;
  if (relativeScore >= 0.75) {
    return { label: "Critical", cssClass: "risk-critical", color: "#d62828" };
  }
  if (relativeScore >= 0.45) {
    return { label: "High", cssClass: "risk-high", color: "#f77f00" };
  }
  if (relativeScore >= 0.20) {
    return { label: "Moderate", cssClass: "risk-moderate", color: "#fcbf49" };
  }
  return { label: "Low", cssClass: "risk-low", color: "#2a9d8f" };
}

function getRiskLevel(score) {
  const { label, cssClass } = getRelativeTier(score);
  return { label, cssClass };
}

function setStatusState(state, text) {
  if (!els.apiStatus || !els.apiStatusText) return;
  els.apiStatus.classList.remove("live", "cached", "offline");
  if (state) els.apiStatus.classList.add(state);
  els.apiStatusText.textContent = text;
}

function heatColor(score) {
  return getRelativeTier(score).color;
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

function getQuickCoolingPreview(zone) {
  const baseScore = Math.max(0, Math.min(100, Number(zone?.hotspot_score) || 0));
  const baseTemp = Number(zone?.current_temp_c) || 0;
  const bFactor = 0.85 + ((Number(zone?.cause_breakdown?.building_mass_pct) || 33) / 100) * 0.45;
  const gFactor = 0.85 + ((Number(zone?.cause_breakdown?.green_deficit_pct) || 33) / 100) * 0.45;
  const scoreDrop = Math.min(
    baseScore * 0.35,
    Number((7.5 * ((bFactor + gFactor) / 2)).toFixed(1))
  );
  const tempDrop = Math.min(2.5, Number((0.45 + (scoreDrop / 100) * 3.2).toFixed(2)));
  const projectedScore = Math.max(0, Math.round(baseScore - scoreDrop));
  const projectedTemp = Number((baseTemp - tempDrop).toFixed(2));

  return {
    presetLabel: "+30% Trees \u00b7 +30% Roofs \u00b7 +20% Shade",
    tempDrop,
    scoreDrop,
    projectedTemp,
    projectedScore,
  };
}

function buildPopupHtml(zone) {
  const risk = getRiskLevel(zone.hotspot_score);
  const spatial = getZoneSpatialInfo(zone);
  const preview = getQuickCoolingPreview(zone);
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
      <div class="hl-popup-preview">
        <h4>Quick cooling preview</h4>
        <p class="hl-popup-preview-preset">${escapeHtml(preview.presetLabel)}</p>
        <p><span>Estimated change</span><strong>-${preview.tempDrop.toFixed(2)}\u00b0C \u00b7 -${preview.scoreDrop.toFixed(1)} score</strong></p>
        <p><span>Projected result</span><strong>${preview.projectedTemp.toFixed(2)}\u00b0C \u00b7 ${preview.projectedScore}/100</strong></p>
      </div>
      <button class="hl-popup-focus" type="button" data-focus-zone="${escapeHtml(zone.zone_id)}">
        Focus &amp; Simulate Zone
      </button>
    </article>`;
}

function buildTooltipHtml(zone) {
  const spatial = getZoneSpatialInfo(zone);
  const preview = getQuickCoolingPreview(zone);
  return `
    <div class="hl-tooltip-card">
      <strong class="hl-tooltip-title">${escapeHtml(zone.zone_name)}</strong>
      <span>Center ${spatial.centerLabel}</span>
      <span>Spread ~${spatial.spanLabel} \u00b7 halo ~${spatial.outerRadiusMeters} m</span>
      <strong class="hl-tooltip-cooling">
        Preview: -${preview.tempDrop.toFixed(2)}\u00b0C \u00b7 -${preview.scoreDrop.toFixed(1)} score
      </strong>
    </div>`;
}

function initMap() {
  map = L.map("map").setView([12.8675, 77.439], 14);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
  zoneLayer = L.layerGroup().addTo(map);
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
      {
        color,
        weight: zone.zone_id === activeZoneId ? 3 : 1.5,
        fillColor: color,
        fillOpacity: 0.22,
      }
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
      zoneLayer.eachLayer((layer) => {
        if (layer._hlZoneId) {
          layer.setStyle({ weight: layer._hlZoneId === activeZoneId ? 3 : 1.5 });
        }
      });
      map.panTo(center);
      await runSimulation();
      if (comparisonLoaded) await compareScenarios(false);
    });
    rect.addTo(zoneLayer);

    [
      { radius: spatial.outerRadiusMeters, opacity: 0.035 },
      { radius: haloRadius, opacity: 0.075 },
      { radius: haloRadius * 0.55, opacity: 0.14 },
    ].forEach((halo) => {
      L.circle(center, {
        radius: halo.radius,
        stroke: false,
        fillColor: color,
        fillOpacity: halo.opacity * intensity,
        interactive: false,
        bubblingMouseEvents: false,
      }).addTo(zoneLayer);
    });
  });
  renderWardRanking();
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
      `<td><strong>${zone.zone_name}</strong></td>` +
      `<td>${zone.hotspot_score} / 100 <span class="risk-badge ${risk.cssClass}">${risk.label}</span></td>` +
      `<td>${zone.current_temp_c}\u00b0C</td>` +
      `<td>+${zone.uhi_uplift_c}\u00b0C</td>` +
      `<td>${zone.primary_cause}</td>` +
      `<td>${zone.data_sources?.cache_status || "unknown"}</td>`;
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
}

function renderDriverBreakdown(zone) {
  if (!els.driverBreakdown) return;
  const causes = zone.cause_breakdown || {};
  const weather = zone.baseline_weather || {};
  const drivers = [
    {
      label: "Building Mass",
      value: Number(causes.building_mass_pct) || 0,
      color: "#d95d39",
    },
    {
      label: "Road / Impervious",
      value: Number(causes.road_asphalt_pct) || 0,
      color: "#f77f00",
    },
    {
      label: "Canopy Deficit",
      value: Number(causes.green_deficit_pct) || 0,
      color: "#2a9d8f",
    },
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

async function runSimulation() {
  if (!activeZoneId) return;
  const treePct = Number(els.treeSlider.value);
  const roofPct = Number(els.roofSlider.value);
  const shadePct = Number(els.shadeSlider.value);
  els.treeVal.textContent = treePct;
  els.roofVal.textContent = roofPct;
  els.shadeVal.textContent = shadePct;

  try {
    const res = await fetch(`${API_BASE}/simulate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        zone_id: activeZoneId,
        tree_pct: treePct,
        cool_roof_pct: roofPct,
        shade_pct: shadePct,
      }),
    });
    if (!res.ok) throw new Error("Simulation unavailable");
    const sim = await res.json();
    els.beforeTemp.textContent = `${sim.before_after.before.temp_c}\u00b0C`;
    els.beforeScore.textContent = `${sim.before_after.before.hotspot_score}`;
    els.afterTemp.textContent = `${sim.before_after.after.temp_c}\u00b0C`;
    els.afterScore.textContent = `${sim.before_after.after.hotspot_score}`;
    const numericDrop = Number(sim.temp_drop_c) || 0;
    els.tempDrop.textContent =
      Math.abs(numericDrop) < 0.005
        ? "0\u00b0C"
        : `-${Math.abs(numericDrop).toFixed(2)}\u00b0C`;
    els.elecSavings.textContent = `${sim.estimated_electricity_savings_pct}%`;
  } catch (err) {
    els.scenarioStatus.textContent = "Simulation unavailable while the API is waking up.";
  }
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
  await runSimulation();
  if (comparisonLoaded) await compareScenarios(false);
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

async function compareScenarios(usePinned = false, animateRows = false) {
  if (isComparing || !activeZoneId) return;
  isComparing = true;
  comparisonLoaded = true;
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
        zone_id: activeZoneId,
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
      name: scenarios[index].name,
    })).sort((a, b) =>
      a.result.simulated_hotspot_score - b.result.simulated_hotspot_score
    );
    const bestScore = ranked[0].result.simulated_hotspot_score;
    const bestTempDrop = Math.max(
      0,
      ...ranked.map(({ result }) => Number(result.temp_drop_c) || 0)
    );
    els.scenarioTableBody.innerHTML = "";

    ranked.forEach(({ result, name }) => {
      const tr = document.createElement("tr");
      if (animateRows) tr.classList.add("compare-row-enter");
      const mix = result.interventions;
      const isTop = result.simulated_hotspot_score === bestScore;
      const tempDrop = Number(result.temp_drop_c) || 0;
      const barWidth = bestTempDrop > 0
        ? Math.round((tempDrop / bestTempDrop) * 100)
        : 0;
      const scoreReduction = Number(result.score_reduction) || 0;
      tr.innerHTML =
        `<td><strong>${name}</strong>${isTop ? '<span class="top-cooling-badge">Top Cooling</span>' : ""}</td>` +
        `<td>${mix.tree_pct}% / ${mix.cool_roof_pct}% / ${mix.shade_pct}%</td>` +
        `<td>${result.simulated_hotspot_score} (-${scoreReduction})</td>` +
        `<td>${result.simulated_temp_c}\u00b0C (-${tempDrop.toFixed(2)}\u00b0C)` +
        `<div class="compare-bar-track" aria-label="${tempDrop.toFixed(2)} degrees Celsius reduction"><div class="compare-bar-fill"></div></div></td>`;
      els.scenarioTableBody.appendChild(tr);
      requestAnimationFrame(() => {
        const fill = tr.querySelector(".compare-bar-fill");
        if (fill) fill.style.width = `${barWidth}%`;
      });
    });
    els.scenarioStatus.textContent = `Compared ${ranked.length} scenarios for ${payload.zone_name}.`;
  } catch (err) {
    els.scenarioStatus.textContent = "Comparison unavailable while the API is waking up.";
  } finally {
    isComparing = false;
    els.comparePresetsBtn.disabled = false;
    els.pinScenarioBtn.disabled = false;
  }
}

async function syncZones(forceRefresh = false) {
  if (isSyncing) return;
  isSyncing = true;
  const selectedZoneId = activeZoneId;
  if (forceRefresh) {
    els.refreshNowBtn.disabled = true;
    els.refreshNowBtn.textContent = "Refreshing...";
  }

  try {
    const healthRes = await fetch(`${API_BASE}/health`);
    if (!healthRes.ok) throw new Error("Health check failed");
    setStatusState("live", "Live Open-Meteo");
    els.apiStatus.title = `Connected to ${API_BASE}`;

    const url = forceRefresh ? `${API_BASE}/refresh` : `${API_BASE}/zones`;
    const zonesRes = await fetch(url, { method: forceRefresh ? "POST" : "GET" });
    if (!zonesRes.ok) throw new Error("Zone sync failed");
    const payload = await zonesRes.json();
    zonesData = payload.zones || [];

    const priorSelection = selectedZoneId || els.zoneSelect.value;
    els.zoneSelect.innerHTML = "";
    zonesData.forEach((zone) => {
      const opt = document.createElement("option");
      opt.value = zone.zone_id;
      opt.textContent = `${zone.zone_name} (${zone.hotspot_score}/100)`;
      els.zoneSelect.appendChild(opt);
    });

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
      } else if (cacheStatus === "stale-fallback" || cacheStatus === "seeded-baseline") {
        setStatusState("cached", "Cached");
      } else {
        setStatusState("cached", "Cached");
      }
      await runSimulation();
      if (comparisonLoaded) await compareScenarios(pinnedScenarios.length > 0);
      if (!initialLoadComplete) {
        const center = zonesData.find((item) => item.zone_id === activeZoneId)?.center;
        if (center) map.setView([center.lat, center.lon], 14);
        initialLoadComplete = true;
      }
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
      els.refreshNowBtn.textContent = "Refresh";
    }
  }
}

async function boot() {
  setStatusState("", "Connecting...");
  initMap();
  await syncZones(false);
}

els.zoneSelect.addEventListener("change", (e) => selectZone(e.target.value, true));
[els.treeSlider, els.roofSlider, els.shadeSlider].forEach((slider) => {
  slider.addEventListener("input", runSimulation);
});
els.resetBtn.addEventListener("click", () => {
  els.treeSlider.value = 0;
  els.roofSlider.value = 0;
  els.shadeSlider.value = 0;
  runSimulation();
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
  els.scenarioStatus.textContent = `${pinnedScenarios.length} pinned scenario${pinnedScenarios.length === 1 ? "" : "s"} ready.`;
  compareScenarios(true, true);
});

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") syncZones(false);
});

boot();
setInterval(() => syncZones(false), AUTO_REFRESH_INTERVAL_MS);
