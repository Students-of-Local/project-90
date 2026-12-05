import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0656" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "course_code": "BIO 342",
    "assignment_topic": "Coastal Wetland Ecology",
    "earliest_year": 2010,
    "sources": [
        {"title": "Marsh Carbon Budgets", "author": "Okafor", "year": 2016, "subject": "Coastal Wetland Ecology", "material_type": "journal_article"},
        {"title": "Introduction to Ecology", "author": "Lindqvist", "year": 2019, "subject": "Coastal Wetland Ecology", "material_type": "textbook"},
        {"title": "Tidal Creek Sediment Transport", "author": "Abara", "year": 2008, "subject": "Coastal Wetland Ecology", "material_type": "technical_report"},
        {"title": "Mangrove Nursery Function", "author": "Brandt", "year": 2012, "subject": "Coastal Wetland Ecology", "material_type": "monograph"},
        {"title": "Desert Dune Stabilization", "author": "Castillo", "year": 2018, "subject": "Arid Land Ecology", "material_type": "monograph"},
    ],
}

INPUT = (
    "Course: BIO 342. Topic: Coastal Wetland Ecology. Use 2010 or later.\n"
    "Marsh Carbon Budgets / Okafor / Introduction to Ecology / Lindqvist / "
    "Tidal Creek Sediment Transport / Abara / Mangrove Nursery Function / Brandt / "
    "Desert Dune Stabilization / Castillo"
)


class T(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["included_count"], 2)
        self.assertEqual([x["position"] for x in e["entries"]], [2, 0, 0, 1, 0])

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_float_whole_ok(self):
        out = self.good.replace('"included_count": 2', '"included_count": 2.0')
        self.assertEqual(check.check_grade(self.case, out), [])

    def test_bad_outputs(self):
        bad = []
        d = copy.deepcopy(self.expected)
        del d["included_count"]
        bad.append(json.dumps(d))
        d = copy.deepcopy(self.expected)
        d["course_code"] = "x"
        bad.append(json.dumps(d))
        d = copy.deepcopy(self.expected)
        d["included_count"] = "2"
        bad.append(json.dumps(d))
        d = copy.deepcopy(self.expected)
        d["entries"][0]["title"] = "Marsh Carbon Budgetz"
        bad.append(json.dumps(d))
        d = copy.deepcopy(self.expected)
        d["entries"][1]["decision"] = "include"
        bad.append(json.dumps(d))
        d = copy.deepcopy(self.expected)
        d["entries"][0]["position"], d["entries"][3]["position"] = 1, 2
        bad.append(json.dumps(d))
        d = copy.deepcopy(self.expected)
        d["entries"] = d["entries"][:4]
        bad.append(json.dumps(d))
        bad.append(self.good + " extra")
        bad.append("```json\n" + self.good + "\n```")
        bad.append("")
        for b in bad:
            self.assertTrue(check.check_grade(self.case, b), b[:60])

    def test_runtime_hints(self):
        d = copy.deepcopy(self.expected)
        d["entries"][2]["position"] = 3
        fixes = check.check_runtime(INPUT, json.dumps(d))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))


if __name__ == "__main__":
    unittest.main()
