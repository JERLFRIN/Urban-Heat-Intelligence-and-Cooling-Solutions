from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.database import get_all_zones, init_db, resolve_db_path, resolve_seed_path, resolve_ttl_seconds
from backend.scoring import compare_scenarios, load_zones, score_zone, simulate_cooling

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
    if not zones:
        raise HTTPException(status_code=404, detail="No zones available.")
    if zone_id is None or zone_id.strip() == "":
        return zones[0]
    for zone in zones:
        if zone["zone_id"] == zone_id:
            return zone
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
    defaults = {"max_tree_pct": 35.0, "max_cool_roof_pct": 60.0, "max_shade_pct": 40.0}
    return {
        key: float(default if zone.get(key) is None else zone[key])
        for key, default in defaults.items()
    }


def _candidate_sites(zone: dict) -> list[dict]:
    zone_id = zone["zone_id"]
    zone_name = zone.get("zone_name") or zone.get("name") or zone_id
    center_lat, center_lon = _zone_center(zone)
    return [
        {
            "id": f"{zone_id}-cand-tree",
            "name": f"{zone_name} Roadside Canopy Corridor",
            "type": "tree_planting",
            "lat": round(center_lat + 0.002, 6),
            "lon": round(center_lon - 0.002, 6),
            "feasibility_caps": {"max_tree_pct": 25.0, "max_cool_roof_pct": 10.0, "max_shade_pct": 15.0},
        },
        {
            "id": f"{zone_id}-cand-roof",
            "name": f"{zone_name} Institutional Rooftop Cluster",
            "type": "cool_roof",
            "lat": round(center_lat - 0.0015, 6),
            "lon": round(center_lon + 0.002, 6),
            "feasibility_caps": {"max_tree_pct": 10.0, "max_cool_roof_pct": 55.0, "max_shade_pct": 15.0},
        },
        {
            "id": f"{zone_id}-cand-shade",
            "name": f"{zone_name} Transit & Walkway Shade Hub",
            "type": "shade_structure",
            "lat": round(center_lat + 0.001, 6),
            "lon": round(center_lon + 0.0015, 6),
            "feasibility_caps": {"max_tree_pct": 15.0, "max_cool_roof_pct": 15.0, "max_shade_pct": 35.0},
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


@app.get("/zones/{zone_id}")
def get_zone(zone_id: str) -> dict:
    zone = _resolve_zone(zone_id)
    return _zone_detail(zone)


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