import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0512" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0512_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Study area 4200 km2. Candidate: Riverbend Terrain Grid, coverage 5000 km2, resolution 30 m, direct download.",
    "expected": {
        "selected_database": "Riverbend Terrain Grid",
        "access_method": "direct_download",
        "coverage_km2": 5000,
        "resolution_m": 30.0,
    },
}
GOOD = json.dumps(CASE["expected"])


class TestS0512Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_database_fails(self):
        bad = json.dumps({**CASE["expected"], "selected_database": "x"})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({**CASE["expected"], "coverage_km2": "5000"})
        self.assertTrue(check_grade(CASE, bad))

    def test_bad_access_fails(self):
        bad = json.dumps({**CASE["expected"], "access_method": "email"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, GOOD + " extra"))


if __name__ == "__main__":
    unittest.main()
