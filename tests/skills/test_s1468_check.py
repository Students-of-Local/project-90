import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1468" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1468_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade


CASE = {
    "input": "ignored",
    "expected": {
        "driver": "Marisol Quintero",
        "vehicle_unit": "Unit TR-44",
        "duty_log": [
            {"date": "2026-03-02", "driving_hours": 10.33, "on_duty_not_driving_hours": 1.42,
             "off_duty_hours": 12.25, "limit_status": "within_limits"}
        ],
        "service_status": {"status": "repair_pending", "last_service_date": "2026-02-27", "open_defects": 1},
    },
}


def _good():
    return json.dumps(CASE["expected"])


class TestS1468Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_limit_status_fails(self):
        bad = json.loads(_good())
        bad["duty_log"][0]["limit_status"] = "at_limit"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_defect_count_fails(self):
        bad = json.loads(_good())
        bad["service_status"]["open_defects"] = "1"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_driver_fails(self):
        bad = json.loads(_good())
        bad["driver"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
