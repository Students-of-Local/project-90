import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0274" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0274_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": {"records": [{"id": "A", "value": 10, "weight": 2}, {"id": "B", "value": -4, "weight": 1}], "factor": 1.5},
    "expected": {
        "organized": [
            {"id": "A", "value": 10, "weight": 2, "adjusted": 15},
            {"id": "B", "value": -4, "weight": 1, "adjusted": -6},
        ],
        "inaccuracies": ["B: negative value"],
        "weighted_total": 30,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0274Check(unittest.TestCase):
    def test_valid_passes_runtime(self):
        self.assertEqual(check_runtime(CASE["input"], GOOD), [])

    def test_valid_passes_grade(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "organized: A"))

    def test_missing_key_fails(self):
        bad = dict(CASE["expected"])
        del bad["weighted_total"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["weighted_total"] = "30"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_id_fails(self):
        bad = json.loads(GOOD)
        bad["organized"][0]["id"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad["weighted_total"] = 30.01
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_inaccuracy_fails(self):
        bad = json.loads(GOOD)
        bad["inaccuracies"] = []
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
