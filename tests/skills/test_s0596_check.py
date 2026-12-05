from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0596" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check", CHECK_PATH)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class TestS0596Check(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "Order TSR-100...",
            "expected": {
                "request_id": "TSR-10029",
                "evidence_type": "full_abstract",
                "search_period_years": 40,
                "property": {
                    "parcel_id": "APN-881-22",
                    "legal_description": "Lot 5, Block 1, Sunny Acre",
                    "county": "Travis",
                    "state": "TX",
                },
                "parties": [
                    {"party_name": "John Doe", "role": "seller"},
                    {"party_name": "Jane Smith", "role": "buyer"},
                ],
            },
        }

    def test_valid_output_passes(self):
        out_str = json.dumps(self.case["expected"])
        errors = check.check_grade(self.case, out_str)
        self.assertEqual(errors, [])

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_missing_required_field_fails(self):
        bad = dict(self.case["expected"])
        del bad["evidence_type"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(self.case["expected"])
        bad["search_period_years"] = "40"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_diff_fails(self):
        bad = dict(self.case["expected"])
        bad["request_id"] = "TSR-10028"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_property_mismatch_fails(self):
        bad = dict(self.case["expected"])
        bad["property"] = dict(bad["property"])
        bad["property"]["county"] = "Dallas"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_party_role_mismatch_fails(self):
        bad = json.loads(json.dumps(self.case["expected"]))
        bad["parties"][0]["role"] = "buyer"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
