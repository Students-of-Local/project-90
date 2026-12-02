import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0577" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0577_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

GOOD = {
    "station_id": "HX-114", "parameter": "stage", "period_start": "2026-02-01",
    "period_end": "2026-02-03", "unit": "ft", "record_count": 3,
    "mean_value": 4.27, "recipient_category": "contractor",
}
CASE = {"input": "irrelevant", "expected": GOOD}


class TestS0577(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_missing_key_fails(self):
        bad = dict(GOOD)
        del bad["unit"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_text_fails(self):
        bad = dict(GOOD, station_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(GOOD, record_count="3")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_mean_fails(self):
        bad = dict(GOOD, mean_value=4.5)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(None, "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
