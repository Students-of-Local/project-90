import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0617" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0617_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Period: March week 2. 120 checkouts, 98 returns. 14 added, 3 withdrawn. 6 on loan, 10 available.",
    "expected": {
        "period": "March week 2",
        "circulation": {"checkouts": 120, "returns": 98},
        "materials": {"added": 14, "withdrawn": 3},
        "equipment": {"on_loan": 6, "available": 10},
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0617(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["materials"]["added"] = "14"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = json.loads(GOOD)
        bad["equipment"]["available"] = 11
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = json.loads(GOOD)
        del bad["circulation"]
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, GOOD + " extra"))


if __name__ == "__main__":
    unittest.main()
