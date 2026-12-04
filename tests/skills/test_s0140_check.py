import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0140" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "orders": [
        {"order_no": "PO-4471", "customer": "Harbor Supply Co", "product": "corn", "quantity": 12000, "status": "confirmed"},
        {"order_no": "PO-4472", "customer": "Delta Feed Mill", "product": "soybeans", "quantity": 8500, "status": "confirmed"},
        {"order_no": "PO-4473", "customer": "Harbor Supply Co", "product": "corn", "quantity": 3000, "status": "cancelled"},
        {"order_no": "PO-4474", "customer": "Prairie Foods", "product": "corn", "quantity": 5000, "status": "quote"},
        {"order_no": "PO-4475", "customer": "Delta Feed Mill", "product": "corn", "quantity": 4000, "status": "confirmed"},
    ],
    "inventory": [
        {"product": "corn", "on_hand": 9000, "inbound": 2000},
        {"product": "soybeans", "on_hand": 10000, "inbound": 0},
        {"product": "wheat", "on_hand": 1500, "inbound": 0},
    ],
}

INPUT = (
    "ORDER LOG\n"
    "PO-4471 | Harbor Supply Co | yellow corn | 12,000 bu | confirmed\n"
    "PO-4472 | Delta Feed Mill | soybeans | 8,500 bu | firm order\n"
    "PO-4473 | Harbor Supply Co | corn | 3,000 bu | cancelled\n"
    "PO-4474 | Prairie Foods | maize | 5,000 bu | quote\n"
    "PO-4475 | Delta Feed Mill | corn | 4,000 bu | confirmed\n"
    "STOCK SHEET\ncorn: on hand 9,000, inbound 2,000\nsoybeans: on hand 10,000, inbound 0\nwheat: on hand 1,500, inbound 0\n"
)


class S0140Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        corn = self.expected["products"][0]
        self.assertEqual(corn["demand"], 16000)
        self.assertEqual(corn["to_buy"], 5000)
        self.assertEqual(self.expected["products"][1]["action"], "no_purchase")
        self.assertEqual([o["counted"] for o in self.expected["orders"]], ["yes", "yes", "no", "no", "yes"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_whole_float_ok(self):
        out = json.loads(self.good)
        out["products"][0]["to_buy"] = 5000.0
        self.assertEqual(check.check_grade(self.case, json.dumps(out)), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_fence(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_wrong_to_buy(self):
        out = json.loads(self.good)
        out["products"][0]["to_buy"] = 4999
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_quote_counted(self):
        out = json.loads(self.good)
        out["orders"][3]["counted"] = "yes"
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_dropped_field(self):
        out = json.loads(self.good)
        del out["products"][1]["inbound"]
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_string_number(self):
        out = json.loads(self.good)
        out["products"][0]["demand"] = "16000"
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_first_text_x(self):
        out = json.loads(self.good)
        out["orders"][0]["order_no"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_char_changed(self):
        out = json.loads(self.good)
        out["orders"][1]["order_no"] = "PO-4473"
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_dropped_order(self):
        out = json.loads(self.good)
        out["orders"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_wrong_product_case(self):
        out = json.loads(self.good)
        out["products"][0]["product"] = "Corn"
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))


if __name__ == "__main__":
    unittest.main()
