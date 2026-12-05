import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0831" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

REPORT = (
    "Lakeview Heart Clinic - Transthoracic Echocardiogram\n"
    "Study ID: ECHO-4471    Sex: Female    Age: 63\n"
    "IVSd 11 mm\nLVPWd 0.9 cm\nLVIDd 49 mm\nLVIDs 3.6 cm\n"
    "LA diameter 41 mm\nRV basal diameter 38 mm\n"
)
FACTS = {
    "study_id": "ECHO-4471",
    "sex": "female",
    "measurements": [
        {"structure": "IVSd", "value": 11, "unit": "mm"},
        {"structure": "LVPWd", "value": 0.9, "unit": "cm"},
        {"structure": "LVIDd", "value": 49, "unit": "mm"},
        {"structure": "LVIDs", "value": 3.6, "unit": "cm"},
        {"structure": "LA diameter", "value": 41, "unit": "mm"},
        {"structure": "RV basal diameter", "value": 38, "unit": "mm"},
    ],
}


class T(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": REPORT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["abnormal_count"], 3)
        self.assertEqual(e["pattern"], "wall_and_chamber")
        self.assertEqual([f["status"] for f in e["findings"]],
                         ["high", "normal", "normal", "high", "high", "normal"])
        self.assertEqual(e["findings"][1]["value_mm"], 9.0)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(REPORT, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_and_junk(self):
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_wrong_status(self):
        bad = json.loads(self.good)
        bad["findings"][1]["status"] = "high"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_value_same_status(self):
        bad = json.loads(self.good)
        bad["findings"][2]["value_mm"] = 49.1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_cm_not_converted(self):
        bad = json.loads(self.good)
        bad["findings"][3]["value_mm"] = 3.6
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_and_type(self):
        bad = json.loads(self.good)
        del bad["pattern"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["abnormal_count"] = "3"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["findings"][0]["value_mm"] = "11"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_changes(self):
        bad = json.loads(self.good)
        bad["study_id"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["study_id"] = "ECHO-4472"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_male_boundary(self):
        facts = {"study_id": "E-1", "sex": "male",
                 "measurements": [{"structure": "LVIDd", "value": 5.8, "unit": "cm"},
                                  {"structure": "IVSd", "value": 5, "unit": "mm"}]}
        e = ans.answer(facts)
        self.assertEqual([f["status"] for f in e["findings"]], ["normal", "low"])
        self.assertEqual(e["pattern"], "wall_only")
        case = {"input": "Study ID: E-1 Sex: Male LVIDd IVSd", "expected": e}
        self.assertEqual(check.check_grade(case, json.dumps(e)), [])


if __name__ == "__main__":
    unittest.main()
