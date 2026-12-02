import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0512" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check_s0512", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {"need": "land cover for a river basin", "database": "Regional Land Cover Archive", "coverage": "regional", "access": "open", "resolution_m": 30}
CASE = {"input": "x", "expected": EXPECTED}


class TestS0512(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_coverage_fails(self):
        bad = dict(EXPECTED, coverage="local")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_resolution_fails(self):
        bad = dict(EXPECTED, resolution_m="30")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, extra=1)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
