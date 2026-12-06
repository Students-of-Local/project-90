from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

_checker_path = Path(__file__).resolve().parents[2] / "skills" / "s1084" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1084_check", _checker_path)
assert _spec and _spec.loader
_checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_checker)
check_runtime = _checker.check_runtime
check_grade = _checker.check_grade

_answer_path = Path(__file__).resolve().parents[2] / "skills" / "s1084" / "scripts" / "answer.py"
_ans_spec = importlib.util.spec_from_file_location("s1084_answer", _answer_path)
assert _ans_spec and _ans_spec.loader
_ans_module = importlib.util.module_from_spec(_ans_spec)
_ans_spec.loader.exec_module(_ans_module)
answer = _ans_module.answer


class TestS1084Check(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "customer_name": "Apex Logistics Corp",
            "account_number": "DDA-449102",
            "statement_date": "2026-03-01",
            "issue_category": "outstanding_unpaid",
            "statement_balance": 1200.50,
            "unpaid_or_discrepant_amount": 650.00,
            "notice_period_days": 10,
        }
        self.expected = answer(self.facts)
        self.case = {
            "input": "Customer statement record for Apex Logistics Corp...",
            "expected": self.expected,
        }

    def test_valid_output_passes(self) -> None:
        out_str = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.case["input"], out_str), [])
        self.assertEqual(check_grade(self.case, out_str), [])

    def test_missing_field_fails(self) -> None:
        bad = dict(self.expected)
        del bad["action_deadline"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_set_to_x_fails(self) -> None:
        bad = dict(self.expected)
        bad["customer_name"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_field_changed_type_fails(self) -> None:
        bad = dict(self.expected)
        bad["statement_balance"] = "1200.50"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_char_changed_fails(self) -> None:
        bad = dict(self.expected)
        bad["account_number"] = "DDA-449103"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_empty_output_fails(self) -> None:
        self.assertTrue(check_grade(self.case, ""))

    def test_discrepancy_flow(self) -> None:
        disc_facts = {
            "customer_name": "Riverdale Health Clinic",
            "account_number": "CHK-109283",
            "statement_date": "2026-06-15",
            "issue_category": "discrepancy",
            "statement_balance": 5000.00,
            "unpaid_or_discrepant_amount": 250.00,
            "notice_period_days": 30,
        }
        exp = answer(disc_facts)
        self.assertEqual(exp["correspondence_type"], "reconciliation_letter")
        self.assertEqual(exp["mailing_method"], "standard_first_class")
        self.assertEqual(exp["adjusted_balance"], 4750.00)
        self.assertEqual(exp["action_deadline"], "2026-07-15")
        case = {"input": "test", "expected": exp}
        self.assertEqual(check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
