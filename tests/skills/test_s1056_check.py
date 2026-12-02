import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1056" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1056_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Document INV-4471 ...",
    "expected": {
        "document_id": "INV-4471",
        "coded_lines": [
            {"description": "Printer paper, 10 reams", "account_code": "6100", "amount": 84},
            {"description": "Taxi to client site", "account_code": "6200", "amount": 36},
        ],
    },
}


class TestS1056Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_code_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["coded_lines"][1]["account_code"] = "6100"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_amount_as_string_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["coded_lines"][0]["amount"] = "84"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
