import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1485" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1485_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "program text",
    "expected": {
        "program_name": "Harbor Freight Rail Operating Rules",
        "compliant_count": 1,
        "non_compliant_count": 0,
        "findings": [
            {"requirement_id": "R-4.2", "program_element": "qualification_guidelines", "status": "compliant"},
            {"requirement_id": "R-7.1", "program_element": "absent", "status": "not_addressed"},
        ],
    },
}

GOOD = {
    "program_name": "Harbor Freight Rail Operating Rules",
    "findings": [
        {"requirement_id": "R-4.2", "program_element": "qualification_guidelines", "status": "compliant"},
        {"requirement_id": "R-7.1", "program_element": "absent", "status": "not_addressed"},
    ],
    "compliant_count": 1,
    "non_compliant_count": 0,
}


class S1485CheckTests(unittest.TestCase):
    def test_good_output_passes(self):
        self.assertEqual(chk.check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_count_fails(self):
        bad = dict(GOOD, compliant_count=2)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(GOOD, compliant_count="1")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_bad_status_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["findings"][0]["status"] = "maybe"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
