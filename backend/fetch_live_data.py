"""Refresh Bengaluru ward weather and OpenStreetMap feature counts."""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import tempfile
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Sequence

import requests


DEFAULT_DATA_PATH = Path(__file__).resolve().parent / "data" / "pilot_zone.json"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
OVERPASS_ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)
WEATHER_SOURCE = "https://open-meteo.com/"
FEATURE_SOURCE = "https://overpass-turbo.eu/"
REQUEST_TIMEOUT_SECONDS = 20
INTER_ZONE_DELAY_SECONDS = 1.0
USER_AGENT = "UrbanHeatIntelligencePrototype/0.2 (Bengaluru ward dataset)"
RETRYABLE_STATUSES = {408, 429, 500, 502, 503, 504}
LOGGER = logging.getLogger("urban_heat.fetch_live_data")
Sleeper = Callable[[float], None]


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{field} must be a finite number") from error
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a finite number")
    return number


def _retry_delay(response: Any, attempt: int) -> float:
    headers = getattr(response, "headers", {}) or {}
    retry_after = headers.get("Retry-After")
    if retry_after is not None:
        try:
            return min(30.0, max(0.0, float(retry_after)))
        except (TypeError, ValueError):
            try:
                retry_at = parsedate_to_datetime(retry_after)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                remaining = (retry_at - datetime.now(timezone.utc)).total_seconds()
                return min(30.0, max(0.0, remaining))
            except (TypeError, ValueError, OverflowError):
                pass
    return min(10.0, float(2**attempt))


def _request_json(
    session: Any,
    method: str,
    url: str,
    *,
    timeout: float,
    retries: int,
    sleeper: Sleeper,
    **request_kwargs: Any,
) -> dict[str, Any]:
    if not math.isfinite(timeout) or timeout <= 0.0:
        raise ValueError("timeout must be a positive finite number")
    if retries < 0:
        raise ValueError("retries must be zero or greater")
    request_method = getattr(session, method)
    for attempt in range(retries + 1):
        response = None
        try:
            response = request_method(url, timeout=timeout, **request_kwargs)
            status_code = getattr(response, "status_code", None)
            if status_code in RETRYABLE_STATUSES:
                if attempt < retries:
                    sleeper(_retry_delay(response, attempt))
                    continue
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError(f"Expected a JSON object from {url}")
            return payload
        except (requests.RequestException, ValueError):
            if attempt >= retries:
                raise
            delay = _retry_delay(response, attempt) if response is not None else min(10.0, float(2**attempt))
            sleeper(delay)
    raise RuntimeError(f"Request failed without a response: {url}")


def fetch_weather(
    session: Any,
    latitude: float,
    longitude: float,
    *,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
    retries: int = 2,
    sleeper: Sleeper = time.sleep,
) -> dict[str, float]:
    """Fetch and normalize current weather for a ward center."""
    payload = _request_json(
        session,
        "get",
        OPEN_METEO_URL,
        timeout=timeout,
        retries=retries,
        sleeper=sleeper,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,shortwave_radiation,wind_speed_10m",
            "timezone": "auto",
        },
    )
    current = payload.get("current")
    if not isinstance(current, dict):
        raise ValueError("Open-Meteo response is missing current weather")

    field_map = {
        "temperature_c": ("temperature_2m", -20.0, 60.0),
        "relative_humidity_pct": ("relative_humidity_2m", 0.0, 100.0),
        "shortwave_radiation_wm2": ("shortwave_radiation", 0.0, 1500.0),
        "wind_speed_kmh": ("wind_speed_10m", 0.0, 120.0),
    }
    weather: dict[str, float] = {}
    for output_key, (input_key, lower, upper) in field_map.items():
        number = _finite_number(current.get(input_key), input_key)
        if not lower <= number <= upper:
            raise ValueError(f"Open-Meteo value {input_key} is outside the supported range")
        weather[output_key] = round(number, 2 if output_key == "temperature_c" else 1)
    return weather


