import json
import time
from datetime import datetime, timezone
from pathlib import Path
import requests

# Bounding box: (south, west, north, east) — update to your chosen neighborhood/zone
BBOX = (12.965, 77.630, 12.980, 77.648)
OUTPUT_PATH = Path("backend/data/pilot_zone.json")
HEADERS = {"User-Agent": "UrbanHeatIntelligencePrototype/0.1 (student-hackathon-project)"}


def get_weather(lat: float, lon: float) -> dict:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,shortwave_radiation,wind_speed_10m",
        "timezone": "auto",
    }
    res = requests.get(url, params=params, headers=HEADERS, timeout=20)
    res.raise_for_status()
    return res.json().get("current", {})


def get_osm_counts(bbox: tuple[float, float, float, float]) -> tuple[dict, str]:
    s, w, n, e = bbox
    query = f"""
    [out:json][timeout:25];
    (
      way["building"]({s},{w},{n},{e});
      way["highway"]({s},{w},{n},{e});
      way["leisure"="park"]({s},{w},{n},{e});
      way["landuse"="grass"]({s},{w},{n},{e});
      way["natural"="wood"]({s},{w},{n},{e});
      node["amenity"="school"]({s},{w},{n},{e});
      way["amenity"="school"]({s},{w},{n},{e});
      node["amenity"="hospital"]({s},{w},{n},{e});
      way["amenity"="hospital"]({s},{w},{n},{e});
    );
    out tags;
    """
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    ]

    for ep in endpoints:
        for attempt in range(2):
            try:
                r = requests.post(ep, data={"data": query}, headers=HEADERS, timeout=30)
                if r.status_code in (429, 502, 503, 504):
                    time.sleep(2.5 * (attempt + 1))
                    continue
                r.raise_for_status()
                elements = r.json().get("elements", [])

                summary = {
                    "buildings": 0,
                    "roads": 0,
                    "green_spaces": 0,
                    "schools_hospitals": 0,
                }
                for item in elements:
                    tags = item.get("tags", {})
                    if "building" in tags:
                        summary["buildings"] += 1
                    elif "highway" in tags:
                        summary["roads"] += 1
                    elif (
                        tags.get("leisure") == "park"
                        or tags.get("landuse") == "grass"
                        or tags.get("natural") == "wood"
                    ):
                        summary["green_spaces"] += 1
                    elif tags.get("amenity") in ("school", "hospital"):
                        summary["schools_hospitals"] += 1

                return summary, f"live_overpass:{ep}"
            except requests.RequestException:
                time.sleep(1.5)

    # Fallback sample counts if Overpass public mirrors are rate-limiting
    fallback = {
        "buildings": 420,
        "roads": 185,
        "green_spaces": 14,
        "schools_hospitals": 5,
    }
    return fallback, "fallback_sample_due_to_rate_limit"


def main() -> None:
    center_lat = (BBOX[0] + BBOX[2]) / 2
    center_lon = (BBOX[1] + BBOX[3]) / 2

    weather = get_weather(center_lat, center_lon)
    osm, osm_source = get_osm_counts(BBOX)

    payload = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "osm_source": osm_source,
        "bbox": {
            "south": BBOX[0],
            "west": BBOX[1],
            "north": BBOX[2],
            "east": BBOX[3],
},
        "weather": weather,
        "osm_features": osm,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved dataset to {OUTPUT_PATH} (source: {osm_source})")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
