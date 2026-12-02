import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0938" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0938_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Vendor Harbor Supply Co: order 1,200, invoiced 1,150. Client Reyes Family: charges 5,600, payments 4,000.",
    "expected": {
        "vendor_balances": [{"vendor": "Harbor Supply Co", "order_total": 1200, "invoiced_total": 1150, "balance_owed": -50}],
        "client_balance": {"client": "Reyes Family", "charges": 5600, "payments": 4000, "outstanding": 1600},
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0938(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_sign_fails(self):
        bad = json.loads(GOOD)
        bad["vendor_balances"][0]["balance_owed"] = 50
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_name_fails(self):
        bad = json.loads(GOOD)
        bad["client_balance"]["client"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_type_change_fails(self):
        bad = json.loads(GOOD)
        bad["client_balance"]["outstanding"] = "1600"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