def _overpass_query(south: float, west: float, north: float, east: float) -> str:
    box = f"{south:.6f},{west:.6f},{north:.6f},{east:.6f}"
    return f"""[out:json][timeout:25];
(
  way["building"]({box});
  way["highway"]({box});
  way["leisure"="park"]({box});
  way["landuse"~"^(grass|forest|meadow|village_green)$"]({box});
  way["natural"~"^(wood|scrub)$"]({box});
  node["amenity"~"^(school|hospital)$"]({box});
  way["amenity"~"^(school|hospital)$"]({box});
  relation["amenity"~"^(school|hospital)$"]({box});
);
out tags;"""


def _count_features(payload: dict[str, Any]) -> dict[str, int]:
    elements = payload.get("elements")
    if not isinstance(elements, list):
        raise ValueError("Overpass response is missing its elements list")
    counts = {"buildings": 0, "roads": 0, "green_spaces": 0, "schools_hospitals": 0}
    seen: set[tuple[str, Any]] = set()
    for element in elements:
        if not isinstance(element, dict):
            continue
        identity = (str(element.get("type", "")), element.get("id"))
        if identity[1] is not None and identity in seen:
            continue
        seen.add(identity)
        tags = element.get("tags")
        if not isinstance(tags, dict):
            continue
        counts["buildings"] += int("building" in tags)
        counts["roads"] += int("highway" in tags)
        is_green = (
            tags.get("leisure") == "park"
            or tags.get("landuse") in {"grass", "forest", "meadow", "village_green"}
            or tags.get("natural") in {"wood", "scrub"}
        )
        counts["green_spaces"] += int(is_green)
        counts["schools_hospitals"] += int(tags.get("amenity") in {"school", "hospital"})
    return counts


def fetch_urban_features(
    session: Any,
    bbox: dict[str, Any],
    *,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
    retries: int = 2,
    sleeper: Sleeper = time.sleep,
    endpoints: Sequence[str] = OVERPASS_ENDPOINTS,
) -> dict[str, int]:
    """Fetch OSM feature counts, retrying transient failures across mirrors."""
    south = _finite_number(bbox.get("south"), "bbox.south")
    west = _finite_number(bbox.get("west"), "bbox.west")
    north = _finite_number(bbox.get("north"), "bbox.north")
    east = _finite_number(bbox.get("east"), "bbox.east")
    if north <= south or east <= west:
        raise ValueError("Ward bbox must have north > south and east > west")
    query = _overpass_query(south, west, north, east)
    last_error: Exception | None = None
    for endpoint in endpoints:
        try:
            payload = _request_json(
                session,
                "post",
                endpoint,
                timeout=timeout,
                retries=retries,
                sleeper=sleeper,
                data={"data": query},
            )
            return _count_features(payload)
        except (requests.RequestException, ValueError, RuntimeError) as error:
            last_error = error
            LOGGER.warning("Overpass endpoint %s failed: %s", endpoint, error)
    if last_error is None:
        raise RuntimeError("No Overpass endpoints were configured")
    raise RuntimeError("All configured Overpass endpoints failed") from last_error


