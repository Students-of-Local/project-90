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
    "input": "System: Harbor Lite. db node and api node. Install the database first, then configure the api node, then start both.",
    "expected": {
        "system_name": "Harbor Lite",
        "design_summary": "Harbor Lite is a two-node system with a database node and an API node.",
        "components": ["db node", "api node"],
        "installation_steps": [
            "Install the database on the db node.",
            "Configure the api node to point at the database.",
            "Start both services.",
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class S0285CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_runtime(CASE["input"], GOOD), [])
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fences_fail(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], notes="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in CASE["expected"].items() if k != "components"}
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(CASE["expected"], components="db node, api node")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_first_text_field_changed_fails(self):
        bad = dict(CASE["expected"], system_name="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_reordered_steps_fail(self):
        steps = list(reversed(CASE["expected"]["installation_steps"]))
        bad = dict(CASE["expected"], installation_steps=steps)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = dict(CASE["expected"], system_name="Harbor Lit")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
