import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0946" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0946_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "Care log - Blue Moon (gelding)\n"
    "2026-03-03 AM feed: offered 2,000 g pellets, Blue Moon ate 1,700 g.\n"
    "2026-03-04 Weigh-in: 512 kg today; last weigh-in 540 kg.\n"
    "2026-03-05 Groundwork: 9 of 10 halts correct.\n"
)
FACTS = {
    "animal_name": "Blue Moon",
    "entries": [
        {"date": "2026-03-03", "category": "diet", "value": 1700, "baseline": 2000},
        {"date": "2026-03-04", "category": "health", "value": 512, "baseline": 540},
        {"date": "2026-03-05", "category": "behavior", "value": 9, "baseline": 10},
    ],
}


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        self.assertEqual(
            [e["status"] for e in self.expected["entries"]], ["partial", "loss", "on_target"]
        )
        self.assertEqual(self.expected["follow_up_count"], 1)

    def test_edges(self):
        f = {
            "animal_name": "Nina",
            "entries": [
                {"date": "2026-04-10", "category": "health", "value": 0.46, "baseline": 0.45},
                {"date": "2026-04-11", "category": "diet", "value": 18, "baseline": 40},
                {"date": "2026-04-12", "category": "behavior", "value": 8, "baseline": 10},
                {"date": "2026-04-13", "category": "diet", "value": 20, "baseline": 40},
                {"date": "2026-04-14", "category": "health", "value": 102, "baseline": 100},
            ],
        }
        got = [e["status"] for e in ans.answer(f)["entries"]]
        self.assertEqual(got, ["gain", "poor", "on_target", "partial", "stable"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_bad_outputs_fail(self):
        bad = []
        d = json.loads(self.good)
        d.pop("animal")
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["animal"] = "x"
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["entries"][0]["status"] = "full"
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["entries"][1]["date"] = "2026-03-14"
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["follow_up_count"] = "1"
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["follow_up_count"] = True
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["entries"] = d["entries"][:2]
        bad.append(json.dumps(d))
        d = json.loads(self.good)
        d["entries"][2]["category"] = "diet"
        bad.append(json.dumps(d))
        bad.append(self.good + " extra")
        bad.append(self.good.replace("Blue Moon", "Blue Moox"))
        bad.append("")
        bad.append("{}")
        for b in bad:
            self.assertTrue(check.check_grade(self.case, b), b)

    def test_runtime_flags_inconsistent_follow_up(self):
        d = json.loads(self.good)
        d["entries"][1]["follow_up"] = "no"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
