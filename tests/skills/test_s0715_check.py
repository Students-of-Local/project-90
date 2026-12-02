import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0715" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS = {
    "game_id": "G-2041",
    "home_team": "Harbor Hawks",
    "away_team": "Cedar Owls",
    "plays": [
        {"side": "home", "score_type": "field_goal", "status": "counted"},
        {"side": "away", "score_type": "three_pointer", "status": "counted"},
        {"side": "home", "score_type": "free_throw", "status": "counted"},
        {"side": "away", "score_type": "field_goal", "status": "waived"},
        {"side": "home", "score_type": "three_pointer", "status": "counted"},
    ],
}
INPUT = (
    "Game G-2041 | HOME: Harbor Hawks | AWAY: Cedar Owls\n"
    "1. HOME FG good\n2. AWAY 3PT good\n3. HOME FT good\n"
    "4. AWAY FG waved off\n5. HOME 3PT good\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0715(unittest.TestCase):
    def test_answer_values(self):
        self.assertEqual(EXPECTED["home_points"], 6)
        self.assertEqual(EXPECTED["away_points"], 3)
        self.assertEqual(EXPECTED["margin"], 3)
        self.assertEqual(EXPECTED["result"], "home_win")

    def test_tie(self):
        f = dict(FACTS)
        f["plays"] = [
            {"side": "away", "score_type": "field_goal", "status": "counted"},
            {"side": "home", "score_type": "field_goal", "status": "counted"},
        ]
        a = ans.answer(f)
        self.assertEqual(a["result"], "tie")
        self.assertEqual(a["margin"], 0)

    def test_valid_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check_grade(CASE, out), [])
        self.assertEqual(check_runtime(INPUT, out), [])

    def test_fenced_passes(self):
        out = "```json\n" + json.dumps(EXPECTED) + "\n```"
        self.assertEqual(check_grade(CASE, out), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_missing_field_fails(self):
        bad = dict(EXPECTED)
        del bad["margin"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = dict(EXPECTED)
        bad["game_id"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(EXPECTED)
        bad["home_points"] = "6"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))
        bad = dict(EXPECTED)
        bad["home_points"] = 6.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))
        bad = dict(EXPECTED)
        bad["margin"] = True
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_number_fails(self):
        bad = dict(EXPECTED)
        bad["away_points"] = 5
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_inconsistent_result_fails(self):
        bad = dict(EXPECTED)
        bad["result"] = "away_win"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " done"))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED)
        bad["note"] = "ok"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_char_change_fails(self):
        out = json.dumps(EXPECTED).replace("Harbor", "Harbar")
        self.assertTrue(check_grade(CASE, out))


if __name__ == "__main__":
    unittest.main()
