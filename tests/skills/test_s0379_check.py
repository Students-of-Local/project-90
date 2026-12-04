import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0379" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0379_check", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Project Harbor Annex Hall...",
    "expected": {
        "project": "Harbor Annex Hall",
        "structure_type": "steel_frame",
        "primary_material": "Corten panel",
        "color_finish": "Slate Grey",
        "equipment_count": 6,
        "estimated_cost_usd": 60900,
        "construction_weeks": 8,
    },
}


class TestS0379Check(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_wrong_cost_fails(self):
        bad = dict(CASE["expected"], estimated_cost_usd=60901)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], equipment_count="6")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        out = "```json\n" + json.dumps(CASE["expected"]) + "\n```"
        self.assertTrue(check.check_grade(CASE, out))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
