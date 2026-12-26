# 02 — Data Sources, Fallback & SQLite Caching

## 1. Core Free Data Sources (No Paid Keys Required)
| Purpose | Source | Fields / Entities | Notes |
| :--- | :--- | :--- | :--- |
| Live & Forecast Weather | Open-Meteo API | `temperature_c`, `relative_humidity_pct`, `shortwave_radiation_wm2`, `wind_speed_kmh` | Free for non-commercial use; no API key required |
| Urban Features | OpenStreetMap Overpass API | `buildings`, `roads`, `green_spaces`, `schools_hospitals` | Free and open-source; rate-limited under heavy traffic |
| Base Map Tiles | OpenStreetMap Raster Tiles via Leaflet.js | Street/neighborhood base layer | Free, open-source rendering |
| Offline Baseline | `backend/data/pilot_zone.json` | Bounding boxes (`bbox`), baseline weather metrics, urban feature counts, source references | Committed to Git for deterministic offline runs and tests |

## 2. Optional Phase 2 Data Sources
- **Google Earth Engine / USGS EarthExplorer:** Landsat 8/9 thermal bands (surface temperature) and Sentinel-2 NDVI vegetation index.
- **OpenAQ API:** Ground-station environmental readings to cross-check neighborhood conditions (requires free API key).
- Core functionality must **never** depend on Phase 2 sources being enabled.

## 3. SQLite Persistence & Caching (`backend/database.py`)
- **Database File:** `urban_heat.db` (excluded from Git via `.gitignore`).
- **Concurrency Mode:** Enable **WAL (Write-Ahead Logging)** mode so concurrent reads and writes do not block API responses.
- **TTL Caching:** Store latest weather payloads per ward with a fetch timestamp. Serve cached data while within TTL to avoid hammering Open-Meteo.
- **Historical Logging:** Append weather snapshots to `weather_history` for trend auditing and fallback recovery.

## 4. Resilience & Fallback Hierarchy
1. **Fresh cache hit:** Return SQLite cached data with source flagged as `cache`.
2. **Stale/empty cache:** Query Open-Meteo (and Overpass when refreshing features) with explicit request timeouts.
3. **Upstream failure / timeout / HTTP 502 or 504:** Fall back to the most recent `weather_history` / cached record if available; otherwise fall back to `backend/data/pilot_zone.json` with source flagged as `baseline`.
4. **Transparency:** Every zone response must include data freshness metadata (source type and last updated timestamp).

## 5. Portability Guardrails
- Use relative `pathlib.Path` references (never hardcoded drive letters such as `D:\`).
- Read JSON files with UTF-8 without BOM support (`encoding="utf-8-sig"`).
