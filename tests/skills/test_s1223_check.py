import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1223" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1223_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

EXPECTED = {
    "employee_name": "Maren Holloway",
    "start_date": "2026-03-14",
    "department": "Fulfillment Operations",
    "pay_method": "hourly",
    "pay_rate": 21.5,
    "pay_frequency": "biweekly",
    "filing_status": "single",
    "direct_deposit": "yes",
}
CASE = {"input": "packet", "expected": EXPECTED}


class TestS1223Check(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_fences_fail(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_wrong_name_fails(self):
        bad = dict(EXPECTED, employee_name="maren holloway")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_rate_fails(self):
        bad = dict(EXPECTED, pay_rate="21.5")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(EXPECTED, start_date="03/14/2026")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
