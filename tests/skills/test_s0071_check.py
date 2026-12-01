import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0071" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0071_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Items:\n- Gearbox oil change, preventive maintenance, quantity 2, unit cost 450.00\n- Blade crack repair, repair, quantity 1, unit cost 1200.50",
    "expected": {
        "items": [
            {"name": "Gearbox oil change", "category": "preventive maintenance", "line_cost": 900.00},
            {"name": "Blade crack repair", "category": "repair", "line_cost": 1200.50},
        ],
        "total_cost": 2100.50,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0071Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_not_json_fails(self):
        self.assertTrue(chk.check_grade(CASE, "Total is 2100.50"))

    def test_wrong_total_fails(self):
        bad = json.dumps({**CASE["expected"], "total_cost": 2100.51})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({**CASE["expected"], "total_cost": "2100.50"})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_category_fails(self):
        exp = CASE["expected"]
        bad = json.dumps({"items": [{**exp["items"][0], "category": "repair"}, exp["items"][1]], "total_cost": exp["total_cost"]})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_dropped_item_fails(self):
        bad = json.dumps({"items": [CASE["expected"]["items"][0]], "total_cost": 900.00})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
