import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0297" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0297_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "notice_type": "problem",
    "site": "Harbor Supply Portal",
    "feature": "Order Tracking",
    "status": "identified",
    "effective_date": "2026-04-02",
    "user_action": "retry later",
    "message": "Order status pages return errors.",
}
CASE = {"input": "incident record", "expected": EXPECTED}


class TestS0297(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, status="resolved")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_site_case_fails(self):
        bad = dict(EXPECTED, site="harbor supply portal")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
