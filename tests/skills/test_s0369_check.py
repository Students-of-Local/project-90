import importlib.util
import json
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "skills" / "s0369" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0369_check", PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

INPUT = (
    "Control Effectiveness Report - Q3\n"
    "| AC-02 | Privileged Access Review | Accounts reviewed on time (%) | 96.5 | at least 95 | below 85 |\n"
    "| PM-07 | Patch Deployment | Critical patch time (hours) | 60 | at most 48 | above 72 |\n"
    "| IR-04 | Incident Response Drill | Drills passed (count) | 1 | at least 4 | below 2 |\n"
)
EXPECTED = {
    "controls": [
        {"control_id": "AC-02", "rating": "effective"},
        {"control_id": "PM-07", "rating": "needs_improvement"},
        {"control_id": "IR-04", "rating": "ineffective"},
    ],
    "effective_count": 1,
    "needs_improvement_count": 1,
    "ineffective_count": 1,
    "overall_quality": "weak",
}
CASE = {"input": INPUT, "expected": EXPECTED}


def dump(o):
    return json.dumps(o)


class S0369Test(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(check_grade(CASE, dump(EXPECTED)), [])

    def test_valid_float_whole_count(self):
        o = json.loads(dump(EXPECTED))
        o["effective_count"] = 1.0
        self.assertEqual(check_grade(CASE, dump(o)), [])

    def test_empty(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended(self):
        self.assertTrue(check_grade(CASE, dump(EXPECTED) + " x"))

    def test_wrong_rating(self):
        o = json.loads(dump(EXPECTED))
        o["controls"][0]["rating"] = "ineffective"
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_wrong_id(self):
        o = json.loads(dump(EXPECTED))
        o["controls"][0]["control_id"] = "x"
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_dropped_field(self):
        o = json.loads(dump(EXPECTED))
        del o["overall_quality"]
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_string_count(self):
        o = json.loads(dump(EXPECTED))
        o["ineffective_count"] = "1"
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_bool_count(self):
        o = json.loads(dump(EXPECTED))
        o["ineffective_count"] = True
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_fractional_count(self):
        o = json.loads(dump(EXPECTED))
        o["effective_count"] = 1.4
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_wrong_overall(self):
        o = json.loads(dump(EXPECTED))
        o["overall_quality"] = "strong"
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_reordered(self):
        o = json.loads(dump(EXPECTED))
        o["controls"].reverse()
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_fence_ok_runtime(self):
        self.assertEqual(check_runtime(INPUT, "```json\n" + dump(EXPECTED) + "\n```"), [])


if __name__ == "__main__":
    unittest.main()
