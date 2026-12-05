import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0715" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS = {
    "home_team": "Harbor City Hawks",
    "away_team": "Quillon Falls Otters",
    "plays": [
        {"player": "Dana Ortiz", "side": "home", "play": "three_point_basket"},
        {"player": "Lee Park", "side": "away", "play": "free_throw"},
        {"player": "Sam Reyes", "side": "home", "play": "foul"},
        {"player": "Lee Park", "side": "away", "play": "two_point_basket"},
        {"player": "Dana Ortiz", "side": "home", "play": "two_point_basket"},
        {"player": "Kim Lowe", "side": "away", "play": "foul"},
    ],
}
INPUT = (
    "GAME SCORE SHEET - Basketball\n"
    "Home: Harbor City Hawks    Visitor: Quillon Falls Otters\n"
    "Q1 | Home | #4 Dana Ortiz | 3-pt basket\n"
    "Q1 | Visitor | #9 Lee Park | free throw\n"
    "Q1 | Home | #12 Sam Reyes | personal foul\n"
    "Q2 | Visitor | #9 Lee Park | 2-pt basket\n"
    "Q2 | Home | #4 Dana Ortiz | two-point basket\n"
    "Q2 | Visitor | #7 Kim Lowe | foul\n"
)
EXPECTED = answer_mod.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class S0715Check(unittest.TestCase):
    def test_answer_values(self):
        self.assertEqual(EXPECTED["home_points"], 5)
        self.assertEqual(EXPECTED["away_points"], 3)
        self.assertEqual(EXPECTED["home_fouls"], 1)
        self.assertEqual(EXPECTED["away_fouls"], 1)
        self.assertEqual(EXPECTED["winner"], "home")

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " x"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad["winner"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_text_field_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["home_team"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["home_points"] = "5"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad["home_points"] = True
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["away_points"] = 4
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_points_for_play_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["events"][0]["points"] = 2
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_char_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["events"][1]["player"] = "Lee Parl"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_event_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["events"].pop()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_whole_float_ok_for_integer(self):
        ok = copy.deepcopy(EXPECTED)
        ok["home_points"] = 5.0
        self.assertEqual(check_grade(CASE, json.dumps(ok)), [])
        bad = copy.deepcopy(EXPECTED)
        bad["home_points"] = 5.4
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_tie_and_football(self):
        facts = {
            "home_team": "Ridge Valley Wolves",
            "away_team": "Oak Point Bears",
            "plays": [
                {"player": "Tess Moran", "side": "away", "play": "touchdown"},
                {"player": "Ben Ito", "side": "away", "play": "extra_point"},
                {"player": "Cal Ruiz", "side": "home", "play": "field_goal"},
                {"player": "Jo Vega", "side": "home", "play": "foul"},
                {"player": "Cal Ruiz", "side": "home", "play": "safety"},
            ],
        }
        exp = answer_mod.answer(facts)
        self.assertEqual(exp["winner"], "away")
        text = "Ridge Valley Wolves (home) vs Oak Point Bears (visitor) Tess Moran Ben Ito Cal Ruiz Jo Vega"
        case = {"input": text, "expected": exp}
        self.assertEqual(check_grade(case, json.dumps(exp)), [])
        bad = copy.deepcopy(exp)
        bad["winner"] = "home"
        self.assertTrue(check_grade(case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
