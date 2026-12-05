from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest


class TestS1386Check(unittest.TestCase):
    def setUp(self):
        check_path = (
            Path(__file__).resolve().parents[2]
            / "skills"
            / "s1386"
            / "scripts"
            / "check.py"
        )
        spec = importlib.util.spec_from_file_location("check", check_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.check_runtime = module.check_runtime
        self.check_grade = module.check_grade

        answer_path = (
            Path(__file__).resolve().parents[2]
            / "skills"
            / "s1386"
            / "scripts"
            / "answer.py"
        )
        ans_spec = importlib.util.spec_from_file_location("answer", answer_path)
        self.assertIsNotNone(ans_spec)
        self.assertIsNotNone(ans_spec.loader)
        ans_module = importlib.util.module_from_spec(ans_spec)
        ans_spec.loader.exec_module(ans_module)
        self.answer_fn = ans_module.answer

    def test_valid_pass_case(self):
        facts = {
            "program_id": "O5001",
            "part_number": "TURBINE-HUB-99",
            "coord_tolerance": 0.001,
            "blocks": [
                {
                    "block_number": "N100",
                    "instruction_type": "ROUGH_CONTOUR",
                    "programmed_feed_ipm": 20.0,
                    "specified_feed_ipm": 20.0,
                    "programmed_speed_rpm": 1500,
                    "specified_speed_rpm": 1500,
                    "programmed_x": 4.500,
                    "blueprint_x": 4.500,
                    "programmed_y": 2.250,
                    "blueprint_y": 2.250,
                    "programmed_z": -0.500,
                    "blueprint_z": -0.500,
                    "programmed_tool_id": "T02",
                    "blueprint_tool_id": "T02",
                    "programmed_coolant": "FLOOD",
                    "blueprint_coolant": "FLOOD",
                    "programmed_op_code": "G01",
                    "blueprint_op_code": "G01",
                }
            ],
        }
        expected = self.answer_fn(facts)
        case = {"input": "test-case-doc", "expected": expected}
        valid_output = json.dumps(expected)

        runtime_errs = self.check_runtime(case["input"], valid_output)
        self.assertEqual(runtime_errs, [])
        grade_errs = self.check_grade(case, valid_output)
        self.assertEqual(grade_errs, [])

    def test_failures_caught(self):
        facts = {
            "program_id": "O5002",
            "part_number": "TURBINE-HUB-99",
            "coord_tolerance": 0.001,
            "blocks": [
                {
                    "block_number": "N100",
                    "instruction_type": "ROUGH_CONTOUR",
                    "programmed_feed_ipm": 25.0,
                    "specified_feed_ipm": 20.0,
                    "programmed_speed_rpm": 1500,
                    "specified_speed_rpm": 1500,
                    "programmed_x": 4.500,
                    "blueprint_x": 4.500,
                    "programmed_y": 2.250,
                    "blueprint_y": 2.250,
                    "programmed_z": -0.500,
                    "blueprint_z": -0.500,
                    "programmed_tool_id": "T02",
                    "blueprint_tool_id": "T02",
                    "programmed_coolant": "FLOOD",
                    "blueprint_coolant": "FLOOD",
                    "programmed_op_code": "G01",
                    "blueprint_op_code": "G01",
                }
            ],
        }
        expected = self.answer_fn(facts)
        case = {"input": "test-case-doc", "expected": expected}

        # Empty output
        self.assertTrue(self.check_grade(case, ""))

        # Missing field
        corrupt = dict(expected)
        del corrupt["overall_status"]
        self.assertTrue(self.check_grade(case, json.dumps(corrupt)))

        # Altered value
        corrupt2 = dict(expected)
        corrupt2["overall_status"] = "VERIFIED_PASS"
        self.assertTrue(self.check_grade(case, json.dumps(corrupt2)))

        # Wrong discrepancy count
        corrupt3 = dict(expected)
        corrupt3["discrepancy_count"] = 0
        self.assertTrue(self.check_grade(case, json.dumps(corrupt3)))

        # Changed string in sub-item
        corrupt4 = json.loads(json.dumps(expected))
        corrupt4["block_verifications"][0]["status"] = "MATCH"
        self.assertTrue(self.check_grade(case, json.dumps(corrupt4)))


if __name__ == "__main__":
    unittest.main()
