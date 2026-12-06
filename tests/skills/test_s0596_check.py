from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

check_path = Path(__file__).resolve().parents[2] / "skills" / "s0596" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check", check_path)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

answer_path = Path(__file__).resolve().parents[2] / "skills" / "s0596" / "scripts" / "answer.py"
ans_spec = importlib.util.spec_from_file_location("answer", answer_path)
ans_module = importlib.util.module_from_spec(ans_spec)
ans_spec.loader.exec_module(ans_module)


class TestS0596Check(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "order_number": "TS-2026-0814",
            "search_type": "full_search",
            "check_taxes": "yes",
            "check_judgments": "yes",
            "check_easements": "no",
            "parcel_id": "041-890-12-00",
            "street_address": "1044 Crescent Ridge Road, Lakewood, CO 80214",
            "legal_description": "Lot 12, Block 4, Meadow Vista Estates Filing No. 2, County of Jefferson, State of Colorado",
            "parties": [
                {"name": "Eleanor Vance", "role": "seller"},
                {"name": "Thomas Sterling", "role": "buyer"},
                {"name": "Apex Mutual Mortgage LLC", "role": "lender"}
            ]
        }
        self.expected = ans_module.answer(self.facts)
        self.case = {"input": "Sample input text", "expected": self.expected}

    def test_valid_output(self) -> None:
        output = json.dumps(self.expected)
        self.assertEqual(check.check_runtime(self.case["input"], output), [])
        self.assertEqual(check.check_grade(self.case, output), [])

    def test_empty_output(self) -> None:
        self.assertTrue(check.check_runtime(self.case["input"], ""))
        self.assertTrue(check.check_grade(self.case, ""))

    def test_missing_field(self) -> None:
        bad = dict(self.expected)
        del bad["order_number"]
        bad_output = json.dumps(bad)
        self.assertTrue(check.check_runtime(self.case["input"], bad_output))
        self.assertTrue(check.check_grade(self.case, bad_output))

    def test_wrong_value(self) -> None:
        bad = dict(self.expected)
        bad["order_number"] = "x"
        bad_output = json.dumps(bad)
        self.assertEqual(check.check_runtime(self.case["input"], bad_output), [])
        self.assertTrue(check.check_grade(self.case, bad_output))

    def test_wrong_evidence_type(self) -> None:
        bad = dict(self.expected)
        bad["evidence_types_required"] = ["invalid_evidence"]
        bad_output = json.dumps(bad)
        self.assertTrue(check.check_runtime(self.case["input"], bad_output))
        self.assertTrue(check.check_grade(self.case, bad_output))

    def test_wrong_nested_property(self) -> None:
        bad = json.loads(json.dumps(self.expected))
        bad["property_description"]["parcel_id"] = "999-999-99-99"
        bad_output = json.dumps(bad)
        self.assertTrue(check.check_grade(self.case, bad_output))


if __name__ == "__main__":
    unittest.main()
