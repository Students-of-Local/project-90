import importlib.util
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0144" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0144", _path)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Order ORD-48213 for Dana Whitfield, dana.w@example.com. Status: completed. Shipped via Harbor Freight Post, tracking HF7741920, shipped 2026-03-02.",
    "expected": {
        "to": "dana.w@example.com",
        "subject": "Your order has shipped",
        "transaction_summary": "Payment completed",
        "shipment_summary": "Shipped",
    },
}


class TestS0144(unittest.TestCase):
    def test_valid_passes(self):
        out = '{"to": "dana.w@example.com", "subject": "Your order has shipped", "transaction_summary": "Payment completed", "shipment_summary": "Shipped"}'
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_subject_fails(self):
        bad = '{"to": "dana.w@example.com", "subject": "Order confirmation", "transaction_summary": "Payment completed", "shipment_summary": "Shipped"}'
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_changed_email_case_fails(self):
        bad = '{"to": "Dana.W@example.com", "subject": "Your order has shipped", "transaction_summary": "Payment completed", "shipment_summary": "Shipped"}'
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = '{"to": "dana.w@example.com", "subject": "Your order has shipped", "transaction_summary": "Payment completed", "shipment_summary": "Shipped", "note": "x"}'
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
