import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0350" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0350", _PATH)
assert _spec and _spec.loader
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Report for March 2024. Monitored devices: 40. Devices up all period: 38. Uptime was 99.5%. Recorded incidents: 3. Overall status: degraded.",
    "expected": {
        "period": "March 2024",
        "total_devices": 40,
        "devices_up": 38,
        "uptime_percent": 99.5,
        "incident_count": 3,
        "status": "degraded",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0350Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_missing_field_fails(self):
        bad = dict(CASE["expected"])
        del bad["status"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(CASE["expected"], total_devices="40")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = dict(CASE["expected"], status="healthy")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, GOOD + " extra"))


if __name__ == "__main__":
    unittest.main()
