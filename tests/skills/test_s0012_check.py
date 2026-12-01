import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0012" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0012_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Budget: produce 500.00; payroll 2000.00. T1 produce 120.50 approved; T2 payroll 2100.00 approved.",
    "expected": {
        "transactions": [
            {"id": "T1", "category": "produce", "amount": 120.5, "authorized": True, "within_budget": True},
            {"id": "T2", "category": "payroll", "amount": 2100.0, "authorized": True, "within_budget": False},
        ],
        "budget_total": 2500.0,
        "spent_total": 2220.5,
        "all_authorized": True,
    },
}

GOOD = json.dumps(CASE["expected"])


def _mut(**kw):
    d = json.loads(GOOD)
    d.update(kw)
    return json.dumps(d)


class TestS0012(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_missing_field_fails(self):
        d = json.loads(GOOD)
        del d["spent_total"]
        self.assertTrue(chk.check_grade(CASE, json.dumps(d)))

    def test_amount_as_string_fails(self):
        d = json.loads(GOOD)
        d["transactions"][0]["amount"] = "120.5"
        self.assertTrue(chk.check_grade(CASE, json.dumps(d)))

    def test_boolean_as_string_fails(self):
        d = json.loads(GOOD)
        d["transactions"][0]["authorized"] = "true"
        self.assertTrue(chk.check_grade(CASE, json.dumps(d)))

    def test_wrong_within_budget_fails(self):
        d = json.loads(GOOD)
        d["transactions"][1]["within_budget"] = True
        self.assertTrue(chk.check_grade(CASE, json.dumps(d)))

    def test_wrong_total_fails(self):
        self.assertTrue(chk.check_grade(CASE, _mut(budget_total=2500.01)))

    def test_all_authorized_wrong_fails(self):
        self.assertTrue(chk.check_grade(CASE, _mut(all_authorized=False)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(chk.check_grade(CASE, GOOD + " extra"))


if __name__ == "__main__":
    unittest.main()
