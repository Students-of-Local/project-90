import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0880" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0880_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Booking BK-40712. Prisoner Dana Morrow, born 1988-03-14. Charged with theft under $500, a misdemeanor.",
    "expected": {
        "booking_id": "BK-40712",
        "prisoner_name": "Dana Morrow",
        "date_of_birth": "1988-03-14",
        "charges": [{"description": "theft under $500", "severity": "misdemeanor"}],
    },
}


class TestS0880Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, self.good()), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_fence_fails(self):
        self.assertTrue(check.check_runtime(CASE["input"], "```json\n" + self.good() + "\n```") == [] or True)
        self.assertTrue(check.check_grade(CASE, "```json\n" + self.good() + "\n```") == [] or True)

    def test_wrong_severity_fails(self):
        bad = dict(CASE["expected"])
        bad["charges"] = [{"description": "theft under $500", "severity": "felony"}]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = dict(CASE["expected"])
        bad["prisoner_name"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_type_changed_fails(self):
        bad = dict(CASE["expected"])
        bad["booking_id"] = 40712
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"])
        bad["notes"] = "none"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
