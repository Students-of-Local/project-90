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
    "lower_limit": 0,
    "upper_limit": 100,
    "records": [
        {"id": "A1", "value": 40, "weight": 2},
        {"id": "A2", "value": 55, "weight": 1},
        {"id": "A3", "value": 130, "weight": 1},
        {"id": "A2", "value": 60, "weight": 3},
        {"id": "A4", "value": 70, "weight": 1},
    ],
}
INPUT = (
    "Survey scores must be between 0 and 100 inclusive. Records:\n"
    "A1: value 40, weight 2\nA2: value 55, weight 1\nA3: value 130, weight 1\n"
    "A2: value 60, weight 3\nA4: value 70, weight 1\n"
)


class T(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([r["status"] for r in e["records"]],
                         ["ok", "ok", "out_of_range", "duplicate_id", "ok"])
        self.assertEqual(e["valid_count"], 3)
        self.assertEqual(e["excluded_count"], 2)
        self.assertAlmostEqual(e["total_weight"], 4.0)
        self.assertAlmostEqual(e["weighted_mean"], 51.25)

    def test_rounding_and_edges(self):
        f = {"lower_limit": -5.0, "upper_limit": 5.0, "records": [
            {"id": "R-1", "value": -5.0, "weight": 0.5},
            {"id": "R-2", "value": 5.1, "weight": 2.0},
            {"id": "R-3", "value": 1.5, "weight": 1.5}]}
        e = ans.answer(f)
        self.assertAlmostEqual(e["weighted_mean"], -0.13)
        self.assertEqual(e["valid_count"], 2)
        none_ok = ans.answer({"lower_limit": 0, "upper_limit": 1, "records": [
            {"id": "x", "value": 9, "weight": 1}]})
        self.assertEqual(none_ok["weighted_mean"], 0.0)

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_runtime(INPUT, self.good), [])

    def test_int_valued_float_passes(self):
        o = json.loads(self.good)
        o["total_weight"] = 4
        self.assertEqual(check_grade(self.case, json.dumps(o)), [])

    def test_empty_and_junk(self):
        self.assertTrue(check_grade(self.case, ""))
        self.assertTrue(check_grade(self.case, self.good + "x"))
        self.assertTrue(check_grade(self.case, "```json\n" + self.good + "\n```"))
        self.assertTrue(check_grade(self.case, "[]"))

    def test_dropped_field(self):
        for k in list(self.expected):
            o = copy.deepcopy(self.expected)
            del o[k]
            self.assertTrue(check_grade(self.case, json.dumps(o)), k)

    def test_text_field_x(self):
        o = copy.deepcopy(self.expected)
        o["records"][0]["id"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["records"][0]["status"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_type_changes(self):
        for k, bad in [("valid_count", "3"), ("valid_count", True), ("valid_count", 3.0),
                       ("weighted_mean", "51.25"), ("total_weight", True),
                       ("records", {}), ("excluded_count", [2])]:
            o = copy.deepcopy(self.expected)
            o[k] = bad
            self.assertTrue(check_grade(self.case, json.dumps(o)), (k, bad))

    def test_one_char_changes(self):
        o = copy.deepcopy(self.expected)
        o["weighted_mean"] = 51.24
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["total_weight"] = 4.1
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["records"][2]["status"] = "ok"
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["valid_count"] = 4
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["records"][1]["id"] = "A5"
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_runtime_consistency(self):
        o = copy.deepcopy(self.expected)
        o["records"][3]["status"] = "ok"
        self.assertTrue(check_runtime(INPUT, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["records"][0]["status"] = "duplicate_id"
        self.assertTrue(check_runtime(INPUT, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["extra"] = 1
        self.assertTrue(check_runtime(INPUT, json.dumps(o)))

    def test_extra_record_and_reorder(self):
        o = copy.deepcopy(self.expected)
        o["records"] = o["records"][:-1]
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["records"][0], o["records"][4] = o["records"][4], o["records"][0]
        self.assertTrue(check_grade(self.case, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
