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

FACTS = {
    "bar_name": "Copper Door Tavern",
    "items": [
        {"name": "Aldous Gin 750ml", "vendor": "Harbor Supply Co", "on_hand": 2, "reorder_point": 4, "par": 12, "storeroom_stock": 3, "pack_size": 6, "unit_price": 18.5},
        {"name": "Lime Juice 1L", "vendor": "Bayline Foods", "on_hand": 6, "reorder_point": 4, "par": 10, "storeroom_stock": 5, "pack_size": 12, "unit_price": 4.25},
        {"name": "Cocktail Napkins", "vendor": "Harbor Supply Co", "on_hand": 1, "reorder_point": 2, "par": 5, "storeroom_stock": 10, "pack_size": 10, "unit_price": 0.3},
        {"name": "Dry Vermouth 1L", "vendor": "Northgate Wine Merchants", "on_hand": 3, "reorder_point": 3, "par": 6, "storeroom_stock": 0, "pack_size": 12, "unit_price": 9.0},
    ],
}

INPUT = (
    "COPPER DOOR TAVERN - Weekly Stock Count (Copper Door Tavern)\n"
    "Item | Vendor | On hand | Reorder at | Par | Storeroom | Case pack | Price/unit\n"
    "Aldous Gin 750ml | Harbor Supply Co | 2 | 4 | 12 | 3 | 6 | $18.50\n"
    "Lime Juice 1L | Bayline Foods | 6 | 4 | 10 | 5 | 12 | $4.25\n"
    "Cocktail Napkins | Harbor Supply Co | 1 | 2 | 5 | 10 | 10 | $0.30\n"
    "Dry Vermouth 1L | Northgate Wine Merchants | 3 | 3 | 6 | 0 | 12 | $9.00\n"
)

EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0918(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual(EXPECTED["total_cases"], 3)
        self.assertAlmostEqual(EXPECTED["total_order_cost"], 330.0)
        self.assertEqual([l["action"] for l in EXPECTED["lines"]],
                         ["requisition_and_order", "none", "requisition", "order"])

    def test_valid_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check.check_grade(CASE, out), [])
        self.assertEqual(check.check_runtime(INPUT, out), [])

    def test_whole_float_int_passes(self):
        e = json.loads(json.dumps(EXPECTED))
        e["total_cases"] = 3.0
        e["lines"][0]["order_cases"] = 2.0
        self.assertEqual(check.check_grade(CASE, json.dumps(e)), [])

    def test_empty_and_junk(self):
        self.assertTrue(check.check_grade(CASE, ""))
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " junk"))
        self.assertTrue(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"))

    def _mut(self, fn):
        e = json.loads(json.dumps(EXPECTED))
        fn(e)
        return json.dumps(e)

    def test_dropped_field(self):
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e.pop("total_cases"))))
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e["lines"][0].pop("vendor"))))

    def test_text_changed(self):
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e.__setitem__("bar", "x"))))
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e["lines"][0].__setitem__("name", "x"))))
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e["lines"][1].__setitem__("vendor", "Bayline Food"))))

    def test_wrong_types(self):
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e.__setitem__("total_cases", "3"))))
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e["lines"][0].__setitem__("order_cases", True))))
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e["lines"][0].__setitem__("order_cost", "222.00"))))

    def test_wrong_numbers(self):
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e.__setitem__("total_order_cost", 330.01))))
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e["lines"][0].__setitem__("order_cases", 3))))
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e["lines"][2].__setitem__("requisition_units", 5))))

    def test_wrong_action_and_missing_line(self):
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e["lines"][1].__setitem__("action", "order"))))
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e["lines"].pop(1))))

    def test_extra_key(self):
        self.assertTrue(check.check_grade(CASE, self._mut(lambda e: e.__setitem__("note", "ok"))))


if __name__ == "__main__":
    unittest.main()
