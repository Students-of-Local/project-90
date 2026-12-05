import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1378" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1378_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "batch B-2041",
    "expected": {
        "batch_id": "B-2041",
        "requirements": [
            {"name": "Sodium Carbonate", "quantity": 200.0},
            {"name": "Glycerin Base", "quantity": 625.0},
        ],
        "yield_percent": 94.0,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1378Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_quantity_fails(self):
        bad = json.loads(GOOD)
        bad["requirements"][0]["quantity"] = 201.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["yield_percent"] = "94.0"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_batch_id_fails(self):
        bad = json.loads(GOOD)
        bad["batch_id"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
