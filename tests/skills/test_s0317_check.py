import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0317" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANSWER = _load("answer")

FACTS = {
    "build_label": "Build 0.9.4-rc2",
    "qa_lead": "Priya Raman",
    "features": [
        {"feature_id": "FT-204", "area": "combat", "change_type": "new", "platform_count": 3, "open_crash_bugs": 0},
        {"feature_id": "FT-211", "area": "multiplayer", "change_type": "modified", "platform_count": 2, "open_crash_bugs": 2},
        {"feature_id": "FT-219", "area": "menus", "change_type": "bugfix", "platform_count": 3, "open_crash_bugs": 0},
    ],
}
INPUT = (
    "To: QA - attn Priya Raman, QA Lead\nSubject: Specs for Build 0.9.4-rc2\n"
    "| FT-204 | Shield bash | combat | new feature | 3 | 0 |\n"
    "| FT-211 | Lobby timeout | matchmaking | modified | 2 | 2 |\n"
    "| FT-219 | Pause menu fix | menus | bugfix | 3 | 0 |\n"
)


class S0317Test(unittest.TestCase):
    def setUp(self):
        self.expected = ANSWER.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([s["priority"] for s in e["specs"]], ["P2", "P1", "P3"])
        self.assertEqual([s["test_passes"] for s in e["specs"]], [3, 4, 3])
        self.assertEqual(e["total_test_passes"], 10)
        self.assertEqual(e["p1_count"], 1)

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])
        self.assertEqual(CHECK.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_float_whole_ok(self):
        o = json.loads(self.good)
        o["p1_count"] = 1.0
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(o)), [])

    def test_empty(self):
        self.assertTrue(CHECK.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(CHECK.check_grade(self.case, self.good + " extra"))

    def test_dropped_field(self):
        o = json.loads(self.good)
        del o["p1_count"]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))

    def test_first_text_x(self):
        o = json.loads(self.good)
        o["build_label"] = "x"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))

    def test_wrong_type(self):
        o = json.loads(self.good)
        o["total_test_passes"] = "10"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["specs"][0]["test_passes"] = True
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))

    def test_one_char_change(self):
        o = json.loads(self.good)
        o["specs"][1]["feature_id"] = "FT-212"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["qa_lead"] = "Priya Ramam"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))

    def test_wrong_priority_and_team(self):
        o = json.loads(self.good)
        o["specs"][0]["priority"] = "P1"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["specs"][2]["qa_team"] = "gameplay_qa"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))

    def test_wrong_total_runtime(self):
        o = json.loads(self.good)
        o["total_test_passes"] = 11
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(o)))

    def test_missing_spec(self):
        o = json.loads(self.good)
        o["specs"] = o["specs"][:2]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
