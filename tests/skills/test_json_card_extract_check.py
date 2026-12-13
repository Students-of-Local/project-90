import importlib.util
import json
import unittest
from pathlib import Path

_PATH = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "json-card-extract"
    / "scripts"
    / "check.py"
)
_spec = importlib.util.spec_from_file_location("json_card_extract_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

INPUT = (
    'FIELDS: {"vendor": "string", "invoice_number": "string", "total": "number", "paid": "boolean"}\n'
    "TEXT:\n"
    "Cedar & Slate Studio\n"
    "Invoice No: INV-2041\n"
    "Subtotal: $1,180.00\n"
    "Tax (8.25%): $97.35\n"
    "Total Due: $1,277.35\n"
    "Status: PAID"
)
CASE = {
    "input": INPUT,
    "expected": {
        "vendor": "Cedar & Slate Studio",
        "invoice_number": "INV-2041",
        "total": 1277.35,
        "paid": True,
    },
}
VALID = json.dumps(CASE["expected"])


class TestJsonCardExtract(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_runtime(INPUT, VALID), [])
        self.assertEqual(check_grade(CASE, VALID), [])

    def test_string_whitespace_and_quote_wrapping_pass(self):
        out = json.dumps(
            {
                "vendor": '  "Cedar  &  Slate Studio"  ',
                "invoice_number": "INV-2041",
                "total": 1277.35,
                "paid": True,
            }
        )
        self.assertEqual(check_grade(CASE, out), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_missing_key_fails(self):
        out = json.dumps(
            {
                "vendor": "Cedar & Slate Studio",
                "invoice_number": "INV-2041",
                "total": 1277.35,
            }
        )
        self.assertTrue(check_grade(CASE, out))

    def test_extra_key_fails(self):
        out = json.dumps({**CASE["expected"], "note": "paid in full"})
        self.assertTrue(check_grade(CASE, out))

    def test_grounded_but_wrong_value_fails(self):
        out = json.dumps({**CASE["expected"], "total": 1180.00})
        self.assertEqual(check_runtime(INPUT, out), [])
        self.assertTrue(check_grade(CASE, out))

    def test_wrong_string_case_fails_grade(self):
        out = json.dumps({**CASE["expected"], "vendor": "cedar & slate studio"})
        self.assertEqual(check_runtime(INPUT, out), [])
        self.assertTrue(check_grade(CASE, out))

    def test_fence_wrapped_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + VALID + "\n```"))

    def test_number_as_string_fails(self):
        out = json.dumps({**CASE["expected"], "total": "1277.35"})
        self.assertTrue(check_grade(CASE, out))

    def test_boolean_as_word_fails(self):
        out = json.dumps({**CASE["expected"], "paid": "yes"})
        self.assertTrue(check_grade(CASE, out))

    def test_ungrounded_string_fails(self):
        out = json.dumps({**CASE["expected"], "vendor": "Cedar and Slate Studio"})
        self.assertTrue(check_grade(CASE, out))


if __name__ == "__main__":
    unittest.main()
