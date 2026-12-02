import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0898" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0898_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Case 24-0417 submitted to the Harbor Crime Lab on 2026-03-14: EV-1001 blood-stained towel; EV-1002 spent 9mm casing.",
    "expected": {
        "case_number": "24-0417",
        "recipient_type": "crime_lab",
        "submission_date": "2026-03-14",
        "item_count": 2,
        "items": [
            {"evidence_id": "EV-1001", "description": "blood-stained towel"},
            {"evidence_id": "EV-1002", "description": "spent 9mm casing"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0898Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_wrong_count_fails(self):
        bad = dict(CASE["expected"], item_count=3)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_recipient_fails(self):
        bad = dict(CASE["expected"], recipient_type="court_official")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_dropped_item_fails(self):
        bad = dict(CASE["expected"], items=CASE["expected"]["items"][:1])
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fence_wrapped_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
