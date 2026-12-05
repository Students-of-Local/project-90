import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0565" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0565_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Sample ID: SMP-20417\nCollected: 04 March 2026\nAnalyte: Glucose\nResult: 112 mg/L\nReference max: 140",
    "expected": {
        "sample_id": "SMP-20417",
        "collection_date": "2026-03-04",
        "analyte": "Glucose",
        "value": 112,
        "unit": "mg/L",
        "status": "entered",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0565Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], status="flagged")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_value_fails(self):
        bad = dict(CASE["expected"], value="112")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_extra_prose_fails(self):
        self.assertTrue(chk.check_grade(CASE, GOOD + " done"))


if __name__ == "__main__":
    unittest.main()
