import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0512" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade

FACTS = {
    "project_region": "Marlow County",
    "min_year": 2018,
    "budget_usd": 2500,
    "datasets": [
        {"name": "Marlow County Parcels", "publisher": "County Assessor", "format": "shapefile", "coverage": "inside_area", "year": 2022, "access": "open_download", "price_usd": 0},
        {"name": "Coastal Elevation Lidar", "publisher": "State Geospatial Office", "format": "geotiff", "coverage": "inside_area", "year": 2021, "access": "paid", "price_usd": 4800},
        {"name": "Historic Floodplain Atlas", "publisher": "Archive Unit", "format": "pdf_map", "coverage": "inside_area", "year": 2020, "access": "open_download", "price_usd": 0},
        {"name": "Regional Soils Survey", "publisher": "Soil Survey Unit", "format": "geodatabase", "coverage": "outside_area", "year": 2023, "access": "open_download", "price_usd": 0},
        {"name": "Wetland Inventory", "publisher": "Fish Bureau", "format": "csv_points", "coverage": "inside_area", "year": 2015, "access": "on_request", "price_usd": 0},
        {"name": "Utility Corridors", "publisher": "Water Board", "format": "shapefile", "coverage": "inside_area", "year": 2022, "access": "restricted", "price_usd": 0},
        {"name": "Tide Gauge Records", "publisher": "Harbor Authority", "format": "csv_points", "coverage": "inside_area", "year": 2019, "access": "on_request", "price_usd": 0},
        {"name": "Marlow Orthophoto", "publisher": "Regional Mapping Co", "format": "geotiff", "coverage": "inside_area", "year": 2018, "access": "paid", "price_usd": 2500},
    ],
}

INPUT_TEXT = "Catalog: " + " | ".join(d["name"] for d in FACTS["datasets"])
EXPECTED = answer_mod.answer(FACTS)
CASE = {"input": INPUT_TEXT, "expected": EXPECTED}


class S0512Check(unittest.TestCase):
    def test_expected_decisions(self):
        got = [r["decision"] for r in EXPECTED["results"]]
        self.assertEqual(got, [
            "download_now", "skip_over_budget", "skip_not_database", "skip_no_coverage",
            "skip_outdated", "skip_restricted", "request_access", "purchase",
        ])

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " junk"))

    def test_wrong_decision_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][7]["decision"] = "skip_over_budget"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][0]["name"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["results"][0]["decision"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][0]["decision"] = 1
        self.assertTrue(check_grade(CASE, json.dumps(bad)))
        self.assertTrue(check_grade(CASE, json.dumps({"results": "x"})))

    def test_missing_entry_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"].pop()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_reordered_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"].reverse()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
