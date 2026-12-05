import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0946" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade

INPUT = (
    "DAILY CARE LOG - Harbor Kennels\n"
    "Animal: Juno (Labrador Retriever)   Date: 2026-03-14\n"
    "Weight: yesterday 28.0 kg, today 26.4 kg\n"
    "Meals: 07:30 offered 400 g, ate 400 g; 17:30 offered 400 g, ate 150 g\n"
    "Notes: 08:10 limping on rear left; 10:00 sat on cue 5 of 5\n"
)
FACTS = {
    "animal_name": "Juno",
    "species": "Labrador Retriever",
    "record_date": "2026-03-14",
    "previous_weight_kg": 28.0,
    "current_weight_kg": 26.4,
    "meals": [{"offered_g": 400, "eaten_g": 400}, {"offered_g": 400, "eaten_g": 150}],
    "notes": [{"observation": "lameness"}, {"observation": "cue_response"}],
}
EXPECTED = {
    "animal_name": "Juno",
    "species": "Labrador Retriever",
    "record_date": "2026-03-14",
    "weight_change_kg": -1.6,
    "weight_status": "loss",
    "intake_percent": 69,
    "intake_status": "reduced",
    "observations": [
        {"record_type": "health", "flag": "follow_up"},
        {"record_type": "behavior", "flag": "routine"},
    ],
    "next_step": "escalate",
}
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0946(unittest.TestCase):
    def test_answer_matches_expected(self):
        self.assertEqual(answer_mod.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_whole_float_for_integer_passes(self):
        out = dict(EXPECTED, intake_percent=69.0)
        self.assertEqual(check_grade(CASE, json.dumps(out)), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " junk"))

    def test_dropped_field_fails(self):
        out = dict(EXPECTED)
        del out["species"]
        self.assertTrue(check_grade(CASE, json.dumps(out)))

    def test_first_text_x_fails(self):
        out = dict(EXPECTED, animal_name="x")
        self.assertTrue(check_grade(CASE, json.dumps(out)))

    def test_string_number_fails(self):
        out = dict(EXPECTED, intake_percent="69")
        self.assertTrue(check_grade(CASE, json.dumps(out)))

    def test_wrong_weight_change_fails(self):
        out = dict(EXPECTED, weight_change_kg=-1.5)
        self.assertTrue(check_grade(CASE, json.dumps(out)))

    def test_wrong_percent_fails(self):
        out = dict(EXPECTED, intake_percent=68)
        self.assertTrue(check_grade(CASE, json.dumps(out)))

    def test_wrong_flag_fails(self):
        out = json.loads(json.dumps(EXPECTED))
        out["observations"][1]["flag"] = "follow_up"
        self.assertTrue(check_grade(CASE, json.dumps(out)))

    def test_missing_observation_fails(self):
        out = json.loads(json.dumps(EXPECTED))
        out["observations"] = out["observations"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(out)))

    def test_inconsistent_next_step_fails(self):
        out = dict(EXPECTED, next_step="routine")
        self.assertTrue(check_grade(CASE, json.dumps(out)))

    def test_bad_date_fails(self):
        out = dict(EXPECTED, record_date="2026-03-15")
        self.assertTrue(check_grade(CASE, json.dumps(out)))

    def test_runtime_gives_fix_lines(self):
        fixes = check.check_runtime(INPUT, json.dumps(dict(EXPECTED, intake_status="full")))
        self.assertTrue(fixes and fixes[0].startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
