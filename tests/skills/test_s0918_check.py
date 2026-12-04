import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0918" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "Riverside Tap House - Weekly Bar Order Sheet\n"
    "Item | Source | On hand | On order | Par | Pack | Case price\n"
    "Harbor Gold Rum 750ml | Vendor | 4 | 0 | 14 | 6 | $132.00\n"
    "Lime Juice 1L | Storeroom | 2 | 3 | 12 | 1 | $4.50\n"
    "Cocktail Napkins | Vendor | 20 | 0 | 15 | 10 | $18.75\n"
    "Old Pier Gin 1L | Discontinued | 1 | 0 | 6 | 12 | $150.00\n"
)
FACTS = {"lines": [
    {"item": "Harbor Gold Rum 750ml", "source": "vendor", "on_hand": 4, "on_order": 0, "par": 14, "pack_size": 6, "case_price": 132.0},
    {"item": "Lime Juice 1L", "source": "storeroom", "on_hand": 2, "on_order": 3, "par": 12, "pack_size": 1, "case_price": 4.5},
    {"item": "Cocktail Napkins", "source": "vendor", "on_hand": 20, "on_order": 0, "par": 15, "pack_size": 10, "case_price": 18.75},
    {"item": "Old Pier Gin 1L", "source": "discontinued", "on_hand": 1, "on_order": 0, "par": 6, "pack_size": 12, "case_price": 150.0},
]}


class TestS0918(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_expected_values(self):
        e = self.expected
        self.assertEqual([l["cases"] for l in e["lines"]], [2, 7, 0, 0])
        self.assertEqual([l["decision"] for l in e["lines"]], ["order", "requisition", "no_order", "discontinued"])
        self.assertAlmostEqual(e["total_cost"], 295.5)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        fenced = "```json\n" + json.dumps(self.expected) + "\n```"
        self.assertEqual(check.check_grade(self.case, fenced), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.expected)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " junk"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["total_cost"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        del bad["lines"][0]["cases"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][0]["item"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][0]["cases"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["lines"][0]["cases"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_rounded_down_cases_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][0]["cases"] = 1
        bad["lines"][0]["line_cost"] = 132.0
        bad["total_cost"] = 163.5
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][1]["decision"] = "order"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_small_number_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][1]["line_cost"] = 31.51
        bad["total_cost"] = 295.51
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_total_fails_runtime(self):
        bad = copy.deepcopy(self.expected)
        bad["total_cost"] = 300.0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_item_not_in_input_fails_runtime(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][0]["item"] = "harbor gold rum 750ml"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_missing_line_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"] = bad["lines"][:-1]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
