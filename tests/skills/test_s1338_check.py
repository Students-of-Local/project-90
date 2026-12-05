import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1338" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1338_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "WO-4417 | Ridgeline 21in Mower | Replaced carburetor and fuel line | Labor 90 min | Parts: CB-7733 x1, FL-2201 x2",
    "expected": {"records": [{
        "work_order": "WO-4417",
        "equipment": "Ridgeline 21in Mower",
        "repair": "Replaced carburetor and fuel line",
        "labor_hours": 1.5,
        "parts": [{"part_number": "CB-7733", "quantity": 1}, {"part_number": "FL-2201", "quantity": 2}],
    }]},
}

GOOD = json.dumps(CASE["expected"])


class TestS1338Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_hours_fails(self):
        bad = json.dumps({"records": [dict(CASE["expected"]["records"][0], labor_hours=2)]})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_quantity_fails(self):
        rec = json.loads(GOOD)
        rec["records"][0]["parts"][0]["quantity"] = "1"
        self.assertTrue(check_grade(CASE, json.dumps(rec)))

    def test_missing_part_fails(self):
        rec = json.loads(GOOD)
        rec["records"][0]["parts"].pop()
        self.assertTrue(check_grade(CASE, json.dumps(rec)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
