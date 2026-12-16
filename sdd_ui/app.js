const API_BASE = "http://127.0.0.1:8000";
const AUTO_REFRESH_INTERVAL_MS = 60000;

let map;
let zoneLayer;
let zonesData = [];
let activeZoneId = null;
let isSyncing = false;
let initialLoadComplete = false;

const els = {
  apiStatus: document.getElementById("apiStatus"),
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
};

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
}

function renderZoneDetails(zone) {
  els.zoneSummary.textContent = zone.summary;
  els.hotspotScore.textContent = `${zone.hotspot_score} / 100 (${zone.risk_level})`;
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
    if (!res.ok) return;
    const sim = await res.json();
    els.beforeTemp.textContent = `${sim.before_after.before.temp_c}°C`;
    els.beforeScore.textContent = `${sim.before_after.before.hotspot_score}`;
    els.afterTemp.textContent = `${sim.before_after.after.temp_c}°C`;
    els.afterScore.textContent = `${sim.before_after.after.hotspot_score}`;
    els.tempDrop.textContent = `-${sim.temp_drop_c}°C`;
    els.elecSavings.textContent = `${sim.estimated_electricity_savings_pct}%`;
  } catch (err) {
    console.error(err);
  }
}

async function selectZone(zoneId, panMap = false) {
  activeZoneId = zoneId;
  els.zoneSelect.value = zoneId;
  const zone = zonesData.find((z) => z.zone_id === zoneId);
  if (zone) {
    renderZoneDetails(zone);
    renderMapZones();
    if (panMap && zone.center) {
      map.panTo([zone.center.lat, zone.center.lon]);
    }
  }
  await runSimulation();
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
    els.apiStatus.textContent = "API Connected (:8000)";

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
      await runSimulation();
      if (!initialLoadComplete) {
        const center = zonesData.find((item) => item.zone_id === activeZoneId)?.center;
        if (center) map.setView([center.lat, center.lon], 14);
        initialLoadComplete = true;
      }
    }
    updateLastUpdated(payload.last_updated_utc);
  } catch (err) {
    els.apiStatus.textContent = "API Offline — Start Uvicorn";
    els.lastUpdated.textContent = "Cache unavailable";
    console.error(err);
  } finally {
    isSyncing = false;
    if (forceRefresh) {
      els.refreshNowBtn.disabled = false;
      els.refreshNowBtn.textContent = "Refresh";
    }
  }
}

async function boot() {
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

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") syncZones(false);
});

boot();
setInterval(() => syncZones(false), AUTO_REFRESH_INTERVAL_MS);
