import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0823" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {"eye": "OD", "sphere": -6.0, "cylinder": 1.5, "axis": 180, "vertex_mm": 12}
EXPECTED = {"eye": "OD", "minus_sphere": -4.5, "minus_cylinder": -1.5, "minus_axis": 90,
            "spherical_equivalent": -5.25, "compensation": "applied",
            "contact_sphere": -4.25, "contact_cylinder": -1.25, "contact_axis": 90}
CASE = {"input": "Harbor Eye Clinic final Rx OD -6.00 +1.50 x 180 vertex 12 mm", "expected": EXPECTED}


class T(unittest.TestCase):
    def test_answer_matches(self):
        self.assertEqual(ans.answer(FACTS), EXPECTED)

    def test_second(self):
        r = ans.answer({"eye": "OS", "sphere": 1.0, "cylinder": -0.75, "axis": 170, "vertex_mm": 13})
        self.assertEqual(r["compensation"], "not_needed")
        self.assertEqual(r["spherical_equivalent"], 0.625)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])
        self.assertEqual(check.check_grade(CASE, json.dumps({**EXPECTED, "minus_axis": 90.0})), [])

    def test_bad_fail(self):
        bad = []
        d = dict(EXPECTED); del d["eye"]; bad.append(d)
        bad.append({**EXPECTED, "eye": "x"})
        bad.append({**EXPECTED, "eye": "OS"})
        bad.append({**EXPECTED, "minus_axis": "90"})
        bad.append({**EXPECTED, "minus_sphere": -4.51})
        bad.append({**EXPECTED, "contact_sphere": -4.5})
        bad.append({**EXPECTED, "compensation": True})
        bad.append({**EXPECTED, "extra": 1})
        bad.append({**EXPECTED, "spherical_equivalent": -5.0})
        for b in bad:
            self.assertTrue(check.check_grade(CASE, json.dumps(b)))
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " junk"))
        self.assertTrue(check.check_grade(CASE, ""))

    def test_runtime_fix(self):
        b = {**EXPECTED, "minus_cylinder": 1.5}
        self.assertTrue(check.check_runtime(CASE["input"], json.dumps(b)))


if __name__ == "__main__":
    unittest.main()
