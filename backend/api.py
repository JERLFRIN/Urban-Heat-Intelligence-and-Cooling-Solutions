from __future__ import annotations

import hashlib
import http.client
import socket
import json
import os
import random
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.database import get_all_zones, init_db, resolve_db_path, resolve_seed_path, resolve_ttl_seconds
from backend.scoring import (
    _resolve_feasibility_caps,
    compare_scenarios,
    load_zones,
    normalize_zone,
    score_zone,
    simulate_cooling,
)

app = FastAPI(
    title="Urban Heat Intelligence & Cooling Solutions API",
    version="0.1.0",
)

ALLOWED_ORIGINS_RAW = os.getenv("ALLOWED_ORIGINS", "*").strip()
if ALLOWED_ORIGINS_RAW == "*" or not ALLOWED_ORIGINS_RAW:
    ALLOWED_ORIGINS = ["*"]
    ALLOW_CREDENTIALS = False
else:
    ALLOWED_ORIGINS = [origin.strip().rstrip("/") for origin in ALLOWED_ORIGINS_RAW.split(",") if origin.strip()]
    ALLOW_CREDENTIALS = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SimulateRequest(BaseModel):
    zone_id: str | None = None
    tree_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    cool_roof_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    shade_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    candidate_id: str | None = None


class ScenarioItem(BaseModel):
    tree_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    cool_roof_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    shade_pct: float = Field(default=0.0, ge=0.0, le=100.0)


class CompareRequest(BaseModel):
    zone_id: str | None = None
    scenarios: list[ScenarioItem] = Field(default_factory=list)


class ZoneFromLinkRequest(BaseModel):
    url: str = Field(min_length=1)
    name: str | None = None


# In-memory only: cleared on restart and not shared between worker processes.
_CUSTOM_ZONES: dict[str, dict] = {}
_GEOMETRY_CACHE: dict[str, dict] = {}

_OVERPASS_URL = "https://overpass-api.de/api/interpreter"
_MAX_BUILDINGS, _MAX_ROADS, _MAX_OPEN_SPACES, _MAX_ROAD_POINTS = 40, 25, 35, 8

_LINK_ERROR = "Could not extract valid coordinates from the provided Google Maps link."
_GOOGLE_HOST = re.compile(r"^(?:(?:www|maps|consent)\.)?google\.(?:com|[a-z]{2}|com?\.[a-z]{2})$")
_SHORT_HOSTS = {"maps.app.goo.gl", "goo.gl", "share.google"}
_NUMBER = r"(-?\d+(?:\.\d+)?)"
_PAIR = _NUMBER + r",[\s+]*" + _NUMBER
_COORD_PATTERNS = (
    re.compile(r"!3d" + _NUMBER + r"!4d" + _NUMBER),
    re.compile(r"[?&](?:q|query|ll|center)=" + _PAIR),
    re.compile(r"/maps/search/" + _PAIR),
    re.compile(r"@" + _PAIR),
    re.compile(r"^\s*" + _PAIR + r"\s*$"),
)
_PLACE_RE = re.compile(r"/maps/place/([^/@?]+)")


def _is_maps_url(url: str) -> bool:
    try:
        parts = urllib.parse.urlsplit(url)
        host = (parts.hostname or "").lower()
    except ValueError:
        return False
    if parts.scheme not in ("http", "https"):
        return False
    if host == "goo.gl":
        return parts.path.startswith("/maps")
    return host in _SHORT_HOSTS or bool(_GOOGLE_HOST.match(host))


def _resolve_short_url_ipv4(url: str, max_hops: int = 5) -> str | None:
    current = url
    for _ in range(max_hops):
        parts = urllib.parse.urlsplit(current)
        host = parts.hostname
        if not host:
            return current
        port = parts.port or (443 if parts.scheme == "https" else 80)
        path = parts.path or "/"
        if parts.query:
            path += f"?{parts.query}"
        try:
            ipv4 = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
            conn_cls = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
            conn = conn_cls(ipv4, port=port, timeout=6)
            conn._http_vsn = 11
            conn.request("HEAD", path, headers={"Host": host, "User-Agent": "Mozilla/5.0"})
            resp = conn.getresponse()
            loc = resp.getheader("Location")
            conn.close()
            if resp.status in (301, 302, 303, 307, 308) and loc:
                current = urllib.parse.urljoin(current, loc)
                if _match_coords(current):
                    return current
                continue
            return current
        except Exception:
            return None
    return current


