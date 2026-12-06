from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

_checker_path = Path(__file__).resolve().parents[2] / "skills" / "s0997" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0997", _checker_path)
assert _spec and _spec.loader
_check_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_check_mod)

check_runtime = _check_mod.check_runtime
check_grade = _check_mod.check_grade

_answer_path = Path(__file__).resolve().parents[2] / "skills" / "s0997" / "scripts" / "answer.py"
_ans_spec = importlib.util.spec_from_file_location("answer_s0997", _answer_path)
assert _ans_spec and _ans_spec.loader
_ans_mod = importlib.util.module_from_spec(_ans_spec)
_ans_spec.loader.exec_module(_ans_mod)

answer = _ans_mod.answer


class TestS0997Check(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "order_id": "PO-TECH-8820",
            "customer_name": "BioHelix Analytical Corp",
            "customer_contact_email": "procure@biohelix.com",
            "dispatch_date": "2026-04-10",
            "transit_days": 4,
            "delivery_status_cue": "on_schedule",
            "shipping_carrier": "FastFreight Global",
            "tracking_reference": "FF-100293",
            "service_tier": "comprehensive_calibration",
            "service_sla_hours": 12,
            "service_duration_months": 24,
            "warranty_type": "full_system",
            "warranty_months": 36,
            "compliance_cert": "iso_17025",
            "hazmat_class": "class_9_misc_dry_ice",
            "comm_channel": "email",
        }
        self.expected = answer(self.facts)
        self.case = {
            "input": "Order PO-TECH-8820 for BioHelix Analytical Corp...",
            "expected": self.expected,
        }

    def test_valid_output(self) -> None:
        valid_str = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.case["input"], valid_str), [])
        self.assertEqual(check_grade(self.case, valid_str), [])

    def test_empty_output(self) -> None:
        self.assertTrue(check_grade(self.case, ""))

    def test_missing_field(self) -> None:
        bad = dict(self.expected)
        del bad["warranty"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_type(self) -> None:
        bad = dict(self.expected)
        bad["warranty"] = dict(bad["warranty"])
        bad["warranty"]["coverage_months"] = "36"  # string instead of int
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_changed_char(self) -> None:
        bad = dict(self.expected)
        bad["order_id"] = "PO-TECH-8821"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_date_calculation(self) -> None:
        bad = dict(self.expected)
        bad["estimated_delivery_date"] = "2026-04-15"  # should be 2026-04-14
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_extra_key(self) -> None:
        bad = dict(self.expected)
        bad["extra_field"] = "junk"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
