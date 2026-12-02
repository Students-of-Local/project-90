import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0408" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0408", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "workers Alder 40, Birch 32; machines M1 50, M2 30; delay minor",
    "expected": {
        "assignments": [
            {"worker": "Alder", "machine": "M1", "units": 40, "status": "at_risk"},
            {"worker": "Birch", "machine": "M2", "units": 30, "status": "at_risk"},
        ],
        "total_units": 70,
    },
}


class TestS0408(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(CASE["expected"])), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_units=71)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_units_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["assignments"][0]["units"] = "40"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
