import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0943" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "facility_kind": "tennis_court",
    "unit_count": 3,
    "open_hour": 8,
    "close_hour": 20,
    "existing_bookings": [
        {"unit": 1, "start_hour": 9, "end_hour": 11},
        {"unit": 2, "start_hour": 8, "end_hour": 10},
    ],
    "requests": [
        {"group": "Harbor Supply Co", "start_hour": 9, "hours": 2},
        {"group": "Eastside Juniors", "start_hour": 9, "hours": 3},
        {"group": "Night Owls Club", "start_hour": 19, "hours": 2},
        {"group": "Pine Street Team", "start_hour": 9, "hours": 1},
        {"group": "Ana Reyes", "start_hour": 10, "hours": 1},
    ],
}
INPUT = "Tennis Courts sheet. " + " ".join(r["group"] for r in FACTS["requests"])


def make_case():
    return {"input": INPUT, "expected": ans.answer(FACTS)}


class TestS0943(unittest.TestCase):
    def test_expected_values(self):
        exp = ans.answer(FACTS)
        got = [(s["decision"], s["unit"], s["start_hour"]) for s in exp["schedule"]]
        self.assertEqual(
            got,
            [("booked", 3, 9), ("too_long", 0, 0), ("outside_hours", 0, 0), ("full", 0, 0), ("booked", 2, 10)],
        )
        self.assertEqual(exp["booked_count"], 2)

    def test_valid_passes(self):
        case = make_case()
        self.assertEqual(check.check_grade(case, json.dumps(case["expected"])), [])
        self.assertEqual(check.check_runtime(case["input"], json.dumps(case["expected"], indent=2)), [])

    def test_float_whole_number_ok(self):
        case = make_case()
        out = json.loads(json.dumps(case["expected"]))
        out["booked_count"] = 2.0
        self.assertEqual(check.check_grade(case, json.dumps(out)), [])

    def test_bad_outputs_fail(self):
        case = make_case()
        good = case["expected"]
        self.assertTrue(check.check_grade(case, ""))
        self.assertTrue(check.check_grade(case, json.dumps(good) + " extra"))
        self.assertTrue(check.check_grade(case, "```json\n" + json.dumps(good) + "\n```"))
        bad = json.loads(json.dumps(good))
        del bad["booked_count"]
        self.assertTrue(check.check_grade(case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad["schedule"][0]["group"] = "x"
        self.assertTrue(check.check_grade(case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad["schedule"][0]["unit"] = 2
        self.assertTrue(check.check_grade(case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad["schedule"][0]["unit"] = "3"
        self.assertTrue(check.check_grade(case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad["schedule"][3]["decision"] = "booked"
        self.assertTrue(check.check_grade(case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad["schedule"][4]["start_hour"] = 11
        self.assertTrue(check.check_grade(case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad["booked_count"] = 3
        self.assertTrue(check.check_grade(case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad["schedule"][0]["group"] = "Harbor Supply C"
        self.assertTrue(check.check_grade(case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad["schedule"].pop()
        self.assertTrue(check.check_grade(case, json.dumps(bad)))

    def test_runtime_consistency(self):
        case = make_case()
        bad = json.loads(json.dumps(case["expected"]))
        bad["schedule"][1]["unit"] = 1
        self.assertTrue(check.check_runtime(case["input"], json.dumps(bad)))

    def test_examples_run(self):
        m = json.loads((ROOT.parent / "manifest.json").read_text(encoding="utf-8"))
        for f in m["facts_examples"]:
            out = ans.answer(f)
            self.assertEqual(check.check_grade({"input": " ".join(r["group"] for r in f["requests"]), "expected": out}, json.dumps(out)), [])


if __name__ == "__main__":
    unittest.main()
