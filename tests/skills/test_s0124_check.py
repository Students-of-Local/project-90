import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0124" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0124_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

GOOD = {
    "entity": "Harbor Freight Partners",
    "method_category": "cash",
    "verdict": "non-compliant",
    "reason": "method differs from statutory requirement",
}
CASE = {"input": "Harbor Freight Partners reports on a cash basis...", "expected": GOOD}


class S0124CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_verdict_fails(self):
        bad = dict(GOOD, verdict="compliant")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_reason_fails(self):
        bad = dict(GOOD, reason="looks fine")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_entity_fails(self):
        bad = dict(GOOD, entity="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(GOOD, note="extra")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_prose_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "Sure! " + json.dumps(GOOD)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
