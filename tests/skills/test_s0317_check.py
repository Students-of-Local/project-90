import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0317" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0317_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "game_title": "Ember Reach",
    "build_number": "0.9.14",
    "features": [
        {"feature_id": "FT-204", "feature_name": "Dash Cancel Combo", "area": "combat", "change_type": "new_feature",
         "risk": "high", "scope_status": "in_build", "criteria_count": 4, "platform_count": 3},
        {"feature_id": "FT-212", "feature_name": "Inventory Sort Button", "area": "interface", "change_type": "bug_fix",
         "risk": "low", "scope_status": "in_build", "criteria_count": 2, "platform_count": 2},
        {"feature_id": "FT-219", "feature_name": "Cloud Save Sync", "area": "save_data", "change_type": "rework",
         "risk": "medium", "scope_status": "in_build", "criteria_count": 5, "platform_count": 3},
        {"feature_id": "FT-230", "feature_name": "Seasonal Shop Rotation", "area": "economy", "change_type": "new_feature",
         "risk": "medium", "scope_status": "deferred", "criteria_count": 3, "platform_count": 3},
    ],
}

INPUT = (
    "EMBER REACH - Design Change List for QA handoff\n"
    "Game: Ember Reach\nBuild: 0.9.14\n\n"
    "FT-204 | Dash Cancel Combo | combat | new feature | high risk | in build | 4 acceptance criteria | 3 platforms\n"
    "FT-212 | Inventory Sort Button | menu | bug fix | low risk | in build | 2 acceptance criteria | 2 platforms\n"
    "FT-219 | Cloud Save Sync | cloud save | reworked | medium risk | in build | 5 acceptance criteria | 3 platforms\n"
    "FT-230 | Seasonal Shop Rotation | shop | new feature | medium risk | deferred | 3 acceptance criteria | 3 platforms\n"
)


class S0317Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def _mut(self, fn):
        d = json.loads(json.dumps(self.expected))
        fn(d)
        return json.dumps(d)

    def test_answer_values(self):
        self.assertEqual(self.expected["total_test_cases"], 31)
        self.assertEqual(self.expected["p1_feature_count"], 1)
        self.assertEqual([f["priority"] for f in self.expected["features"]], ["P1", "P3", "P2", "none"])
        self.assertEqual(self.expected["features"][3]["test_case_count"], 0)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_whole_float_passes(self):
        out = self._mut(lambda d: d.__setitem__("total_test_cases", 31.0))
        self.assertEqual(check.check_grade(self.case, out), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_dropped_field_fails(self):
        out = self._mut(lambda d: d.pop("build_number"))
        self.assertTrue(check.check_grade(self.case, out))
        out = self._mut(lambda d: d["features"][0].pop("priority"))
        self.assertTrue(check.check_grade(self.case, out))

    def test_first_text_x_fails(self):
        out = self._mut(lambda d: d.__setitem__("game_title", "x"))
        self.assertTrue(check.check_grade(self.case, out))

    def test_type_change_fails(self):
        out = self._mut(lambda d: d.__setitem__("total_test_cases", "31"))
        self.assertTrue(check.check_grade(self.case, out))
        out = self._mut(lambda d: d["features"][0].__setitem__("test_case_count", True))
        self.assertTrue(check.check_grade(self.case, out))

    def test_one_char_change_fails(self):
        out = self._mut(lambda d: d.__setitem__("build_number", "0.9.15"))
        self.assertTrue(check.check_grade(self.case, out))
        out = self._mut(lambda d: d["features"][1].__setitem__("feature_name", "Inventory Sort Buttons"))
        self.assertTrue(check.check_grade(self.case, out))

    def test_wrong_priority_fails(self):
        out = self._mut(lambda d: d["features"][2].__setitem__("priority", "P1"))
        self.assertTrue(check.check_grade(self.case, out))

    def test_wrong_count_fails(self):
        def fn(d):
            d["features"][0]["test_case_count"] = 7
            d["total_test_cases"] = 26
        self.assertTrue(check.check_grade(self.case, self._mut(fn)))

    def test_sum_mismatch_runtime_fix(self):
        out = self._mut(lambda d: d.__setitem__("total_test_cases", 30))
        fixes = check.check_runtime(INPUT, out)
        self.assertTrue(any(x.startswith("FIX:") for x in fixes))

    def test_dropped_feature_fails(self):
        def fn(d):
            d["features"].pop()
        self.assertTrue(check.check_grade(self.case, self._mut(fn)))

    def test_team_mismatch_fails(self):
        out = self._mut(lambda d: d["features"][0].__setitem__("qa_team", "media_qa"))
        self.assertTrue(check.check_grade(self.case, out))

    def test_deferred_changes_fail(self):
        def fn(d):
            d["features"][3]["priority"] = "P2"
        self.assertTrue(check.check_grade(self.case, self._mut(fn)))


if __name__ == "__main__":
    unittest.main()
