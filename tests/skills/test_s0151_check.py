import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0151" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "store_name": "Harbor Supply Co",
    "orders": [
        {"order_id": "A-1001", "item": "Canvas Tote", "quantity": 3, "unit_price": 12.5, "discount": 0, "status": "completed"},
        {"order_id": "A-1002", "item": "Steel Bottle", "quantity": 2, "unit_price": 18.0, "discount": 4.0, "status": "refunded"},
        {"order_id": "A-1003", "item": "Desk Lamp", "quantity": 1, "unit_price": 45.0, "discount": 0, "status": "cancelled"},
        {"order_id": "A-1004", "item": "Candle Set", "quantity": 4, "unit_price": 9.75, "discount": 2.5, "status": "completed"},
    ],
    "expenses": [
        {"description": "Wholesale restock", "category": "product_cost", "amount": 40.0},
        {"description": "Postage", "category": "shipping", "amount": 12.4},
        {"description": "Marketplace fee", "category": "platform_fees", "amount": 8.3},
        {"description": "Sponsored listing", "category": "advertising", "amount": 15.0},
        {"description": "Carrier credit", "category": "shipping", "amount": -2.4},
    ],
}
INPUT = ("Harbor Supply Co - Monthly report\nA-1001 | Canvas Tote | 3 | 12.50 | | Shipped\n"
         "A-1002 | Steel Bottle | 2 | 18.00 | 4.00 | Refunded\nA-1003 | Desk Lamp | 1 | 45.00 | | Cancelled\n"
         "A-1004 | Candle Set | 4 | 9.75 | 2.50 | Delivered\n")


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["sales"], 106.0)
        self.assertEqual(e["refunds"], 32.0)
        self.assertEqual(e["revenue"], 74.0)
        self.assertEqual(e["expenses"]["shipping"], 10.0)
        self.assertEqual(e["total_expenses"], 73.3)
        self.assertEqual(e["net_profit"], 0.7)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_dropped_field(self):
        for k in list(self.expected):
            bad = copy.deepcopy(self.expected)
            del bad[k]
            self.assertTrue(check.check_grade(self.case, json.dumps(bad)), k)

    def test_text_changed(self):
        bad = copy.deepcopy(self.expected)
        bad["store"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["store"] = "harbor Supply Co"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_changed(self):
        bad = copy.deepcopy(self.expected)
        bad["sales"] = "106.0"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["orders"][0]["line_total"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_digit_change(self):
        bad = copy.deepcopy(self.expected)
        bad["net_profit"] = 0.71
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["orders"][3]["line_total"] = 36.51
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_status_and_cancelled_counted(self):
        bad = copy.deepcopy(self.expected)
        bad["orders"][2]["status"] = "completed"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["sales"] = 151.0
        bad["revenue"] = 119.0
        bad["net_profit"] = 45.7
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_inconsistent(self):
        bad = copy.deepcopy(self.expected)
        bad["revenue"] = 80.0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_extra_key(self):
        bad = copy.deepcopy(self.expected)
        bad["note"] = "hi"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
