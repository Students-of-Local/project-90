import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0369" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "controls": [
        {"control_id": "AC-2", "control_name": "Account Review", "indicator": "Stale accounts", "direction": "lower_is_better", "target": 2, "critical_limit": 5, "measured": 1.8},
        {"control_id": "PM-1", "control_name": "Patch Management", "indicator": "Patches in 14 days", "direction": "higher_is_better", "target": 95, "critical_limit": 85, "measured": 91},
        {"control_id": "IR-4", "control_name": "Incident Response", "indicator": "Hours to contain", "direction": "lower_is_better", "target": 4, "critical_limit": 8, "measured": 9.5},
        {"control_id": "BK-3", "control_name": "Backup Verification", "indicator": "Restore tests", "direction": "higher_is_better", "target": 98, "critical_limit": 90, "measured": 98},
    ]
}
INPUT = "Scorecard Q3 - Harbor Supply Co\nAC-2 | Account Review\nPM-1 | Patch Management\nIR-4 | Incident Response\nBK-3 | Backup Verification\n"


class T(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_expected_values(self):
        e = self.expected
        self.assertEqual([r["rating"] for r in e["controls"]],
                         ["effective", "needs_improvement", "ineffective", "effective"])
        self.assertEqual(e["overall"], "adequate")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + json.dumps(self.expected) + "\n```"), [])

    def test_whole_float_count_passes(self):
        bad = json.loads(json.dumps(self.expected))
        bad["effective_count"] = 2.0
        self.assertEqual(check.check_grade(self.case, json.dumps(bad)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_dropped_field_fails(self):
        bad = dict(self.expected)
        del bad["overall"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_rating_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["controls"][1]["rating"] = "effective"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_id_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["controls"][0]["control_id"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["ineffective_count"] = "1"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad["ineffective_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " junk"))

    def test_reordered_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["controls"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_overall_runtime_fix(self):
        bad = json.loads(json.dumps(self.expected))
        bad["overall"] = "weak"
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(fixes)
        for f in fixes:
            self.assertNotIn("adequate", f)

    def test_equal_to_limit_rules(self):
        facts = {"controls": [
            {"control_id": "A-1", "control_name": "X Y", "indicator": "i", "direction": "lower_is_better", "target": 3, "critical_limit": 6, "measured": 6},
            {"control_id": "A-2", "control_name": "X Z", "indicator": "i", "direction": "higher_is_better", "target": 90, "critical_limit": 80, "measured": 79.9},
        ]}
        e = ans.answer(facts)
        self.assertEqual([r["rating"] for r in e["controls"]], ["needs_improvement", "ineffective"])
        self.assertEqual(e["overall"], "weak")


if __name__ == "__main__":
    unittest.main()
