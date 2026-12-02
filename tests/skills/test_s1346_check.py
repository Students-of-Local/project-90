import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1346" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1346_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "site_id": "TX-4471",
    "latitude": 32.7851,
    "longitude": -96.8041,
    "status": "active",
    "work_location": "Harbor Supply Co",
    "distance_km": 1.2,
}
CASE = {"input": "x", "expected": EXPECTED}


class TestS1346Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_site_fails(self):
        bad = dict(EXPECTED, site_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, distance_km="1.2")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_status_fails(self):
        bad = dict(EXPECTED, status="Active")
        self.assertTrue(check_runtime(None, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(None, "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