def _match_coords(text_blob: str) -> tuple[float, float] | None:
    decoded = urllib.parse.unquote(text_blob)
    for pattern in _COORD_PATTERNS:
        match = pattern.search(decoded)
        if match:
            lat, lon = float(match.group(1)), float(match.group(2))
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                return lat, lon
    return None


def _geocode_place_name(place_name: str) -> tuple[float, float] | None:
    query = urllib.parse.urlencode({"q": place_name, "format": "json", "limit": 1})
    req = urllib.request.Request(
        f"https://nominatim.openstreetmap.org/search?{query}",
        headers={"User-Agent": "HeatLensBLR/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            items = json.load(resp)
        if items:
            return float(items[0]["lat"]), float(items[0]["lon"])
    except Exception:
        return None
    return None


def _extract_lat_lon_from_maps_url(url: str) -> tuple[float, float]:
    raw = url.strip()
    coords = _match_coords(raw)
    if coords is not None:
        return coords

    candidate_url = raw if "://" in raw else f"https://{raw}"
    final_url = candidate_url
    host = (urllib.parse.urlsplit(candidate_url).hostname or "").lower()

    if _is_maps_url(candidate_url):
        coords = _match_coords(candidate_url)
        if coords is None and host in _SHORT_HOSTS:
            resolved = _resolve_short_url_ipv4(candidate_url)
            if resolved:
                final_url = resolved
                coords = _match_coords(final_url)
            else:
                raise HTTPException(
                    status_code=400,
                    detail="Short link timed out on this network. Open it in your browser and paste the full Google Maps URL (with @lat,lon) or paste lat, lon directly.",
                )

    if coords is None:
        place_match = _PLACE_RE.search(final_url) or _PLACE_RE.search(candidate_url)
        if place_match:
            place_name = urllib.parse.unquote_plus(place_match.group(1)).replace("+", " ")
            coords = _geocode_place_name(place_name)

    if coords is None or not (-90 <= coords[0] <= 90 and -180 <= coords[1] <= 180):
        raise HTTPException(status_code=400, detail=_LINK_ERROR)
    return coords


def _fetch_custom_weather(lat: float, lon: float) -> tuple[dict, str]:
    fields = {
        "temperature_c": "temperature_2m",
        "relative_humidity_pct": "relative_humidity_2m",
        "shortwave_radiation_wm2": "shortwave_radiation",
        "wind_speed_kmh": "wind_speed_10m",
    }
    query = urllib.parse.urlencode(
        {"latitude": lat, "longitude": lon, "current": ",".join(fields.values())}
    )
    try:
        with urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{query}", timeout=4) as response:
            current = json.load(response)["current"]
        return {key: float(current[source]) for key, source in fields.items()}, "custom-live"
    except Exception:
        fallback = {
            "temperature_c": 32.5,
            "relative_humidity_pct": 55.0,
            "shortwave_radiation_wm2": 680.0,
            "wind_speed_kmh": 9.5,
        }
        return fallback, "custom-fallback"


def _estimate_urban_features(lat: float, lon: float) -> dict:
    # Placeholder counts seeded by location; they are not measurements.
    seed = hashlib.sha256(f"{lat:.4f},{lon:.4f}".encode()).digest()
    return {
        "buildings": 150 + int.from_bytes(seed[0:2], "big") % 450,
        "roads": 40 + seed[2] % 110,
        "green_spaces": 2 + seed[3] % 12,
        "schools_hospitals": 1 + seed[4] % 6,
    }


def _db_settings() -> tuple[Path, Path, int, bool, object | None]:
    db_path = getattr(app.state, "db_path", resolve_db_path())
    seed_path = getattr(app.state, "seed_path", resolve_seed_path())
    ttl_seconds = resolve_ttl_seconds(getattr(app.state, "ttl_seconds", None))
    auto_refresh = bool(getattr(app.state, "auto_refresh", True))
    weather_fetcher = getattr(app.state, "weather_fetcher", None)
    return Path(db_path), Path(seed_path), ttl_seconds, auto_refresh, weather_fetcher


def _load_sqlite_zones(
    *,
    force_refresh: bool = False,
    auto_refresh: bool | None = None,
) -> list[dict]:
    db_path, seed_path, ttl_seconds, configured_auto_refresh, weather_fetcher = _db_settings()
    init_db(db_path, seed_path)
    return get_all_zones(
        db_path=db_path,
        seed_path=seed_path,
        ttl_seconds=ttl_seconds,
        force_refresh=force_refresh,
        auto_refresh=configured_auto_refresh if auto_refresh is None else auto_refresh,
        weather_fetcher=weather_fetcher,
    )


def _latest_timestamp(zones: list[dict]) -> str | None:
    timestamps = [
        zone["data_sources"]["last_updated_utc"]
        for zone in zones
        if zone.get("data_sources", {}).get("last_updated_utc")
    ]
    return max(timestamps) if timestamps else None


def _resolve_zone(zone_id: str | None) -> dict:
    zones = _load_sqlite_zones(auto_refresh=False)
    if zone_id is None or zone_id.strip() == "":
        if not zones:
            raise HTTPException(status_code=404, detail="No zones available.")
        return zones[0]
    for zone in zones:
        if zone["zone_id"] == zone_id:
            return zone
    if zone_id in _CUSTOM_ZONES:
        return _CUSTOM_ZONES[zone_id]
    raise HTTPException(status_code=404, detail=f"Zone '{zone_id}' not found.")


def _bbox_center(bbox: object) -> tuple[float | None, float | None]:
    try:
        if isinstance(bbox, dict):
            south = bbox.get("south", bbox.get("min_lat"))
            north = bbox.get("north", bbox.get("max_lat"))
            west = bbox.get("west", bbox.get("min_lon"))
            east = bbox.get("east", bbox.get("max_lon"))
            return (float(south) + float(north)) / 2, (float(west) + float(east)) / 2
        first, second, third, fourth = (float(value) for value in bbox)
        # Accepts either axis order: in Bengaluru, latitude is always smaller than longitude.
        lat, lon = sorted(((first + third) / 2, (second + fourth) / 2))
        return lat, lon
    except (TypeError, ValueError):
        return None, None


def _zone_center(zone: dict) -> tuple[float, float]:
    center = zone.get("center")
    if not isinstance(center, dict):
        center = {}
    bbox_lat, bbox_lon = _bbox_center(zone.get("bbox"))

    lat = center.get("lat")
    if lat is None:
        lat = 12.9716 if bbox_lat is None else bbox_lat
    lon = center.get("lon")
    if lon is None:
        lon = 77.5946 if bbox_lon is None else bbox_lon
    return float(lat), float(lon)


def _feasibility_caps(zone: dict) -> dict:
    return _resolve_feasibility_caps(zone)


def _scaled_caps(ward_caps: dict, tree: float, roof: float, shade: float) -> dict:
    factors = {"max_tree_pct": tree, "max_cool_roof_pct": roof, "max_shade_pct": shade}
    return {key: round(min(100.0, ward_caps[key] * factor), 1) for key, factor in factors.items()}


def _candidate_sites(zone: dict) -> list[dict]:
    zone_id = zone["zone_id"]
    zone_name = zone.get("zone_name") or zone.get("name") or zone_id
    center_lat, center_lon = _zone_center(zone)
    ward_caps = _feasibility_caps(zone)
    return [
        {
            "id": f"{zone_id}-cand-tree",
            "name": f"{zone_name} Roadside Canopy Corridor",
            "type": "tree_planting",
            "lat": round(center_lat + 0.002, 6),
            "lon": round(center_lon - 0.002, 6),
            "feasibility_caps": _scaled_caps(ward_caps, 25 / 35, 10 / 60, 15 / 40),
        },
        {
            "id": f"{zone_id}-cand-roof",
            "name": f"{zone_name} Institutional Rooftop Cluster",
            "type": "cool_roof",
            "lat": round(center_lat - 0.0015, 6),
            "lon": round(center_lon + 0.002, 6),
            "feasibility_caps": _scaled_caps(ward_caps, 10 / 35, 55 / 60, 15 / 40),
        },
        {
            "id": f"{zone_id}-cand-shade",
            "name": f"{zone_name} Transit & Walkway Shade Hub",
            "type": "shade_structure",
            "lat": round(center_lat + 0.001, 6),
            "lon": round(center_lon + 0.0015, 6),
            "feasibility_caps": _scaled_caps(ward_caps, 15 / 35, 15 / 60, 35 / 40),
        },
    ]


def _zone_detail(zone: dict) -> dict:
    scored = score_zone(zone)
    source = {**zone, **scored}
    detail = dict(scored)
    detail.setdefault(
        "feasibility_caps",
        source["feasibility_caps"] if "feasibility_caps" in source else _feasibility_caps(source),
    )
    detail.setdefault(
        "candidate_sites",
        source["candidate_sites"] if "candidate_sites" in source else _candidate_sites(source),
    )
    return detail


def _simulate(
    zone_id: str | None,
    *,
    tree_pct: float,
    cool_roof_pct: float,
    shade_pct: float,
    candidate_id: str | None,
) -> dict:
    zone = _resolve_zone(zone_id)
    candidate_args = {}
    if candidate_id:
        sites = _zone_detail(zone)["candidate_sites"]
        matched_site = next((site for site in sites if site["id"] == candidate_id), None)
        if matched_site is None:
            raise HTTPException(
                status_code=404,
                detail=f"Candidate site '{candidate_id}' not found for zone '{zone['zone_id']}'",
            )
        # Requires simulate_cooling in backend/scoring.py to accept a `candidate` keyword.
        candidate_args["candidate"] = matched_site
    return simulate_cooling(
        zone,
        tree_pct=tree_pct,
        cool_roof_pct=cool_roof_pct,
        shade_pct=shade_pct,
        **candidate_args,
    )


@app.get("/health")
def health() -> dict:
    db_path, seed_path, ttl_seconds, _auto_refresh, _weather_fetcher = _db_settings()
    zones = _load_sqlite_zones(auto_refresh=False)
    return {
        "status": "ok",
        "service": "urban-heat-intelligence-api",
        "zones_loaded": len(zones),
        "storage": "sqlite",
        "cache_ttl_seconds": ttl_seconds,
        "last_updated_utc": _latest_timestamp(zones),
    }


@app.get("/zones")
def list_zones() -> dict:
    _db_path, _seed_path, ttl_seconds, _auto_refresh, _weather_fetcher = _db_settings()
    zones = [score_zone(zone) for zone in _load_sqlite_zones()]
    return {
        "count": len(zones),
        "zones": zones,
        "last_updated_utc": _latest_timestamp(zones),
        "cache_ttl_seconds": ttl_seconds,
    }


def _refresh_zones() -> dict:
    _db_path, _seed_path, ttl_seconds, _auto_refresh, _weather_fetcher = _db_settings()
    zones = [score_zone(zone) for zone in _load_sqlite_zones(force_refresh=True)]
    refreshed = all(
        zone["data_sources"].get("cache_status") == "fresh-live"
        for zone in zones
    )
    return {
        "status": "ok",
        "refreshed": refreshed,
        "fallback_used": not refreshed,
        "count": len(zones),
        "last_updated_utc": _latest_timestamp(zones),
        "cache_ttl_seconds": ttl_seconds,
        "zones": zones,
    }


@app.post("/refresh")
def refresh_zones() -> dict:
    return _refresh_zones()


@app.post("/zones/refresh")
def refresh_zones_alias() -> dict:
    return _refresh_zones()


@app.post("/zones/from-link")
def post_zone_from_link(payload: ZoneFromLinkRequest) -> dict:
    lat, lon = _extract_lat_lon_from_maps_url(payload.url)
    weather, cache_status = _fetch_custom_weather(lat, lon)
    name = (payload.name or "").strip() or f"Custom Location ({lat:.4f}, {lon:.4f})"
    zone = normalize_zone(
        {
            "zone_name": name,
            "bbox": {
                "south": max(-90.0, lat - 0.0075),
                "west": max(-180.0, lon - 0.0075),
                "north": min(90.0, lat + 0.0075),
                "east": min(180.0, lon + 0.0075),
            },
            "baseline_weather": weather,
            "urban_features": _estimate_urban_features(lat, lon),
            "data_sources": {
                "weather": "open-meteo" if cache_status == "custom-live" else "default-baseline",
                "urban_features": "estimated-fallback",
                "cache_status": cache_status,
                "last_updated_utc": datetime.now(timezone.utc).isoformat(),
            },
        }
    )
    zone["zone_id"] = "custom-" + hashlib.sha256(f"{lat:.6f},{lon:.6f}".encode()).hexdigest()[:12]
    detail = _zone_detail(zone)
    _CUSTOM_ZONES[detail["zone_id"]] = detail
    return detail


@app.get("/zones/{zone_id}")
def get_zone(zone_id: str) -> dict:
    zone = _resolve_zone(zone_id)
    return _zone_detail(zone)


def _bbox_edges(zone: dict) -> tuple[float, float, float, float]:
    """Return (south, west, north, east), or a small box around the center."""
    bbox = zone.get("bbox")
    try:
        if isinstance(bbox, dict):
            return (
                float(bbox.get("south", bbox.get("min_lat"))),
                float(bbox.get("west", bbox.get("min_lon"))),
                float(bbox.get("north", bbox.get("max_lat"))),
                float(bbox.get("east", bbox.get("max_lon"))),
            )
        south, west, north, east = (float(value) for value in bbox)
        return south, west, north, east
    except (TypeError, ValueError):
        lat, lon = _zone_center(zone)
        return lat - 0.0075, lon - 0.0075, lat + 0.0075, lon + 0.0075


def _sample_points(points: list, limit: int) -> list:
    """Thin a polyline to `limit` points, keeping both ends."""
    if len(points) <= limit:
        return points
    step = (len(points) - 1) / (limit - 1)
    return [points[round(i * step)] for i in range(limit)]


def _fetch_overpass_geometry(south: float, west: float, north: float, east: float) -> dict:
    box = f"({south},{west},{north},{east})"
    query = (
        "[out:json][timeout:8];"
        f'way["building"]{box};out center {_MAX_BUILDINGS};'
        f'way["highway"~"^(primary|secondary|tertiary|residential|footway|pedestrian)$"]{box};'
        f"out geom {_MAX_ROADS};"
        "("
        f'way["leisure"~"^(park|garden|playground)$"]{box};'
        f'way["landuse"~"^(grass|recreation_ground|meadow|brownfield)$"]{box};'
        f'node["natural"="tree"]{box};'
        f");out center {_MAX_OPEN_SPACES};"
    )
    request = urllib.request.Request(
        _OVERPASS_URL,
        data=urllib.parse.urlencode({"data": query}).encode(),
        headers={"User-Agent": "HeatLensBLR/1.0"},
    )
    with urllib.request.urlopen(request, timeout=8) as response:
        payload = json.load(response)
    # Overpass reports server-side timeouts and memory limits with HTTP 200.
    if "error" in str(payload.get("remark", "")).lower():
        raise ValueError(payload["remark"])

    buildings: list[dict] = []
    roads: list[list] = []
    open_spaces: list[dict] = []
    seen: set[tuple] = set()
    for element in payload["elements"]:
        key = (element.get("type"), element.get("id"))
        if key in seen:
            continue
        seen.add(key)
        if "geometry" in element:  # only the road statement uses `out geom`
            line = [[point["lat"], point["lon"]] for point in element["geometry"] if point]
            # Ways can run past the bbox; keep only the part inside this zone.
            line = [p for p in line if south <= p[0] <= north and west <= p[1] <= east]
            if len(line) >= 2:
                roads.append(_sample_points(line, _MAX_ROAD_POINTS))
            continue
        point = element.get("center", element)
        if "lat" not in point or "lon" not in point:
            continue
        target = buildings if "building" in element.get("tags", {}) else open_spaces
        target.append({"lat": point["lat"], "lon": point["lon"]})

    return {
        "buildings": buildings[:_MAX_BUILDINGS],
        "roads": roads[:_MAX_ROADS],
        "open_spaces": open_spaces[:_MAX_OPEN_SPACES],
    }


def _seeded_geometry(zone_id: str, south: float, west: float, north: float, east: float) -> dict:
    """Synthetic, repeatable layout for when Overpass cannot be reached."""
    rng = random.Random(int.from_bytes(hashlib.sha256(zone_id.encode()).digest()[:8], "big"))
    height, width = north - south, east - west

    def at(y: float, x: float) -> list[float]:
        y, x = min(0.95, max(0.05, y)), min(0.95, max(0.05, x))
        return [round(south + height * y, 6), round(west + width * x, 6)]

    def spot() -> dict:
        lat, lon = at(rng.uniform(0.05, 0.95), rng.uniform(0.05, 0.95))
        return {"lat": lat, "lon": lon}

    roads = []
    for index in range(_MAX_ROADS):
        along, across = rng.uniform(0.05, 0.7), rng.uniform(0.08, 0.92)
        line = []
        for step in range(5):
            a, b = along + step * 0.05, across + rng.uniform(-0.012, 0.012)
            line.append(at(b, a) if index % 2 == 0 else at(a, b))
        roads.append(line)

    return {
        "buildings": [spot() for _ in range(_MAX_BUILDINGS)],
        "roads": roads,
        "open_spaces": [spot() for _ in range(_MAX_OPEN_SPACES)],
    }


@app.get("/zones/{zone_id}/geometry")
def get_zone_geometry(zone_id: str) -> dict:
    zone = _resolve_zone(zone_id)
    cached = _GEOMETRY_CACHE.get(zone_id)
    if cached is not None:
        return cached
    edges = _bbox_edges(zone)
    try:
        geometry, source = _fetch_overpass_geometry(*edges), "overpass-live"
    except Exception:
        geometry, source = _seeded_geometry(zone_id, *edges), "seeded-fallback"
    result = {"zone_id": zone_id, "source": source, **geometry}
    return _GEOMETRY_CACHE.setdefault(zone_id, result)


@app.post("/simulate")
def post_simulate(payload: SimulateRequest) -> dict:
    return _simulate(
        payload.zone_id,
        tree_pct=payload.tree_pct,
        cool_roof_pct=payload.cool_roof_pct,
        shade_pct=payload.shade_pct,
        candidate_id=payload.candidate_id,
    )


@app.get("/simulate")
def get_simulate(
    zone_id: str | None = None,
    tree_pct: float = Query(default=0.0, ge=0.0, le=100.0),
    cool_roof_pct: float = Query(default=0.0, ge=0.0, le=100.0),
    shade_pct: float = Query(default=0.0, ge=0.0, le=100.0),
    candidate_id: str | None = Query(default=None),
) -> dict:
    return _simulate(
        zone_id,
        tree_pct=tree_pct,
        cool_roof_pct=cool_roof_pct,
        shade_pct=shade_pct,
        candidate_id=candidate_id,
    )


@app.post("/compare")
def post_compare(payload: CompareRequest) -> dict:
    zone = _resolve_zone(payload.zone_id)
    scenario_dicts = [item.model_dump() for item in payload.scenarios]
    return compare_scenarios(zone, scenario_dicts)