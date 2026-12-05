import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0854" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

F1 = {"order_number": "ORD-70412", "order_date": "2025-02-10", "exam_date": "2025-03-04",
      "signature": "yes", "indication": "yes", "ordered_region": "knee",
      "ordered_contrast": "no_contrast", "ordered_laterality": "right",
      "scheduled_region": "knee", "scheduled_contrast": "no_contrast",
      "scheduled_laterality": "right", "egfr": 74}
F2 = dict(F1, order_number="ORD-55198", order_date="2025-05-02", exam_date="2025-05-20",
          signature="no", ordered_region="abdomen", ordered_contrast="both",
          ordered_laterality="not_applicable", scheduled_region="abdomen",
          scheduled_contrast="with_contrast", scheduled_laterality="not_applicable", egfr=24)
F3 = dict(F1, order_number="ORD-1", ordered_contrast="with_contrast", scheduled_contrast="with_contrast", egfr=20)
F4 = dict(F1, order_number="ORD-2", scheduled_laterality="left")
F5 = dict(F1, order_number="ORD-3", exam_date="2025-06-01")


def case_for(f):
    return {"input": "Order No: " + f["order_number"] + " packet", "expected": ans.answer(f)}


class T(unittest.TestCase):
    def test_valid(self):
        for f in (F1, F2, F3, F4, F5):
            c = case_for(f)
            self.assertEqual(check.check_grade(c, json.dumps(c["expected"])), [])

    def test_decisions(self):
        self.assertEqual(ans.answer(F1)["decision"], "confirm_exam")
        self.assertEqual(ans.answer(F2)["decision"], "return_to_physician")
        self.assertEqual(ans.answer(F3)["decision"], "hold_contrast_safety")
        self.assertEqual(ans.answer(F4)["decision"], "correct_schedule")
        self.assertEqual(ans.answer(F5)["decision"], "return_to_physician")

    def test_bad(self):
        c = case_for(F1)
        good = dict(c["expected"])
        bad = dict(good, decision="correct_schedule")
        self.assertTrue(check.check_grade(c, json.dumps(bad)))
        bad = dict(good, order_number="ORD-70413")
        self.assertTrue(check.check_grade(c, json.dumps(bad)))
        bad = dict(good)
        del bad["schedule_check"]
        self.assertTrue(check.check_grade(c, json.dumps(bad)))
        bad = dict(good, prescribed_region=1)
        self.assertTrue(check.check_grade(c, json.dumps(bad)))
        self.assertTrue(check.check_grade(c, json.dumps(good) + " junk"))
        self.assertTrue(check.check_grade(c, ""))
        bad = dict(good, signature_check="fail")
        self.assertTrue(check.check_grade(c, json.dumps(bad)))
        bad = dict(good, extra="x")
        self.assertTrue(check.check_grade(c, json.dumps(bad)))

    def test_runtime_consistency(self):
        c = case_for(F2)
        bad = dict(c["expected"], decision="confirm_exam")
        self.assertTrue(check.check_runtime(c["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
