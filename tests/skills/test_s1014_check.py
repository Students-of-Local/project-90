import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1014" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1014_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Harbor Supply Co: bought 120 units, realized profit 340.5 dollars.",
    "expected": {"positions": [{"instrument": "Harbor Supply Co", "side": "long", "quantity": 120, "realized_result": 340.5}]},
}


class TestS1014(unittest.TestCase):
    def test_valid_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, good), [])

    def test_wrong_side_fails(self):
        bad = json.dumps({"positions": [{"instrument": "Harbor Supply Co", "side": "short", "quantity": 120, "realized_result": 340.5}]})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_string_quantity_fails(self):
        bad = json.dumps({"positions": [{"instrument": "Harbor Supply Co", "side": "long", "quantity": "120", "realized_result": 340.5}]})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
