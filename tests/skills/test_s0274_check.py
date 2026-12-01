import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0274" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS = {
    "valid_min": 0,
    "valid_max": 100,
    "records": [
        {"id": "A1", "value": 40, "weight": 2},
        {"id": "A2", "value": 120, "weight": 1},
        {"id": "A3", "value": 60, "weight": 1.5},
        {"id": "A4", "value": -5, "weight": 1},
    ],
}
INPUT = (
    "Valid range: 0 to 100. Records: A1 value 40 weight 2; A2 value 120 weight 1; "
    "A3 value 60 weight 1.5; A4 value -5 weight 1."
)


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}

    def test_expected_values(self):
        self.assertEqual(self.exp["kept_count"], 2)
        self.assertAlmostEqual(self.exp["weighted_mean"], 48.57)
        self.assertAlmostEqual(self.exp["total_weight"], 3.5)

    def test_valid_passes(self):
        out = json.dumps(self.exp)
        self.assertEqual(check_grade(self.case, out), [])
        self.assertEqual(check_runtime(INPUT, out), [])

    def test_boundary_inclusive(self):
        f = {"valid_min": 10.5, "valid_max": 20, "records": [
            {"id": "S-01", "value": 20, "weight": 1.25},
            {"id": "S-02", "value": 10.5, "weight": 2.1}]}
        e = ans.answer(f)
        self.assertEqual(e["kept_count"], 2)

    def test_none_kept(self):
        f = {"valid_min": 0, "valid_max": 1, "records": [{"id": "Q1", "value": 5, "weight": 1}]}
        e = ans.answer(f)
        self.assertEqual(e["weighted_mean"], 0.0)
        case = {"input": "Q1 value 5", "expected": e}
        self.assertEqual(check_grade(case, json.dumps(e)), [])

    def test_bad_outputs_fail(self):
        bads = []
        for k in self.exp:
            d = copy.deepcopy(self.exp)
            del d[k]
            bads.append(json.dumps(d))
        d = copy.deepcopy(self.exp); d["records"][0]["id"] = "x"; bads.append(json.dumps(d))
        d = copy.deepcopy(self.exp); d["kept_count"] = "2"; bads.append(json.dumps(d))
        d = copy.deepcopy(self.exp); d["kept_count"] = True; bads.append(json.dumps(d))
        d = copy.deepcopy(self.exp); d["weighted_mean"] = 48.58; bads.append(json.dumps(d))
        d = copy.deepcopy(self.exp); d["weighted_mean"] = "48.57"; bads.append(json.dumps(d))
        d = copy.deepcopy(self.exp); d["total_weight"] = 3.0; bads.append(json.dumps(d))
        d = copy.deepcopy(self.exp); d["records"][1]["status"] = "kept"; bads.append(json.dumps(d))
        d = copy.deepcopy(self.exp); d["records"][0]["weighted_value"] = 81.0; bads.append(json.dumps(d))
        d = copy.deepcopy(self.exp); d["extra"] = 1; bads.append(json.dumps(d))
        bads.append(json.dumps(self.exp) + " done")
        bads.append("```json\n" + json.dumps(self.exp) + "\n```")
        bads.append("")
        bads.append("{}")
        for b in bads:
            self.assertTrue(check_grade(self.case, b), b)

    def test_runtime_consistency(self):
        d = copy.deepcopy(self.exp)
        d["kept_count"] = 3
        self.assertTrue(check_runtime(INPUT, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
