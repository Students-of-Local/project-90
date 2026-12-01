import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0315" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0315_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

INPUT = {
    "deliverable": "Sprint 3 release notes",
    "standards": ["peer review completed", "spelling checked"],
    "evidence": ["peer review signed off"],
}
GOOD = {
    "deliverable": "Sprint 3 release notes",
    "standards_checked": [
        {"standard": "peer review completed", "met": True},
        {"standard": "spelling checked", "met": False},
    ],
    "all_standards_met": False,
    "submit": False,
}
CASE = {"input": INPUT, "expected": GOOD}


class TestS0315Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_runtime(INPUT, json.dumps(GOOD)), [])
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(INPUT, "```json\n" + json.dumps(GOOD) + "\n```"))

    def test_string_boolean_fails(self):
        bad = dict(GOOD, submit="false")
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))

    def test_submit_true_with_unmet_fails(self):
        bad = dict(GOOD, submit=True, all_standards_met=True)
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))

    def test_grade_rejects_changed_text(self):
        bad = json.loads(json.dumps(GOOD))
        bad["deliverable"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_grade_rejects_junk_appended(self):
        self.assertTrue(check_grade(CASE, json.dumps(GOOD) + " extra"))

    def test_grade_rejects_empty(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
