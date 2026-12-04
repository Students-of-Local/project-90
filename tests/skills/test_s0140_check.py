import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0140" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "products": [
        {"name": "Yellow Corn", "unit": "bushels", "on_hand": 12000},
        {"name": "Hard Red Wheat", "unit": "bushels", "on_hand": 6000},
        {"name": "Soybeans", "unit": "bushels", "on_hand": 0},
    ],
    "orders": [
        {"order_no": "PO-2101", "customer": "Delta Feed Mill", "product": "Yellow Corn", "quantity": 8000, "status": "confirmed"},
        {"order_no": "PO-2102", "customer": "Ridge Dairy", "product": "Yellow Corn", "quantity": 6500, "status": "cancelled"},
        {"order_no": "PO-2103", "customer": "Delta Feed Mill", "product": "Hard Red Wheat", "quantity": 5000, "status": "confirmed"},
        {"order_no": "PO-2104", "customer": "Lakeview Bakery", "product": "Hard Red Wheat", "quantity": 1500, "status": "on_hold"},
        {"order_no": "PO-2105", "customer": "Ridge Dairy", "product": "Yellow Corn", "quantity": 9000, "status": "confirmed"},
    ],
}

INPUT = (
    "Harbor Supply Co - weekly grain desk\nSTOCK ON HAND\n"
    "Yellow Corn | bushels | 12,000\nHard Red Wheat | bushels | 6,000\nSoybeans | bushels | 0\n"
    "ORDERS\nPO-2101 | Delta Feed Mill | Yellow Corn | 8,000 | confirmed\n"
    "PO-2102 | Ridge Dairy | Yellow Corn | 6,500 | cancelled\n"
    "PO-2103 | Delta Feed Mill | Hard Red Wheat | 5,000 | firm\n"
    "PO-2104 | Lakeview Bakery | Hard Red Wheat | 1,500 | on hold\n"
    "PO-2105 | Ridge Dairy | Yellow Corn | 9,000 | confirmed\n"
)


class TestS0140(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        p = self.expected["products"]
        self.assertEqual([x["to_buy"] for x in p], [5000, 0, 0])
        self.assertEqual([x["action"] for x in p], ["buy", "covered", "no_demand"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_dropped_field(self):
        bad = json.loads(self.good)
        del bad["products"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        del bad["orders"][0]["decision"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_changed(self):
        bad = json.loads(self.good)
        bad["orders"][0]["order_no"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_changed(self):
        bad = json.loads(self.good)
        bad["products"][0]["to_buy"] = "5000"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["products"][0]["demand"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = json.loads(self.good)
        bad["products"][0]["to_buy"] = 5001
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["products"][1]["product"] = "Hard Red Wheat "
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_counted(self):
        bad = json.loads(self.good)
        bad["orders"][1]["decision"] = "count"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_fix_lines(self):
        bad = json.loads(self.good)
        bad["products"][0]["to_buy"] = 0
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))


if __name__ == "__main__":
    unittest.main()
