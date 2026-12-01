import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0144" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0144_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

INPUT = "order_id: ORD-4471, customer: Ana Lim, email: ana.lim@example.com, items: 2 x Desk Lamp; 1 x Cable Set, total: 58.90 USD, carrier: Northwind Post, tracking: NW998812"
GOOD = {
    "to": "ana.lim@example.com",
    "subject": "Order ORD-4471 confirmed and shipped",
    "body": "Dear Ana Lim,\nYour order ORD-4471 has been completed.\n2 x Desk Lamp\n1 x Cable Set\nOrder total: 58.90 USD.\nYour order has shipped with Northwind Post. Tracking number: NW998812.\nThank you for your purchase.",
}
CASE = {"input": INPUT, "expected": GOOD}


class TestS0144(unittest.TestCase):
    def test_good_passes_runtime(self):
        self.assertEqual(check_runtime(INPUT, json.dumps(GOOD)), [])

    def test_good_passes_grade(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_fenced_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + json.dumps(GOOD) + "\n```"))

    def test_extra_key_fails(self):
        bad = dict(GOOD, note="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_total_fails(self):
        bad = dict(GOOD, body=GOOD["body"].replace("58.90", "58.09"))
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(GOOD, to=["ana.lim@example.com"])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(GOOD) + " thanks"))


if __name__ == "__main__":
    unittest.main()
