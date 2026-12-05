import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0794" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "procedures": [
        {"accession": "RAD-5521", "procedure": "Ultrasound-guided Thyroid FNA", "procedure_date": "2025-03-14",
         "performance": "completed_as_planned", "fluoro_minutes": 0, "interpretation": "indeterminate",
         "outcome": "no_complication"},
        {"accession": "RAD-5522", "procedure": "CT-guided Lung Biopsy", "procedure_date": "2025-03-14",
         "performance": "completed_modified", "fluoro_minutes": 30, "interpretation": "suspicious",
         "outcome": "major_complication"},
        {"accession": "IR-90417", "procedure": "Fluoroscopic Lumbar Puncture", "procedure_date": "2025-03-15",
         "performance": "not_completed", "fluoro_minutes": 29.9, "interpretation": "normal",
         "outcome": "no_complication"},
    ]
}

INPUT = (
    "IR SUITE 2 LOG\n"
    "1) Acc RAD-5521 | 2025-03-14 | Ultrasound-guided Thyroid FNA; fluoro 0 min; technically successful; indeterminate; no immediate complication\n"
    "2) Acc RAD-5522 | 2025-03-14 | CT-guided Lung Biopsy; fluoro 30 min; completed with technique change; suspicious for malignancy; major complication\n"
    "3) Acc IR-90417 | 2025-03-15 | Fluoroscopic Lumbar Puncture; fluoro 29.9 min; aborted; unremarkable; no immediate complication\n"
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_rules(self):
        e = self.expected["entries"]
        self.assertEqual(e[0]["follow_up"], "within_30_days")
        self.assertEqual(e[1]["dose_review"], "required")
        self.assertEqual(e[1]["follow_up"], "within_24_hours")
        self.assertEqual(e[2]["dose_review"], "not_required")
        self.assertEqual(e[2]["follow_up"], "within_1_week")
        self.assertEqual(self.expected["complications_documented"], 1)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_not_json(self):
        self.assertTrue(check.check_grade(self.case, "All procedures went fine."))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad["entries"][0]["outcome"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_enum(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][1]["interpretation"] = "benign"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_dose(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][1]["dose_review"] = "not_required"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][0]["accession"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][2]["procedure"] = "Fluoroscopic Lumbar Puncturf"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type(self):
        bad = copy.deepcopy(self.expected)
        bad["procedures_documented"] = "3"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad2 = copy.deepcopy(self.expected)
        bad2["complications_documented"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad2)))

    def test_missing_entry(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_float_whole_ok(self):
        ok = copy.deepcopy(self.expected)
        ok["procedures_documented"] = 3.0
        self.assertEqual(check.check_grade(self.case, json.dumps(ok)), [])


if __name__ == "__main__":
    unittest.main()
