import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1316" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1316_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "Work order WO-1020. 2.5 labor hours at 80. Parts: AX-77 Awning arm, 2 at 35.5.",
    "expected": {
        "job_id": "WO-1020",
        "parts": [{"part_number": "AX-77", "description": "Awning arm", "quantity": 2, "line_cost": 71.0}],
        "parts_subtotal": 71.0,
        "labor_cost": 200.0,
        "total_estimate": 271.0,
        "work_steps": ["Inspect", "Order parts", "Remove component", "Test", "Reassemble", "Road test", "Close out"],
    },
}

GOOD = json.dumps(CASE["expected"])


class S1316CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_estimate=272.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_job_id_fails(self):
        bad = dict(CASE["expected"], job_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_quantity_as_string_fails(self):
        bad = json.loads(GOOD)
        bad["parts"][0]["quantity"] = "2"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
