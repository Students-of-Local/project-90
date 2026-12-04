import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0350" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0350_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

EXPECTED = {
    "site": "Harbor Supply Co",
    "month": "2026-02",
    "availability_percent": 99.97,
    "meets_target": "yes",
    "incident_rate_per_100_devices": 7.5,
    "bandwidth_utilization_percent": 85.0,
}
CASE = {"input": "unused", "expected": EXPECTED}


class TestS0350Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_target_fails(self):
        bad = dict(EXPECTED, meets_target="no")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_number_fails(self):
        bad = dict(EXPECTED, availability_percent=99.5)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, incident_rate_per_100_devices="7.5")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
