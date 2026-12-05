from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import unittest

CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1458" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1458_check", CHECK_PATH)
assert spec and spec.loader
check_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_module)

check_runtime = check_module.check_runtime
check_grade = check_module.check_grade

ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1458" / "scripts" / "answer.py"
spec_ans = importlib.util.spec_from_file_location("s1458_answer", ANSWER_PATH)
assert spec_ans and spec_ans.loader
answer_module = importlib.util.module_from_spec(spec_ans)
spec_ans.loader.exec_module(answer_module)

answer = answer_module.answer


class TestS1458Check(unittest.TestCase):
    def setUp(self):
        self.facts = {
            "log_id": "LOG-2026-9041",
            "driver_name": "Marcus Vance Sterling",
            "vehicle_id": "VAN-884",
            "log_date": "2026-04-12",
            "start_odometer_miles": 42100.0,
            "end_odometer_miles": 42350.5,
            "driving_hours": 7.5,
            "on_duty_not_driving_hours": 2.5,
            "max_allowed_driving_hours": 11.0,
            "max_allowed_duty_hours": 14.0,
            "vehicle_empty_weight_lbs": 8500,
            "gross_vehicle_weight_rating_lbs": 12000,
            "hazmat_placard_displayed": "yes",
            "shipping_papers_attached": "yes",
            "statement_billed_total": 330.0,
            "cargo_items": [
                {
                    "item_description": "Palletized Industrial Electronics",
                    "weight_lbs": 1200,
                    "is_hazardous": "no",
                    "freight_charge": 150.0,
                    "fuel_surcharge": 25.0,
                    "handling_fee": 10.0,
                },
                {
                    "item_description": "Lithium Storage Cells Class 9",
                    "weight_lbs": 800,
                    "is_hazardous": "yes",
                    "freight_charge": 110.0,
                    "fuel_surcharge": 15.0,
                    "handling_fee": 20.0,
                },
            ],
        }
        self.expected = answer(self.facts)
        self.case = {
            "input": self.facts,
            "expected": self.expected,
        }

    def test_valid_answer_passes(self):
        output = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.case["input"], output), [])
        self.assertEqual(check_grade(self.case, output), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(self.case["input"], ""))
        self.assertTrue(check_grade(self.case, ""))

    def test_missing_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["overall_compliance"]
        output = json.dumps(bad)
        self.assertTrue(check_runtime(self.case["input"], output))
        self.assertTrue(check_grade(self.case, output))

    def test_wrong_type_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["total_cargo_weight_lbs"] = "2000"  # string instead of int
        output = json.dumps(bad)
        self.assertTrue(check_grade(self.case, output))

    def test_altered_value_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["hours_of_service_status"] = "violation"
        output = json.dumps(bad)
        self.assertTrue(check_grade(self.case, output))

    def test_altered_number_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["total_miles_driven"] = bad["total_miles_driven"] + 5.0
        output = json.dumps(bad)
        self.assertTrue(check_grade(self.case, output))

    def test_violation_case(self):
        facts = copy.deepcopy(self.facts)
        facts["driving_hours"] = 12.0  # exceeds 11.0 limit
        facts["gross_vehicle_weight_rating_lbs"] = 9000  # 8500 + 2000 = 10500 > 9000 -> overweight
        facts["hazmat_placard_displayed"] = "no"  # hazmat present but no placard
        facts["statement_billed_total"] = 500.0  # mismatch with 330.0
        expected = answer(facts)
        case = {"input": facts, "expected": expected}
        self.assertEqual(expected["hours_of_service_status"], "violation")
        self.assertEqual(expected["vehicle_weight_status"], "overweight")
        self.assertEqual(expected["hazardous_materials_status"], "violation")
        self.assertEqual(expected["billing_accuracy_status"], "discrepancy")
        self.assertEqual(expected["overall_compliance"], "flagged")
        self.assertEqual(check_grade(case, json.dumps(expected)), [])


if __name__ == "__main__":
    unittest.main()
