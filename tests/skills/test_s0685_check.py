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
    "student_name": "Mia Calder Ross",
    "records": [
        {"item": "Immunization Record", "authority": "law", "entries_required": 2, "entries_on_file": 2, "source_check": "matches_source"},
        {"item": "Attendance Register", "authority": "regulation", "entries_required": 180, "entries_on_file": 171, "source_check": "matches_source"},
        {"item": "Parent Contact Form", "authority": "district_policy", "entries_required": 1, "entries_on_file": 1, "source_check": "mismatch"},
        {"item": "Health Screening Form", "authority": "law", "entries_required": 1, "entries_on_file": 0, "source_check": "matches_source"},
    ],
}
INPUT = (
    "STUDENT CUMULATIVE FILE AUDIT - Lakeview Elementary\n"
    "Student: Mia Calder Ross\n"
    "Immunization Record | state law | 2 | 2 | matches source document\n"
    "Attendance Register | administrative regulation | 180 | 171 | matches source document\n"
    "Parent Contact Form | district policy | 1 | 1 | does not match source\n"
    "Health Screening Form | federal law | 1 | 0 | matches source document\n"
)


class T(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        acts = [r["action"] for r in self.expected["records"]]
        self.assertEqual(acts, ["keep_as_is", "complete_entry", "correct_entry", "request_missing"])
        pris = [r["priority"] for r in self.expected["records"]]
        self.assertEqual(pris, ["none", "high", "normal", "high"])
        self.assertEqual(self.expected["items_needing_action"], 3)
        self.assertEqual(self.expected["file_result"], "needs_action")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_compliant_file(self):
        facts = {"student_name": "Daniel Okoro Reyes", "records": [
            {"item": "Enrollment Form", "authority": "district_policy", "entries_required": 1, "entries_on_file": 3, "source_check": "matches_source"}]}
        exp = ans.answer(facts)
        self.assertEqual(exp["file_result"], "compliant")
        case = {"input": "Student: Daniel Okoro Reyes\nEnrollment Form | district policy | 1 | 3 | matches source", "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])

    def _bad(self, mutate):
        o = copy.deepcopy(self.expected)
        mutate(o)
        return json.dumps(o)

    def test_bad_outputs_fail(self):
        def drop(o):
            del o["file_result"]

        def name_x(o):
            o["student_name"] = "x"

        def num_str(o):
            o["items_needing_action"] = "3"

        def wrong_action(o):
            o["records"][1]["action"] = "correct_entry"

        def wrong_pri(o):
            o["records"][2]["priority"] = "high"

        def count(o):
            o["items_needing_action"] = 4

        def item_char(o):
            o["records"][0]["item"] = "Immunization Recorx"

        def fewer(o):
            o["records"].pop()

        def boolean(o):
            o["items_needing_action"] = True

        for m in (drop, name_x, num_str, wrong_action, wrong_pri, count, item_char, fewer, boolean):
            self.assertTrue(check.check_grade(self.case, self._bad(m)), m.__name__)
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_whole_float_ok(self):
        o = copy.deepcopy(self.expected)
        o["items_needing_action"] = 3.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])


if __name__ == "__main__":
    unittest.main()
