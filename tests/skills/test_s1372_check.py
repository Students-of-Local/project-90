import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1372" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1372_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "Machine: Line PL-4 ...",
    "expected": {
        "machine_id": "Line PL-4",
        "setups": [
            {"job_no": "J-2201", "bath": "zinc", "setup_change": "first_job"},
            {"job_no": "J-2202", "bath": "nickel", "setup_change": "bath_change"},
            {"job_no": "J-2203", "bath": "nickel", "setup_change": "none"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1372Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_change_fails(self):
        bad = json.loads(GOOD)
        bad["setups"][2]["setup_change"] = "bath_change"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_bath_fails(self):
        bad = json.loads(GOOD)
        bad["setups"][1]["bath"] = "zinc"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_first_job_not_first_change_fails(self):
        bad = json.loads(GOOD)
        bad["setups"][0]["setup_change"] = "none"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(GOOD)
        bad["note"] = "x"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_machine_case_changed_fails(self):
        bad = json.loads(GOOD)
        bad["machine_id"] = "line pl-4"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
