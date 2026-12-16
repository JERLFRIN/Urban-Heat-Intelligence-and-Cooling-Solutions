"""Local data loading, urban heat scoring, and cooling scenario calculations."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any


DEFAULT_DATA_PATH = Path(__file__).resolve().parent / "data" / "pilot_zone.json"

_WEATHER_DEFAULTS = {
    "temperature_c": 30.0,
    "relative_humidity_pct": 55.0,
    "shortwave_radiation_wm2": 500.0,
    "wind_speed_kmh": 10.0,
}
_FEATURE_DEFAULTS = {
    "buildings": 0,
    "roads": 0,
    "green_spaces": 0,
    "schools_hospitals": 0,
}


def _number(value: Any, default: float) -> float:
    """Return a finite float, using the supplied default for invalid values."""
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return result if math.isfinite(result) else default


def _integer(value: Any, default: int = 0) -> int:
    """Return a safely converted integer."""
    return int(_number(value, float(default)))


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug or "zone"


def _normalize_zone(raw: dict[str, Any], index: int, used_ids: set[str]) -> dict[str, Any]:
    name = str(raw.get("zone_name") or "Pilot Ward Zone 1")
    bbox_raw = raw.get("bbox")
    bbox_raw = bbox_raw if isinstance(bbox_raw, dict) else {}
    bbox = {
        "south": _number(bbox_raw.get("south"), 0.0),
        "west": _number(bbox_raw.get("west"), 0.0),
        "north": _number(bbox_raw.get("north"), 0.0),
        "east": _number(bbox_raw.get("east"), 0.0),
    }

    weather_raw = raw.get("baseline_weather")
    if not isinstance(weather_raw, dict):
        weather_raw = raw.get("weather")
    weather_raw = weather_raw if isinstance(weather_raw, dict) else {}
    weather_aliases = {
        "temperature_c": ("temperature_c", "temperature_2m"),
        "relative_humidity_pct": ("relative_humidity_pct", "relative_humidity_2m"),
        "shortwave_radiation_wm2": ("shortwave_radiation_wm2", "shortwave_radiation"),
        "wind_speed_kmh": ("wind_speed_kmh", "wind_speed_10m"),
    }
    weather: dict[str, float] = {}
    for key, aliases in weather_aliases.items():
        value = next((weather_raw[alias] for alias in aliases if alias in weather_raw), _WEATHER_DEFAULTS[key])
        weather[key] = _number(value, _WEATHER_DEFAULTS[key])

    features_raw = raw.get("urban_features")
    if not isinstance(features_raw, dict):
        features_raw = raw.get("osm_features")
    features_raw = features_raw if isinstance(features_raw, dict) else {}
    features = {
        key: max(0, _integer(features_raw.get(key, default), default))
        for key, default in _FEATURE_DEFAULTS.items()
    }

    requested_id = str(raw.get("zone_id") or (_slug(name) if raw.get("zone_name") else f"zone-{index}"))
    base_id = _slug(requested_id)
    zone_id = base_id
    suffix = 2
    while zone_id in used_ids:
        zone_id = f"{base_id}-{suffix}"
        suffix += 1
    used_ids.add(zone_id)

    sources = raw.get("data_sources")
    return {
        "zone_id": zone_id,
        "zone_name": name,
        "bbox": bbox,
        "center": {
            "lat": (bbox["south"] + bbox["north"]) / 2.0,
            "lon": (bbox["west"] + bbox["east"]) / 2.0,
        },
        "baseline_weather": weather,
        "urban_features": features,
        "data_sources": sources if isinstance(sources, dict) else {},
    }


def load_zones(data_path: str | Path = DEFAULT_DATA_PATH) -> list[dict[str, Any]]:
    """Load and normalize one or more zones from a local JSON file."""
    path = Path(data_path)
    with path.open("r", encoding="utf-8-sig") as file:
        payload = json.load(file)

    if isinstance(payload, dict) and isinstance(payload.get("zones"), list):
        raw_zones = payload["zones"]
    elif isinstance(payload, list):
        raw_zones = payload
    elif isinstance(payload, dict):
        raw_zones = [payload]
    else:
        raise ValueError("Zone data must be a zone object, a list, or an object containing a zones list")

    zones: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    for index, raw in enumerate(raw_zones, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"Zone entry {index} must be an object")
        zones.append(_normalize_zone(raw, index, used_ids))
    return zones


def get_zone_by_id(
    zone_id: str | None = None, data_path: str | Path = DEFAULT_DATA_PATH
) -> dict[str, Any]:
    """Find a zone by ID or name, defaulting to the first loaded zone."""
    zones = load_zones(data_path)
    if not zones:
        raise KeyError("No zones are available")
    if zone_id is None or not zone_id.strip():
        return zones[0]
    requested = zone_id.casefold()
    for zone in zones:
        if requested in (zone["zone_id"].casefold(), zone["zone_name"].casefold()):
            return zone
    raise KeyError(f"Zone not found: {zone_id}")


def _cause_shares(buildings: int, roads: int, green_spaces: int, solar: float) -> dict[str, float]:
    building_weight = float(buildings)
    road_weight = roads * (0.65 + 0.55 * min(solar / 800.0, 1.5))
    built_total = buildings + roads
    green_deficit = max(0.0, built_total - green_spaces * 20.0)
    weights = [building_weight, road_weight, green_deficit]
    total = sum(weights)
    if total <= 0.0:
        shares = [100.0 / 3.0] * 3
    else:
        shares = [weight * 100.0 / total for weight in weights]
    rounded = [round(share, 1) for share in shares]
    largest_index = max(range(3), key=lambda position: shares[position])
    rounded[largest_index] = round(rounded[largest_index] + 100.0 - sum(rounded), 1)
    return {
        "building_mass_pct": rounded[0],
        "road_asphalt_pct": rounded[1],
        "green_deficit_pct": rounded[2],
    }


def score_zone(zone: dict[str, Any]) -> dict[str, Any]:
    """Calculate explainable hotspot, uplift, driver shares, and recommendations."""
    weather = zone.get("baseline_weather")
    features = zone.get("urban_features")
    weather = weather if isinstance(weather, dict) else {}
    features = features if isinstance(features, dict) else {}

    buildings = max(0, _integer(features.get("buildings", 0)))
    roads = max(0, _integer(features.get("roads", 0)))
    green_spaces = max(0, _integer(features.get("green_spaces", 0)))
    schools_hospitals = max(0, _integer(features.get("schools_hospitals", 0)))
    base_temp = _number(weather.get("temperature_c"), _WEATHER_DEFAULTS["temperature_c"])
    solar = max(0.0, _number(weather.get("shortwave_radiation_wm2"), _WEATHER_DEFAULTS["shortwave_radiation_wm2"]))
    wind = max(0.0, _number(weather.get("wind_speed_kmh"), _WEATHER_DEFAULTS["wind_speed_kmh"]))
    humidity = min(
        100.0,
        max(0.0, _number(weather.get("relative_humidity_pct"), _WEATHER_DEFAULTS["relative_humidity_pct"])),
    )

    cause_breakdown = _cause_shares(buildings, roads, green_spaces, solar)
    built_total = buildings + roads
    built_intensity = 1.0 - math.exp(-built_total / 450.0)
    green_attenuation = math.exp(-green_spaces / max(20.0, built_total * 0.08 + 20.0))
    solar_factor = 0.75 + 0.25 * min(solar / 800.0, 1.5)
    wind_factor = 1.0 / (1.0 + wind / 70.0)
    uhi_uplift_c = max(
        0.0,
        min(5.5, (0.35 + 4.7 * built_intensity * green_attenuation) * solar_factor * wind_factor),
    )
    current_temp_c = round(base_temp + uhi_uplift_c, 2)

    built_green_ratio = built_total / max(1.0, built_total + green_spaces * 20.0)
    temperature_severity = min(1.0, max(0.0, (base_temp - 18.0) / 22.0))
    uplift_severity = min(1.0, uhi_uplift_c / 5.5)
    vulnerability = min(1.0, schools_hospitals / 20.0)
    hotspot_score = round(
        min(
            100.0,
            max(
                0.0,
                35.0 * temperature_severity
                + 35.0 * uplift_severity
                + 25.0 * built_green_ratio
                + 5.0 * vulnerability,
            ),
        ),
        1,
    )
    if hotspot_score < 25.0:
        risk_level = "Low"
    elif hotspot_score < 50.0:
        risk_level = "Moderate"
    elif hotspot_score < 75.0:
        risk_level = "High"
    else:
        risk_level = "Critical"

    cause_labels = {
        "building_mass_pct": "Building Density",
        "road_asphalt_pct": "Road & Asphalt Network",
        "green_deficit_pct": "Green Space Deficit",
    }
    primary_key = max(cause_breakdown, key=cause_breakdown.get)
    primary_cause = cause_labels[primary_key]
    recommendation_map = {
        "building_mass_pct": [
            "Expand tree canopy around dense building blocks.",
            "Prioritize reflective cool-roof treatments on large buildings.",
        ],
        "road_asphalt_pct": [
            "Add shade trees and structures along high-traffic roads.",
            "Use cooler, reflective materials when resurfacing streets.",
        ],
        "green_deficit_pct": [
            "Add connected tree planting and pocket green spaces.",
            "Protect existing parks and increase shaded public areas.",
        ],
    }
    recommended_actions = recommendation_map[primary_key]
    if schools_hospitals:
        recommended_actions.append(
            f"Prioritize shade and heat-safety measures near {schools_hospitals} schools or hospitals."
        )
    else:
        recommended_actions.append("Target the hottest public routes with shade and heat-safety measures.")

    zone_id = str(zone.get("zone_id") or "zone-1")
    zone_name = str(zone.get("zone_name") or "Pilot Ward Zone 1")
    summary = (
        f"{zone_name} is estimated at {current_temp_c:.2f}°C, "
        f"{uhi_uplift_c:.2f}°C above the {base_temp:.2f}°C baseline, with a "
        f"{hotspot_score:.1f}/100 hotspot score; the leading driver is {primary_cause.lower()}."
    )
    return {
        "zone_id": zone_id,
        "zone_name": zone_name,
        "baseline_temp_c": round(base_temp, 2),
        "current_temp_c": current_temp_c,
        "uhi_uplift_c": round(uhi_uplift_c, 2),
        "hotspot_score": hotspot_score,
        "risk_level": risk_level,
        "cause_breakdown": cause_breakdown,
        "sensitive_sites": {"schools_hospitals": schools_hospitals},
        "primary_cause": primary_cause,
        "recommended_actions": recommended_actions,
        "summary": summary,
    }


def _saturating_cooling(percent: float, maximum: float, solar_multiplier: float = 1.0) -> float:
    """Return a bounded diminishing-returns response for a 0–100 slider."""
    if percent <= 0.0:
        return 0.0
    steepness = 2.5
    fraction = (1.0 - math.exp(-steepness * percent / 100.0)) / (1.0 - math.exp(-steepness))
    return maximum * solar_multiplier * fraction


def simulate_cooling(
    zone: dict[str, Any],
    tree_pct: float = 0.0,
    cool_roof_pct: float = 0.0,
    shade_pct: float = 0.0,
) -> dict[str, Any]:
    """Simulate bounded temperature, hotspot, and electricity-saving impacts."""
    trees = min(100.0, max(0.0, _number(tree_pct, 0.0)))
    cool_roofs = min(100.0, max(0.0, _number(cool_roof_pct, 0.0)))
    shade = min(100.0, max(0.0, _number(shade_pct, 0.0)))
    baseline_score = score_zone(zone)
    baseline_temp_c = baseline_score["baseline_temp_c"]
    current_temp_c = baseline_score["current_temp_c"]
    baseline_hotspot_score = baseline_score["hotspot_score"]
    weather = zone.get("baseline_weather")
    weather = weather if isinstance(weather, dict) else {}
    solar = max(0.0, _number(weather.get("shortwave_radiation_wm2"), _WEATHER_DEFAULTS["shortwave_radiation_wm2"]))
    solar_multiplier = 0.9 + 0.2 * min(solar / 800.0, 1.5)

    trees_c = _saturating_cooling(trees, 1.6)
    cool_roofs_c = _saturating_cooling(cool_roofs, 1.3, solar_multiplier)
    shade_c = _saturating_cooling(shade, 0.9, solar_multiplier)
    raw_drop = trees_c + cool_roofs_c + shade_c
    maximum_drop = max(0.0, current_temp_c - baseline_temp_c + 0.5)
    temp_drop_c = min(raw_drop, maximum_drop)
    simulated_temp_c = round(current_temp_c - temp_drop_c, 2)
    temp_drop_c = round(current_temp_c - simulated_temp_c, 2)

    coverage = 1.0 - (1.0 - trees / 100.0) * (1.0 - cool_roofs / 100.0) * (1.0 - shade / 100.0)
    if temp_drop_c <= 0.0 or coverage <= 0.0:
        simulated_hotspot_score = baseline_hotspot_score
        savings_pct = 0.0
    else:
        score_fraction = min(
            0.75,
            0.32 * temp_drop_c / max(1.0, current_temp_c - baseline_temp_c) + 0.18 * coverage,
        )
        simulated_hotspot_score = round(
            max(0.0, min(baseline_hotspot_score, baseline_hotspot_score * (1.0 - score_fraction))),
            1,
        )
        savings_pct = min(
            45.0,
            0.22 * _saturating_cooling(cool_roofs, 100.0)
            + 0.13 * _saturating_cooling(trees, 100.0)
            + 0.10 * _saturating_cooling(shade, 100.0),
        )
    savings_pct = round(savings_pct, 1)
    score_reduction = round(max(0.0, baseline_hotspot_score - simulated_hotspot_score), 1)

    return {
        "zone_id": str(zone.get("zone_id") or "zone-1"),
        "zone_name": str(zone.get("zone_name") or "Pilot Ward Zone 1"),
        "interventions": {
            "tree_pct": trees,
            "cool_roof_pct": cool_roofs,
            "shade_pct": shade,
        },
        "baseline_temp_c": baseline_temp_c,
        "current_temp_c": current_temp_c,
        "simulated_temp_c": simulated_temp_c,
        "temp_drop_c": temp_drop_c,
        "baseline_hotspot_score": baseline_hotspot_score,
        "simulated_hotspot_score": simulated_hotspot_score,
        "score_reduction": score_reduction,
        "estimated_electricity_savings_pct": savings_pct,
        "breakdown_by_intervention": {
            "trees_c": round(trees_c, 2),
            "cool_roofs_c": round(cool_roofs_c, 2),
            "shade_c": round(shade_c, 2),
        },
        "before_after": {
            "before": {"temp_c": current_temp_c, "hotspot_score": baseline_hotspot_score},
            "after": {
                "temp_c": simulated_temp_c,
                "hotspot_score": simulated_hotspot_score,
                "temp_drop_c": temp_drop_c,
                "electricity_savings_pct": savings_pct,
            },
        },
    }


if __name__ == "__main__":
    for loaded_zone in load_zones():
        print(json.dumps({**loaded_zone, **score_zone(loaded_zone)}, indent=2))