import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1269" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1269_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "change_needed": "yes",
    "changes": [
        {"field": "deductible", "old_value": "500", "new_value": "1000", "effect": "premium_decrease"}
    ],
}
CASE = {"input": "Letter requests deductible change from 500 to 1000.", "expected": EXPECTED}


class TestS1269Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_effect_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["changes"][0]["effect"] = "premium_increase"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {"change_needed": "yes"}
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
