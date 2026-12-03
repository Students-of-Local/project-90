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


CASE = {
    "input": "Currency USD. LIC-1001 fee 250 paid 250. LIC-1002 fee 400 paid 0.",
    "expected": {
        "currency": "USD",
        "licenses": [
            {"license_id": "LIC-1001", "fee_due": 250, "collected": 250, "status": "paid_in_full"},
            {"license_id": "LIC-1002", "fee_due": 400, "collected": 0, "status": "unpaid"},
        ],
        "total_collected": 250,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0215Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_collected=251)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["licenses"][1]["status"] = "paid_in_full"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["total_collected"] = "250"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_license_fails(self):
        bad = json.loads(GOOD)
        bad["licenses"] = bad["licenses"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_runtime_flags_bad_status(self):
        bad = json.loads(GOOD)
        bad["licenses"][0]["status"] = "done"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
