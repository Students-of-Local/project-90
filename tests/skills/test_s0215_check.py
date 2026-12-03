import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0215" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0215_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


class TestS0215Check(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "License lines: LIC-0101 Harbor Supply Co $1,250 paid; LIC-0102 Northfield Works $480 pending.",
            "expected": {
                "total_collected": 1250,
                "lines": [
                    {"license_no": "LIC-0101", "holder": "Harbor Supply Co", "fee_amount": 1250, "payment_status": "collected"},
                    {"license_no": "LIC-0102", "holder": "Northfield Works", "fee_amount": 480, "payment_status": "pending"},
                ],
            },
        }
        self.good = json.dumps(self.case["expected"])

    def test_valid_output_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])

    def test_wrong_total_fails(self):
        bad = json.loads(self.good)
        bad["total_collected"] = 1730
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_pending_added_to_total_fails(self):
        bad = json.loads(self.good)
        bad["total_collected"] = 1730
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_bad_status_fails_runtime(self):
        bad = json.loads(self.good)
        bad["lines"][0]["payment_status"] = "paid"
        self.assertTrue(check_runtime(self.case["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(self.case, ""))


if __name__ == "__main__":
    unittest.main()
