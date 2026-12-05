import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1074" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1074_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Transfer TR-2041 dated 14 March 2026. Moved 120 case of Steel hinge (code FX-3381) at $2.50 per case from Bay North to Dock East.",
    "expected": {
        "transfer_no": "TR-2041", "date": "2026-03-14", "from_location": "Bay North",
        "to_location": "Dock East", "item_code": "FX-3381", "item_name": "Steel hinge",
        "quantity": 120, "unit_value": 2.5, "unit": "case", "transfer_total": 300.0,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1074Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], transfer_total=301.0)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_quantity_fails(self):
        bad = dict(CASE["expected"], quantity="120")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_changed_case_fails(self):
        bad = dict(CASE["expected"], from_location="bay north")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_fences_fail(self):
        self.assertTrue(check.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
