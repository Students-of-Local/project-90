import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0276" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0276_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


def _case(expected):
    return {
        "input": "Modification ... tests run ... passed ... failed ...",
        "expected": expected,
    }


class S0276CheckTests(unittest.TestCase):
    def setUp(self):
        self.case = _case({
            "modification": "Login Retry Patch",
            "total_tests": 25,
            "passed": 22,
            "failed": 3,
            "ready": "not_ready",
        })
        self.good = json.dumps(self.case["expected"])

    def test_valid_output_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_wrong_ready_fails(self):
        bad = json.dumps(dict(self.case["expected"], ready="ready"))
        self.assertTrue(check_grade(self.case, bad))

    def test_string_count_fails(self):
        bad = json.dumps(dict(self.case["expected"], failed="3"))
        self.assertTrue(check_grade(self.case, bad))

    def test_wrong_count_fails(self):
        bad = json.dumps(dict(self.case["expected"], passed=23))
        self.assertTrue(check_grade(self.case, bad))

    def test_changed_name_fails(self):
        bad = json.dumps(dict(self.case["expected"], modification="login retry patch"))
        self.assertTrue(check_grade(self.case, bad))

    def test_runtime_rejects_non_json(self):
        self.assertTrue(check_runtime(self.case["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
