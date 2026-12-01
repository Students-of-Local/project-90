import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0432" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0432_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Project Harbor Ridge Array 2. Wiring torque check passed. Racking bolt torque not verified.",
    "expected": {
        "project_name": "Harbor Ridge Array 2",
        "checklist": [
            {"area": "wiring", "item": "Wiring torque check", "status": "pass"},
            {"area": "mounting", "item": "Racking bolt torque", "status": "not_verified"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0432Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_bad_status_fails(self):
        bad = json.dumps({
            "project_name": "Harbor Ridge Array 2",
            "checklist": [{"area": "wiring", "item": "Wiring torque check", "status": "ok"}],
        })
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_project_name_fails(self):
        bad = json.dumps({
            "project_name": "x",
            "checklist": CASE["expected"]["checklist"],
        })
        self.assertTrue(check.check_grade(CASE, bad))

    def test_missing_item_fails(self):
        bad = json.dumps({
            "project_name": "Harbor Ridge Array 2",
            "checklist": CASE["expected"]["checklist"][:1],
        })
        self.assertTrue(check.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
