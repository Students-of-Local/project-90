import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0167" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0167_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


CASE = {
    "input": "lines...",
    "expected": {
        "lines": [
            {"description": "Steel brackets", "duty_amount": 25.0, "tariff_amount": 250.0, "line_total": 275.0}
        ],
        "total_duty": 25.0,
        "total_tariff": 250.0,
        "total_owed": 275.0,
    },
}


class TestS0167Check(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"])
        bad["total_owed"] = 300.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_description_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["lines"][0]["description"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fences_fail_runtime(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n{}\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
