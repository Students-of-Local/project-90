import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0297" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0297", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "On 2026-03-02 the Harbor Supply Co portal checkout page had an error; it is still ongoing.",
    "expected": {
        "notice_kind": "problem",
        "affected_area": "checkout page",
        "event_date": "2026-03-02",
        "status": "ongoing",
        "message": "Problem reported; investigating.",
    },
}


class TestS0297(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_wrong_kind_fails(self):
        bad = dict(CASE["expected"], notice_kind="update", message="Update released.")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_capitalization_fails(self):
        bad = dict(CASE["expected"], affected_area="Checkout Page")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
