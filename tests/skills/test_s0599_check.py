import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0599" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0599_check", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Source: Harlow Code Annotated, 2019 edition.",
    "expected": {
        "source": {"source_title": "Harlow Code Annotated", "edition_year": 2019},
        "summaries": [
            {"citation": "Sec. 4.12", "kind": "statute", "jurisdiction": "State of Varen",
             "effective_year": 2008, "penalty_amount": 25000, "notice_days": 30, "applies": "yes"}
        ],
    },
}


def _good():
    return json.dumps(CASE["expected"])


class TestS0599(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, _good()), [])

    def test_bad_kind_fails(self):
        bad = json.loads(_good())
        bad["summaries"][0]["kind"] = "opinion"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_penalty_as_string_fails(self):
        bad = json.loads(_good())
        bad["summaries"][0]["penalty_amount"] = "25000"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_citation_fails(self):
        bad = json.loads(_good())
        bad["summaries"][0]["citation"] = "Sec. 4.13"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_applies_bool_fails(self):
        bad = json.loads(_good())
        bad["summaries"][0]["applies"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
