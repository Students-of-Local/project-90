import importlib.util
import json
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "s0818_check",
    Path(__file__).resolve().parents[2] / "skills" / "s0818" / "scripts" / "check.py",
)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {
    "clinic": "Harbor Animal Clinic",
    "appointments_scheduled": 1,
    "next_appointment_date": "2026-03-02",
    "payments_accepted_total": 165.5,
    "payment_method": "card",
    "budget_status": "under",
    "budget_variance": -200.0,
}
CASE = {"input": "x", "expected": EXPECTED}


class TestS0818(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, budget_status="over")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(EXPECTED, appointments_scheduled="1")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in EXPECTED.items() if k != "budget_variance"}
        self.assertTrue(check.check_runtime("x", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
