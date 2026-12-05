import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0656"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("s0656_check", "scripts/check.py")
ans = _load("s0656_answer", "scripts/answer.py")
MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))


class TestS0656(unittest.TestCase):
    def setUp(self):
        self.cases = []
        for facts in MANIFEST["facts_examples"]:
            exp = ans.answer(facts)
            self.cases.append({"input": "brief and export", "expected": exp})

    def test_expected_values_example_one(self):
        exp = self.cases[0]["expected"]
        decs = [e["decision"] for e in exp["entries"]]
        self.assertEqual(decs, ["supplementary", "core", "exclude_not_scholarly", "exclude_duplicate",
                                "exclude_over_budget", "exclude_off_topic"])
        self.assertEqual(exp["total_pages"], 52)
        self.assertEqual([e["rank"] for e in exp["entries"]], [1, 2, 0, 0, 0, 0])

    def test_expected_values_example_two(self):
        exp = self.cases[1]["expected"]
        decs = [e["decision"] for e in exp["entries"]]
        self.assertEqual(decs, ["supplementary", "exclude_unavailable", "exclude_too_old", "core",
                                "exclude_over_budget"])
        self.assertEqual(exp["included_count"], 2)
        self.assertEqual(exp["core_count"], 1)

    def test_valid_passes(self):
        for case in self.cases:
            out = json.dumps(case["expected"])
            self.assertEqual(check.check_grade(case, out), [])
            self.assertEqual(check.check_runtime(case["input"], out), [])

    def test_bad_outputs_fail(self):
        for case in self.cases:
            good = case["expected"]
            bads = []
            b = copy.deepcopy(good); del b["total_pages"]; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["unit_title"] = "x"; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"][0]["decision"] = "exclude_off_topic"; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"][0]["year"] = str(b["entries"][0]["year"]); bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"][0]["title"] += "!"; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"][0]["pages"] += 1; bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["entries"].reverse(); bads.append(json.dumps(b))
            b = copy.deepcopy(good); b["included_count"] = True; bads.append(json.dumps(b))
            bads.append(json.dumps(good) + " extra")
            bads.append("```json\n" + json.dumps(good) + "\n```")
            bads.append("")
            bads.append("{}")
            for bad in bads:
                self.assertTrue(check.check_grade(case, bad), bad[:60])

    def test_runtime_consistency(self):
        good = copy.deepcopy(self.cases[0]["expected"])
        good["entries"][0]["rank"] = 2
        self.assertTrue(check.check_runtime("x", json.dumps(good)))
        good = copy.deepcopy(self.cases[0]["expected"])
        good["total_pages"] = 60
        self.assertTrue(check.check_runtime("x", json.dumps(good)))

    def test_float_whole_accepted(self):
        case = self.cases[0]
        b = copy.deepcopy(case["expected"])
        b["total_pages"] = float(b["total_pages"])
        self.assertEqual(check.check_grade(case, json.dumps(b)), [])


if __name__ == "__main__":
    unittest.main()
