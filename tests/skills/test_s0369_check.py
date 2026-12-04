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
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

INPUT = (
    "Harbor Supply Co - Security Control Performance Review, Q2 2025\n"
    "AC-2 | Privileged account review | Accounts reviewed on time | 188 of 200 | at least 95% | below 85%\n"
    "VM-1 | Patch management | Critical patches missed past SLA | 54 of 1,200 | no more than 3% | above 6%\n"
    "LG-4 | Log collection | Sources forwarding logs | 1,462 of 1,490 | at least 97% | below 90%\n"
    "IR-3 | Phishing response | Reports not triaged within 24h | 9 of 40 | no more than 10% | above 20%\n"
)

FACTS = {
    "organization": "Harbor Supply Co",
    "review_period": "Q2 2025",
    "controls": [
        {"control_id": "AC-2", "control_name": "Privileged account review", "indicator_name": "Accounts reviewed on time", "direction": "at_least", "counted": 188, "population": 200, "target_percent": 95, "threshold_percent": 85},
        {"control_id": "VM-1", "control_name": "Patch management", "indicator_name": "Critical patches missed past SLA", "direction": "at_most", "counted": 54, "population": 1200, "target_percent": 3, "threshold_percent": 6},
        {"control_id": "LG-4", "control_name": "Log collection", "indicator_name": "Sources forwarding logs", "direction": "at_least", "counted": 1462, "population": 1490, "target_percent": 97, "threshold_percent": 90},
        {"control_id": "IR-3", "control_name": "Phishing response", "indicator_name": "Reports not triaged within 24h", "direction": "at_most", "counted": 9, "population": 40, "target_percent": 10, "threshold_percent": 20},
    ],
}

EXPECTED = {
    "controls": [
        {"control_id": "AC-2", "rate_percent": 94.0, "rating": "needs_improvement"},
        {"control_id": "VM-1", "rate_percent": 4.5, "rating": "needs_improvement"},
        {"control_id": "LG-4", "rate_percent": 98.1, "rating": "effective"},
        {"control_id": "IR-3", "rate_percent": 22.5, "rating": "ineffective"},
    ],
    "effective_count": 1,
    "needs_improvement_count": 2,
    "ineffective_count": 1,
    "overall_quality": "weak",
}

CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0369(unittest.TestCase):
    def test_answer_matches_expected(self):
        self.assertEqual(answer_mod.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_whole_float_counts_pass(self):
        out = dict(EXPECTED, effective_count=1.0)
        self.assertEqual(check_grade(CASE, json.dumps(out)), [])

    def test_boundary_values(self):
        facts = {
            "organization": "Quillon Depot", "review_period": "Q1 2025",
            "controls": [
                {"control_id": "NET-7", "control_name": "x", "indicator_name": "y", "direction": "at_most", "counted": 12, "population": 240, "target_percent": 5, "threshold_percent": 10},
                {"control_id": "BK-1", "control_name": "x", "indicator_name": "y", "direction": "at_least", "counted": 38, "population": 40, "target_percent": 95, "threshold_percent": 80},
            ],
        }
        a = answer_mod.answer(facts)
        self.assertEqual(a["overall_quality"], "strong")
        self.assertEqual(a["controls"][0]["rate_percent"], 5.0)

    def test_wrong_rating_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["controls"][0]["rating"] = "ineffective"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_rate_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["controls"][1]["rate_percent"] = 4.4
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = dict(EXPECTED)
        del bad["overall_quality"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = dict(EXPECTED, effective_count="1")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))
        bad2 = dict(EXPECTED, effective_count=True)
        self.assertTrue(check_grade(CASE, json.dumps(bad2)))

    def test_inconsistent_counts_fail(self):
        bad = dict(EXPECTED, ineffective_count=0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_id_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["controls"][0]["control_id"] = "ac-2"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " junk"))
        self.assertTrue(check_grade(CASE, ""))
        self.assertTrue(check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"))

    def test_dropped_control_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["controls"].pop()
        bad["ineffective_count"] = 0
        bad["overall_quality"] = "adequate"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
