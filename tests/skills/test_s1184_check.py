import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1184" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1184_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {
    "document_type": "damage_claim",
    "reference_number": "INV-40718",
    "recipient": "Harbor Supply Co",
    "amount_due": 0,
    "invoice_date": "2026-02-03",
    "response_due_date": "2026-02-17",
    "subject": "damaged_goods",
}
CASE = {"input": "packet", "expected": EXPECTED}


class TestS1184Check(unittest.TestCase):
    def good(self):
        import json
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_fenced_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_wrong_reference_fails(self):
        import json
        bad = dict(EXPECTED, reference_number="inv-40718")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_amount_fails(self):
        import json
        bad = dict(EXPECTED, amount_due=1)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_amount_fails(self):
        import json
        bad = dict(EXPECTED, amount_due="0")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        import json
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
