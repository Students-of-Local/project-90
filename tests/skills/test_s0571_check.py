from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0571" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check", CHECK_PATH)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

check_runtime = check.check_runtime
check_grade = check.check_grade


class TestS0571Check(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "Client CL-100, Marcus Brody, session on 2025-03-10...",
            "expected": {
                "client_id": "CL-1049",
                "client_name": "Marcus Brody",
                "session_date": "2025-03-10",
                "service_code": "90837",
                "session_duration_minutes": 60,
                "assessment_instrument": "Beck Depression Inventory",
                "score_percent": 72.5,
                "impairment_level": "moderate",
                "risk_category": "medium",
                "progress_rating": "moderate",
                "documentation_status": "complete",
            },
        }

    def test_valid_exact_match(self):
        out_str = json.dumps(self.case["expected"])
        self.assertEqual(check_grade(self.case, out_str), [])

    def test_empty_output(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_dropped_field(self):
        bad = dict(self.case["expected"])
        del bad["client_id"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_set_to_x(self):
        bad = dict(self.case["expected"])
        bad["client_id"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_field_changed_to_another_type(self):
        bad = dict(self.case["expected"])
        bad["session_duration_minutes"] = "60"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_character_changed_in_number(self):
        bad = dict(self.case["expected"])
        bad["score_percent"] = 72.4
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_extra_garbage_field(self):
        bad = dict(self.case["expected"])
        bad["junk_field"] = "junk"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
