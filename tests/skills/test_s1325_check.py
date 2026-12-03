import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1325" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1325_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Record EQ-1001 installed 24 ports; EQ-1002 pending 8 ports.",
    "expected": {
        "records": [{"record_id": "EQ-1001", "status": "pass"}, {"record_id": "EQ-1002", "status": "fail"}],
        "pass_count": 1,
        "fail_count": 1,
    },
}
GOOD = json.dumps(CASE["expected"])


class S1325CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.dumps({"records": [{"record_id": "EQ-1001", "status": "fail"}, {"record_id": "EQ-1002", "status": "fail"}], "pass_count": 1, "fail_count": 1})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_count_fails(self):
        bad = json.dumps({**CASE["expected"], "pass_count": "1"})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
