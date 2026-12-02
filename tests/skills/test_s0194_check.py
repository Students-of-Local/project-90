import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0194" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0194", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "donor Eleanor Vance, formal; gift 250.0 on 2026-02-14, scholarship; sender Marcus Holt, Development Officer.",
    "expected": {
        "salutation": "Eleanor Vance",
        "gift_summary": "scholarship gift received",
        "send_date": "2026-02-21",
        "delivery_method": "mail",
        "signature": {"name": "Marcus Holt", "title": "Development Officer"},
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0194Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_date_fails(self):
        bad = json.loads(GOOD)
        bad["send_date"] = "2026-02-22"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_delivery_fails(self):
        bad = json.loads(GOOD)
        bad["delivery_method"] = "email"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = json.loads(GOOD)
        del bad["signature"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
