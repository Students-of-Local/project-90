import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0533" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "dataset_id": "Harbor Lung Pilot",
    "genes": [
        {"name": "TP53", "control": 200, "treated": 640, "p_value": 0.001},
        {"name": "MYC", "control": 500, "treated": 180, "p_value": 0.01},
        {"name": "GAPDH", "control": 900, "treated": 950, "p_value": 0.4},
        {"name": "Olfr12", "control": 40, "treated": 60, "p_value": 0.02},
        {"name": "IL6", "control": 300, "treated": 500, "p_value": 0.03},
    ],
    "fold_cutoff": 2,
    "p_cutoff": 0.05,
    "background": 100,
}
INPUT = (
    "RUN REPORT  Dataset: Harbor Lung Pilot   Platform: expression microarray\n"
    "Analysis plan: fold-change cutoff 2.0x; significance p < 0.05; background level 100\n"
    "Gene    Control_mean  Treated_mean  p_value\n"
    "TP53    200           640           0.001\n"
    "MYC     500           180           0.01\n"
    "GAPDH   900           950           0.40\n"
    "Olfr12  40            60            0.02\n"
    "IL6     300           500           0.03\n"
)


class S0533Test(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        calls = [c["call"] for c in self.expected["calls"]]
        self.assertEqual(calls, ["upregulated", "downregulated", "not_significant",
                                 "low_signal", "not_significant"])
        self.assertEqual(self.expected["up_count"], 1)
        self.assertEqual(self.expected["verdict"], "differential_expression_found")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_boundaries(self):
        facts = {
            "dataset_id": "Edge Run",
            "genes": [
                {"name": "A1", "control": 100, "treated": 200, "p_value": 0.05},
                {"name": "B2", "control": 100, "treated": 200, "p_value": 0.049},
                {"name": "C3", "control": 100, "treated": 99, "p_value": 0.001},
                {"name": "D4", "control": 99, "treated": 300, "p_value": 0.001},
            ],
            "fold_cutoff": 2,
            "p_cutoff": 0.05,
            "background": 100,
        }
        out = answer_mod.answer(facts)
        self.assertEqual([c["call"] for c in out["calls"]],
                         ["not_significant", "upregulated", "not_significant", "upregulated"])

    def test_no_diff(self):
        facts = dict(FACTS, genes=[{"name": "X", "control": 10, "treated": 12, "p_value": 0.5}])
        out = answer_mod.answer(facts)
        self.assertEqual(out["verdict"], "no_differential_expression")
        self.assertEqual(out["low_signal_count"], 1)

    def test_bad_outputs_fail(self):
        bads = []
        d = json.loads(self.good)
        del d["verdict"]
        bads.append(json.dumps(d))
        d = json.loads(self.good)
        d["dataset_id"] = "x"
        bads.append(json.dumps(d))
        d = json.loads(self.good)
        d["up_count"] = "1"
        bads.append(json.dumps(d))
        d = json.loads(self.good)
        d["up_count"] = True
        bads.append(json.dumps(d))
        d = json.loads(self.good)
        d["calls"][0]["call"] = "downregulated"
        bads.append(json.dumps(d))
        d = json.loads(self.good)
        d["calls"][1]["gene"] = "MYD"
        bads.append(json.dumps(d))
        d = json.loads(self.good)
        d["calls"].pop()
        bads.append(json.dumps(d))
        d = json.loads(self.good)
        d["extra"] = 1
        bads.append(json.dumps(d))
        bads.append(self.good + " junk")
        bads.append(self.good.replace("TP53", "TP54"))
        bads.append(self.good.replace("\"up_count\": 1", "\"up_count\": 2"))
        bads.append("")
        bads.append("not json")
        for bad in bads:
            self.assertTrue(check.check_grade(self.case, bad), bad)

    def test_float_whole_count_ok(self):
        d = json.loads(self.good)
        d["up_count"] = 1.0
        self.assertEqual(check.check_grade(self.case, json.dumps(d)), [])


if __name__ == "__main__":
    unittest.main()