def _load_dataset(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    with path.open("r", encoding="utf-8-sig") as handle:
        payload = json.load(handle)
    if isinstance(payload, dict) and isinstance(payload.get("zones"), list):
        dataset = payload
        zones = payload["zones"]
    elif isinstance(payload, dict):
        zones = [payload]
        dataset = {"zones": zones}
    elif isinstance(payload, list):
        zones = payload
        dataset = {"zones": zones}
    else:
        raise ValueError("Dataset must be a zone object, a list, or an object containing a zones list")
    if not zones or any(not isinstance(zone, dict) for zone in zones):
        raise ValueError("Dataset must contain at least one valid zone object")
    return dataset, zones


def _validate_zone(zone: dict[str, Any]) -> tuple[dict[str, float], float, float]:
    raw_bbox = zone.get("bbox")
    if not isinstance(raw_bbox, dict):
        raise ValueError(f"{zone.get('zone_name', 'Zone')} is missing a bbox object")
    bbox = {
        key: _finite_number(raw_bbox.get(key), f"bbox.{key}")
        for key in ("south", "west", "north", "east")
    }
    if bbox["north"] <= bbox["south"] or bbox["east"] <= bbox["west"]:
        raise ValueError(f"{zone.get('zone_name', 'Zone')} has an invalid bbox")
    latitude = (bbox["south"] + bbox["north"]) / 2.0
    longitude = (bbox["west"] + bbox["east"]) / 2.0
    return bbox, latitude, longitude


def _existing_values(zone: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    weather = zone.get("baseline_weather")
    features = zone.get("urban_features")
    weather = dict(weather) if isinstance(weather, dict) else {}
    features = dict(features) if isinstance(features, dict) else {}
    return weather, features


def _atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def fetch_live_data(
    data_path: str | Path = DEFAULT_DATA_PATH,
    *,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
    retries: int = 2,
    session: Any | None = None,
    sleeper: Sleeper = time.sleep,
    inter_zone_delay: float = INTER_ZONE_DELAY_SECONDS,
    overpass_endpoints: Sequence[str] = OVERPASS_ENDPOINTS,
) -> dict[str, Any]:
    """Refresh each zone while preserving existing values when a source fails.

    The dataset is replaced atomically only after all zones have been processed.
    """
    path = Path(data_path)
    if not math.isfinite(timeout) or timeout <= 0.0:
        raise ValueError("timeout must be a positive finite number")
    if retries < 0:
        raise ValueError("retries must be zero or greater")
    if not math.isfinite(inter_zone_delay) or inter_zone_delay < 0.0:
        raise ValueError("inter_zone_delay must be a non-negative finite number")
    dataset, zones = _load_dataset(path)
    owns_session = session is None
    client = session if session is not None else requests.Session()
    if hasattr(client, "headers"):
        client.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})

    try:
        for index, zone in enumerate(zones):
            bbox, latitude, longitude = _validate_zone(zone)
            existing_weather, existing_features = _existing_values(zone)
            errors: list[str] = []
            weather = existing_weather
            features = existing_features

            try:
                weather = fetch_weather(
                    client,
                    latitude,
                    longitude,
                    timeout=timeout,
                    retries=retries,
                    sleeper=sleeper,
                )
            except (requests.RequestException, ValueError, RuntimeError) as error:
                errors.append(f"weather fallback: {type(error).__name__}")
                LOGGER.warning("Using saved weather for %s: %s", zone.get("zone_name", "zone"), error)

            try:
                features = fetch_urban_features(
                    client,
                    bbox,
                    timeout=timeout,
                    retries=retries,
                    sleeper=sleeper,
                    endpoints=overpass_endpoints,
                )
            except (requests.RequestException, ValueError, RuntimeError) as error:
                errors.append(f"urban features fallback: {type(error).__name__}")
                LOGGER.warning("Using saved urban features for %s: %s", zone.get("zone_name", "zone"), error)

            zone["baseline_weather"] = weather
            zone["urban_features"] = features
            sources = zone.get("data_sources")
            sources = dict(sources) if isinstance(sources, dict) else {}
            failures = len(errors)
            sources.update(
                {
                    "weather": WEATHER_SOURCE,
                    "urban_features": FEATURE_SOURCE,
                    "mode": "live" if failures == 0 else ("partial-fallback" if failures == 1 else "fallback-existing"),
                    "last_updated_utc": datetime.now(timezone.utc).isoformat(),
                }
            )
            if errors:
                sources["notes"] = "; ".join(errors)
            else:
                sources.pop("notes", None)
            zone["data_sources"] = sources

            if index < len(zones) - 1 and inter_zone_delay > 0.0:
                sleeper(inter_zone_delay)
    finally:
        if owns_session:
            client.close()

    _atomic_write(path, dataset)
    return dataset


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-path", type=Path, default=DEFAULT_DATA_PATH)
    parser.add_argument("--timeout", type=float, default=REQUEST_TIMEOUT_SECONDS)
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    payload = fetch_live_data(args.data_path, timeout=args.timeout, retries=args.retries)
    print(f"Updated {len(payload['zones'])} zones in {args.data_path}")


if __name__ == "__main__":
    main()
