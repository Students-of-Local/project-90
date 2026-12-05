from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import unittest

CHECKER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1472" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1472_checker", CHECKER_PATH)
checker_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker_mod)
check_runtime = checker_mod.check_runtime
check_grade = checker_mod.check_grade


class TestS1472Checker(unittest.TestCase):
    def setUp(self) -> None:
        self.case = {
            "input": "dummy",
            "expected": {
                "report_id": "RPT-100",
                "reporting_role": "conductor",
                "train_id": "TRN-501",
                "subdivision": "Allegheny Sub",
                "events": [
                    {
                        "log_id": "L-1",
                        "event_type": "delay",
                        "location_mp": "MP 12.0",
                        "start_time": "2026-03-01T10:00:00Z",
                        "end_time": "2026-03-01T10:30:00Z",
                        "delay_minutes": 30,
                        "primary_cause": "signal_failure",
                        "fra_reportable": "no",
                    }
                ],
                "total_delay_minutes": 30,
                "incident_summary": {
                    "has_accident": "no",
                    "has_unscheduled_stop": "no",
                    "has_delay": "yes",
                    "total_fra_reportable_events": 0,
                },
            },
        }

    def test_valid_output_passes(self) -> None:
        output_str = json.dumps(self.case["expected"])
        runtime_errs = check_runtime(self.case["input"], output_str)
        self.assertEqual(runtime_errs, [])
        grade_errs = check_grade(self.case, output_str)
        self.assertEqual(grade_errs, [])

    def test_empty_output_fails(self) -> None:
        self.assertTrue(check_grade(self.case, ""))

    def test_missing_field_fails(self) -> None:
        bad = copy.deepcopy(self.case["expected"])
        del bad["total_delay_minutes"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self) -> None:
        bad = copy.deepcopy(self.case["expected"])
        bad["total_delay_minutes"] = "30"  # string instead of integer
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_changed_char_fails(self) -> None:
        bad = copy.deepcopy(self.case["expected"])
        bad["report_id"] = "RPT-101"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_x_fails(self) -> None:
        bad = copy.deepcopy(self.case["expected"])
        bad["report_id"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_junk_appended_fails(self) -> None:
        output_str = json.dumps(self.case["expected"]) + "\nextra text"
        self.assertTrue(check_grade(self.case, output_str))


if __name__ == "__main__":
    unittest.main()
