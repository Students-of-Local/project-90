import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "itemized-invoice" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("itemized_invoice_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

GOOD = {
    "invoice_no": "INV-100", "seller": "Harbor Print", "customer": "Lee Co.",
    "lines": [
        {"description": "posters", "quantity": 3, "unit_price": 12.50, "line_total": 37.50},
        {"description": "banner", "quantity": 1, "unit_price": 40.00, "line_total": 40.00},
    ],
    "subtotal": 77.50, "discount": 0.00, "tax": 7.75, "amount_due": 85.25,
}

CASE = {"input": "unused", "expected": {"subtotal": 77.50, "tax": 7.75, "amount_due": 85.25,
        "invoice_no": "INV-100", "seller": "Harbor Print", "customer": "Lee Co.", "lines": GOOD["lines"]}}


class ItemizedInvoiceCheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(GOOD)), [])

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_runtime(None, "```json\n" + json.dumps(GOOD) + "\n```"))

    def test_string_money_fails(self):
        bad = dict(GOOD, subtotal="77.50")
        self.assertTrue(mod.check_runtime(None, json.dumps(bad)))

    def test_wrong_subtotal_fails(self):
        bad = dict(GOOD, subtotal=80.00)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_tax_before_discount_fails(self):
        bad = dict(GOOD, discount=5.00, amount_due=85.25)
        self.assertTrue(mod.check_runtime(None, json.dumps(bad)))

    def test_missing_field_fails(self):
        bad = {k: v for k, v in GOOD.items() if k != "tax"}
        self.assertTrue(mod.check_runtime(None, json.dumps(bad)))

    def test_line_total_mismatch_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["lines"][0]["line_total"] = 36.00
        self.assertTrue(mod.check_runtime(None, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
