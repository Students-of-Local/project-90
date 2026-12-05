import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1065" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1065_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "sheet 80 chart 78",
    "expected": {
        "employee": "Dana Whitfield",
        "period_start": "2026-03-01",
        "period_end": "2026-03-14",
        "discrepancies": [
            {"source": "time_sheet", "kind": "hours_mismatch", "reported": 80, "expected": 78, "reconciled_amount": -45}
        ],
        "total_reconciled_amount": -45,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1065Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_reconciled_amount=-46)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_case_changed_fails(self):
        bad = dict(CASE["expected"], employee="dana whitfield")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total_reconciled_amount="-45")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
