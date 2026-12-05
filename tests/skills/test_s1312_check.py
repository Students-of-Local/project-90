import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1312" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1312_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {
    "device_id": "MED-0817",
    "maintenance_count": 1,
    "repair_count": 1,
    "update_count": 1,
    "total_repair_cost": 1412.5,
    "latest_service_date": "2025-04-18",
    "open_updates": ["Firmware 4.2 safety recall"],
}
CASE = {"input": "log", "expected": EXPECTED}


class S1312CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_cost_fails(self):
        bad = dict(EXPECTED, total_repair_cost=1412.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_device_fails(self):
        bad = dict(EXPECTED, device_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(EXPECTED, repair_count="1")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
