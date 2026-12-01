import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0012" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0012_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Kitchen knives cost 240.00 dollars, approved by the manager. Budget remaining is 1000.00 dollars.",
    "expected": {
        "category": "authorized_within_budget",
        "expenditure": "kitchen knives",
        "amount": 240.0,
        "remaining_budget": 760.0,
    },
}


class TestS0012Check(unittest.TestCase):
    def test_valid_output_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, good), [])

    def test_wrong_category_fails(self):
        bad = json.dumps({**CASE["expected"], "category": "unauthorized"})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_number_type_fails(self):
        bad = json.dumps({**CASE["expected"], "amount": "240.0"})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "note": "x"})
        self.assertTrue(mod.check_runtime(CASE["input"], bad))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
