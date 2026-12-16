from __future__ import annotations

import inspect
import json
import logging
import os
import sqlite3
import threading
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from backend.scoring import load_zones

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "urban_heat.db"
DEFAULT_SEED_PATH = Path(__file__).resolve().parent / "data" / "pilot_zone.json"
DEFAULT_TTL_SECONDS = 900
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_SOURCE = "https://open-meteo.com/"
FEATURE_SOURCE = "https://overpass-turbo.eu/"
LOGGER = logging.getLogger("urban_heat.database")
REFRESH_LOCK = threading.Lock()


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    return Path(os.getenv("UHI_DB_PATH", str(DEFAULT_DB_PATH)))


def resolve_seed_path(seed_path: str | Path | None = None) -> Path:
    return Path(seed_path) if seed_path is not None else DEFAULT_SEED_PATH


def resolve_ttl_seconds(ttl_seconds: int | float | None = None) -> int:
    if ttl_seconds is not None:
        return max(0, int(ttl_seconds))
    try:
        return max(0, int(os.getenv("UHI_WEATHER_TTL_SECONDS", str(DEFAULT_TTL_SECONDS))))
    except ValueError:
        return DEFAULT_TTL_SECONDS


@contextmanager
def get_connection(db_path: str | Path):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | Path | None = None, seed_path: str | Path | None = None) -> Path:
    path = resolve_db_path(db_path)
    seed = resolve_seed_path(seed_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS zones (
                zone_id TEXT PRIMARY KEY,
                zone_name TEXT NOT NULL,
                south REAL NOT NULL,
                west REAL NOT NULL,
                north REAL NOT NULL,
                east REAL NOT NULL,
                buildings INTEGER NOT NULL DEFAULT 0,
                roads INTEGER NOT NULL DEFAULT 0,
                green_spaces INTEGER NOT NULL DEFAULT 0,
                schools_hospitals INTEGER NOT NULL DEFAULT 0,
                temperature_c REAL NOT NULL,
                relative_humidity_pct REAL NOT NULL,
                shortwave_radiation_wm2 REAL NOT NULL,
                wind_speed_kmh REAL NOT NULL,
                weather_source TEXT NOT NULL DEFAULT 'https://open-meteo.com/',
                features_source TEXT NOT NULL DEFAULT 'https://overpass-turbo.eu/',
                data_mode TEXT NOT NULL DEFAULT 'seeded-baseline',
                weather_updated_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS weather_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                zone_id TEXT NOT NULL,
                fetched_at TEXT NOT NULL,
                temperature_c REAL NOT NULL,
                relative_humidity_pct REAL NOT NULL,
                shortwave_radiation_wm2 REAL NOT NULL,
                wind_speed_kmh REAL NOT NULL,
                status TEXT NOT NULL
            );
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM zones").fetchone()[0]
        if count == 0:
            now = datetime.now(timezone.utc)
            epoch = "1970-01-01T00:00:00+00:00"
            for zone in load_zones(seed):
                weather = zone["baseline_weather"]
                features = zone["urban_features"]
                bbox = zone["bbox"]
                sources = zone.get("data_sources", {})
                conn.execute(
                    """
                    INSERT INTO zones (
                        zone_id, zone_name, south, west, north, east,
                        buildings, roads, green_spaces, schools_hospitals,
                        temperature_c, relative_humidity_pct,
                        shortwave_radiation_wm2, wind_speed_kmh,
                        weather_source, features_source, data_mode,
                        weather_updated_at, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        zone["zone_id"], zone["zone_name"], bbox["south"], bbox["west"],
                        bbox["north"], bbox["east"], features["buildings"], features["roads"],
                        features["green_spaces"], features["schools_hospitals"],
                        weather["temperature_c"], weather["relative_humidity_pct"],
                        weather["shortwave_radiation_wm2"], weather["wind_speed_kmh"],
                        sources.get("weather", WEATHER_SOURCE),
                        sources.get("urban_features", FEATURE_SOURCE),
                        "seeded-baseline", epoch, now.isoformat(),
                    ),
                )
    return path


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_utc(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return datetime.fromtimestamp(0, tz=timezone.utc)


def default_weather_fetcher(zones: list[dict[str, Any]]) -> list[dict[str, float]]:
    results: list[dict[str, float]] = []
    latitudes = [zone["latitude"] for zone in zones]
    longitudes = [zone["longitude"] for zone in zones]
    params = urllib.parse.urlencode(
        [
            ("latitude", ",".join(str(value) for value in latitudes)),
            ("longitude", ",".join(str(value) for value in longitudes)),
            ("current", "temperature_2m,relative_humidity_2m,shortwave_radiation,wind_speed_10m"),
            ("timezone", "Asia/Kolkata"),
        ]
    )
    request = urllib.request.Request(
        f"{OPEN_METEO_URL}?{params}",
        headers={"Accept": "application/json", "User-Agent": "UrbanHeatIntelligence/2.0"},
    )
    with urllib.request.urlopen(request, timeout=6.0) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if len(zones) == 1:
        payloads = [payload]
    elif isinstance(payload, list):
        payloads = payload
    else:
        raise ValueError("Unexpected Open-Meteo batch response")
    for item in payloads:
        current = item.get("current") if isinstance(item, dict) else None
        if not isinstance(current, dict):
            raise ValueError("Open-Meteo response is missing current weather")
        results.append(
            {
                "temperature_c": current.get("temperature_2m"),
                "relative_humidity_pct": current.get("relative_humidity_2m"),
                "shortwave_radiation_wm2": current.get("shortwave_radiation"),
                "wind_speed_kmh": current.get("wind_speed_10m"),
            }
        )
    return results


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _call_weather_fetcher(fetcher: Callable[..., Any], stale: list[dict[str, Any]]) -> list[dict[str, float] | None]:
    try:
        sig = inspect.signature(fetcher)
        parameter_count = len([p for p in sig.parameters.values() if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)])
    except (TypeError, ValueError):
        parameter_count = 2

    if parameter_count >= 2:
        results: list[dict[str, float] | None] = []
        for zone in stale:
            try:
                fetched = fetcher(zone["latitude"], zone["longitude"])
                results.append(fetched if isinstance(fetched, dict) else None)
            except (Exception, KeyboardInterrupt) as error:
                LOGGER.warning("Weather refresh failed for %s: %s", zone["zone_name"], error)
                results.append(None)
        return results

    try:
        fetched = fetcher(stale)
        if len(stale) == 1:
            if isinstance(fetched, dict):
                return [fetched]
            if isinstance(fetched, list):
                return fetched
        if isinstance(fetched, list):
            return fetched
    except (Exception, KeyboardInterrupt) as error:
        LOGGER.warning("Batch weather refresh failed: %s", error)
    return [None] * len(stale)


def _record_row(row: sqlite3.Row) -> dict[str, Any]:
    cache_status = "seeded-baseline"
    if row["data_mode"] == "live-sqlite-ttl":
        cache_status = "fresh-live"
    elif row["data_mode"] == "cached-fallback":
        cache_status = "stale-fallback"
    elif row["data_mode"] == "seeded-baseline":
        cache_status = "seeded-baseline"

    return {
        "zone_id": row["zone_id"],
        "zone_name": row["zone_name"],
        "bbox": {
            "south": float(row["south"]),
            "west": float(row["west"]),
            "north": float(row["north"]),
            "east": float(row["east"]),
        },
        "baseline_weather": {
            "temperature_c": float(row["temperature_c"]),
            "relative_humidity_pct": float(row["relative_humidity_pct"]),
            "shortwave_radiation_wm2": float(row["shortwave_radiation_wm2"]),
            "wind_speed_kmh": float(row["wind_speed_kmh"]),
        },
        "urban_features": {
            "buildings": int(row["buildings"]),
            "roads": int(row["roads"]),
            "green_spaces": int(row["green_spaces"]),
            "schools_hospitals": int(row["schools_hospitals"]),
        },
        "data_sources": {
            "weather": row["weather_source"],
            "urban_features": row["features_source"],
            "mode": row["data_mode"],
            "last_updated_utc": row["weather_updated_at"],
            "cache_status": cache_status,
        },
    }


def get_all_zones(
    db_path: str | Path | None = None,
    seed_path: str | Path | None = None,
    ttl_seconds: int | float = 900,
    force_refresh: bool = False,
    auto_refresh: bool = True,
    weather_fetcher: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    path = init_db(db_path, seed_path)
    ttl = resolve_ttl_seconds(ttl_seconds)
    now = _utc_now()

    with REFRESH_LOCK:
        with get_connection(path) as conn:
            rows = conn.execute("SELECT * FROM zones ORDER BY rowid ASC").fetchall()
            stale: list[dict[str, Any]] = []
            for row in rows:
                updated = _parse_utc(row["weather_updated_at"])
                if force_refresh or (auto_refresh and (now - updated).total_seconds() >= ttl):
                    stale.append(
                        {
                            "zone_id": row["zone_id"],
                            "zone_name": row["zone_name"],
                            "latitude": (float(row["south"]) + float(row["north"])) / 2.0,
                            "longitude": (float(row["west"]) + float(row["east"])) / 2.0,
                        }
                    )

            if stale:
                fetched_results: list[dict[str, float] | None]
                if weather_fetcher is not None:
                    fetched_results = _call_weather_fetcher(weather_fetcher, stale)
                else:
                    try:
                        fetched_results = default_weather_fetcher(stale)
                    except (Exception, KeyboardInterrupt) as error:
                        LOGGER.warning("Open-Meteo batch refresh failed: %s", error)
                        fetched_results = [None] * len(stale)

                for zone, fetched in zip(stale, fetched_results):
                    row = conn.execute("SELECT * FROM zones WHERE zone_id = ?", (zone["zone_id"],)).fetchone()
                    if fetched is None:
                        status = "fallback"
                        data_mode = "cached-fallback" if row["data_mode"] == "live-sqlite-ttl" else "seeded-baseline"
                        conn.execute(
                            "UPDATE zones SET data_mode = ? WHERE zone_id = ?",
                            (data_mode, zone["zone_id"]),
                        )
                    else:
                        temperature = _finite(fetched.get("temperature_c"))
                        humidity = _finite(fetched.get("relative_humidity_pct"))
                        radiation = _finite(fetched.get("shortwave_radiation_wm2"))
                        wind = _finite(fetched.get("wind_speed_kmh"))
                        temperature = row["temperature_c"] if temperature is None else temperature
                        humidity = row["relative_humidity_pct"] if humidity is None else humidity
                        radiation = row["shortwave_radiation_wm2"] if radiation is None else radiation
                        wind = row["wind_speed_kmh"] if wind is None else wind
                        status = "live"
                        conn.execute(
                            """
                            UPDATE zones
                            SET temperature_c = ?, relative_humidity_pct = ?,
                                shortwave_radiation_wm2 = ?, wind_speed_kmh = ?,
                                weather_source = ?, data_mode = 'live-sqlite-ttl',
                                weather_updated_at = ?
                            WHERE zone_id = ?
                            """,
                            (
                                temperature, humidity, radiation, wind, WEATHER_SOURCE,
                                now.isoformat(), zone["zone_id"],
                            ),
                        )
                    history_row = conn.execute("SELECT * FROM zones WHERE zone_id = ?", (zone["zone_id"],)).fetchone()
                    conn.execute(
                        """
                        INSERT INTO weather_history (
                            zone_id, fetched_at, temperature_c,
                            relative_humidity_pct, shortwave_radiation_wm2,
                            wind_speed_kmh, status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            zone["zone_id"], now.isoformat(), history_row["temperature_c"],
                            history_row["relative_humidity_pct"],
                            history_row["shortwave_radiation_wm2"],
                            history_row["wind_speed_kmh"], status,
                        ),
                    )
                    conn.execute(
                        """
                        DELETE FROM weather_history
                        WHERE id IN (
                            SELECT id FROM weather_history
                            WHERE zone_id = ?
                            ORDER BY id DESC LIMIT -1 OFFSET 50
                        )
                        """,
                        (zone["zone_id"],),
                    )

            refreshed_rows = conn.execute("SELECT * FROM zones ORDER BY rowid ASC").fetchall()
            return [_record_row(row) for row in refreshed_rows]
