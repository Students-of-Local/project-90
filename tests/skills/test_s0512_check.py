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
ans = _load("answer")

FACTS = {
    "project_area": "Harlow County",
    "project_state": "State of Marren",
    "project_country": "Republic of Veldia",
    "required_theme": "elevation",
    "min_year": 2015,
    "max_resolution_m": 10,
    "fee_limit": 200,
    "datasets": [
        {"dataset_id": "EL-101", "provider": "Marren State GIS Office", "theme": "elevation",
         "coverage_area": "State of Marren", "format": "geotiff", "data_year": 2019,
         "resolution_m": 10, "access": "open_download", "fee": 0},
        {"dataset_id": "EL-102", "provider": "Tiller County Survey", "theme": "elevation",
         "coverage_area": "Tiller County", "format": "geotiff", "data_year": 2021,
         "resolution_m": 5, "access": "request_form", "fee": 0},
        {"dataset_id": "RD-7", "provider": "Veldia Mapping Agency", "theme": "roads",
         "coverage_area": "Republic of Veldia", "format": "shapefile", "data_year": 2022,
         "resolution_m": 5, "access": "paid", "fee": 90.0},
        {"dataset_id": "EL-205", "provider": "Harlow Lidar Consortium", "theme": "elevation",
         "coverage_area": "Harlow County", "format": "geotiff", "data_year": 2020,
         "resolution_m": 1, "access": "paid", "fee": 150.0},
        {"dataset_id": "EL-300", "provider": "Veldia Survey Office", "theme": "elevation",
         "coverage_area": "Republic of Veldia", "format": "geodatabase", "data_year": 2012,
         "resolution_m": 30, "access": "open_download", "fee": 0},
    ],
}

INPUT = "Flood study for Harlow County, State of Marren, Republic of Veldia. " + " ".join(
    "%s %s" % (d["dataset_id"], d["provider"]) for d in FACTS["datasets"])


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual([r["decision"] for r in e["datasets"]],
                         ["select", "reject_area", "reject_theme", "select", "reject_year"])
        self.assertEqual(e["selected_count"], 2)
        self.assertAlmostEqual(e["total_fee"], 150.0)
        self.assertEqual(e["best_pick"], 4)

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_whole_float_count_ok(self):
        o = json.loads(self.good)
        o["selected_count"] = 2.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])

    def test_bad_outputs_fail(self):
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, self.good + " junk"))
        o = json.loads(self.good)
        del o["total_fee"]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["datasets"][0]["dataset_id"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["total_fee"] = "150.0"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["total_fee"] = 150.01
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["best_pick"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["datasets"][1]["decision"] = "select"
        o["datasets"][1]["obtain_step"] = "submit_request"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["datasets"][3]["obtain_step"] = "download"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["datasets"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["selected_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_no_selection(self):
        facts = json.loads(json.dumps(FACTS))
        facts["required_theme"] = "soils"
        exp = ans.answer(facts)
        self.assertEqual(exp["best_pick"], 0)
        self.assertEqual(exp["total_fee"], 0.0)
        case = {"input": INPUT, "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])
        self.assertTrue(check.check_grade(case, self.good))


if __name__ == "__main__":
    unittest.main()
