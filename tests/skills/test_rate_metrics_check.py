from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

# Load check.py via importlib
CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "rate-metrics" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("rate_metrics_check", CHECK_PATH)
check_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_mod)
check_runtime = check_mod.check_runtime
check_grade = check_mod.check_grade

# Load answer.py via importlib
ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "rate-metrics" / "scripts" / "answer.py"
aspec = importlib.util.spec_from_file_location("rate_metrics_answer", ANSWER_PATH)
answer_mod = importlib.util.module_from_spec(aspec)
aspec.loader.exec_module(answer_mod)
answer = answer_mod.answer


class TestRateMetricsCheck(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "metric_id": "M-001",
            "metric_type": "on_time_delivery_rate",
            "numerator": 98,
            "denominator": 100,
        }
        self.expected = answer(self.facts)
        self.case = {
            "input": "Compute on-time delivery rate for M-001 with 98 on-time out of 100 shipments.",
            "facts": self.facts,
            "expected": self.expected,
        }

    def test_valid_answer_passes(self) -> None:
        output = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.case["input"], output), [])
        self.assertEqual(check_grade(self.case, output), [])

    def test_empty_output_fails(self) -> None:
        self.assertTrue(check_runtime(self.case["input"], ""))
        self.assertTrue(check_grade(self.case, ""))

    def test_malformed_json_fails(self) -> None:
        self.assertTrue(check_runtime(self.case["input"], "{invalid-json"))
        self.assertTrue(check_grade(self.case, "{invalid-json"))

    def test_missing_field_fails(self) -> None:
        bad = dict(self.expected)
        del bad["metric_value"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_extra_field_fails(self) -> None:
        bad = dict(self.expected)
        bad["extra_note"] = "unexpected"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_field_set_to_x_fails(self) -> None:
        bad = dict(self.expected)
        bad["metric_id"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self) -> None:
        bad = dict(self.expected)
        bad["metric_value"] = "98.0"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_bool_type_fails(self) -> None:
        bad = dict(self.expected)
        bad["metric_value"] = True
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_character_or_small_change_fails(self) -> None:
        bad = dict(self.expected)
        bad["metric_value"] = self.expected["metric_value"] + 0.01
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_junk_appended_fails(self) -> None:
        junk = json.dumps(self.expected) + "\nextra junk"
        self.assertTrue(check_grade(self.case, junk))

    def test_all_metric_types_via_answer(self) -> None:
        test_cases = [
            ("order_fulfillment_rate", 190, 200, 95.0, "percent"),
            ("inventory_turns", 1000000, 250000, 4.0, "turns"),
            ("defect_percentage", 5, 200, 2.5, "percent"),
            ("average_defects_per_unit", 30, 100, 0.3, "defects_per_unit"),
        ]
        for m_type, num, den, exp_val, unit in test_cases:
            f = {
                "metric_id": "T-TEST",
                "metric_type": m_type,
                "numerator": num,
                "denominator": den,
            }
            ans = answer(f)
            self.assertEqual(ans["metric_value"], exp_val)
            self.assertEqual(ans["unit"], unit)
            c = {"input": "test", "expected": ans}
            self.assertEqual(check_grade(c, json.dumps(ans)), [])


if __name__ == "__main__":
    unittest.main()
