import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0352" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0352_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "The OrdersDB schema change adds an index. 4 tests planned, 1 expected to fail.",
    "expected": {
        "system": "OrdersDB",
        "change_kind": "schema",
        "test_count": 4,
        "expected_failures": 1,
        "verdict_rule": "expected_failures_only",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0352Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_system_fails(self):
        bad = json.dumps({**CASE["expected"], "system": "x"})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({**CASE["expected"], "test_count": "4"})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_verdict_fails(self):
        bad = json.dumps({**CASE["expected"], "verdict_rule": "all_pass"})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
