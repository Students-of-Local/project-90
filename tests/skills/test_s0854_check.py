import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "s0854" / "scripts"


def _load(name, fname):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / fname)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("s0854_check", "check.py")
ANS = _load("s0854_answer", "answer.py")

FACTS = {
    "orders": [
        {"order_no": "ORD-30511", "region": "brain", "contrast": "with", "laterality": "not_stated",
         "code_written": "70552", "signed": "yes", "patient_match": "yes", "implant": "none", "egfr": 92},
        {"order_no": "ORD-30512", "region": "knee", "contrast": "without", "laterality": "not_stated",
         "code_written": "73721", "signed": "yes", "patient_match": "yes", "implant": "mr_conditional", "egfr": 41},
        {"order_no": "ORD-30513", "region": "abdomen", "contrast": "with_and_without", "laterality": "not_stated",
         "code_written": "74181", "signed": "yes", "patient_match": "yes", "implant": "none", "egfr": 25},
        {"order_no": "ORD-30514", "region": "lumbar_spine", "contrast": "with", "laterality": "not_stated",
         "code_written": "72149", "signed": "yes", "patient_match": "yes", "implant": "none", "egfr": 30},
    ]
}


def make_input(facts):
    lines = ["Harbor Imaging Center - MRI worklist"]
    for o in facts["orders"]:
        lines.append("%s | signed=%s | match=%s | %s %s | side %s | CPT %s | implant %s | eGFR %d" % (
            o["order_no"], o["signed"], o["patient_match"], o["region"], o["contrast"],
            o["laterality"], o["code_written"], o["implant"], o["egfr"]))
    return "\n".join(lines)


class TestS0854(unittest.TestCase):
    def setUp(self):
        self.expected = ANS.answer(FACTS)
        self.case = {"input": make_input(FACTS), "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        reasons = [o["reason"] for o in self.expected["orders"]]
        self.assertEqual(reasons, ["none", "laterality_missing", "code_mismatch", "none"])
        self.assertEqual(self.expected["orders"][2]["correct_code"], "74183")
        self.assertEqual(self.expected["orders"][3]["egfr_check"], "ok")

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])
        self.assertEqual(CHECK.check_runtime(self.case["input"], self.good), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(CHECK.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(CHECK.check_grade(self.case, self.good + " done"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["orders"][0]["reason"]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["orders"][0]["order_no"] = "x"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["orders"][1]["signed"] = True
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_wrong_reason_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["orders"][1]["reason"] = "none"
        bad["orders"][1]["decision"] = "confirm"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_decision_fails_runtime(self):
        bad = copy.deepcopy(self.expected)
        bad["orders"][2]["decision"] = "confirm"
        self.assertTrue(CHECK.check_runtime(self.case["input"], json.dumps(bad)))

    def test_wrong_lookup_code_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["orders"][0]["correct_code"] = "70551"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_swapped_order_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["orders"][0], bad["orders"][1] = bad["orders"][1], bad["orders"][0]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_dropped_order_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["orders"].pop()
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
