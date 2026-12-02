import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0180" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0180_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "units 12000 complaints 18 ...",
    "expected": {"metrics": [
        {"metric_name": "complaint_rate", "value": 1.5, "status": "meets_target"},
        {"metric_name": "on_time_inspection_percent", "value": 92.5, "status": "below_target"},
        {"metric_name": "deviation_count", "value": 2, "status": "meets_target"},
    ]},
}


class TestS0180(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(CASE["expected"])), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["metrics"][0]["status"] = "below_target"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["metrics"][2]["value"] = 3
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_missing_metric_fails(self):
        bad = {"metrics": CASE["expected"]["metrics"][:2]}
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
