import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0144" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "store_name": "Harbor Supply Co",
    "from_address": "orders@harborsupply.example",
    "orders": [
        {"order_id": "HS-20417", "customer_name": "Dana Whitfield",
         "customer_email": "dana.whitfield@mailbox.example", "payment_status": "paid",
         "shipment_status": "shipped", "carrier": "ups", "tracking_number": "1Z999AA10123456784",
         "order_email_log": "done", "ship_email_log": "open", "shipping_fee": 7.95,
         "lines": [{"item": "Cedar planter box", "quantity": 2, "unit_price": 34.5},
                   {"item": "Garden kneeler", "quantity": 1, "unit_price": 18.25}]},
        {"order_id": "HS-20418", "customer_name": "Priya Nair",
         "customer_email": "priya.nair@mailbox.example", "payment_status": "auth_only",
         "shipment_status": "packing", "carrier": "none", "tracking_number": "PENDING",
         "order_email_log": "open", "ship_email_log": "open", "shipping_fee": 5.5,
         "lines": [{"item": "Brass hose nozzle", "quantity": 1, "unit_price": 12.0}]},
        {"order_id": "HS-20419", "customer_name": "Tom Reyes",
         "customer_email": "tom.reyes@mailbox.example", "payment_status": "paid",
         "shipment_status": "backorder", "carrier": "none", "tracking_number": "PENDING",
         "order_email_log": "open", "ship_email_log": "open", "shipping_fee": 6.0,
         "lines": [{"item": "Terracotta pot", "quantity": 3, "unit_price": 9.99}]},
        {"order_id": "HS-20420", "customer_name": "Mei-Lin O'Connor",
         "customer_email": "meilin.oconnor@mailbox.example", "payment_status": "refunded",
         "shipment_status": "cancelled", "carrier": "none", "tracking_number": "PENDING",
         "order_email_log": "done", "ship_email_log": "open", "shipping_fee": 8.0,
         "lines": [{"item": "Patio heater", "quantity": 1, "unit_price": 1249.99}]},
    ],
}

INPUT = (
    "Harbor Supply Co - order export. Sender: orders@harborsupply.example\n"
    "ORDER HS-20417 Dana Whitfield <dana.whitfield@mailbox.example> tracking 1Z999AA10123456784\n"
    "ORDER HS-20418 Priya Nair <priya.nair@mailbox.example> tracking PENDING\n"
    "ORDER HS-20419 Tom Reyes <tom.reyes@mailbox.example> tracking PENDING\n"
    "ORDER HS-20420 Mei-Lin O'Connor <meilin.oconnor@mailbox.example> tracking PENDING\n"
)


class S0144Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        o = self.expected["orders"]
        self.assertEqual(o[0]["order_total"], 95.2)
        self.assertEqual(o[0]["order_confirmation"], "already_sent")
        self.assertEqual(o[0]["shipment_confirmation"], "send")
        self.assertEqual(o[0]["tracking_site"], "ups.com")
        self.assertEqual((o[1]["order_confirmation"], o[1]["shipment_confirmation"]), ("hold", "hold"))
        self.assertEqual(o[2]["order_total"], 35.97)
        self.assertEqual((o[2]["order_confirmation"], o[2]["shipment_confirmation"]), ("send", "wait"))
        self.assertEqual(o[3]["order_total"], 1257.99)
        self.assertEqual(o[3]["shipment_confirmation"], "hold")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " thanks"))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["orders"][0]["tracking_site"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        del bad["from_address"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = json.loads(self.good)
        bad["store_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(self.good)
        bad["orders"][0]["order_total"] = "95.2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["orders"][0]["order_total"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = json.loads(self.good)
        bad["orders"][0]["order_total"] = 95.21
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["orders"][1]["order_confirmation"] = "send"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["orders"][2]["shipment_confirmation"] = "hold"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = json.loads(self.good)
        bad["orders"][0]["tracking_number"] = "1Z999AA10123456785"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["orders"][0]["to_address"] = "dana.whitfield@mailbox.exampl"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_order_fails(self):
        bad = json.loads(self.good)
        bad["orders"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(self.good)
        bad["note"] = "hi"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
