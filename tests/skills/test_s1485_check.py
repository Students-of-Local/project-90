import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1485" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1485_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

EXPECTED = {
    "item_name": "Ridgeline Freight Brake Testing Program",
    "item_kind": "testing_program",
    "overall_status": "non_compliant",
    "requirements": [
        {"requirement_id": "R-1", "status": "met", "gap": "none"},
        {"requirement_id": "R-2", "status": "not_met", "gap": "below_minimum"},
    ],
}
CASE = {"input": "x", "expected": EXPECTED}


def good():
    return json.dumps(EXPECTED)


class CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, good()), [])

    def test_wrong_gap_fails(self):
        bad = json.loads(good())
        bad["requirements"][1]["gap"] = "wrong_frequency"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_overall_fails(self):
        bad = json.loads(good())
        bad["overall_status"] = "compliant"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_requirement_fails(self):
        bad = json.loads(good())
        bad["requirements"].pop()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_runtime_rejects_bad_kind(self):
        bad = json.loads(good())
        bad["item_kind"] = "manual"
        self.assertTrue(check_runtime("x", json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
