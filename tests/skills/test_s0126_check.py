import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0126" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0126_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

GOOD = {
    "institution": "Harbor Savings Bank",
    "total_assets_recomputed": 79260,
    "total_liabilities_recomputed": 77050,
    "balance_identity": "unbalanced",
    "loan_reconciliation": "difference",
    "net_income_recomputed": 920,
    "findings": [
        {"item": "total_assets", "status": "confirmed"},
        {"item": "total_liabilities", "status": "confirmed"},
        {"item": "balance_identity", "status": "not_confirmed"},
        {"item": "loan_file_total", "status": "not_confirmed"},
        {"item": "documentation", "status": "not_confirmed"},
        {"item": "collateral", "status": "not_confirmed"},
        {"item": "net_income", "status": "confirmed"},
    ],
}
CASE = {"input": "packet", "expected": {
    "institution": "Harbor Savings Bank",
    "total_assets_recomputed": 79260,
    "total_liabilities_recomputed": 77050,
    "balance_identity": "unbalanced",
    "loan_reconciliation": "difference",
    "net_income_recomputed": 920,
    "findings": GOOD["findings"],
}}


class TestS0126Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, json.dumps(GOOD)), [])

    def test_not_json_fails(self):
        self.assertTrue(chk.check_grade(CASE, "not json"))

    def test_wrong_total_fails(self):
        bad = dict(GOOD, total_assets_recomputed=79261)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(GOOD, total_liabilities_recomputed="77050")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_finding_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["findings"][2]["status"] = "confirmed"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_order_fails(self):
        bad = dict(GOOD)
        bad["findings"] = list(reversed(GOOD["findings"]))
        self.assertTrue(chk.check_runtime("packet", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
