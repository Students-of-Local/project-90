import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0170" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0170_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

GOOD = {
    "report_title": "Operational and Financial Results Report",
    "objectives": [
        {"objective": "Restore services in 4 hours", "status": "met", "result": "Restored in 3 hours."}
    ],
    "overall_summary": "Target met.",
}
CASE = {"input": "x", "expected": GOOD}


class TestS0170(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(GOOD)
        self.assertEqual(check_runtime(CASE["input"], out), [])
        self.assertEqual(check_grade(CASE, out), [])

    def test_fenced_output_fails(self):
        out = "```json\n" + json.dumps(GOOD) + "\n```"
        self.assertTrue(check_grade(CASE, out))

    def test_bad_status_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["objectives"][0]["status"] = "done"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["objectives"] = "none"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_text_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["report_title"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
