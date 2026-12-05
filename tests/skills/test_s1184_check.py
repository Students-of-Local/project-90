import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1184" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1184_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "packet",
    "expected": {
        "customer_name": "Harbor Supply Co",
        "account": "AC-20417",
        "document_kind": "damage_claim",
        "reference": "DC-77120",
        "disputed_with_tax": 335.84,
        "due_date": "2026-04-01",
    },
}

GOOD = json.dumps(CASE["expected"])


class S1184CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_amount_fails(self):
        bad = dict(CASE["expected"], disputed_with_tax=335.5)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_lowercase_name_fails(self):
        bad = dict(CASE["expected"], customer_name="harbor supply co")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fences_fail(self):
        self.assertTrue(mod.check_runtime("x", "```json\n" + GOOD + "\n```"))

    def test_missing_key_fails(self):
        bad = dict(CASE["expected"])
        del bad["due_date"]
        self.assertTrue(mod.check_runtime("x", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
