from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from backend.api import app
from backend.database import get_all_zones, init_db
from backend.fetch_live_data import fetch_live_data, fetch_urban_features, fetch_weather
from backend.scoring import load_zones, score_zone, simulate_cooling


class FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200, headers: dict | None = None) -> None:
        self.payload = payload
        self.status_code = status_code
        self.headers = headers or {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self) -> dict:
        return self.payload


class SpecPrototypeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._test_tmp = tempfile.TemporaryDirectory()
        app.state.db_path = Path(self._test_tmp.name) / "test.db"
        app.state.seed_path = Path(__file__).resolve().parent / "data" / "pilot_zone.json"
        app.state.ttl_seconds = 900
        app.state.auto_refresh = False
        app.state.weather_fetcher = None
        self.zones = [score_zone(z) for z in load_zones()]
        self.assertGreater(len(self.zones), 0)
        self.zone = self.zones[0]

    def tearDown(self) -> None:
        self._test_tmp.cleanup()

    def test_utf8_bom_and_zero_division_safety(self) -> None:
        sample = {
            "zone_name": "Zero Green Zone",
            "bbox": {"south": 12.80, "west": 77.50, "north": 12.82, "east": 77.52},
            "baseline_weather": {
                "temperature_c": 34.0,
                "relative_humidity_pct": 50.0,
                "shortwave_radiation_wm2": 800.0,
                "wind_speed_kmh": 0.0,
            },
            "urban_features": {
                "buildings": 0,
                "roads": 0,
                "green_spaces": 0,
                "schools_hospitals": 1,
            },
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "bom_zone.json"
            file_path.write_text(json.dumps(sample), encoding="utf-8-sig")
            loaded = load_zones(file_path)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0]["zone_id"], "zero-green-zone")
            scored = score_zone(loaded[0])
            self.assertGreaterEqual(scored["hotspot_score"], 0.0)
            self.assertLessEqual(scored["hotspot_score"], 100.0)

    def test_cause_breakdown_sums_to_100(self) -> None:
        shares = self.zone["cause_breakdown"]
        total = round(
            shares["building_mass_pct"] + shares["road_asphalt_pct"] + shares["green_deficit_pct"],
            1,
        )
        self.assertEqual(total, 100.0)

    def test_simulation_zero_identity_and_diminishing_returns(self) -> None:
        zero_sim = simulate_cooling(self.zone, 0.0, 0.0, 0.0)
        self.assertEqual(zero_sim["temp_drop_c"], 0.0)
        self.assertEqual(zero_sim["simulated_temp_c"], self.zone["current_temp_c"])
        self.assertEqual(zero_sim["estimated_electricity_savings_pct"], 0.0)

        d25 = simulate_cooling(self.zone, 25.0, 0.0, 0.0)["temp_drop_c"]
        d50 = simulate_cooling(self.zone, 50.0, 0.0, 0.0)["temp_drop_c"]
        d100 = simulate_cooling(self.zone, 100.0, 0.0, 0.0)["temp_drop_c"]

        step1 = d25 - 0.0
        step2 = d50 - d25
        step3 = d100 - d50
        self.assertLessEqual(step2, step1 + 1e-6)
        self.assertLessEqual(step3, step2 + 1e-6)

    def test_api_endpoints(self) -> None:
        client = TestClient(app)
        res_health = client.get("/health")
        self.assertEqual(res_health.status_code, 200)
        self.assertEqual(res_health.json()["status"], "ok")

        res_zones = client.get("/zones")
        self.assertEqual(res_zones.status_code, 200)
        self.assertGreater(res_zones.json()["count"], 0)

        res_missing = client.get("/zones/nonexistent-zone-id")
        self.assertEqual(res_missing.status_code, 404)

        res_sim = client.post(
            "/simulate",
            json={
                "zone_id": self.zone["zone_id"],
                "tree_pct": 40,
                "cool_roof_pct": 30,
                "shade_pct": 20,
            },
        )
        self.assertEqual(res_sim.status_code, 200)
        body = res_sim.json()
        self.assertIn("temp_drop_c", body)
        self.assertIn("before_after", body)

    def test_multi_ward_dataset_has_five_distinct_valid_wards(self) -> None:
        self.assertEqual(len(self.zones), 5)
        zone_ids = {zone["zone_id"] for zone in self.zones}
        self.assertEqual(len(zone_ids), 5)
        for zone in self.zones:
            bbox = zone["bbox"]
            self.assertGreater(bbox["north"], bbox["south"])
            self.assertGreater(bbox["east"], bbox["west"])
            self.assertIn("mode", zone["data_sources"])

    def test_overpass_retries_rate_limit_and_counts_feature_types(self) -> None:
        session = Mock()
        session.post.side_effect = [
            FakeResponse({}, status_code=429, headers={"Retry-After": "0.25"}),
            FakeResponse(
                {
                    "elements": [
                        {"type": "way", "id": 1, "tags": {"building": "yes"}},
                        {"type": "way", "id": 2, "tags": {"highway": "residential"}},
                        {"type": "way", "id": 3, "tags": {"leisure": "park"}},
                        {"type": "node", "id": 4, "tags": {"amenity": "school"}},
                    ]
                }
            ),
        ]
        sleep = Mock()
        counts = fetch_urban_features(
            session,
            {"south": 12.9, "west": 77.5, "north": 12.92, "east": 77.52},
            retries=1,
            sleeper=sleep,
            endpoints=("https://overpass.test/interpreter",),
        )
        self.assertEqual(counts, {"buildings": 1, "roads": 1, "green_spaces": 1, "schools_hospitals": 1})
        self.assertEqual(session.post.call_count, 2)
        sleep.assert_called_once_with(0.25)

    def test_open_meteo_fields_are_mapped_to_dataset_schema(self) -> None:
        session = Mock()
        session.get.return_value = FakeResponse(
            {
                "current": {
                    "temperature_2m": 32.4,
                    "relative_humidity_2m": 58,
                    "shortwave_radiation": 725.5,
                    "wind_speed_10m": 9.2,
                }
            }
        )
        weather = fetch_weather(session, 12.95, 77.60, sleeper=Mock())
        self.assertEqual(
            weather,
            {
                "temperature_c": 32.4,
                "relative_humidity_pct": 58.0,
                "shortwave_radiation_wm2": 725.5,
                "wind_speed_kmh": 9.2,
            },
        )
        self.assertEqual(session.get.call_args.kwargs["params"]["latitude"], 12.95)

    def test_fetch_updates_live_values_without_network_access(self) -> None:
        weather = {
            "temperature_c": 30.5,
            "relative_humidity_pct": 57.0,
            "shortwave_radiation_wm2": 640.0,
            "wind_speed_kmh": 8.0,
        }
        features = {"buildings": 10, "roads": 20, "green_spaces": 3, "schools_hospitals": 1}
        original_zone = {
            "zone_name": "Mock Ward",
            "bbox": {"south": 12.9, "west": 77.5, "north": 12.92, "east": 77.52},
            "baseline_weather": {"temperature_c": 29.0},
            "urban_features": {"buildings": 1},
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pilot_zone.json"
            path.write_text(json.dumps({"zones": [original_zone]}), encoding="utf-8")
            with (
                patch("backend.fetch_live_data.fetch_weather", return_value=weather) as fetch_weather_mock,
                patch("backend.fetch_live_data.fetch_urban_features", return_value=features),
            ):
                result = fetch_live_data(path, session=object(), inter_zone_delay=0.0)

            self.assertEqual(result["zones"][0]["baseline_weather"], weather)
            self.assertEqual(result["zones"][0]["urban_features"], features)
            self.assertEqual(result["zones"][0]["data_sources"]["mode"], "live")
            fetch_weather_mock.assert_called_once()
            self.assertEqual(path.read_bytes()[:3], b"{\n ")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["zones"][0]["zone_name"], "Mock Ward")

    def test_fetch_preserves_saved_data_when_live_sources_fail(self) -> None:
        import requests

        original_zone = {
            "zone_name": "Offline Ward",
            "bbox": {"south": 12.9, "west": 77.5, "north": 12.92, "east": 77.52},
            "baseline_weather": {"temperature_c": 31.0, "relative_humidity_pct": 60.0},
            "urban_features": {"buildings": 50, "roads": 25, "green_spaces": 4, "schools_hospitals": 2},
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pilot_zone.json"
            path.write_text(json.dumps({"zones": [original_zone]}), encoding="utf-8")
            with (
                patch("backend.fetch_live_data.fetch_weather", side_effect=requests.Timeout("mock timeout")),
                patch("backend.fetch_live_data.fetch_urban_features", side_effect=RuntimeError("offline")),
            ):
                result = fetch_live_data(path, session=object(), inter_zone_delay=0.0)

        zone = result["zones"][0]
        self.assertEqual(zone["baseline_weather"], original_zone["baseline_weather"])
        self.assertEqual(zone["urban_features"], original_zone["urban_features"])
        self.assertEqual(zone["data_sources"]["mode"], "fallback-existing")
        self.assertIn("notes", zone["data_sources"])


class SQLiteDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "urban_heat.db"
        self.seed_path = Path(__file__).resolve().parent / "data" / "pilot_zone.json"

    def tearDown(self) -> None:
        app.state.db_path = None
        app.state.seed_path = None
        app.state.ttl_seconds = 900
        app.state.auto_refresh = True
        app.state.weather_fetcher = None
        self._tmp.cleanup()

    def test_initialization_seeds_all_wards(self) -> None:
        init_db(self.db_path, self.seed_path)
        zones = get_all_zones(
            db_path=self.db_path,
            seed_path=self.seed_path,
            ttl_seconds=900,
            auto_refresh=False,
        )
        self.assertEqual(len(zones), 5)
        for zone in zones:
            self.assertIn("zone_id", zone)
            self.assertGreater(zone["bbox"]["north"], zone["bbox"]["south"])
            self.assertGreater(zone["bbox"]["east"], zone["bbox"]["west"])
            self.assertIn("buildings", zone["urban_features"])

    def test_ttl_cache_hit_force_refresh_and_expiry(self) -> None:
        call_count = {"count": 0}

        def fetcher(latitude: float, longitude: float) -> dict:
            call_count["count"] += 1
            return {
                "temperature_c": 33.0 + call_count["count"] / 10.0,
                "relative_humidity_pct": 58.0,
                "shortwave_radiation_wm2": 700.0,
                "wind_speed_kmh": 8.0,
            }

        first = get_all_zones(
            db_path=self.db_path,
            seed_path=self.seed_path,
            ttl_seconds=900,
            force_refresh=True,
            weather_fetcher=fetcher,
        )
        self.assertEqual(call_count["count"], 5)
        self.assertEqual(first[0]["baseline_weather"]["temperature_c"], 33.1)
        second = get_all_zones(
            db_path=self.db_path,
            seed_path=self.seed_path,
            ttl_seconds=900,
            weather_fetcher=fetcher,
        )
        self.assertEqual(call_count["count"], 5)
        forced = get_all_zones(
            db_path=self.db_path,
            seed_path=self.seed_path,
            ttl_seconds=900,
            force_refresh=True,
            weather_fetcher=fetcher,
        )
        self.assertEqual(call_count["count"], 10)
        self.assertEqual(forced[0]["data_sources"]["cache_status"], "fresh-live")

    def test_offline_fallback_api_and_refresh(self) -> None:
        def timeout_fetcher(latitude: float, longitude: float) -> dict:
            raise TimeoutError("offline")

        app.state.db_path = self.db_path
        app.state.seed_path = self.seed_path
        app.state.ttl_seconds = 900
        app.state.auto_refresh = True
        app.state.weather_fetcher = timeout_fetcher

        zones = get_all_zones(
            db_path=self.db_path,
            seed_path=self.seed_path,
            ttl_seconds=900,
            force_refresh=True,
            weather_fetcher=timeout_fetcher,
        )
        self.assertEqual(len(zones), 5)
        self.assertTrue(zones)

        client = TestClient(app)
        health = client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["storage"], "sqlite")

        listed = client.get("/zones")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["count"], 5)

        refreshed = client.post("/refresh")
        self.assertEqual(refreshed.status_code, 200)
        self.assertEqual(refreshed.json()["count"], 5)
        self.assertIn("fallback_used", refreshed.json())

    def test_fastapi_temporary_sqlite_simulation(self) -> None:
        app.state.db_path = self.db_path
        app.state.seed_path = self.seed_path
        app.state.ttl_seconds = 900
        app.state.auto_refresh = False
        app.state.weather_fetcher = None

        client = TestClient(app)
        zones = client.get("/zones")
        self.assertEqual(zones.status_code, 200)
        body = zones.json()
        self.assertEqual(body["count"], 5)

        zone_id = body["zones"][0]["zone_id"]
        simulated = client.post(
            "/simulate",
            json={
                "zone_id": zone_id,
                "tree_pct": 40,
                "cool_roof_pct": 30,
                "shade_pct": 20,
            },
        )
        self.assertEqual(simulated.status_code, 200)
        result = simulated.json()
        self.assertIn("before_after", result)
        self.assertGreaterEqual(result["temp_drop_c"], 0.0)

    def test_compare_preserves_valid_results_and_zone_lookup(self) -> None:
        app.state.db_path = self.db_path
        app.state.seed_path = self.seed_path
        app.state.ttl_seconds = 900
        app.state.auto_refresh = False
        app.state.weather_fetcher = None

        client = TestClient(app)
        valid = client.get("/zones/kengeri-ward")
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.json()["zone_id"], "kengeri-ward")

        missing = client.get("/zones/nonexistent-zone-id")
        self.assertEqual(missing.status_code, 404)

        compared = client.post(
            "/compare",
            json={
                "zone_id": "kengeri-ward",
                "scenarios": [
                    {"tree_pct": 0, "cool_roof_pct": 0, "shade_pct": 0},
                    {"tree_pct": 40, "cool_roof_pct": 10, "shade_pct": 10},
                    {"tree_pct": 30, "cool_roof_pct": 30, "shade_pct": 25},
                ],
            },
        )
        self.assertEqual(compared.status_code, 200)
        result = compared.json()
        self.assertEqual(result["zone_id"], "kengeri-ward")
        self.assertEqual(result["count"], 3)
        self.assertEqual(len(result["scenarios"]), 3)
        self.assertIn("baseline", result)
        for scenario in result["scenarios"]:
            self.assertIn("before_after", scenario)
            self.assertGreaterEqual(scenario["simulated_hotspot_score"], 0.0)
            self.assertLessEqual(scenario["simulated_hotspot_score"], 100.0)

    def test_cors_preflight_allows_external_static_origin(self) -> None:
        client = TestClient(app)
        preflight = client.options(
            "/zones",
            headers={
                "Origin": "https://example.github.io",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(preflight.status_code, 200)
        allowed_origin = preflight.headers.get("access-control-allow-origin")
        self.assertIn(allowed_origin, ("*", "https://example.github.io"))


class FeasibilityCapTests(unittest.TestCase):
    def test_simulate_cooling_clamps_to_feasibility_caps(self) -> None:
        from backend.scoring import load_zones, simulate_cooling

        zone = load_zones()[0]
        result = simulate_cooling(zone, tree_pct=90.0, cool_roof_pct=95.0, shade_pct=80.0)

        self.assertEqual(result["requested"]["tree_pct"], 90.0)
        self.assertEqual(result["applied"]["tree_pct"], result["caps"]["max_tree_pct"])
        self.assertEqual(result["interventions"]["tree_pct"], result["caps"]["max_tree_pct"])
        self.assertTrue(result["cap_reached"]["tree_pct"])
        self.assertTrue(result["cap_reached"]["cool_roof_pct"])
        self.assertTrue(result["cap_reached"]["shade_pct"])

    def test_simulate_cooling_respects_candidate_override_caps(self) -> None:
        from backend.scoring import load_zones, simulate_cooling

        zone = load_zones()[0]
        candidate = {
            "id": "cand-park-01",
            "feasibility_caps": {
                "max_tree_pct": 20.0,
                "max_cool_roof_pct": 10.0,
                "max_shade_pct": 15.0,
            },
        }
        result = simulate_cooling(
            zone,
            tree_pct=50.0,
            cool_roof_pct=5.0,
            shade_pct=25.0,
            candidate=candidate,
        )

        self.assertEqual(result["candidate_id"], "cand-park-01")
        self.assertEqual(result["applied"]["tree_pct"], 20.0)
        self.assertEqual(result["applied"]["cool_roof_pct"], 5.0)
        self.assertEqual(result["applied"]["shade_pct"], 15.0)
        self.assertTrue(result["cap_reached"]["tree_pct"])
        self.assertFalse(result["cap_reached"]["cool_roof_pct"])
        self.assertTrue(result["cap_reached"]["shade_pct"])


class CandidateSiteApiTests(unittest.TestCase):
    def test_zone_detail_exposes_caps_and_candidate_sites(self) -> None:
        from fastapi.testclient import TestClient

        client = TestClient(app)
        zones = client.get("/zones").json()["zones"]
        zone_id = zones[0]["zone_id"]

        res = client.get(f"/zones/{zone_id}")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIn("feasibility_caps", body)
        self.assertIn("candidate_sites", body)
        self.assertEqual(len(body["candidate_sites"]), 3)

    def test_simulate_with_valid_and_invalid_candidate_id(self) -> None:
        from fastapi.testclient import TestClient

        client = TestClient(app)
        zone_id = client.get("/zones").json()["zones"][0]["zone_id"]
        site = client.get(f"/zones/{zone_id}").json()["candidate_sites"][0]

        ok = client.post(
            "/simulate",
            json={
                "zone_id": zone_id,
                "tree_pct": 80.0,
                "cool_roof_pct": 50.0,
                "shade_pct": 50.0,
                "candidate_id": site["id"],
            },
        )
        self.assertEqual(ok.status_code, 200)
        payload = ok.json()
        self.assertEqual(payload["candidate_id"], site["id"])
        self.assertEqual(payload["applied"]["tree_pct"], site["feasibility_caps"]["max_tree_pct"])

        missing = client.post(
            "/simulate",
            json={"zone_id": zone_id, "tree_pct": 10.0, "candidate_id": "nonexistent-site"},
        )
        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()


class TestCustomLinkAndGeometry(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        import backend.api as api_mod
        self.api = api_mod
        self.api._CUSTOM_ZONES.clear()
        self.api._GEOMETRY_CACHE.clear()
        self.client = TestClient(self.api.app)

    def tearDown(self):
        self.api._CUSTOM_ZONES.clear()
        self.api._GEOMETRY_CACHE.clear()

    def test_dynamic_feasibility_caps_vary_by_ward(self):
        from backend.scoring import load_zones, score_zone
        scored = [score_zone(z) for z in load_zones()]
        tree_caps = {s["feasibility_caps"]["max_tree_pct"] for s in scored}
        roof_caps = {s["feasibility_caps"]["max_cool_roof_pct"] for s in scored}
        self.assertGreater(len(tree_caps), 1)
        self.assertGreater(len(roof_caps), 1)

    def test_from_link_valid_url_and_simulate(self):
        from unittest.mock import patch
        mock_weather = (
            {
                "temperature_c": 33.0,
                "relative_humidity_pct": 50.0,
                "shortwave_radiation_wm2": 700.0,
                "wind_speed_kmh": 10.0,
            },
            "custom-live",
        )
        with patch.object(self.api, "_fetch_custom_weather", return_value=mock_weather):
            res = self.client.post(
                "/zones/from-link",
                json={
                    "url": "https://www.google.com/maps/@27.1751,78.0421,15z",
                    "name": "Taj Test Area",
                },
            )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["zone_name"], "Taj Test Area")
        self.assertIn("feasibility_caps", data)
        self.assertEqual(len(data["candidate_sites"]), 3)

        sim = self.client.post(
            "/simulate",
            json={
                "zone_id": data["zone_id"],
                "tree_pct": 20,
                "cool_roof_pct": 25,
                "shade_pct": 15,
            },
        )
        self.assertEqual(sim.status_code, 200)
        self.assertGreater(sim.json()["temp_drop_c"], 0.0)

    def test_from_link_raw_coordinates(self):
        from unittest.mock import patch
        mock_weather = (
            {
                "temperature_c": 31.0,
                "relative_humidity_pct": 55.0,
                "shortwave_radiation_wm2": 650.0,
                "wind_speed_kmh": 8.0,
            },
            "custom-fallback",
        )
        with patch.object(self.api, "_fetch_custom_weather", return_value=mock_weather):
            res = self.client.post("/zones/from-link", json={"url": "12.9716, 77.5946"})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["zone_id"].startswith("custom-"))

    def test_from_link_invalid_returns_400(self):
        res = self.client.post("/zones/from-link", json={"url": "https://example.com/not-a-map"})
        self.assertEqual(res.status_code, 400)

    def test_zone_geometry_live_and_fallback_caching(self):
        from unittest.mock import patch
        fake_live = {
            "buildings": [{"lat": 12.91, "lon": 77.48}],
            "roads": [[[12.91, 77.48], [12.911, 77.481]]],
            "open_spaces": [{"lat": 12.912, "lon": 77.482}],
        }
        with patch.object(self.api, "_fetch_overpass_geometry", return_value=fake_live):
            res = self.client.get("/zones/kengeri-ward/geometry")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["source"], "overpass-live")
        self.assertEqual(len(res.json()["buildings"]), 1)

        self.api._GEOMETRY_CACHE.clear()
        with patch.object(self.api, "_fetch_overpass_geometry", side_effect=TimeoutError("overpass timeout")):
            res_fb = self.client.get("/zones/kengeri-ward/geometry")
        self.assertEqual(res_fb.status_code, 200)
        fb = res_fb.json()
        self.assertEqual(fb["source"], "seeded-fallback")
        self.assertGreater(len(fb["buildings"]), 0)
        self.assertGreater(len(fb["roads"]), 0)
        self.assertGreater(len(fb["open_spaces"]), 0)

