from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest


def load_module(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestS0338Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(__file__).resolve().parents[2] / "skills" / "s0338" / "scripts"
        cls.check_mod = load_module("check_s0338", base / "check.py")
        cls.answer_mod = load_module("answer_s0338", base / "answer.py")

    def test_answer_and_valid_grade(self):
        facts = {
            "project_name": "WAN Backbone Upgrade 2026",
            "planned_value": 60000.0,
            "earned_value": 65000.0,
            "actual_cost": 50000.0,
            "budget_at_completion": 120000.0,
        }
        expected = self.answer_mod.answer(facts)
        case = {"input": facts, "expected": expected}
        output_str = json.dumps(expected)

        self.assertEqual(self.check_mod.check_runtime(case["input"], output_str), [])
        self.assertEqual(self.check_mod.check_grade(case, output_str), [])

    def test_failing_cases(self):
        facts = {
            "project_name": "WAN Backbone Upgrade 2026",
            "planned_value": 60000.0,
            "earned_value": 65000.0,
            "actual_cost": 50000.0,
            "budget_at_completion": 120000.0,
        }
        expected = self.answer_mod.answer(facts)
        case = {"input": facts, "expected": expected}

        # 1. Empty output
        self.assertTrue(self.check_mod.check_grade(case, ""))

        # 2. Dropped required field
        bad1 = dict(expected)
        del bad1["cost_variance"]
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad1)))

        # 3. First text field set to 'x'
        bad2 = dict(expected)
        bad2["project_name"] = "x"
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad2)))

        # 4. Field changed to another type (string instead of float)
        bad3 = dict(expected)
        bad3["cost_performance_index"] = "1.3"
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad3)))

        # 5. One character change in number (e.g., 92307.69 -> 92307.61)
        bad4 = dict(expected)
        bad4["estimate_at_completion"] = 92307.61
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad4)))

        # 6. Extraneous field appended
        bad5 = dict(expected)
        bad5["extra_field"] = 123
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad5)))

        # 7. Invalid enum value
        bad6 = dict(expected)
        bad6["cost_status"] = "not_a_status"
        self.assertTrue(self.check_mod.check_grade(case, json.dumps(bad6)))


if __name__ == "__main__":
    unittest.main()
