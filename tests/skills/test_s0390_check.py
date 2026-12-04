"""Tests for the s0390 checker."""
import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "s0390" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0390_" + name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "part_number": "BRK-4471-02", "revision": "C", "report_no": "CMM-20931", "units": "mm",
    "features": [
        {"id": "D1", "criticality": "critical", "nominal": 25.0, "tol_plus": 0.03, "tol_minus": 0.0, "measured": 25.04},
        {"id": "L2", "criticality": "minor", "nominal": 80.0, "tol_plus": 0.1, "tol_minus": 0.1, "measured": 79.93},
        {"id": "H3", "criticality": "minor", "nominal": 40.0, "tol_plus": 0.15, "tol_minus": 0.15, "measured": 40.15},
    ],
}

DOC = (
    "DRAWING BRK-4471-02 REV C UNITS: mm Supplier: Harbor Supply Co\n"
    "D1 | Bore | 25.00 | +0.03/-0.00 | CRITICAL\n"
    "L2 | Length | 80.00 | +/-0.10 | MINOR\n"
    "H3 | Spacing | 40.00 | +/-0.15 | MINOR\n"
    "INSPECTION REPORT CMM-20931\nH3 40.15\nD1 25.04\nL2 79.93\n"
)


def make_case(facts=FACTS, doc=DOC):
    return {"input": doc, "expected": ans.answer(facts)}


class CheckTest(unittest.TestCase):
    def test_answer_values(self):
        a = ans.answer(FACTS)
        self.assertEqual([r["status"] for r in a["features"]], ["over_limit", "in_tolerance", "in_tolerance"])
        self.assertEqual(a["disposition"], "reject")
        self.assertEqual(a["features"][1]["deviation"], -0.07)

    def test_valid_passes(self):
        case = make_case()
        self.assertEqual(check.check_grade(case, json.dumps(case["expected"])), [])
        self.assertEqual(check.check_runtime(case["input"], json.dumps(case["expected"])), [])

    def test_review_and_accept(self):
        f = copy.deepcopy(FACTS)
        f["features"][0]["measured"] = 25.03
        self.assertEqual(ans.answer(f)["disposition"], "accept")
        f["features"][1]["measured"] = 79.8
        a = ans.answer(f)
        self.assertEqual(a["disposition"], "review")
        self.assertEqual(a["features"][1]["status"], "under_limit")

    def test_bad_outputs_fail(self):
        case = make_case()
        good = case["expected"]
        bads = []
        b = copy.deepcopy(good); del b["disposition"]; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["part_number"] = "x"; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["features"][0]["status"] = "in_tolerance"; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["features"][1]["deviation"] = -0.01; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["features"][1]["deviation"] = "-0.07"; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["out_of_tolerance_count"] = "1"; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["disposition"] = "review"; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["features"][0]["id"] = "d1"; bads.append(json.dumps(b))
        b = copy.deepcopy(good); b["units"] = "in"; bads.append(json.dumps(b))
        bads.append(json.dumps(good) + " extra")
        bads.append("")
        bads.append("{}")
        for bad in bads:
            self.assertTrue(check.check_grade(case, bad), bad)

    def test_fenced_ok(self):
        case = make_case()
        out = "```json\n" + json.dumps(case["expected"]) + "\n```"
        self.assertEqual(check.check_grade(case, out), [])


if __name__ == "__main__":
    unittest.main()
