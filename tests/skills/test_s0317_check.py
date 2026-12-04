import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0317" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

DOC = (
    "FEATURE SPEC: Harbor Siege Mode    Build: 0.9.14-rc2\n"
    "Target platforms: PC, Console A, Console B\n"
    "REQ-101 | Performance | Load time no more than 8,000 ms | players cannot progress | platform certification requirement | Approved\n"
    "REQ-102 | Gameplay rules | Crew size at least 2 players | gameplay is degraded | no certification impact | Draft\n"
    "REQ-103 | Save data | Save slots exactly 3 slots | data loss | Cert: none | Approved\n"
)

FACTS = {
    "feature_name": "Harbor Siege Mode",
    "build_version": "0.9.14-rc2",
    "platforms": ["PC", "Console A", "Console B"],
    "requirements": [
        {"req_id": "REQ-101", "area": "performance", "comparator": "at_most", "threshold": 8000, "unit": "ms", "impact": "blocks_progress", "certification": "required", "status": "approved"},
        {"req_id": "REQ-102", "area": "gameplay_rules", "comparator": "at_least", "threshold": 2, "unit": "players", "impact": "gameplay_degraded", "certification": "not_required", "status": "draft"},
        {"req_id": "REQ-103", "area": "save_data", "comparator": "exactly", "threshold": 3, "unit": "slots", "impact": "crash_or_data_loss", "certification": "not_required", "status": "approved"},
    ],
}


class TestS0317(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": DOC, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["total_test_runs"], 20)
        self.assertEqual(e["blocked_count"], 1)
        r = e["requirements"]
        self.assertEqual(r[0]["priority"], "P1")
        self.assertEqual(r[0]["fail_value"], 8001)
        self.assertEqual(r[0]["test_runs"], 15)
        self.assertEqual(r[1]["fail_value"], 1)
        self.assertEqual(r[1]["status"], "blocked_draft")
        self.assertEqual(r[2]["test_runs"], 5)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(DOC, self.good), [])

    def test_whole_float_passes(self):
        d = copy.deepcopy(self.expected)
        d["total_test_runs"] = 20.0
        self.assertEqual(check.check_grade(self.case, json.dumps(d)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field_fails(self):
        d = copy.deepcopy(self.expected)
        del d["blocked_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_priority_fails(self):
        d = copy.deepcopy(self.expected)
        d["requirements"][1]["priority"] = "P2"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_string_number_fails(self):
        d = copy.deepcopy(self.expected)
        d["requirements"][0]["test_cases"] = "5"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_bool_number_fails(self):
        d = copy.deepcopy(self.expected)
        d["blocked_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_first_text_x_fails(self):
        d = copy.deepcopy(self.expected)
        d["feature_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_one_char_change_fails(self):
        d = copy.deepcopy(self.expected)
        d["requirements"][0]["pass_value"] = 7999
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d = copy.deepcopy(self.expected)
        d["build_version"] = "0.9.14-rc3"
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_reordered_fails(self):
        d = copy.deepcopy(self.expected)
        d["requirements"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_runtime_consistency_fix(self):
        d = copy.deepcopy(self.expected)
        d["total_test_runs"] = 99
        fixes = check.check_runtime(DOC, json.dumps(d))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))


if __name__ == "__main__":
    unittest.main()
