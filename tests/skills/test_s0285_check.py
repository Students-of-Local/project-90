import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0285" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0285_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "System: Edge Gateway Alpha. Components: Controller board v2.1; Network module v4.0. Installation: Mount the controller board. Connect the network module.",
    "expected": {
        "system_name": "Edge Gateway Alpha",
        "design_specification": {
            "component_count": 2,
            "components": [
                {"name": "Controller board", "version": "2.1"},
                {"name": "Network module", "version": "4.0"},
            ],
        },
        "installation_steps": ["Mount the controller board.", "Connect the network module."],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0285Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_count_as_string_fails(self):
        bad = json.loads(GOOD)
        bad["design_specification"]["component_count"] = "2"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = json.loads(GOOD)
        bad["design_specification"]["component_count"] = 3
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_version_fails(self):
        bad = json.loads(GOOD)
        bad["design_specification"]["components"][0]["version"] = "2.2"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_reordered_steps_fail(self):
        bad = json.loads(GOOD)
        bad["installation_steps"].reverse()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(GOOD)
        bad["notes"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_runtime_flags_missing_key(self):
        bad = json.loads(GOOD)
        del bad["installation_steps"]
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
