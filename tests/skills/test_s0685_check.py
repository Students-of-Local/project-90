import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0685" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "school": "Willow Creek Elementary",
    "records": [
        {"student": "Ana Petrova", "birth_certificate": "on_file", "immunization": "on_file", "emergency_contact": "on_file", "days_enrolled": 120, "days_present": 114, "days_absent": 6},
        {"student": "Ben Okafor", "birth_certificate": "on_file", "immunization": "expired", "emergency_contact": "on_file", "days_enrolled": 120, "days_present": 110, "days_absent": 12},
        {"student": "Li Wei Chen", "birth_certificate": "missing", "immunization": "expired", "emergency_contact": "missing", "days_enrolled": 90, "days_present": 88, "days_absent": 2},
        {"student": "Tom Hadley", "birth_certificate": "on_file", "immunization": "on_file", "emergency_contact": "on_file", "days_enrolled": 90, "days_present": 80, "days_absent": 6},
    ],
}
INPUT = (
    "Willow Creek Elementary - Student Records Audit\n"
    "| Student | Birth cert | Immunization | Emergency contact | Enrolled | Present | Absent |\n"
    "| Ana Petrova | received | verified | on file | 120 | 114 | 6 |\n"
    "| Ben Okafor | on file | expired | received | 120 | 110 | 12 |\n"
    "| Li Wei Chen | missing | lapsed | blank | 90 | 88 | 2 |\n"
    "| Tom Hadley | verified | on file | received | 90 | 80 | 6 |\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0685(unittest.TestCase):
    def test_answer_values(self):
        acts = [r["action"] for r in EXPECTED["records"]]
        self.assertEqual(acts, ["no_action", "correct_and_request", "request_documents", "correct_attendance"])
        self.assertEqual(EXPECTED["flagged_count"], 3)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_float_whole_int_passes(self):
        o = copy.deepcopy(EXPECTED)
        o["flagged_count"] = 3.0
        self.assertEqual(check.check_grade(CASE, json.dumps(o)), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " extra"))

    def test_dropped_field(self):
        o = copy.deepcopy(EXPECTED)
        del o["flagged_count"]
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))
        o = copy.deepcopy(EXPECTED)
        del o["records"][0]["action"]
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_first_text_x(self):
        o = copy.deepcopy(EXPECTED)
        o["school"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_wrong_types(self):
        o = copy.deepcopy(EXPECTED)
        o["flagged_count"] = "3"
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))
        o = copy.deepcopy(EXPECTED)
        o["records"][1]["problem_count"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))
        o = copy.deepcopy(EXPECTED)
        o["records"][1]["problem_count"] = 1.5
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_wrong_values(self):
        o = copy.deepcopy(EXPECTED)
        o["records"][3]["attendance_check"] = "matches"
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))
        o = copy.deepcopy(EXPECTED)
        o["records"][2]["problem_count"] = 2
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))
        o = copy.deepcopy(EXPECTED)
        o["records"][0]["student"] = "Ana Petrov"
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_reordered_or_short(self):
        o = copy.deepcopy(EXPECTED)
        o["records"] = o["records"][:-1]
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))
        o = copy.deepcopy(EXPECTED)
        o["records"].reverse()
        self.assertTrue(check.check_grade(CASE, json.dumps(o)))

    def test_inconsistent_action_runtime(self):
        o = copy.deepcopy(EXPECTED)
        o["records"][0]["action"] = "request_documents"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
