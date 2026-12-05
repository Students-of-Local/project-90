import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0872" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade

INPUT = (
    "SPEECH-LANGUAGE THERAPY DATA SHEET\nClient: Client MR-2041\n"
    "Objective 1: Produce /s/ in word-initial position\n"
    "Criterion: 80% across 3 consecutive sessions Baseline: 40%\n"
    "Objective 2: Follow two-step directions\n"
)

FACTS = {
    "client_id": "Client MR-2041",
    "objectives": [
        {"label": "Produce /s/ in word-initial position", "target_percent": 80,
         "required_sessions": 3, "baseline_percent": 40,
         "sessions": [
             {"session_date": "2025-02-03", "session_status": "data_taken", "trials_correct": 14, "trials_total": 20},
             {"session_date": "2025-02-10", "session_status": "data_taken", "trials_correct": 17, "trials_total": 20},
             {"session_date": "2025-02-12", "session_status": "no_data", "trials_correct": 0, "trials_total": 0},
             {"session_date": "2025-02-17", "session_status": "data_taken", "trials_correct": 17, "trials_total": 20},
             {"session_date": "2025-02-24", "session_status": "data_taken", "trials_correct": 18, "trials_total": 20}]},
        {"label": "Follow two-step directions", "target_percent": 90,
         "required_sessions": 2, "baseline_percent": 50,
         "sessions": [
             {"session_date": "2025-02-03", "session_status": "data_taken", "trials_correct": 6, "trials_total": 12},
             {"session_date": "2025-02-10", "session_status": "data_taken", "trials_correct": 8, "trials_total": 12}]},
    ],
}

EXPECTED = {
    "client_id": "Client MR-2041",
    "objectives_met": 1,
    "overall_status": "some_met",
    "objectives": [
        {"label": "Produce /s/ in word-initial position", "sessions_with_data": 4,
         "latest_percent": 90, "consecutive_at_criterion": 3, "status": "met",
         "next_step": "close_objective"},
        {"label": "Follow two-step directions", "sessions_with_data": 2,
         "latest_percent": 67, "consecutive_at_criterion": 0, "status": "progressing",
         "next_step": "continue_plan"},
    ],
}

CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0872(unittest.TestCase):
    def test_answer_matches_expected(self):
        self.assertEqual(answer_mod.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_float_whole_number_passes(self):
        out = copy.deepcopy(EXPECTED)
        out["objectives"][0]["latest_percent"] = 90.0
        self.assertEqual(check_grade(CASE, json.dumps(out)), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " x"))

    def test_wrong_status_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["objectives"][1]["status"] = "no_change"
        bad["objectives"][1]["next_step"] = "flag_for_slp"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_latest_percent_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["objectives"][1]["latest_percent"] = 66
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["objectives"][0]["sessions_with_data"] = "4"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bool_instead_of_int_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["objectives_met"] = True
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad["overall_status"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["client_id"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_label_char_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["objectives"][1]["label"] = "Follow two-step direction"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_inconsistent_overall_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["overall_status"] = "all_met"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_no_data_case(self):
        facts = {"client_id": "Client TB-7710", "objectives": [
            {"label": "Name 10 common objects", "target_percent": 70, "required_sessions": 2,
             "baseline_percent": 60,
             "sessions": [{"session_date": "2025-03-04", "session_status": "no_data",
                           "trials_correct": 0, "trials_total": 0}]}]}
        exp = answer_mod.answer(facts)
        self.assertEqual(exp["objectives"][0]["status"], "not_assessed")
        self.assertEqual(exp["overall_status"], "none_met")
        case = {"input": "Client TB-7710 Name 10 common objects", "expected": exp}
        self.assertEqual(check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
