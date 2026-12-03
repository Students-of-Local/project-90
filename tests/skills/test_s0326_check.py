import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0326" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0326_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {"study": "Harbor Trial HX-14", "items_completed": 36, "items_total": 40, "on_time_rate_pct": 83.3, "queries_open": 7, "quality_status": "compliant", "productivity_status": "non_compliant"}
CASE = {"input": "report", "expected": EXPECTED}


class T(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_rate_fails(self):
        bad = dict(EXPECTED, on_time_rate_pct=83.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, productivity_status="compliant")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, items_total="40")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
