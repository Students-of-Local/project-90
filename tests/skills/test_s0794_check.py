import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0794" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0794_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Procedure: Chest CT with contrast. Date 2026-03-14. Performed by Dr. Anika Solberg. Completed. Interpretation abnormal. No complications.",
    "expected": {
        "procedure_name": "Chest CT with contrast",
        "procedure_date": "2026-03-14",
        "radiologist": "Dr. Anika Solberg",
        "performance_status": "completed",
        "interpretation": "abnormal",
        "outcome": "no complication",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0794Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], performance_status="partial")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_radiologist_case_fails(self):
        bad = dict(CASE["expected"], radiologist="dr. anika solberg")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], notes="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
