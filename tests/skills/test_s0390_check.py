import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0390" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0390_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade

FACTS = {"drawing_number": "DWG-4471", "unit": "mm", "material": "aluminum", "quantity": 4,
         "nominal": 25.4, "plus_tol": 0.05, "minus_tol": 0.02, "measured": 25.462}
INPUT = ("Title block: drawing number DWG-4471, rev C, scale 2:1. Material: 6061-T6 aluminum. "
         "All dimensions in millimeters. Quantity required: 4. Callout: shaft diameter 25.400 "
         "with tolerance +0.050 / -0.020. Inspection measured diameter 25.462.")


def make_case(facts=FACTS, text=INPUT):
    return {"input": text, "expected": answer_mod.answer(facts)}


class TestS0390(unittest.TestCase):
    def test_answer_values(self):
        exp = answer_mod.answer(FACTS)
        self.assertEqual(exp["max_limit"], 25.45)
        self.assertEqual(exp["min_limit"], 25.38)
        self.assertEqual(exp["tolerance_band"], 0.07)
        self.assertEqual(exp["status"], "reject")

    def test_valid_passes(self):
        case = make_case()
        self.assertEqual(check_grade(case, json.dumps(case["expected"])), [])
        fenced = "```json\n" + json.dumps(case["expected"]) + "\n```"
        self.assertEqual(check_grade(case, fenced), [])

    def test_inclusive_limit_accept(self):
        f = dict(FACTS, measured=25.38)
        self.assertEqual(answer_mod.answer(f)["status"], "accept")
        f2 = dict(FACTS, nominal=1.25, plus_tol=0.003, minus_tol=0.001, measured=1.249, unit="in")
        exp = answer_mod.answer(f2)
        self.assertEqual(exp["status"], "accept")
        self.assertEqual(exp["max_limit"], 1.253)

    def test_bad_outputs_fail(self):
        case = make_case()
        good = case["expected"]
        bads = []
        for k in good:
            d = dict(good)
            del d[k]
            bads.append(json.dumps(d))
        d = dict(good); d["drawing_number"] = "x"; bads.append(json.dumps(d))
        d = dict(good); d["quantity"] = "4"; bads.append(json.dumps(d))
        d = dict(good); d["quantity"] = 4.0; bads.append(json.dumps(d))
        d = dict(good); d["quantity"] = True; bads.append(json.dumps(d))
        d = dict(good); d["max_limit"] = "25.45"; bads.append(json.dumps(d))
        d = dict(good); d["max_limit"] = 25.451; bads.append(json.dumps(d))
        d = dict(good); d["min_limit"] = 25.37; bads.append(json.dumps(d))
        d = dict(good); d["tolerance_band"] = 0.06; bads.append(json.dumps(d))
        d = dict(good); d["status"] = "accept"; bads.append(json.dumps(d))
        d = dict(good); d["unit"] = "in"; bads.append(json.dumps(d))
        d = dict(good); d["material"] = "Aluminum"; bads.append(json.dumps(d))
        d = dict(good); d["extra"] = 1; bads.append(json.dumps(d))
        bads.append(json.dumps(good) + " ok")
        bads.append(json.dumps(good) + "x")
        bads.append("")
        bads.append("[]")
        bads.append("not json")
        for b in bads:
            self.assertTrue(check_grade(case, b), b)

    def test_runtime_fix_lines(self):
        fixes = check.check_runtime(INPUT, json.dumps({"drawing_number": "DWG-9999"}))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))
        good = dict(make_case()["expected"])
        good["drawing_number"] = "DWG-0000"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(good)))
        good = dict(make_case()["expected"])
        good["tolerance_band"] = 0.5
        self.assertTrue(check.check_runtime(INPUT, json.dumps(good)))


if __name__ == "__main__":
    unittest.main()
