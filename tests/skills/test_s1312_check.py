import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1312" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1312_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "log",
    "expected": {
        "asset_id": "BME-4471",
        "model": "Vitalix 300 Monitor",
        "records": [
            {"date": "2025-03-22", "kind": "corrective", "description": "Replaced SpO2 sensor cable", "parts_cost": 84.5}
        ],
        "total_parts_cost": 84.5,
    },
}

GOOD = {
    "asset_id": "BME-4471",
    "model": "Vitalix 300 Monitor",
    "records": [
        {"date": "2025-03-22", "kind": "corrective", "description": "Replaced SpO2 sensor cable", "parts_cost": 84.5}
    ],
    "total_parts_cost": 84.5,
}


class S1312CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_kind_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["records"][0]["kind"] = "preventive"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["total_parts_cost"] = 845
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_altered_model_case_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["model"] = "vitalix 300 monitor"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
