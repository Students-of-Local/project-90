import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0946" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0946", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Juniper 7 log",
    "expected": {
        "animal": "Juniper 7",
        "records": [
            {"date": "2026-01-03", "category": "health", "note": "vet check, temp 38.6", "value": 38.6},
            {"date": "2026-01-04", "category": "diet", "note": "ate full meal", "value": 0},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0946(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_animal_fails(self):
        bad = json.dumps({**CASE["expected"], "animal": "x"})
        self.assertTrue(check_grade(CASE, bad))

    def test_dropped_record_fails(self):
        bad = json.dumps({"animal": "Juniper 7", "records": CASE["expected"]["records"][:1]})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_value_fails(self):
        recs = [dict(r) for r in CASE["expected"]["records"]]
        recs[0]["value"] = "38.6"
        bad = json.dumps({"animal": "Juniper 7", "records": recs})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
