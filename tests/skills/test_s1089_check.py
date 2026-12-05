import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1089" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1089_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Ticket TKT-40213 ...",
    "expected": {
        "ticket_id": "TKT-40213",
        "resolved": "resolved",
        "post_change_value": 99.0,
        "verification_date": "2026-03-04",
    },
}


class TestS1089Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_wrong_resolution_fails(self):
        bad = dict(CASE["expected"], resolved="not_resolved")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_ticket_case_fails(self):
        bad = dict(CASE["expected"], ticket_id="tkt-40213")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(CASE["expected"], verification_date="March 4 2026")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], post_change_value="99.0")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
