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
  actionList: document.getElementById("actionList"),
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

function getRiskLevel(score) {
  const numericScore = Number(score) || 0;
  if (numericScore >= 75) return { label: "Critical", cssClass: "risk-critical" };
  if (numericScore >= 55) return { label: "High", cssClass: "risk-high" };
  if (numericScore >= 30) return { label: "Moderate", cssClass: "risk-moderate" };
  return { label: "Low", cssClass: "risk-low" };
}

function setStatusState(state, text) {
  if (!els.apiStatus || !els.apiStatusText) return;
  els.apiStatus.classList.remove("live", "cached", "offline");
  if (state) els.apiStatus.classList.add(state);
  els.apiStatusText.textContent = text;
}

function heatColor(score) {
  if (score >= 75) return "#d62828";
  if (score >= 55) return "#f77f00";
  if (score >= 30) return "#fcbf49";
  return "#2a9d8f";
}

function initMap() {
  map = L.map("map").setView([12.8675, 77.439], 14);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
  zoneLayer = L.layerGroup().addTo(map);
}

function renderMapZones() {
  zoneLayer.clearLayers();
  zonesData.forEach((zone) => {
    const b = zone.bbox;
    const color = heatColor(zone.hotspot_score);
    const rect = L.rectangle(
      [[b.south, b.west], [b.north, b.east]],
      {
        color,
        weight: zone.zone_id === activeZoneId ? 3 : 1.5,
        fillColor: color,
        fillOpacity: 0.35,
      }
    );
    rect.bindPopup(
      `<strong>${zone.zone_name}</strong><br/>Score: ${zone.hotspot_score}/100<br/>Temp: ${zone.current_temp_c}°C (+${zone.uhi_uplift_c}°C)`
    );
    rect.on("click", () => selectZone(zone.zone_id, true));
    rect.addTo(zoneLayer);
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
      `<td>${zone.current_temp_c}°C</td>` +
      `<td>+${zone.uhi_uplift_c}°C</td>` +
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
  els.uhiUplift.textContent = `+${zone.uhi_uplift_c}°C`;
  els.currentTemp.textContent = `${zone.current_temp_c}°C`;
  els.sensitiveCount.textContent = zone.sensitive_sites?.schools_hospitals ?? 0;
  els.primaryCause.textContent = `Primary driver: ${zone.primary_cause}`;
  els.causeBuilding.textContent = `${zone.cause_breakdown.building_mass_pct}%`;
  els.causeRoad.textContent = `${zone.cause_breakdown.road_asphalt_pct}%`;
  els.causeGreen.textContent = `${zone.cause_breakdown.green_deficit_pct}%`;
  els.actionList.innerHTML = "";
  (zone.recommended_actions || []).forEach((act) => {
    const li = document.createElement("li");
    li.textContent = act;
    els.actionList.appendChild(li);
  });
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
    els.beforeTemp.textContent = `${sim.before_after.before.temp_c}°C`;
    els.beforeScore.textContent = `${sim.before_after.before.hotspot_score}`;
    els.afterTemp.textContent = `${sim.before_after.after.temp_c}°C`;
    els.afterScore.textContent = `${sim.before_after.after.hotspot_score}`;
    const numericDrop = Number(sim.temp_drop_c) || 0;
    els.tempDrop.textContent =
      Math.abs(numericDrop) < 0.005
        ? "0°C"
        : `-${Math.abs(numericDrop).toFixed(2)}°C`;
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
  els.lastUpdated.textContent = `Updated ${localTime} · Auto-sync 60s`;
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
        `<td>${result.simulated_temp_c}°C (-${tempDrop.toFixed(2)}°C)` +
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
