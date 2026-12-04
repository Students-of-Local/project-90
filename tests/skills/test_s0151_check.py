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
answer_mod = _load("answer")

INPUT = (
    "Harbor Supply Co - March 2025 ledger\n"
    "HS-1001 | 2 x 15.00 | shipped\nHS-1002 | 1 x 40.00 | refunded\n"
    "HS-1003 | 3 x 10.00 | cancelled\nHS-1004 | 4 x 7.25 | shipped\n"
    "Wholesale restock | 38.50 | cost of goods\nPostage labels | 12.00 | shipping\n"
    "Facebook ads | 20.00 | advertising\nShop platform subscription | 29.00 | software\n"
    "Packing tape | 6.50 | other\nCard processing fee rate: 3%\n"
)

FACTS = {
    "store_name": "Harbor Supply Co",
    "period": "March 2025",
    "processing_fee_rate_percent": 3,
    "orders": [
        {"order_id": "HS-1001", "quantity": 2, "unit_price": 15.0, "status": "shipped"},
        {"order_id": "HS-1002", "quantity": 1, "unit_price": 40.0, "status": "refunded"},
        {"order_id": "HS-1003", "quantity": 3, "unit_price": 10.0, "status": "cancelled"},
        {"order_id": "HS-1004", "quantity": 4, "unit_price": 7.25, "status": "shipped"},
    ],
    "expenses": [
        {"description": "Wholesale restock", "amount": 38.5, "category": "cost_of_goods"},
        {"description": "Postage labels", "amount": 12.0, "category": "shipping"},
        {"description": "Facebook ads", "amount": 20.0, "category": "advertising"},
        {"description": "Shop platform subscription", "amount": 29.0, "category": "software"},
        {"description": "Packing tape", "amount": 6.5, "category": "other"},
    ],
}


class S0151Test(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["gross_sales"], 99.0)
        self.assertEqual(e["refunds"], 40.0)
        self.assertEqual(e["net_revenue"], 59.0)
        self.assertEqual(e["expenses"]["processing_fees"], 2.97)
        self.assertEqual(e["expenses"]["total"], 108.97)
        self.assertEqual(e["net_profit"], -49.97)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " extra"))

    def test_dropped_field_fails(self):
        bad = dict(self.expected)
        del bad["refunds"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_changed_fails(self):
        bad = dict(self.expected)
        bad["store_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["gross_sales"] = "99.00"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_digit_change_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["expenses"]["processing_fees"] = 2.98
        bad["expenses"]["total"] = 108.98
        bad["net_profit"] = -49.98
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_cancelled_counted_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["gross_sales"] = 129.0
        bad["net_revenue"] = 89.0
        bad["net_profit"] = -19.97
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_runtime_fix(self):
        bad = json.loads(json.dumps(self.expected))
        bad["net_profit"] = 10.0
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))


if __name__ == "__main__":
    unittest.main()
