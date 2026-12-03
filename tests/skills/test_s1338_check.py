import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1338" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1338_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Work order for Harbor Supply Co. Kestrel 22 Mower.",
    "expected": {
        "customer": "Harbor Supply Co",
        "equipment": "Kestrel 22 Mower",
        "repair_performed": "replaced carburetor and air filter",
        "total_labor_hours": 1.5,
        "parts_used": [
            {"part_name": "carburetor assembly", "quantity": 1, "line_total": 42.5},
            {"part_name": "air filter", "quantity": 2, "line_total": 12.5},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class S1338CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_missing_key_fails(self):
        bad = dict(CASE["expected"])
        del bad["parts_used"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_customer_fails(self):
        bad = dict(CASE["expected"], customer="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_hours_fails(self):
        bad = dict(CASE["expected"], total_labor_hours="1.5")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_wrong_line_total_fails(self):
        bad = json.loads(GOOD)
        bad["parts_used"][1]["line_total"] = 12.51
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_float_quantity_fails(self):
        bad = json.loads(GOOD)
        bad["parts_used"][0]["quantity"] = 1.0
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(GOOD)
        bad["notes"] = "extra"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
