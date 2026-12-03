import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0408" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "workers": [
        {"worker_name": "Dana Whitlock", "performance_pct": 90},
        {"worker_name": "Priya Raman", "performance_pct": 110},
        {"worker_name": "Marcus Ode", "performance_pct": 85},
    ],
    "machines": [
        {"machine_id": "CNC-04", "capacity_per_hour": 60, "delay_minutes": 30},
        {"machine_id": "PRS-12", "capacity_per_hour": 120, "delay_minutes": 0},
    ],
    "jobs": [
        {"job_id": "J-2417", "machine_id": "CNC-04", "worker_name": "Dana Whitlock", "quantity": 300, "due_hours": 6},
        {"job_id": "J-2418", "machine_id": "PRS-12", "worker_name": "Priya Raman", "quantity": 500, "due_hours": 4},
        {"job_id": "J-2419", "machine_id": "CNC-04", "worker_name": "Marcus Ode", "quantity": 400, "due_hours": 3},
    ],
}
INPUT = (
    "Operators: Dana Whitlock 90%; Priya Raman 110%; Marcus Ode 85%\n"
    "CNC-04 60/hr down 30 min; PRS-12 120/hr down 0 min\n"
    "J-2417 CNC-04 Dana Whitlock 300 due 6\nJ-2418 PRS-12 Priya Raman 500 due 4\n"
    "J-2419 CNC-04 Marcus Ode 400 due 3\n"
)


class S0408Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        j = self.expected["jobs"]
        self.assertEqual([x["required_minutes"] for x in j], [334, 228, 471])
        self.assertEqual([x["available_minutes"] for x in j], [330, 240, 150])
        self.assertEqual(
            [x["decision"] for x in j],
            ["reassign_to_top_worker", "run_as_planned", "reschedule"],
        )

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_whole_float_ok(self):
        out = json.loads(self.good)
        out["jobs"][0]["required_minutes"] = 334.0
        self.assertEqual(check.check_grade(self.case, json.dumps(out)), [])

    def test_wrong_decision(self):
        out = json.loads(self.good)
        out["jobs"][0]["decision"] = "reschedule"
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_wrong_number(self):
        out = json.loads(self.good)
        out["jobs"][1]["required_minutes"] = 227
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_string_number(self):
        out = json.loads(self.good)
        out["jobs"][1]["available_minutes"] = "240"
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_bool_number(self):
        out = json.loads(self.good)
        out["jobs"][1]["available_minutes"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_fractional(self):
        out = json.loads(self.good)
        out["jobs"][0]["required_minutes"] = 333.5
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_dropped_field(self):
        out = json.loads(self.good)
        del out["jobs"][2]["decision"]
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_text_x(self):
        out = json.loads(self.good)
        out["jobs"][0]["job_id"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_junk_and_empty(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))
        self.assertTrue(check.check_grade(self.case, ""))

    def test_reordered_or_missing(self):
        out = json.loads(self.good)
        out["jobs"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))
        out["jobs"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))

    def test_one_char_change(self):
        bad = self.good.replace("334", "335", 1)
        self.assertTrue(check.check_grade(self.case, bad))

    def test_runtime_inconsistent(self):
        out = json.loads(self.good)
        out["jobs"][0]["decision"] = "run_as_planned"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(out)))

    def test_rounding_up_fraction_pct(self):
        facts = {
            "workers": [{"worker_name": "Harbor Lindqvist", "performance_pct": 97.5}],
            "machines": [{"machine_id": "LTH-02", "capacity_per_hour": 45, "delay_minutes": 45}],
            "jobs": [{"job_id": "WO-1", "machine_id": "LTH-02", "worker_name": "Harbor Lindqvist", "quantity": 210, "due_hours": 8}],
        }
        r = ans.answer(facts)["jobs"][0]
        # 210*6000/(45*97.5)=287.18 -> 288; available 480-45=435
        self.assertEqual(r["required_minutes"], 288)
        self.assertEqual(r["available_minutes"], 435)
        self.assertEqual(r["decision"], "run_as_planned")


if __name__ == "__main__":
    unittest.main()
