import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0565" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0565_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

GOOD = {
    "sample_id": "LAB-20417",
    "collection_date": "2026-02-03",
    "analyte": "Glucose",
    "result_value": 1250,
    "unit": "mg/L",
    "status": "final",
}

CASE = {"input": "Sample LAB-20417 drawn 3 Feb 2026. Glucose 1,250 mg/L, released.", "expected": GOOD}


class TestS0565(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_value_fails(self):
        bad = dict(GOOD, result_value=125)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(GOOD, status="preliminary")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(GOOD, result_value="1250")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_fences_fail(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + json.dumps(GOOD) + "\n```"))


if __name__ == "__main__":
    unittest.main()
