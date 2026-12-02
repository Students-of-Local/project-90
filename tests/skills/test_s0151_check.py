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
    "store": "Harbor Supply Co",
    "platform_fee_percent": 6.5,
    "orders": [
        {"order_id": "A-1001", "status": "shipped", "units": 2, "unit_price": 18.5, "discount": 0.0, "shipping_fee": 4.99},
        {"order_id": "A-1002", "status": "refunded", "units": 1, "unit_price": 42.0, "discount": 5.0, "shipping_fee": 6.5},
        {"order_id": "A-1003", "status": "cancelled", "units": 3, "unit_price": 12.0, "discount": 0.0, "shipping_fee": 5.0},
        {"order_id": "A-1004", "status": "shipped", "units": 4, "unit_price": 9.75, "discount": 3.0, "shipping_fee": 0.0},
    ],
    "expenses": [
        {"vendor": "Dockside Wholesale", "category": "cost_of_goods", "amount": 30.0},
        {"vendor": "Dockside Wholesale", "category": "cost_of_goods", "amount": 10.0},
        {"vendor": "QuickPost", "category": "shipping_postage", "amount": 8.4},
        {"vendor": "AdBeam", "category": "advertising", "amount": 12.0},
        {"vendor": "LedgerLite", "category": "software", "amount": 9.0},
        {"vendor": "BoxMart", "category": "other", "amount": 3.6},
    ],
}

INPUT = (
    "Harbor Supply Co - Monthly Sales Export\n"
    "A-1001 | Shipped | 2 | 18.50 | 0.00 | 4.99\n"
    "A-1002 | Refunded | 1 | 42.00 | 5.00 | 6.50\n"
    "A-1003 | Cancelled | 3 | 12.00 | 0.00 | 5.00\n"
    "A-1004 | Delivered | 4 | 9.75 | 3.00 | 0.00\n"
    "Dockside Wholesale | Inventory purchase | 30.00\n"
    "Marketplace fee: 6.5% of net sales\n"
)


class TestS0151(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["gross_sales"], 110.0)
        self.assertEqual(e["refunds"], 37.0)
        self.assertEqual(e["net_sales"], 73.0)
        self.assertEqual(e["shipping_revenue"], 4.99)
        self.assertEqual(e["expenses"]["platform_fees"], 4.75)
        self.assertEqual(e["total_expenses"], 77.75)
        self.assertEqual(e["net_profit"], 0.24)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_missing_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["refunds"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_store_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["store"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_store_case_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["store"] = "harbor supply co"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["net_sales"] = "73.00"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_bool_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["refunds"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_fee_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["expenses"]["platform_fees"] = 4.74
        bad["total_expenses"] = 77.74
        bad["net_profit"] = 0.25
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_digit_off_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["shipping_revenue"] = 4.98
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_cancelled_counted_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["gross_sales"] = 146.0
        bad["net_sales"] = 109.0
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["note"] = "ok"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_profit_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["net_profit"] = 5.0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_negative_profit_example(self):
        facts = {
            "store": "Juniper Lane Books",
            "platform_fee_percent": 8.0,
            "orders": [
                {"order_id": "B-77", "status": "shipped", "units": 3, "unit_price": 15.0, "discount": 0.0, "shipping_fee": 5.5},
                {"order_id": "B-78", "status": "shipped", "units": 1, "unit_price": 60.0, "discount": 10.0, "shipping_fee": 0.0},
                {"order_id": "B-79", "status": "refunded", "units": 2, "unit_price": 20.0, "discount": 0.0, "shipping_fee": 4.0},
            ],
            "expenses": [
                {"vendor": "Page Turner Distributors", "category": "cost_of_goods", "amount": 52.25},
                {"vendor": "FleetParcel", "category": "shipping_postage", "amount": 11.1},
                {"vendor": "ShoutOut", "category": "advertising", "amount": 15.0},
                {"vendor": "CartCloud", "category": "software", "amount": 14.99},
                {"vendor": "Penny Office", "category": "other", "amount": 6.4},
            ],
        }
        e = ans.answer(facts)
        self.assertEqual(e["net_profit"], -6.84)
        text = "Juniper Lane Books - orders\nPlatform fee 8 percent of net sales.\n"
        case = {"input": text, "expected": e}
        self.assertEqual(check.check_grade(case, json.dumps(e)), [])


if __name__ == "__main__":
    unittest.main()
