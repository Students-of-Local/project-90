import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1084" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1084_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


GOOD = {
    "addressee": {"name": "Harbor Supply Co", "street": "418 Ledger Row", "city_state_zip": "Ferrum Bay, OH 44310"},
    "subject": "Account 7203 balance discrepancy",
    "body_paragraphs": ["We found a difference between your statement and our ledger."],
    "discrepancy_summary": {"account_last4": "7203", "statement_balance": 1842.5, "ledger_balance": 1697.5, "difference": 145.0, "direction": "customer_owes_bank"},
    "unpaid_items": [{"item_date": "2026-02-03", "description": "Returned item - NSF", "amount": 145.0, "status": "returned"}],
    "requested_action": "deposit_funds",
    "enclosures": ["Copy of statement dated 2026-02-28"],
    "mailing": {"mail_class": "first_class", "send_by": "2026-03-10"},
}

CASE = {"input": "unused", "expected": GOOD}


class TestS1084(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_fences_fail(self):
        self.assertTrue(check_runtime(None, "```json\n{}\n```"))

    def test_wrong_direction_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["discrepancy_summary"]["direction"] = "none"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_item_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["unpaid_items"] = []
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["unpaid_items"][0]["status"] = "outstanding"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_body_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["body_paragraphs"] = ["x"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_amount_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["discrepancy_summary"]["difference"] = "145.0"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
