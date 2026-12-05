import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0467" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load("check")
ans = _load("answer")

FACTS = {
    "project": "Harbor Supply Co Dock Lighting",
    "lines": [
        {"item": "LED high-bay fixture", "drawing_qty": 12, "estimate_qty": 12, "unit_cost": 185.5,
         "estimate_extended": 2226.0, "drawing_rating": 20, "code_min_rating": 20},
        {"item": "Feeder conduit 2 in EMT", "drawing_qty": 240, "estimate_qty": 250, "unit_cost": 8.4,
         "estimate_extended": 2100.0, "drawing_rating": 60, "code_min_rating": 70},
    ],
    "estimate_total_stated": 4326.0,
}


class T(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        text = FACTS["project"] + " " + " ".join(l["item"] for l in FACTS["lines"])
        self.case = {"input": text, "expected": self.expected}

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["lines"][1]["action"], "correct_both")
        self.assertAlmostEqual(e["corrected_total"], 4242.0)
        self.assertEqual(e["decision"], "returned")
        self.assertEqual(e["lines_needing_action"], 1)

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(self.case, json.dumps(self.expected)), [])

    def test_fenced_passes(self):
        self.assertEqual(chk.check_grade(self.case, "```json\n" + json.dumps(self.expected) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(self.case, ""))

    def test_wrong_total_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["corrected_total"] = 4242.01
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_wrong_action_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["lines"][1]["action"] = "revise_drawing"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["lines_needing_action"] = "1"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_changed_text_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["project"] = "x"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["decision"]
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_junk_fails(self):
        self.assertTrue(chk.check_grade(self.case, json.dumps(self.expected) + " junk"))

    def test_equal_rating_conforms(self):
        self.assertEqual(self.expected["lines"][0]["code_status"], "conforms")


if __name__ == "__main__":
    unittest.main()
