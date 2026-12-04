import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1147" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1147_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "ignored",
    "expected": {
        "patron": "Dana Whitfield",
        "transaction_type": "check_cash",
        "disposition": "approved",
        "amount_usd": 4200,
        "fee_usd": 0,
        "net_cash_usd": 4200,
        "reason": "within_limit",
    },
}


def _out(**kw):
    d = dict(CASE["expected"])
    d.update(kw)
    return json.dumps(d)


class TestS1147(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _out()), [])

    def test_wrong_patron_fails(self):
        self.assertTrue(check_grade(CASE, _out(patron="x")))

    def test_wrong_disposition_fails(self):
        self.assertTrue(check_grade(CASE, _out(disposition="declined")))

    def test_string_number_fails(self):
        self.assertTrue(check_grade(CASE, _out(amount_usd="4200")))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + _out() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
