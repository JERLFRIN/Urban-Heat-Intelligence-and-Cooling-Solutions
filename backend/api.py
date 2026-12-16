"""FastAPI service exposing urban heat scores and cooling simulations."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:
    from .scoring import get_zone_by_id, load_zones, score_zone, simulate_cooling
except ImportError:
    from scoring import get_zone_by_id, load_zones, score_zone, simulate_cooling


app = FastAPI(title="Urban Heat Intelligence & Cooling API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SimulateRequest(BaseModel):
    zone_id: str | None = Field(default=None)
    tree_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    cool_roof_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    shade_pct: float = Field(default=0.0, ge=0.0, le=100.0)


class CompareRequest(BaseModel):
    zone_id: str | None = Field(default=None)
    scenarios: list[SimulateRequest]


def _zone_or_404(zone_id: str | None) -> dict[str, Any]:
    try:
        return get_zone_by_id(zone_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


def _enriched_zone(zone: dict[str, Any]) -> dict[str, Any]:
    return {**zone, **score_zone(zone)}


def _simulation(zone_id: str | None, tree_pct: float, cool_roof_pct: float, shade_pct: float) -> dict[str, Any]:
    zone = _zone_or_404(zone_id)
    return simulate_cooling(zone, tree_pct, cool_roof_pct, shade_pct)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "urban-heat-intelligence-backend"}


@app.get("/zones")
def zones() -> dict[str, Any]:
    items = [_enriched_zone(zone) for zone in load_zones()]
    return {"count": len(items), "zones": items}


@app.get("/zones/{zone_id}")
def zone_detail(zone_id: str) -> dict[str, Any]:
    return _enriched_zone(_zone_or_404(zone_id))


@app.post("/simulate")
def simulate(payload: SimulateRequest) -> dict[str, Any]:
    return _simulation(payload.zone_id, payload.tree_pct, payload.cool_roof_pct, payload.shade_pct)


@app.get("/simulate")
def simulate_query(
    zone_id: str | None = None,
    tree_pct: float = Query(default=0.0),
    cool_roof_pct: float = Query(default=0.0),
    shade_pct: float = Query(default=0.0),
) -> dict[str, Any]:
    return _simulation(zone_id, tree_pct, cool_roof_pct, shade_pct)


@app.post("/compare")
def compare(payload: CompareRequest) -> dict[str, Any]:
    zone = _zone_or_404(payload.zone_id)
    scenario_results = [
        simulate_cooling(
            zone,
            scenario.tree_pct,
            scenario.cool_roof_pct,
            scenario.shade_pct,
        )
        for scenario in payload.scenarios
    ]
    return {
        "zone_id": zone["zone_id"],
        "zone_name": zone["zone_name"],
        "baseline": score_zone(zone),
        "scenarios": scenario_results,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
