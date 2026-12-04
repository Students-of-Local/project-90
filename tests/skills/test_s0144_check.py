import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0144" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0144_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "subject": "Your order has shipped",
    "greeting": "Maren Hollis",
    "order_number": "QX-20931",
    "payment_status": "paid",
    "order_total": 84.5,
    "carrier": "Northwind Freight",
    "tracking_number": "NW998127340",
    "ship_date": "2026-03-11",
    "items": [{"name": "Ceramic pour-over set", "quantity": 1},
              {"name": "Paper filters (100 ct)", "quantity": 2}],
}
CASE = {"input": "order record", "expected": EXPECTED}


class TestS0144Check(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, order_total=84.6)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_total_as_string_fails(self):
        bad = dict(EXPECTED, order_total="84.5")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_quantity_as_string_fails(self):
        bad = dict(EXPECTED, items=[{"name": "Ceramic pour-over set", "quantity": "1"},
                                    {"name": "Paper filters (100 ct)", "quantity": 2}])
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_dropped_item_fails(self):
        bad = dict(EXPECTED, items=EXPECTED["items"][:1])
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_word_fails(self):
        bad = dict(EXPECTED, payment_status="captured")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_changed_name_case_fails(self):
        bad = dict(EXPECTED, greeting="maren hollis")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="thanks")
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_bad_date_format_fails(self):
        bad = dict(EXPECTED, ship_date="11/03/2026")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
