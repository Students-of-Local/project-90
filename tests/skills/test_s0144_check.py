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

EXPECTED = {
    "to": "mara.quillon@example.org",
    "order_number": "ORD-44091",
    "subject": "Your order ORD-44091 has shipped",
    "body": "Thank you for your purchase. Your payment was captured and your order is on its way.",
    "total_charged": 1284.5,
    "currency": "USD",
    "carrier": "Harbor Freight Lines",
    "tracking_number": "HF7720938811",
    "estimated_delivery": "2026-03-14",
}
CASE = {"input": "order text", "expected": EXPECTED}


def good():
    return json.dumps(EXPECTED)


class TestS0144Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, good()), [])

    def test_fences_fail(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + good() + "\n```"))

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total_charged=1284.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_date_fails(self):
        bad = dict(EXPECTED, estimated_delivery="2026-03-13")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_currency_fails(self):
        bad = dict(EXPECTED, currency="JPY")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_capitalization_fails(self):
        bad = dict(EXPECTED, carrier="Harbor freight lines")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
