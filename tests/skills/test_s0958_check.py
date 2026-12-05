import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0958" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0958_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "store": "Maple Court Outfitters",
    "entries": [
        {"doc_no": "PO-2210", "kind": "purchase", "party": "Harbor Supply Co", "item": "Canvas tote", "quantity": 24, "unit_price": 12.5},
        {"doc_no": "S-8841", "kind": "sale", "party": "Walk-in customer", "item": "Canvas tote", "quantity": 2, "unit_price": 29.99},
        {"doc_no": "RQ-0317", "kind": "requisition", "party": "Window Display", "item": "Canvas tote", "quantity": 3, "unit_price": 12.5},
        {"doc_no": "PO-2211", "kind": "purchase", "party": "Delta Textile Ltd", "item": "Wool scarf", "quantity": 1200, "unit_price": 4.75},
    ],
}

INPUT = (
    "Store: Maple Court Outfitters\n"
    "Daily stock log\n"
    "PO-2210 | purchase received from Harbor Supply Co | Canvas tote | 24 x $12.50\n"
    "S-8841 | sale at register to Walk-in customer | Canvas tote | 2 x $29.99\n"
    "RQ-0317 | stock requisition for Window Display | Canvas tote | 3 x $12.50\n"
    "PO-2211 | vendor delivery from Delta Textile Ltd | Wool scarf | 1,200 x $4.75\n"
)


class S0958Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["purchases_total"], 6000.0)
        self.assertEqual(e["sales_total"], 59.98)
        self.assertEqual(e["requisitions_total"], 37.5)
        self.assertEqual(e["net_units"], 1219)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_whole_float_net_units_passes(self):
        o = copy.deepcopy(self.expected)
        o["net_units"] = 1219.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_dropped_field_fails(self):
        for k in list(self.expected):
            o = copy.deepcopy(self.expected)
            del o[k]
            self.assertTrue(check.check_grade(self.case, json.dumps(o)), k)

    def test_store_x_fails(self):
        o = copy.deepcopy(self.expected)
        o["store"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_types_fail(self):
        for k, v in (("net_units", "1219"), ("sales_total", "59.98"), ("entries", "none"), ("store", 5), ("net_units", True)):
            o = copy.deepcopy(self.expected)
            o[k] = v
            self.assertTrue(check.check_grade(self.case, json.dumps(o)), k)

    def test_fractional_net_units_fails(self):
        o = copy.deepcopy(self.expected)
        o["net_units"] = 1219.4
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_kind_fails(self):
        o = copy.deepcopy(self.expected)
        o["entries"][2]["kind"] = "sale"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        self.assertTrue(check.check_runtime(INPUT, json.dumps(o)))

    def test_small_amount_change_fails(self):
        o = copy.deepcopy(self.expected)
        o["entries"][1]["amount"] = 59.97
        o["sales_total"] = 59.97
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_total_not_matching_entries_fails_runtime(self):
        o = copy.deepcopy(self.expected)
        o["purchases_total"] = 300.0
        fixes = check.check_runtime(INPUT, json.dumps(o))
        self.assertTrue(fixes)
        self.assertFalse(any("6000" in f for f in fixes))

    def test_doc_no_case_change_fails(self):
        o = copy.deepcopy(self.expected)
        o["entries"][0]["doc_no"] = "po-2210"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_extra_key_fails(self):
        o = copy.deepcopy(self.expected)
        o["entries"][0]["item"] = "Canvas tote"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_missing_entry_fails(self):
        o = copy.deepcopy(self.expected)
        o["entries"] = o["entries"][:-1]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_empty_kind_totals_zero(self):
        facts = {"store": "Birch Lane Home Goods", "entries": [
            {"doc_no": "S-0042", "kind": "sale", "party": "Walk-in customer", "item": "Ceramic lamp", "quantity": 1, "unit_price": 1249.99}]}
        e = ans.answer(facts)
        self.assertEqual(e["purchases_total"], 0.0)
        self.assertEqual(e["net_units"], -1)
        inp = "Store: Birch Lane Home Goods\nS-0042 | sold to Walk-in customer | Ceramic lamp | 1 x $1,249.99\n"
        self.assertEqual(check.check_grade({"input": inp, "expected": e}, json.dumps(e)), [])


if __name__ == "__main__":
    unittest.main()
