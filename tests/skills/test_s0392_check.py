import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0392" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "project_name": "Harbor Pump Station",
    "direction_1_bays_ft": [18, 18, 16],
    "direction_2_bays_ft": [15, 15],
    "thickness_in": 6,
    "notes_strength_psi": 3000,
    "spec_strength_psi": 4000,
    "waste_pct": 5,
    "bar_size": "#4",
    "bar_spacing_in": 16,
}
INPUT = (
    "SHEET S-101 Project: Harbor Pump Station. Grid 1-4: 18'-0\", 18'-0\", 16'-0\". "
    "Grid A-C: 15'-0\", 15'-0\". Slab 6 in, #4 bars at 16 in o.c., waste 5%."
)


class S0392Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def out(self, **chg):
        d = dict(self.expected)
        d.update(chg)
        return json.dumps(d)

    def test_known_values(self):
        e = self.expected
        self.assertEqual(e["long_side_ft"], 52)
        self.assertEqual(e["short_side_ft"], 30)
        self.assertEqual(e["area_sqft"], 1560)
        self.assertEqual(e["strength_psi"], 4000)
        self.assertEqual(e["concrete_cuyd"], 31)
        self.assertEqual(e["bars_parallel_long"], 23)
        self.assertEqual(e["bars_parallel_short"], 40)
        self.assertEqual(e["rebar_lf"], 2396)
        self.assertEqual(e["rebar_lb"], 1601)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.expected)), [])

    def test_whole_float_ok(self):
        self.assertEqual(check.check_grade(self.case, self.out(area_sqft=1560.0)), [])

    def test_wrong_values_fail(self):
        for k, v in [("concrete_cuyd", 30), ("rebar_lb", 1600), ("strength_psi", 3000),
                     ("long_side_ft", 53), ("bar_size", "#5"), ("project_name", "x"),
                     ("project_name", "harbor pump station"), ("waste_pct", 6)]:
            self.assertTrue(check.check_grade(self.case, self.out(**{k: v})), k)

    def test_types_fail(self):
        self.assertTrue(check.check_grade(self.case, self.out(area_sqft="1560")))
        self.assertTrue(check.check_grade(self.case, self.out(area_sqft=1560.5)))
        self.assertTrue(check.check_grade(self.case, self.out(waste_pct=True)))

    def test_structure_fails(self):
        d = dict(self.expected)
        del d["rebar_lf"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = dict(self.expected)
        d["extra"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " junk"))
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, "```json\n" + json.dumps(self.expected) + "\n```"))

    def test_runtime_gives_fix(self):
        fixes = check.check_runtime(INPUT, self.out(concrete_cuyd=30))
        self.assertTrue(any("concrete_cuyd" in f and "31" in f for f in fixes))

    def test_second_layout(self):
        f2 = {
            "project_name": "Cedar Ridge Lab Annex",
            "direction_1_bays_ft": [12, 12],
            "direction_2_bays_ft": [20, 20, 20],
            "thickness_in": 8,
            "notes_strength_psi": 4000,
            "spec_strength_psi": 3500,
            "waste_pct": 10,
            "bar_size": "#5",
            "bar_spacing_in": 18,
        }
        e = ans.answer(f2)
        self.assertEqual((e["long_side_ft"], e["concrete_cuyd"], e["rebar_lf"], e["rebar_lb"]), (60, 40, 2004, 2091))
        case = {"input": "Cedar Ridge Lab Annex", "expected": e}
        self.assertEqual(check.check_grade(case, json.dumps(e)), [])


if __name__ == "__main__":
    unittest.main()
