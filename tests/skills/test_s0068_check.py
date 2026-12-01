import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0068" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0068_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

INPUT = {"records": [{"id": "R1", "type": "cash_discrepancy"}, {"id": "R2", "type": "exception"}]}
GOOD = {
    "reviewed": [
        {"record_id": "R1", "type": "cash_discrepancy", "adherent": True, "reason": "Within limit."},
        {"record_id": "R2", "type": "exception", "adherent": False, "reason": "No receipt."},
    ],
    "summary": {"total": 2, "adherent": 1, "non_adherent": 1},
}
CASE = {"input": INPUT, "expected": GOOD}


class TestS0068Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_runtime(INPUT, json.dumps(GOOD)), [])
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_fenced_output_fails(self):
        bad = "```json\n" + json.dumps(GOOD) + "\n```"
        self.assertTrue(check_runtime(INPUT, bad))

    def test_string_boolean_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["reviewed"][0]["adherent"] = "true"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["summary"]["total"] = "2"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["summary"]["adherent"] = 2
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))

    def test_changed_reason_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["reviewed"][1]["reason"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(INPUT, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(GOOD) + " extra"))


if __name__ == "__main__":
    unittest.main()
