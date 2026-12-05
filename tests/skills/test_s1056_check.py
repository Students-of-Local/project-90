import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1056" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1056_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Voucher VCH-1001, period 2026-03. Printer toner cartridges: 245.5. Team license renewal: 1,200.",
    "expected": {
        "document_no": "VCH-1001",
        "period": "2026-03",
        "lines": [
            {"description": "Printer toner cartridges", "account_code": "6100", "amount": 245.5},
            {"description": "Team license renewal", "account_code": "6300", "amount": 1200.0},
        ],
        "total": 1445.5,
    },
}

GOOD = {
    "document_no": "VCH-1001",
    "period": "2026-03",
    "lines": [
        {"description": "Printer toner cartridges", "account_code": "6100", "amount": 245.5},
        {"description": "Team license renewal", "account_code": "6300", "amount": 1200},
    ],
    "total": 1445.5,
}


class TestS1056Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_account_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["lines"][1]["account_code"] = "6200"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["total"] = 1445.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_json_fails(self):
        self.assertTrue(check_grade(CASE, "not json"))


if __name__ == "__main__":
    unittest.main()
