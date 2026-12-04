import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0390" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "DRAWING NO: DWG-2207-C    PART: Gear Shaft Support    UNITS: mm\n"
    "ID | DESCRIPTION | NOMINAL | TOL\n"
    "H1 | bore | 20.00 | +0.03/-0.00\n"
    "S1 | pin OD | 8.00 | +0.00/-0.02\n"
    "L1 | overall length | 120.0 | +0.50/-0.50\n"
    "H1 measured 20.05\nS1 measured 8.01\nL1 measured 120.4\n"
)
FACTS = {
    "drawing_number": "DWG-2207-C",
    "part_name": "Gear Shaft Support",
    "features": [
        {"feature_id": "H1", "feature_type": "internal", "nominal": 20.0, "tol_plus": 0.03, "tol_minus": 0.0, "measured": 20.05},
        {"feature_id": "S1", "feature_type": "external", "nominal": 8.0, "tol_plus": 0.0, "tol_minus": 0.02, "measured": 8.01},
        {"feature_id": "L1", "feature_type": "external", "nominal": 120.0, "tol_plus": 0.5, "tol_minus": 0.5, "measured": 120.4},
    ],
}
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class S0390Test(unittest.TestCase):
    def test_answer_values(self):
        self.assertEqual([f["disposition"] for f in EXPECTED["features"]], ["scrap", "rework", "accept"])
        self.assertEqual(EXPECTED["lot_decision"], "scrap")
        self.assertEqual(EXPECTED["nonconforming_count"], 2)

    def test_on_limit_accepts(self):
        f = dict(FACTS)
        f["features"] = [{"feature_id": "H1", "feature_type": "internal", "nominal": 20.0, "tol_plus": 0.03, "tol_minus": 0.0, "measured": 20.03}]
        self.assertEqual(ans.answer(f)["lot_decision"], "release")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        fenced = "```json\n" + json.dumps(EXPECTED) + "\n```"
        self.assertEqual(check.check_grade(CASE, fenced), [])

    def test_bad_outputs_fail(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["features"][0]["disposition"] = "rework"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["drawing_number"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["nonconforming_count"] = "2"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        del bad["lot_decision"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["part_name"] = "Gear Shaft Supporx"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["features"] = bad["features"][:2]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " junk"))
        self.assertTrue(check.check_grade(CASE, ""))

    def test_runtime_consistency(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["lot_decision"] = "release"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
