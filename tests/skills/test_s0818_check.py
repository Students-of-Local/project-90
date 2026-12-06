from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import unittest

_checker_path = Path(__file__).resolve().parents[2] / "skills" / "s0818" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0818_checker", _checker_path)
_checker_module = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_checker_module)
check_runtime = _checker_module.check_runtime
check_grade = _checker_module.check_grade

_answer_path = Path(__file__).resolve().parents[2] / "skills" / "s0818" / "scripts" / "answer.py"
_ans_spec = importlib.util.spec_from_file_location("s0818_answer", _answer_path)
_ans_module = importlib.util.module_from_spec(_ans_spec)
assert _ans_spec.loader is not None
_ans_spec.loader.exec_module(_ans_module)
answer = _ans_module.answer


class TestS0818Check(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "clinic_name": "Oakridge Veterinary Hospital",
            "booked_slots": ["2026-05-10T09:00:00Z"],
            "appointment_requests": [
                {
                    "appointment_id": "APT-101",
                    "patient_name": "Barnaby",
                    "requested_slot": "2026-05-10T09:00:00Z",
                },
                {
                    "appointment_id": "APT-102",
                    "patient_name": "Luna",
                    "requested_slot": "2026-05-10T10:00:00Z",
                },
            ],
            "client_invoices": [
                {
                    "invoice_id": "INV-501",
                    "client_name": "Arthur Pendelton",
                    "billed_amount": 150.00,
                    "amount_paid": 150.00,
                }
            ],
            "budget_period": "2026-Q1",
            "budget_line_items": [
                {
                    "category": "surgical_supplies",
                    "budgeted_amount": 1200.00,
                    "actual_amount": 1150.00,
                }
            ],
            "records": [
                {
                    "record_id": "REC-901",
                    "document_type": "narcotics_log",
                    "age_in_years": 4,
                    "minimum_retention_years": 3,
                }
            ],
        }
        self.expected = answer(self.facts)
        self.case = {
            "input": self.facts,
            "expected": self.expected,
        }

    def test_valid_answer_passes(self) -> None:
        out = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.facts, out), [])
        self.assertEqual(check_grade(self.case, out), [])

    def test_empty_output_fails(self) -> None:
        self.assertTrue(check_grade(self.case, ""))

    def test_missing_field_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        del bad["clinic_name"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_x_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["clinic_name"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["budget_analysis"]["net_variance"] = "-50.0"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_number_tolerance_fails(self) -> None:
        bad = copy.deepcopy(self.expected)
        bad["budget_analysis"]["net_variance"] = -50.01
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_junk_appended_fails(self) -> None:
        bad = json.dumps(self.expected) + "\nextra_junk"
        self.assertTrue(check_grade(self.case, bad))


if __name__ == "__main__":
    unittest.main()
