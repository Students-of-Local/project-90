import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1152" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1152_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {
    "entry_record": {
        "account_holder": "Mara Lindqvist",
        "account_type": "savings",
        "account_number": "400318",
        "opened_on": "2026-03-14",
        "branch": "Harbor Supply Co",
    },
    "files": [
        {"name": "Signature card", "kind": "form"},
        {"name": "Privacy disclosure", "kind": "document"},
    ],
}
CASE = {"input": "intake text", "expected": EXPECTED}


class S1152CheckTest(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_type_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entry_record"]["account_type"] = "checking"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_file_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["files"] = bad["files"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_non_json_fails(self):
        self.assertTrue(check_grade(CASE, "not json"))


if __name__ == "__main__":
    unittest.main()
