import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1316" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1316_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Vehicle: Harbor Vista 27F ...",
    "expected": {
        "vehicle": "Harbor Vista 27F",
        "parts_total": 117.61,
        "work_steps": ["Drain coolant", "Replace water pump", "Refill and bleed system"],
        "parts_needed": [
            {"part_number": "WP-220-C", "part_name": "Water pump assembly", "quantity": 1, "line_total": 84.5, "status": "in_stock"},
            {"part_number": "GK-17", "part_name": "Gasket kit", "quantity": 2, "line_total": 24.5, "status": "order_required"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1316(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], parts_total=109.0)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["parts_needed"][1]["status"] = "in_stock"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_reordered_steps_fail(self):
        bad = json.loads(GOOD)
        bad["work_steps"] = list(reversed(bad["work_steps"]))
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
