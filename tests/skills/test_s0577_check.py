from __future__ import annotations
import importlib.util
import json
import unittest
from pathlib import Path

CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0577" / "scripts" / "check.py"
ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0577" / "scripts" / "answer.py"

spec_check = importlib.util.spec_from_file_location("check", CHECK_PATH)
check_mod = importlib.util.module_from_spec(spec_check)
spec_check.loader.exec_module(check_mod)

spec_ans = importlib.util.spec_from_file_location("answer", ANSWER_PATH)
ans_mod = importlib.util.module_from_spec(spec_ans)
spec_ans.loader.exec_module(ans_mod)


class TestS0577Check(unittest.TestCase):
    def setUp(self):
        self.facts = {
            "request_id": "REQ-2026-1001",
            "customer_name": "Cascade Civil Constructors",
            "customer_type": "contractor",
            "delivery_method": "ftp_push",
            "requested_basin": "Willamette River Basin",
            "requested_parameter_codes": ["00060", "00065"],
            "stations": [
                {
                    "station_id": "OR-WLM-01",
                    "station_name": "Willamette River at Portland",
                    "basin_name": "Willamette River Basin",
                    "station_status": "active",
                    "parameters": [
                        {
                            "parameter_code": "00060",
                            "parameter_name": "Discharge (cfs)",
                            "record_count": 730,
                        },
                        {
                            "parameter_code": "00010",
                            "parameter_name": "Water Temperature (C)",
                            "record_count": 365,
                        },
                    ],
                },
                {
                    "station_id": "OR-CLW-02",
                    "station_name": "Clackamas River near Oregon City",
                    "basin_name": "Clackamas River Basin",
                    "station_status": "active",
                    "parameters": [
                        {
                            "parameter_code": "00060",
                            "parameter_name": "Discharge (cfs)",
                            "record_count": 365,
                        }
                    ],
                },
            ],
        }
        self.expected = ans_mod.answer(self.facts)
        self.case = {
            "input": "dummy input document containing request facts",
            "facts": self.facts,
            "expected": self.expected,
        }

    def test_pass_valid_output(self):
        valid_json = json.dumps(self.expected)
        errors = check_mod.check_grade(self.case, valid_json)
        self.assertEqual(errors, [])

    def test_fail_empty_output(self):
        self.assertTrue(check_mod.check_grade(self.case, ""))

    def test_fail_missing_required_key(self):
        bad = dict(self.expected)
        del bad["matching_stations_count"]
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_fail_field_value_changed(self):
        bad = json.loads(json.dumps(self.expected))
        bad["deliverable_status"] = "no_matching_data"
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_fail_type_changed(self):
        bad = json.loads(json.dumps(self.expected))
        bad["total_records_delivered"] = str(bad["total_records_delivered"])
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_fail_first_text_field_set_to_x(self):
        bad = json.loads(json.dumps(self.expected))
        bad["request_id"] = "x"
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_fail_junk_appended(self):
        valid_json = json.dumps(self.expected) + "\nextra_junk"
        self.assertTrue(check_mod.check_grade(self.case, valid_json))


if __name__ == "__main__":
    unittest.main()
