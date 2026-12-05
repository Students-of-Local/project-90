import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1426" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1426_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "ledger",
    "expected": {"parts": [
        {"part_number": "BP-2290", "description": "Feed auger bearing", "status": "below_reorder", "order_quantity": 9, "on_hand_value": 253.5},
        {"part_number": "BP-1107", "description": "Grate drive belt", "status": "at_or_above_reorder", "order_quantity": 0, "on_hand_value": 281.25},
    ]},
}

GOOD = json.dumps(CASE["expected"])


class S1426CheckTests(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["parts"][1]["status"] = "below_reorder"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_order_quantity_fails(self):
        bad = json.loads(GOOD)
        bad["parts"][0]["order_quantity"] = 8
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_float_order_quantity_fails(self):
        bad = json.loads(GOOD)
        bad["parts"][0]["order_quantity"] = 9.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_description_fails(self):
        bad = json.loads(GOOD)
        bad["parts"][0]["description"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_missing_part_fails(self):
        bad = {"parts": [CASE["expected"]["parts"][0]]}
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
