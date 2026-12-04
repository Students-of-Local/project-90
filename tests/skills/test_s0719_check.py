import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0719" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "major_cost_limit": 1500,
    "items": [
        {"equipment": "Main Stage Mixer", "supervisor": "Dana Ortiz", "repair_type": "replacement", "estimated_cost": 4200, "service_status": "out_of_service"},
        {"equipment": "Hall B Projector", "supervisor": "Lee Park", "repair_type": "part_swap", "estimated_cost": 180, "service_status": "in_service"},
        {"equipment": "Camera Rig North", "supervisor": "Dana Ortiz", "repair_type": "component_repair", "estimated_cost": 1500, "service_status": "in_service"},
        {"equipment": "Rack Amp Two", "supervisor": "Lee Park", "repair_type": "adjustment", "estimated_cost": 60, "service_status": "out_of_service"},
    ],
}
INPUT = (
    "Repair policy: major when estimate is USD 1500 or more.\n"
    "Main Stage Mixer | Dana Ortiz | unit replacement | USD 4200 | out of service\n"
    "Hall B Projector | Lee Park | swap part | USD 180 | still in service\n"
    "Camera Rig North | Dana Ortiz | bench repair | USD 1500 | still in service\n"
    "Rack Amp Two | Lee Park | adjustment | USD 60 | out of service\n"
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        d = [n["decision"] for n in self.expected["notices"]]
        self.assertEqual(d, ["notify_urgent", "no_notice", "notify_routine", "no_notice"])

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_fenced_fails(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["notices"][2]["decision"] = "no_notice"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_urgent_vs_routine_fails(self):
        bad = json.loads(self.good)
        bad["notices"][0]["decision"] = "notify_routine"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = json.loads(self.good)
        bad["notices"][0]["equipment"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["notices"][1]["supervisor"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(self.good)
        bad["notices"][1]["decision"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        self.assertTrue(check.check_grade(self.case, json.dumps({"notices": "none"})))

    def test_char_change_fails(self):
        bad = json.loads(self.good)
        bad["notices"][3]["supervisor"] = "Lee Parx"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_missing_item_fails(self):
        bad = json.loads(self.good)
        bad["notices"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_reorder_fails(self):
        bad = json.loads(self.good)
        bad["notices"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
