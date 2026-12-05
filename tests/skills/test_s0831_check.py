import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0831" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS = {
    "measurements": [
        {"label": "IVSd", "kind": "wall_thickness", "value": 13, "ref_low": 6, "ref_high": 10},
        {"label": "LVPWd", "kind": "wall_thickness", "value": 10, "ref_low": 6, "ref_high": 10},
        {"label": "Left Atrium Diameter", "kind": "chamber_size", "value": 25.5, "ref_low": 27, "ref_high": 38},
    ]
}
INPUT = ("Wall thickness (mm)\nIVSd | 13 | 6 - 10\nLVPWd | 10 | 6 - 10\n"
         "Chamber dimensions (mm)\nLeft Atrium Diameter | 25.5 | 27 - 38\n")


class TestS0831(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        st = [f["status"] for f in self.expected["findings"]]
        self.assertEqual(st, ["above_range", "within_range", "below_range"])
        self.assertEqual(self.expected["abnormal_count"], 2)
        self.assertEqual(self.expected["overall"], "abnormal_found")

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_runtime(INPUT, self.good), [])

    def test_float_whole_count_ok(self):
        o = json.loads(self.good)
        o["abnormal_count"] = 2.0
        self.assertEqual(check_grade(self.case, json.dumps(o)), [])

    def test_empty(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_fenced(self):
        self.assertTrue(check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_junk_appended(self):
        self.assertTrue(check_grade(self.case, self.good + " extra"))

    def test_missing_field(self):
        o = json.loads(self.good)
        del o["overall"]
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_wrong_status(self):
        o = json.loads(self.good)
        o["findings"][1]["status"] = "above_range"
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_label_x(self):
        o = json.loads(self.good)
        o["findings"][0]["label"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_count_string(self):
        o = json.loads(self.good)
        o["abnormal_count"] = "2"
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_count_bool(self):
        o = json.loads(self.good)
        o["abnormal_count"] = True
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_wrong_overall(self):
        o = json.loads(self.good)
        o["overall"] = "all_within_range"
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_dropped_finding(self):
        o = json.loads(self.good)
        o["findings"].pop()
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_label_char_changed(self):
        o = json.loads(self.good)
        o["findings"][2]["label"] = "Left Atrium Diametes"
        self.assertTrue(check_grade(self.case, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
