from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

DEFAULT_PILOT_ZONE_PATH = Path(__file__).resolve().parent / "data" / "pilot_zone.json"


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _to_float(value: Any, default: float = 0.0) -> float:
    if value is None or isinstance(value, bool):
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(num) or math.isinf(num):
        return default
    return num


def _to_non_neg_int(value: Any, default: int = 0) -> int:
    num = _to_float(value, float(default))
    if num < 0:
        return 0
    return int(round(num))


def _slugify(text: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return slug or fallback


def _extract_raw_records(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        if isinstance(payload.get("zones"), list):
            return [item for item in payload["zones"] if isinstance(item, dict)]
        return [payload]
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    return []


def normalize_zone(raw: dict[str, Any], index: int = 0, used_ids: set[str] | None = None) -> dict[str, Any]:
    zone_name = str(raw.get("zone_name") or f"Zone {index + 1}").strip()
    base_slug = _slugify(zone_name, f"zone-{index + 1}")

    zone_id = base_slug
    if used_ids is not None:
        counter = 2
        while zone_id in used_ids:
            zone_id = f"{base_slug}-{counter}"
            counter += 1
        used_ids.add(zone_id)

    raw_bbox = raw.get("bbox") if isinstance(raw.get("bbox"), dict) else {}
    south = _to_float(raw_bbox.get("south"), 12.86)
    west = _to_float(raw_bbox.get("west"), 77.43)
    north = _to_float(raw_bbox.get("north"), south + 0.015)
    east = _to_float(raw_bbox.get("east"), west + 0.015)

    bbox = {
        "south": round(south, 6),
        "west": round(west, 6),
        "north": round(north, 6),
        "east": round(east, 6),
    }
    center = {
        "lat": round((south + north) / 2.0, 6),
        "lon": round((west + east) / 2.0, 6),
    }

    raw_weather = raw.get("baseline_weather") if isinstance(raw.get("baseline_weather"), dict) else {}
    baseline_weather = {
        "temperature_c": round(_clamp(_to_float(raw_weather.get("temperature_c"), 32.0), -20.0, 60.0), 2),
        "relative_humidity_pct": round(_clamp(_to_float(raw_weather.get("relative_humidity_pct"), 55.0), 0.0, 100.0), 1),
        "shortwave_radiation_wm2": round(_clamp(_to_float(raw_weather.get("shortwave_radiation_wm2"), 650.0), 0.0, 1500.0), 1),
        "wind_speed_kmh": round(_clamp(_to_float(raw_weather.get("wind_speed_kmh"), 10.0), 0.0, 120.0), 1),
    }

    raw_features = raw.get("urban_features") if isinstance(raw.get("urban_features"), dict) else {}
    urban_features = {
        "buildings": _to_non_neg_int(raw_features.get("buildings"), 0),
        "roads": _to_non_neg_int(raw_features.get("roads"), 0),
        "green_spaces": _to_non_neg_int(raw_features.get("green_spaces"), 0),
        "schools_hospitals": _to_non_neg_int(raw_features.get("schools_hospitals"), 0),
    }

    normalized: dict[str, Any] = {
        "zone_id": zone_id,
        "zone_name": zone_name,
        "bbox": bbox,
        "center": center,
        "baseline_weather": baseline_weather,
        "urban_features": urban_features,
    }
    if isinstance(raw.get("data_sources"), dict):
        normalized["data_sources"] = raw["data_sources"]
    if isinstance(raw.get("feasibility_caps"), dict):
        normalized["feasibility_caps"] = raw["feasibility_caps"]
    return normalized


def load_zones(data_path: Path | str | None = None) -> list[dict[str, Any]]:
    path = Path(data_path) if data_path is not None else DEFAULT_PILOT_ZONE_PATH
    with path.open("r", encoding="utf-8-sig") as handle:
        payload = json.load(handle)

    records = _extract_raw_records(payload)
    used_ids: set[str] = set()
    return [normalize_zone(rec, idx, used_ids) for idx, rec in enumerate(records)]


def _normalize_shares_to_100(raw_weights: dict[str, float]) -> dict[str, float]:
    total = sum(max(0.0, v) for v in raw_weights.values())
    if total <= 0.0:
        return {
            "building_mass_pct": 33.4,
            "road_asphalt_pct": 33.3,
            "green_deficit_pct": 33.3,
        }

    exact = {k: (max(0.0, v) / total) * 100.0 for k, v in raw_weights.items()}
    rounded = {k: round(v, 1) for k, v in exact.items()}
    diff = round(100.0 - sum(rounded.values()), 1)

    if abs(diff) > 0.0:
        largest_key = max(rounded.keys(), key=lambda key: rounded[key])
        rounded[largest_key] = round(max(0.0, rounded[largest_key] + diff), 1)

    return rounded


def _risk_tier(score: float) -> str:
    if score >= 75.0:
        return "Critical"
    if score >= 55.0:
        return "High"
    if score >= 30.0:
        return "Moderate"
    return "Low"


def compute_feasibility_caps(urban_features: dict[str, Any], bbox: dict[str, Any]) -> dict[str, float]:
    south = _to_float(bbox.get("south"))
    north = _to_float(bbox.get("north"))
    west = _to_float(bbox.get("west"))
    east = _to_float(bbox.get("east"))
    lat_km = abs(north - south) * 111.32
    lon_km = abs(east - west) * 111.32 * abs(math.cos(math.radians((north + south) / 2.0)))
    area_km2 = max(0.25, lat_km * lon_km)

    buildings = _to_non_neg_int(urban_features.get("buildings"))
    roads = _to_non_neg_int(urban_features.get("roads"))
    greens = _to_non_neg_int(urban_features.get("green_spaces"))
    sensitive = _to_non_neg_int(urban_features.get("schools_hospitals"))

    buildings_per_km2 = buildings / area_km2
    roads_per_km2 = roads / area_km2
    greens_per_km2 = greens / area_km2
    built_total = buildings + roads

    # Saturating 0-1 loads; the added constant is the density giving a load of 0.5.
    building_load = buildings_per_km2 / (buildings_per_km2 + 300.0)
    road_load = roads_per_km2 / (roads_per_km2 + 80.0)
    green_availability = greens_per_km2 / (greens_per_km2 + 4.0)
    rooftop_share = buildings / max(1, built_total)

    max_tree = 38.0 - 22.0 * building_load - 4.0 * road_load + 12.0 * green_availability
    max_roof = 20.0 + 40.0 * building_load + 15.0 * rooftop_share
    max_shade = 15.0 + 28.0 * road_load + min(12.0, 1.5 * sensitive)

    return {
        "max_tree_pct": round(_clamp(max_tree, 12.0, 45.0), 1),
        "max_cool_roof_pct": round(_clamp(max_roof, 20.0, 75.0), 1),
        "max_shade_pct": round(_clamp(max_shade, 15.0, 55.0), 1),
    }


def score_zone(zone: dict[str, Any]) -> dict[str, Any]:
    norm = zone if "zone_id" in zone and "center" in zone else normalize_zone(zone)
    weather = norm["baseline_weather"]
    features = norm["urban_features"]

    baseline_temp = float(weather["temperature_c"])
    humidity = float(weather["relative_humidity_pct"])
    radiation = float(weather["shortwave_radiation_wm2"])
    wind = float(weather["wind_speed_kmh"])

    buildings = float(features["buildings"])
    roads = float(features["roads"])
    greens = float(features["green_spaces"])
    sensitive = int(features["schools_hospitals"])

    built_total = buildings + roads
    green_ratio = greens / max(1.0, built_total)
    green_deficit_factor = _clamp(1.0 - min(1.0, green_ratio * 12.0), 0.1, 1.0)

    solar_factor = _clamp(radiation / 900.0, 0.15, 1.35)
    wind_relief = _clamp(1.0 - (wind / 45.0), 0.55, 1.0)

    building_driver = (buildings / max(1.0, built_total + 10.0)) * 2.2
    road_driver = (roads / max(1.0, built_total + 10.0)) * 1.4 * solar_factor
    green_driver = green_deficit_factor * 1.6

    raw_uplift = (building_driver + road_driver + green_driver) * wind_relief
    uhi_uplift_c = round(_clamp(raw_uplift, 0.0, 8.0), 2)
    current_temp_c = round(baseline_temp + uhi_uplift_c, 2)

    cause_breakdown = _normalize_shares_to_100(
        {
            "building_mass_pct": building_driver + (buildings * 0.05),
            "road_asphalt_pct": road_driver + (roads * 0.04),
            "green_deficit_pct": green_driver * 1.4,
        }
    )

    cause_labels = {
        "building_mass_pct": "Building Mass & Heat Retention",
        "road_asphalt_pct": "Road Network & Solar Trapping",
        "green_deficit_pct": "Green-Space Deficit",
    }
    top_key = max(cause_breakdown.keys(), key=lambda k: cause_breakdown[k])
    primary_cause = cause_labels[top_key]

    temp_component = _clamp((current_temp_c - 24.0) * 2.2, 0.0, 35.0)
    uplift_component = _clamp(uhi_uplift_c * 6.5, 0.0, 28.0)
    surface_component = _clamp((cause_breakdown["green_deficit_pct"] * 0.22) + (built_total / 25.0), 0.0, 24.0)
    sensitive_component = _clamp(sensitive * 2.5, 0.0, 13.0)
    humidity_adjustment = 2.0 if (current_temp_c >= 32.0 and humidity >= 65.0) else 0.0

    hotspot_score = round(
        _clamp(
            temp_component + uplift_component + surface_component + sensitive_component + humidity_adjustment,
            0.0,
            100.0,
        ),
        1,
    )
    risk_level = _risk_tier(hotspot_score)

    actions: list[str] = []
    if cause_breakdown["green_deficit_pct"] >= 35.0:
        actions.append("Expand street tree canopy and pocket parks to offset low green-space coverage.")
    if cause_breakdown["building_mass_pct"] >= 30.0:
        actions.append("Promote cool/reflective roof coatings on dense commercial and residential buildings.")
    if cause_breakdown["road_asphalt_pct"] >= 25.0:
        actions.append("Install shaded pedestrian corridors and bus-stop shelters along high-traffic roads.")
    if sensitive > 0:
        actions.append(f"Prioritize cooling interventions around {sensitive} nearby school/hospital site(s).")
    if not actions:
        actions.append("Maintain existing green cover and monitor peak afternoon heat conditions.")

    summary = (
        f"{norm['zone_name']} has a hotspot score of {hotspot_score}/100 ({risk_level}) with an estimated "
        f"+{uhi_uplift_c}°C UHI uplift ({current_temp_c}°C local vs. {baseline_temp}°C baseline), "
        f"led by {primary_cause.lower()}."
    )

    if isinstance(zone.get("feasibility_caps"), dict):
        feasibility_caps = zone["feasibility_caps"]
    else:
        feasibility_caps = compute_feasibility_caps(features, norm.get("bbox") or {})
        # Explicit flat caps on the input still win over computed values.
        for key in feasibility_caps:
            if zone.get(key) is not None:
                feasibility_caps[key] = _clamp(_to_float(zone[key], feasibility_caps[key]), 0.0, 100.0)

    scored = dict(norm)
    scored.update(
        {
            "baseline_temp_c": baseline_temp,
            "uhi_uplift_c": uhi_uplift_c,
            "current_temp_c": current_temp_c,
            "hotspot_score": hotspot_score,
            "risk_level": risk_level,
            "cause_breakdown": cause_breakdown,
            "primary_cause": primary_cause,
            "sensitive_sites": {"schools_hospitals": sensitive},
            "recommended_actions": actions[:3],
            "summary": summary,
            "feasibility_caps": feasibility_caps,
        }
    )
    return scored


def _saturating_gain(pct: float, max_gain: float, k: float = 0.028) -> float:
    if pct <= 0.0:
        return 0.0
    raw = 1.0 - math.exp(-k * pct)
    norm_factor = 1.0 - math.exp(-k * 100.0)
    return max_gain * (raw / norm_factor)


def _resolve_feasibility_caps(
    zone: dict[str, Any],
    candidate: dict[str, Any] | None = None,
) -> dict[str, float]:
    source = candidate if isinstance(candidate, dict) else {}
    zone_caps = zone.get("feasibility_caps") if isinstance(zone.get("feasibility_caps"), dict) else {}
    cand_caps = source.get("feasibility_caps") if isinstance(source.get("feasibility_caps"), dict) else {}

    def _cap_value(key: str, default: float) -> float:
        if key in cand_caps:
            return _clamp(_to_float(cand_caps.get(key), default), 0.0, 100.0)
        if key in source:
            return _clamp(_to_float(source.get(key), default), 0.0, 100.0)
        if key in zone_caps:
            return _clamp(_to_float(zone_caps.get(key), default), 0.0, 100.0)
        if key in zone:
            return _clamp(_to_float(zone.get(key), default), 0.0, 100.0)
        return default

    return {
        "max_tree_pct": round(_cap_value("max_tree_pct", 35.0), 2),
        "max_cool_roof_pct": round(_cap_value("max_cool_roof_pct", 60.0), 2),
        "max_shade_pct": round(_cap_value("max_shade_pct", 40.0), 2),
    }


def _clean_zero(value: float) -> float:
    return 0.0 if abs(value) < 1e-9 else value

def simulate_cooling(
    zone: dict[str, Any],
    tree_pct: float = 0.0,
    cool_roof_pct: float = 0.0,
    shade_pct: float = 0.0,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    scored = score_zone(zone)
    caps = _resolve_feasibility_caps(scored, candidate)

    req_tree = round(_clamp(_to_float(tree_pct, 0.0), 0.0, 100.0), 2)
    req_roof = round(_clamp(_to_float(cool_roof_pct, 0.0), 0.0, 100.0), 2)
    req_shade = round(_clamp(_to_float(shade_pct, 0.0), 0.0, 100.0), 2)

    requested = {"tree_pct": req_tree, "cool_roof_pct": req_roof, "shade_pct": req_shade}
    applied = {
        "tree_pct": round(min(req_tree, caps["max_tree_pct"]), 2),
        "cool_roof_pct": round(min(req_roof, caps["max_cool_roof_pct"]), 2),
        "shade_pct": round(min(req_shade, caps["max_shade_pct"]), 2),
    }
    cap_reached = {
        "tree_pct": req_tree >= caps["max_tree_pct"] and caps["max_tree_pct"] > 0.0,
        "cool_roof_pct": req_roof >= caps["max_cool_roof_pct"] and caps["max_cool_roof_pct"] > 0.0,
        "shade_pct": req_shade >= caps["max_shade_pct"] and caps["max_shade_pct"] > 0.0,
    }

    t_pct = applied["tree_pct"]
    r_pct = applied["cool_roof_pct"]
    s_pct = applied["shade_pct"]

    baseline_temp_c = float(scored["baseline_temp_c"])
    current_temp_c = float(scored["current_temp_c"])
    baseline_score = float(scored["hotspot_score"])

    if t_pct == 0.0 and r_pct == 0.0 and s_pct == 0.0:
        return {
            "zone_id": scored["zone_id"],
            "zone_name": scored["zone_name"],
            "candidate_id": (candidate or {}).get("id") if isinstance(candidate, dict) else None,
            "requested": requested,
            "applied": applied,
            "caps": caps,
            "cap_reached": cap_reached,
            "interventions": {
                "tree_pct": 0.0,
                "cool_roof_pct": 0.0,
                "shade_pct": 0.0,
            },
            "baseline_temp_c": baseline_temp_c,
            "current_temp_c": current_temp_c,
            "simulated_temp_c": current_temp_c,
            "temp_drop_c": 0.0,
            "baseline_hotspot_score": baseline_score,
            "simulated_hotspot_score": baseline_score,
            "score_reduction": 0.0,
            "estimated_electricity_savings_pct": 0.0,
            "breakdown_by_intervention": {
                "trees_c": 0.0,
                "cool_roofs_c": 0.0,
                "shade_c": 0.0,
            },
            "before_after": {
                "before": {"temp_c": current_temp_c, "hotspot_score": baseline_score},
                "after": {"temp_c": current_temp_c, "hotspot_score": baseline_score},
            },
        }

    trees_c = _saturating_gain(t_pct, max_gain=1.35)
    cool_roofs_c = _saturating_gain(r_pct, max_gain=1.10)
    shade_c = _saturating_gain(s_pct, max_gain=0.85)

    max_possible_drop = max(0.0, current_temp_c - (baseline_temp_c - 0.5))
    raw_drop = trees_c + cool_roofs_c + shade_c
    temp_drop_c = round(_clamp(raw_drop, 0.0, max_possible_drop), 2)

    if raw_drop > 0.0 and temp_drop_c < raw_drop:
        scale = temp_drop_c / raw_drop
        trees_c *= scale
        cool_roofs_c *= scale
        shade_c *= scale

    simulated_temp_c = round(current_temp_c - temp_drop_c, 2)

    score_drop = _clamp(temp_drop_c * 7.5 + (r_pct * 0.05) + (t_pct * 0.04), 0.0, baseline_score)
    simulated_hotspot_score = round(_clamp(baseline_score - score_drop, 0.0, 100.0), 1)
    score_reduction = round(max(0.0, baseline_score - simulated_hotspot_score), 1)

    roof_savings = _saturating_gain(r_pct, max_gain=22.0, k=0.025)
    tree_savings = _saturating_gain(t_pct, max_gain=13.0, k=0.025)
    shade_savings = _saturating_gain(s_pct, max_gain=10.0, k=0.025)
    electricity_savings_pct = round(
        _clamp(roof_savings + tree_savings + shade_savings, 0.0, 45.0),
        1,
    )

    breakdown_by_intervention = {
        "trees_c": round(trees_c, 2),
        "cool_roofs_c": round(cool_roofs_c, 2),
        "shade_c": round(shade_c, 2),
    }

    return {
        "zone_id": scored["zone_id"],
        "zone_name": scored["zone_name"],
        "candidate_id": (candidate or {}).get("id") if isinstance(candidate, dict) else None,
        "requested": requested,
        "applied": applied,
        "caps": caps,
        "cap_reached": cap_reached,
        "interventions": {
            "tree_pct": t_pct,
            "cool_roof_pct": r_pct,
            "shade_pct": s_pct,
        },
        "baseline_temp_c": baseline_temp_c,
        "current_temp_c": current_temp_c,
        "simulated_temp_c": simulated_temp_c,
        "temp_drop_c": temp_drop_c,
        "baseline_hotspot_score": baseline_score,
        "simulated_hotspot_score": simulated_hotspot_score,
        "score_reduction": score_reduction,
        "estimated_electricity_savings_pct": electricity_savings_pct,
        "breakdown_by_intervention": breakdown_by_intervention,
        "before_after": {
            "before": {"temp_c": current_temp_c, "hotspot_score": baseline_score},
            "after": {"temp_c": simulated_temp_c, "hotspot_score": simulated_hotspot_score},
        },
    }


def compare_scenarios(zone: dict[str, Any], scenarios: list[dict[str, Any]]) -> dict[str, Any]:
    scored = score_zone(zone)
    results = [
        simulate_cooling(
            scored,
            tree_pct=item.get("tree_pct", 0.0),
            cool_roof_pct=item.get("cool_roof_pct", 0.0),
            shade_pct=item.get("shade_pct", 0.0),
        )
        for item in scenarios
    ]
    return {
        "zone_id": scored["zone_id"],
        "zone_name": scored["zone_name"],
        "baseline": {
            "baseline_temp_c": scored["baseline_temp_c"],
            "current_temp_c": scored["current_temp_c"],
            "hotspot_score": scored["hotspot_score"],
            "risk_level": scored["risk_level"],
        },
        "count": len(results),
        "scenarios": results,
    }