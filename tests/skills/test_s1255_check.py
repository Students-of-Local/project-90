import importlib.util
import json
import unittest
from pathlib import Path

_CHECK = Path(__file__).resolve().parents[2] / "skills" / "s1255" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1255_check", _CHECK)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


GOOD = {
    "transcription": {"speaker": "Dana Whitcombe", "text": "Please confirm the hearing for Harbor Supply Co."},
    "proofreading": [{"wrong": "hearng", "correct": "hearing"}],
    "filings": [{"form_number": "CM-22", "action": "file", "destination": "Cabinet B"}],
    "schedule": [{"client_name": "Harbor Supply Co", "date": "2026-03-14", "time": "09:30"}],
}
CASE = {"input": "x", "expected": GOOD}


class TestS1255Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_bad_date_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["schedule"][0]["date"] = "14/03/2026"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["filings"][0]["action"] = "distribute"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in GOOD.items() if k != "schedule"}
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
