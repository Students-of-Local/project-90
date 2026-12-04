import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0383" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT1 = (
    "LARKFIELD SUBSTATION - FEEDER LOADING STUDY\n"
    "Scope: existing system (as-built), no new load\n"
    "Project: Larkfield Substation Upgrade\n"
    "Feeder | Rating (A) | 06:00 | 13:00 | 19:00 | New load (A)\n"
    "F-101 | 400 | 312 | 340 | 338 | 0\n"
    "F-102 | 300 | 181 | 198 | 190 | 0\n"
    "F-103 | 250 | 180 | 205 | 262 | 0\n"
)
FACTS1 = {
    "project_name": "Larkfield Substation Upgrade",
    "study_type": "existing",
    "feeders": [
        {"feeder_id": "F-101", "rated_a": 400, "morning_a": 312, "afternoon_a": 340, "evening_a": 338, "added_load_a": 0},
        {"feeder_id": "F-102", "rated_a": 300, "morning_a": 181, "afternoon_a": 198, "evening_a": 190, "added_load_a": 0},
        {"feeder_id": "F-103", "rated_a": 250, "morning_a": 180, "afternoon_a": 205, "evening_a": 262, "added_load_a": 0},
    ],
}
INPUT2 = (
    "Harbor Supply Co Warehouse Expansion - proposed project load check\n"
    "MCC North, rated 200 A: readings 96 / 120 / 110 A, new load 40 A\n"
    "Panel B, rated 125 A: readings 60 / 70 / 65 A, new load 20 A\n"
)
FACTS2 = {
    "project_name": "Harbor Supply Co Warehouse Expansion",
    "study_type": "potential",
    "feeders": [
        {"feeder_id": "MCC North", "rated_a": 200, "morning_a": 96, "afternoon_a": 120, "evening_a": 110, "added_load_a": 40},
        {"feeder_id": "Panel B", "rated_a": 125, "morning_a": 60, "afternoon_a": 70, "evening_a": 65, "added_load_a": 20},
    ],
}


def make_case(inp, facts):
    return {"input": inp, "expected": ans.answer(facts)}


class TestS0383(unittest.TestCase):
    def setUp(self):
        self.c1 = make_case(INPUT1, FACTS1)
        self.c2 = make_case(INPUT2, FACTS2)

    def test_answer_values(self):
        e = self.c1["expected"]
        self.assertEqual([r["loading_percent"] for r in e["feeders"]], [85.0, 66.0, 104.8])
        self.assertEqual(e["recommendation"], "upgrade_required")
        e2 = self.c2["expected"]
        self.assertEqual(e2["feeders"][0]["projected_peak_a"], 160)
        self.assertEqual(e2["feeders"][0]["status"], "watch")
        self.assertEqual(e2["recommendation"], "monitor")

    def test_valid_pass(self):
        for c in (self.c1, self.c2):
            out = json.dumps(c["expected"])
            self.assertEqual(check.check_runtime(c["input"], out), [])
            self.assertEqual(check.check_grade(c, out), [])

    def test_bad_fail(self):
        c = self.c1
        good = c["expected"]

        def mutate(fn):
            d = json.loads(json.dumps(good))
            fn(d)
            return json.dumps(d)

        bads = [
            "",
            json.dumps(good) + " extra",
            "```json\n" + json.dumps(good) + "\n```",
            mutate(lambda d: d.pop("recommendation")),
            mutate(lambda d: d.__setitem__("project_name", "x")),
            mutate(lambda d: d.__setitem__("watch_count", "1")),
            mutate(lambda d: d.__setitem__("overloaded_count", True)),
            mutate(lambda d: d["feeders"][2].__setitem__("loading_percent", 104.3)),
            mutate(lambda d: d["feeders"][2].__setitem__("status", "watch")),
            mutate(lambda d: d["feeders"][0].__setitem__("peak_reading_a", 341)),
            mutate(lambda d: d["feeders"][1].__setitem__("feeder_id", "f-102")),
            mutate(lambda d: d.__setitem__("feeders", d["feeders"][::-1])),
            mutate(lambda d: d.__setitem__("recommendation", "monitor")),
            mutate(lambda d: d.__setitem__("extra", 1)),
        ]
        for b in bads:
            self.assertTrue(check.check_grade(c, b), b[:80])

    def test_potential_wrong_rule_fails(self):
        c = self.c2
        d = json.loads(json.dumps(c["expected"]))
        d["feeders"][0]["projected_peak_a"] = 120
        d["feeders"][0]["loading_percent"] = 60.0
        d["feeders"][0]["status"] = "normal"
        self.assertTrue(check.check_grade(c, json.dumps(d)))

    def test_float_whole_ok_fraction_bad(self):
        c = self.c1
        d = json.loads(json.dumps(c["expected"]))
        d["watch_count"] = 1.0
        self.assertEqual(check.check_grade(c, json.dumps(d)), [])
        d["watch_count"] = 1.4
        self.assertTrue(check.check_grade(c, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
