"""Focused tests for data normalization, scoring, simulation, and API routes."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from scoring import DEFAULT_DATA_PATH, get_zone_by_id, load_zones, score_zone, simulate_cooling

try:
    from fastapi.testclient import TestClient

    import httpx  # noqa: F401
    from api import app

    API_TESTS_AVAILABLE = True
except ImportError:
    API_TESTS_AVAILABLE = False


class ScoringTests(unittest.TestCase):
    def setUp(self) -> None:
        self.zone = load_zones()[0]

    def test_loads_valid_zone_and_scores_bounded_metrics(self) -> None:
        zones = load_zones()
        self.assertGreaterEqual(len(zones), 1)
        zone = zones[0]
        for key in ("zone_id", "bbox", "baseline_weather", "urban_features"):
            self.assertIn(key, zone)

        result = score_zone(zone)
        self.assertGreaterEqual(result["hotspot_score"], 0.0)
        self.assertLessEqual(result["hotspot_score"], 100.0)
        self.assertGreaterEqual(result["uhi_uplift_c"], 0.0)
        self.assertGreaterEqual(result["current_temp_c"], result["baseline_temp_c"])
        self.assertAlmostEqual(sum(result["cause_breakdown"].values()), 100.0, delta=0.2)

    def test_normalizes_bom_wrapped_zones_and_unique_identifiers(self) -> None:
        zone_data = {
            "zones": [
                {"zone_name": "Same Name", "bbox": {"south": 1, "north": 3, "west": 4, "east": 8}},
                {"zone_name": "Same Name"},
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "zones.json"
            path.write_text("\ufeff" + json.dumps(zone_data), encoding="utf-8")
            zones = load_zones(path)
        self.assertEqual([zone["zone_id"] for zone in zones], ["same-name", "same-name-2"])
        self.assertEqual(zones[0]["center"], {"lat": 2.0, "lon": 6.0})

    def test_zone_lookup_is_case_insensitive(self) -> None:
        zone = get_zone_by_id(self.zone["zone_name"].upper())
        self.assertEqual(zone["zone_id"], self.zone["zone_id"])
        with self.assertRaisesRegex(KeyError, "Zone not found"):
            get_zone_by_id("unknown-zone")

    def test_zero_interventions_preserve_baseline_exactly(self) -> None:
        result = simulate_cooling(self.zone, 0, 0, 0)
        self.assertEqual(result["temp_drop_c"], 0.0)
        self.assertEqual(result["simulated_temp_c"], result["current_temp_c"])
        self.assertEqual(result["simulated_hotspot_score"], result["baseline_hotspot_score"])
        self.assertEqual(result["estimated_electricity_savings_pct"], 0.0)

    def test_interventions_cool_and_have_diminishing_returns(self) -> None:
        results = [
            simulate_cooling(self.zone, tree_pct=percent)
            for percent in (25.0, 50.0, 100.0)
        ]
        self.assertGreater(results[0]["temp_drop_c"], 0.0)
        self.assertLess(results[0]["simulated_temp_c"], results[0]["current_temp_c"])
        self.assertLessEqual(results[0]["simulated_hotspot_score"], results[0]["baseline_hotspot_score"])
        self.assertGreater(results[0]["estimated_electricity_savings_pct"], 0.0)

        first_gain = results[1]["temp_drop_c"] - results[0]["temp_drop_c"]
        second_gain = results[2]["temp_drop_c"] - results[1]["temp_drop_c"]
        self.assertLessEqual(second_gain, first_gain)

    def test_slider_inputs_are_clamped(self) -> None:
        clamped = simulate_cooling(self.zone, -20.0, 250.0, -5.0)
        expected = simulate_cooling(self.zone, 0.0, 100.0, 0.0)
        self.assertEqual(
            clamped["interventions"],
            {"tree_pct": 0.0, "cool_roof_pct": 100.0, "shade_pct": 0.0},
        )
        self.assertEqual(clamped["temp_drop_c"], expected["temp_drop_c"])
        self.assertGreaterEqual(clamped["temp_drop_c"], 0.0)
        self.assertLessEqual(clamped["simulated_temp_c"], clamped["current_temp_c"])

    def test_empty_counts_and_missing_weather_are_safe(self) -> None:
        minimal: dict[str, Any] = {"urban_features": {}, "baseline_weather": {}}
        result = score_zone(minimal)
        self.assertEqual(sum(result["cause_breakdown"].values()), 100.0)
        self.assertGreaterEqual(result["hotspot_score"], 0.0)

    def test_default_data_path_exists(self) -> None:
        self.assertTrue(DEFAULT_DATA_PATH.is_file())


@unittest.skipUnless(API_TESTS_AVAILABLE, "FastAPI TestClient requires FastAPI and httpx")
class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_health_and_zone_endpoints(self) -> None:
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        zones = self.client.get("/zones")
        self.assertEqual(zones.status_code, 200)
        payload = zones.json()
        self.assertGreaterEqual(payload["count"], 1)
        for key in ("zone_id", "zone_name", "hotspot_score", "cause_breakdown"):
            self.assertIn(key, payload["zones"][0])

    def test_simulation_and_unknown_zone(self) -> None:
        response = self.client.post("/simulate", json={"tree_pct": 30, "cool_roof_pct": 20})
        self.assertEqual(response.status_code, 200)
        self.assertIn("temp_drop_c", response.json())
        self.assertIn("before_after", response.json())

        query_simulation = self.client.get("/simulate", params={"shade_pct": 25})
        self.assertEqual(query_simulation.status_code, 200)

        comparison = self.client.post(
            "/compare",
            json={"scenarios": [{"tree_pct": 25}, {"cool_roof_pct": 40}]},
        )
        self.assertEqual(comparison.status_code, 200)
        self.assertEqual(len(comparison.json()["scenarios"]), 2)

        missing = self.client.get("/zones/not-a-real-zone")
        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()
