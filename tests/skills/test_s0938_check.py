import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0938" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0938_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

EXPECTED = {"reference": "INV-0412", "counterparty": "Harlow Supply Co.", "item": "oak casket liner",
            "quantity": 3, "unit_price": 41.5, "subtotal": 124.5, "tax_rate_percent": 6.0,
            "tax": 7.47, "total": 131.97}
CASE = {"input": "Note INV-0412 ...", "expected": EXPECTED}


class TestS0938(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_fenced_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_wrong_tax_fails(self):
        bad = dict(EXPECTED, tax=7.48)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_quantity_as_string_fails(self):
        bad = dict(EXPECTED, quantity="3")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_text_changed_fails(self):
        bad = dict(EXPECTED, item="x")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="extra")
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_rate_as_fraction_fails(self):
        bad = dict(EXPECTED, tax_rate_percent=0.06)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
