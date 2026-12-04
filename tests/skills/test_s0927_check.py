import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0927" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

INPUT = (
    "Larkfield Public Library - Custodial closet count, 2nd floor\n"
    "Manager sign-off needed for any line of $80.00 or more.\n\n"
    "Item | Type | On hand | Reorder at | Par | Pack | Case price\n"
    "Trash liners 33 gal | consumable | 40 | 60 | 200 | 100 per case | $32.50\n"
    "Microfiber mop head | equipment | 3 | 2 | 6 | each | $14.00\n"
    "Glass cleaner, 1 gal | consumable | 5 | 6 | 16 | 4 per case | $27.25\n"
    "Wet floor sign | durable | 1 | 1 | 4 | 1 | $22.00\n"
)

FACTS = {
    "building": "Larkfield Public Library",
    "approval_limit": 80,
    "items": [
        {"name": "Trash liners 33 gal", "category": "supply", "on_hand": 40, "reorder_point": 60, "par_level": 200, "pack_size": 100, "case_price": 32.5},
        {"name": "Microfiber mop head", "category": "equipment", "on_hand": 3, "reorder_point": 2, "par_level": 6, "pack_size": 1, "case_price": 14},
        {"name": "Glass cleaner, 1 gal", "category": "supply", "on_hand": 5, "reorder_point": 6, "par_level": 16, "pack_size": 4, "case_price": 27.25},
        {"name": "Wet floor sign", "category": "equipment", "on_hand": 1, "reorder_point": 1, "par_level": 4, "pack_size": 1, "case_price": 22},
    ],
}

EXPECTED = answer_mod.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class S0927Test(unittest.TestCase):
    def test_answer_values(self):
        self.assertEqual(EXPECTED["order_lines"], 3)
        self.assertAlmostEqual(EXPECTED["total_cost"], 212.75)
        self.assertEqual([l["cases"] for l in EXPECTED["lines"]], [2, 0, 3, 3])
        self.assertEqual([l["approval"] for l in EXPECTED["lines"]], ["none", "none", "manager", "none"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " done"))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["total_cost"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_building_x_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["building"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_cases_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["lines"][0]["cases"] = 1
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_type_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["lines"][2]["cases"] = "3"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_cost_one_digit_off_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["lines"][2]["line_cost"] = 81.74
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_missing_approval_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["lines"][2]["approval"] = "none"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_equal_to_reorder_point_orders(self):
        self.assertEqual(EXPECTED["lines"][3]["action"], "order")


if __name__ == "__main__":
    unittest.main()
