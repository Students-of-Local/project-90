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
    "supervisor": "Dana Whitlock",
    "threshold": 3000,
    "items": [
        {"equipment": "Studio B Mixing Console SSL-9", "condition": "failed", "estimate": 4200},
        {"equipment": "Cam 3 Tripod Head", "condition": "cosmetic", "estimate": 90},
        {"equipment": "Rack 2 Power Amp PA-40", "condition": "safety_hazard", "estimate": 350},
        {"equipment": "Lobby Projector HP-7", "condition": "degraded", "estimate": 3000},
        {"equipment": "Lav Mic Kit 12", "condition": "failed", "estimate": 240},
    ],
}
INPUT = (
    "HARBOR THEATER AV SHOP - REPAIR LOG\n"
    "Policy: major when estimate is $3,000 or more, or safety hazard. Notify Supervisor Dana Whitlock.\n"
    "| Studio B Mixing Console SSL-9 | no output | 4,200 |\n"
    "| Cam 3 Tripod Head | scuffed | 90 |\n"
    "| Rack 2 Power Amp PA-40 | burning smell | 350 |\n"
    "| Lobby Projector HP-7 | intermittent | 3,000 |\n"
    "| Lav Mic Kit 12 | dead | 240 |\n"
)


class TestS0719(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        reasons = [i["reason"] for i in self.expected["items"]]
        self.assertEqual(reasons, ["cost_over_threshold", "none", "safety_hazard", "cost_over_threshold", "none"])
        self.assertEqual(self.expected["notify_count"], 3)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_float_whole_count_passes(self):
        d = json.loads(self.good)
        d["notify_count"] = 3.0
        self.assertEqual(check.check_grade(self.case, json.dumps(d)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_wrong_reason_fails(self):
        d = json.loads(self.good)
        d["items"][3]["reason"] = "none"
        d["items"][3]["notify"] = "no"
        d["notify_count"] = 2
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_dropped_field_fails(self):
        d = json.loads(self.good)
        del d["notify_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_text_field_x_fails(self):
        d = json.loads(self.good)
        d["supervisor"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_type_fails(self):
        d = json.loads(self.good)
        d["notify_count"] = "3"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = json.loads(self.good)
        d["notify_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_one_char_change_fails(self):
        d = json.loads(self.good)
        d["items"][0]["equipment"] = "Studio B Mixing Console SSL-8"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_reordered_fails(self):
        d = json.loads(self.good)
        d["items"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_inconsistent_notify_fails_runtime(self):
        d = json.loads(self.good)
        d["items"][1]["notify"] = "yes"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
