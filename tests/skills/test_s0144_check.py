import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0144" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0144_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "order record",
    "expected": {
        "order_number": "ORD-40517",
        "customer_email": "m.penhallow@example.com",
        "confirmation_date": "2026-02-05",
        "payment_status": "paid",
        "shipment": {"carrier": "Northwind Express", "tracking_number": "NX7741902",
                     "ship_date": "2026-02-05", "estimated_delivery": "2026-02-09"},
        "items": [{"name": "Trail Kettle 1L", "quantity": 2, "line_total": 49.00},
                  {"name": "Insulated Mug", "quantity": 1, "line_total": 13.00}],
        "order_total": 62.00,
        "currency": "USD",
    },
}

GOOD = {
    "order_number": "ORD-40517",
    "customer_email": "m.penhallow@example.com",
    "confirmation_date": "2026-02-05",
    "payment_status": "paid",
    "shipment": {"carrier": "Northwind Express", "tracking_number": "NX7741902",
                 "ship_date": "2026-02-05", "estimated_delivery": "2026-02-09"},
    "items": [{"name": "Trail Kettle 1L", "quantity": 2, "line_total": 49.00},
              {"name": "Insulated Mug", "quantity": 1, "line_total": 13.00}],
    "order_total": 62.00,
    "currency": "USD",
}


class TestS0144(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_status_fails(self):
        bad = dict(GOOD, payment_status="unpaid")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_changed_total_fails(self):
        bad = dict(GOOD, order_total=62.5)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + json.dumps(GOOD) + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
