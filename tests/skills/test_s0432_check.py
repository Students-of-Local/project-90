import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0432" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0432_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "project": "Harbor Field Array",
    "items": [
        {"area": "array", "check": "verify_panel_count", "status": "pass"},
        {"area": "mounting", "check": "verify_torque", "status": "not_applicable"},
        {"area": "grounding", "check": "verify_grounding", "status": "pass"},
        {"area": "documentation", "check": "verify_labels", "status": "not_applicable"},
        {"area": "inverter", "check": "verify_inverter_commissioned", "status": "not_applicable"},
        {"area": "documentation", "check": "verify_permits", "status": "not_applicable"},
    ],
}
CASE = {"input": "Project Harbor Field Array. Grounding verified.", "expected": EXPECTED}


class TestS0432Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["items"][2]["status"] = "fail"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_project_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["project"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + json.dumps(EXPECTED) + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
