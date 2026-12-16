# 02 — Data Schema, Ingestion & Normalization Specification

## 2.1 Primary Data Source
- **Default Dataset:** `backend/data/pilot_zone.json`
- **Encoding Rule:** Always read JSON files with `encoding="utf-8-sig"` so a leading UTF-8 BOM (`\ufeff`) never causes a `JSONDecodeError`.

## 2.2 Raw Schema Structure
A zone record represents a geographic ward/area and its baseline weather and urban features:
- `zone_name` (`string`): Display name of the zone (e.g., `"Pilot Ward Zone 1"`).
- `bbox` (`object`): Geographic bounds with numeric `south`, `west`, `north`, and `east` coordinates (decimal degrees).
- `baseline_weather` (`object`):
  - `temperature_c` (`number`): Baseline ambient air temperature in `°C`.
  - `relative_humidity_pct` (`number`): Relative humidity percentage (`0–100`).
  - `shortwave_radiation_wm2` (`number`): Shortwave solar radiation in `W/m²`.
  - `wind_speed_kmh` (`number`): Wind speed in `km/h`.
- `urban_features` (`object`):
  - `buildings` (`integer`, `>= 0`): Count of building features in the zone.
  - `roads` (`integer`, `>= 0`): Count of road network features in the zone.
  - `green_spaces` (`integer`, `>= 0`): Count of green spaces (parks, grass, wooded areas) in the zone.
  - `schools_hospitals` (`integer`, `>= 0`): Count of sensitive facilities (schools, hospitals) in the zone.
- `data_sources` (`object`, optional): Provenance metadata and reference URLs (e.g., Open-Meteo, Overpass).

## 2.3 Normalization Rules & Edge Cases
- **Input Shapes:** `load_zones()` must accept a single zone dictionary, a list of zone dictionaries, or a wrapper dictionary containing a `"zones"` list.
- **Deterministic `zone_id`:** Generate a clean lowercase slug from `zone_name` (e.g., `"pilot-ward-zone-1"`), falling back to `"zone-1"`, `"zone-2"`, etc., and ensuring uniqueness if multiple zones share a name.
- **Computed `center`:** Compute `{"lat": (south + north) / 2.0, "lon": (west + east) / 2.0}` when `bbox` bounds are present.
- **Safe Defaults & Zero-Division Guards:** Coerce missing or invalid numeric values to safe defaults, clamp negative counts/speeds/radiation to `0` or `0.0`, and never divide by zero when `green_spaces == 0` or total feature counts equal `0`.
