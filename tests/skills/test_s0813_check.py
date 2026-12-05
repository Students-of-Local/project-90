import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0813" / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = load("check")
ans = load("answer")

FACTS = {"patient_ref": "Chart OR-20417", "age_years": 6, "onset": "long_standing",
         "va_right_logmar": 0.0, "va_left_logmar": 0.3, "distance_pd": 6,
         "distance_direction": "exo", "near_pd": 18, "near_direction": "exo",
         "control": "latent", "npc_cm": 12, "stereo_arcsec": 100}


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": "Chart OR-20417 exam note", "expected": self.exp}

    def test_expected_values(self):
        self.assertEqual(self.exp["alignment"], "exophoria")
        self.assertEqual(self.exp["pattern"], "convergence_insufficiency_type")
        self.assertEqual(self.exp["plan"], "treatment_review")

    def test_good_passes(self):
        self.assertFalse(check.check_grade(self.case, json.dumps(self.exp)))

    def test_bad_fail(self):
        bad = dict(self.exp, npc="normal")
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = dict(self.exp, patient_ref="x")
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = dict(self.exp)
        del bad["plan"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        self.assertTrue(check.check_grade(self.case, json.dumps(self.exp) + " junk"))
        self.assertTrue(check.check_grade(self.case, ""))
        bad = dict(self.exp, stereo=1)
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_urgent(self):
        f = dict(FACTS, onset="recent", control="manifest")
        self.assertEqual(ans.answer(f)["plan"], "urgent_referral")

    def test_routine(self):
        f = dict(FACTS, va_left_logmar=0.0, distance_pd=2, near_pd=3, npc_cm=8, stereo_arcsec=40)
        r = ans.answer(f)
        self.assertEqual(r["alignment"], "aligned")
        self.assertEqual(r["plan"], "routine_recall")


if __name__ == "__main__":
    unittest.main()
