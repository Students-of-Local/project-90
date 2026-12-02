import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1426" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1426_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


class TestS1426(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "Plant: Harbor Supply Co Station",
            "expected": {
                "plant_name": "Harbor Supply Co Station",
                "items": [
                    {"part_name": "Feed auger bearing", "status": "reorder", "reorder_qty": 4},
                    {"part_name": "Boiler gasket set", "status": "ok", "reorder_qty": 0},
                ],
                "total_reorder_qty": 4,
            },
        }
        self.good = json.dumps(self.case["expected"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])

    def test_bad_total_fails(self):
        bad = json.loads(self.good)
        bad["total_reorder_qty"] = 5
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_bad_status_fails(self):
        bad = json.loads(self.good)
        bad["items"][1]["status"] = "reorder"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(self.case["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
