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
    "input": "Customer: Harbor Supply Co. Equipment: Trimax 26 Brushcutter.",
    "expected": {
        "customer": "Harbor Supply Co",
        "equipment": "Trimax 26 Brushcutter",
        "repairs": [{"repair": "Replaced spark plug"}, {"repair": "Cleaned carburetor jets"}],
        "total_hours": 1.75,
        "parts_used": [{"name": "Spark plug", "quantity": 1}, {"name": "Fuel filter", "quantity": 2}],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1338Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_hours_fails(self):
        bad = json.loads(GOOD)
        bad["total_hours"] = 2.5
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_quantity_as_string_fails(self):
        bad = json.loads(GOOD)
        bad["parts_used"][0]["quantity"] = "1"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_dropped_repair_fails(self):
        bad = json.loads(GOOD)
        bad["repairs"] = bad["repairs"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
