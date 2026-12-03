import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1139" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1139_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Log: Harbor Notes Quarterly master transmitted to Quillon Press Co on 2026-03-14. Receipt confirmed.",
    "expected": {
        "master_title": "Harbor Notes Quarterly",
        "printer_name": "Quillon Press Co",
        "method": "electronic transmission",
        "date_sent": "2026-03-14",
        "confirmed": "yes",
    },
}


class TestS1139Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_wrong_method_fails(self):
        bad = dict(CASE["expected"], method="mail")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_title_fails(self):
        bad = dict(CASE["expected"], master_title="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_date_format_fails(self):
        bad = dict(CASE["expected"], date_sent="03/14/2026")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_non_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
