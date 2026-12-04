import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0408" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0408_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "overtime_limit_min": 45,
    "jobs": [
        {"job_id": "WO-5101", "worker": "Dana Whitfield", "machine": "CNC Mill 2", "units": 240, "rate_per_hr": 50, "efficiency_pct": 80, "delay_min": 30, "window_min": 360},
        {"job_id": "WO-5102", "worker": "Tomas Reyes", "machine": "Press 7", "units": 91, "rate_per_hr": 18, "efficiency_pct": 75, "delay_min": 0, "window_min": 420},
        {"job_id": "WO-5103", "worker": "Mei Lin Ortiz", "machine": "Lathe 3", "units": 60, "rate_per_hr": 10, "efficiency_pct": 90, "delay_min": 90, "window_min": 400},
    ],
}

INPUT = (
    "SHIFT PLAN - Line 4 Day Shift\nOvertime up to 45 min per job.\n"
    "WO-5101 | Dana Whitfield | CNC Mill 2 | 240 | 50 | 80% | 30 min | 360 min\n"
    "WO-5102 | Tomas Reyes | Press 7 | 91 | 18 | 75% | none | 420 min\n"
    "WO-5103 | Mei Lin Ortiz | Lathe 3 | 60 | 10 | 90% | 90 min | 400 min\n"
)


class S0408Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([j["required_minutes"] for j in e["jobs"]], [390, 405, 490])
        self.assertEqual([j["action"] for j in e["jobs"]], ["overtime", "on_plan", "reassign"])
        self.assertEqual(e["jobs_needing_action"], 2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        fenced = "```json\n" + json.dumps(self.expected) + "\n```"
        self.assertEqual(check.check_grade(self.case, fenced), [])

    def test_whole_float_ok(self):
        e = copy.deepcopy(self.expected)
        e["jobs"][0]["required_minutes"] = 390.0
        self.assertEqual(check.check_grade(self.case, json.dumps(e)), [])

    def test_empty_and_junk(self):
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " junk"))
        self.assertTrue(check.check_grade(self.case, "not json"))

    def test_dropped_field(self):
        e = copy.deepcopy(self.expected)
        del e["jobs"][1]["action"]
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        del e["jobs_needing_action"]
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))

    def test_first_text_x(self):
        e = copy.deepcopy(self.expected)
        e["jobs"][0]["job_id"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))

    def test_type_changes(self):
        e = copy.deepcopy(self.expected)
        e["jobs"][0]["required_minutes"] = "390"
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        e["jobs_needing_action"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        e["jobs_needing_action"] = 2.5
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))

    def test_wrong_values(self):
        e = copy.deepcopy(self.expected)
        e["jobs"][1]["required_minutes"] = 404
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        e["jobs"][0]["worker"] = "dana Whitfield"
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        e["jobs"][0]["action"] = "reassign"
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))

    def test_order_and_extra_job(self):
        e = copy.deepcopy(self.expected)
        e["jobs"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        e["jobs"].append(e["jobs"][0])
        self.assertTrue(check.check_grade(self.case, json.dumps(e)))

    def test_runtime_fix_lines(self):
        e = copy.deepcopy(self.expected)
        e["jobs"][0]["overrun_minutes"] = 99
        fixes = check.check_runtime(INPUT, json.dumps(e))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))
        e = copy.deepcopy(self.expected)
        e["jobs_needing_action"] = 3
        self.assertTrue(check.check_runtime(INPUT, json.dumps(e)))

    def test_edge_exact_fit_and_limit(self):
        facts = {
            "overtime_limit_min": 30,
            "jobs": [
                {"job_id": "A-1", "worker": "Harbor Quinn", "machine": "Press 1", "units": 100, "rate_per_hr": 10, "efficiency_pct": 100, "delay_min": 0, "window_min": 600},
                {"job_id": "A-2", "worker": "Harbor Quinn", "machine": "Press 1", "units": 100, "rate_per_hr": 10, "efficiency_pct": 100, "delay_min": 30, "window_min": 600},
                {"job_id": "A-3", "worker": "Harbor Quinn", "machine": "Press 1", "units": 100, "rate_per_hr": 10, "efficiency_pct": 100, "delay_min": 31, "window_min": 600},
            ],
        }
        e = ans.answer(facts)
        self.assertEqual([j["action"] for j in e["jobs"]], ["on_plan", "overtime", "reassign"])
        text = "A-1 A-2 A-3 Harbor Quinn Press 1"
        self.assertEqual(check.check_grade({"input": text, "expected": e}, json.dumps(e)), [])


if __name__ == "__main__":
    unittest.main()
