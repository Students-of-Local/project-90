import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0723" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS1 = {
    "channel": "Harbor Sports Remote",
    "standard": "ntsc_525",
    "tolerance_ire": 1.0,
    "chroma_tolerance_pct": 3,
    "brightness_step_ire": 0.5,
    "contrast_step_ire": 1.0,
    "chroma_step_pct": 2,
    "brightness_setting": 12,
    "contrast_setting": 40,
    "chroma_setting": -3,
    "readings": [
        {"time": "14:02:10", "black_ire": 8.5, "white_ire": 98.0, "chroma_pct": 96},
        {"time": "14:12:40", "black_ire": 9.5, "white_ire": 97.0, "chroma_pct": 90},
        {"time": "14:07:25", "black_ire": 9.0, "white_ire": 97.5, "chroma_pct": 93},
    ],
}
FACTS2 = {
    "channel": "Quillon Depot Cam 3",
    "standard": "hd_1080",
    "tolerance_ire": 1.0,
    "chroma_tolerance_pct": 3,
    "brightness_step_ire": 0.5,
    "contrast_step_ire": 1.0,
    "chroma_step_pct": 2,
    "brightness_setting": 5,
    "contrast_setting": 22,
    "chroma_setting": 0,
    "readings": [
        {"time": "09:15:00", "black_ire": 0.4, "white_ire": 99.5, "chroma_pct": 101},
        {"time": "09:10:00", "black_ire": 3.0, "white_ire": 91.0, "chroma_pct": 80},
    ],
}
FACTS3 = {
    "channel": "Northgate Evening News",
    "standard": "pal_625",
    "tolerance_ire": 0.5,
    "chroma_tolerance_pct": 2,
    "brightness_step_ire": 0.5,
    "contrast_step_ire": 2.0,
    "chroma_step_pct": 1,
    "brightness_setting": -2,
    "contrast_setting": 18,
    "chroma_setting": 4,
    "readings": [
        {"time": "19:30:05", "black_ire": 2.3, "white_ire": 104.0, "chroma_pct": 97},
        {"time": "19:25:00", "black_ire": 1.0, "white_ire": 100.0, "chroma_pct": 100},
    ],
}


def make_case(facts):
    text = "Feed: " + facts["channel"] + "\n" + json.dumps(facts)
    return {"input": text, "expected": ans.answer(facts)}


class TestS0723(unittest.TestCase):
    def test_answers(self):
        a = ans.answer(FACTS1)
        self.assertEqual(a["brightness"], {"action": "lower", "clicks": 4, "new_setting": 8})
        self.assertEqual(a["contrast"], {"action": "raise", "clicks": 5, "new_setting": 45})
        self.assertEqual(a["chroma"], {"action": "raise", "clicks": 5, "new_setting": 2})
        self.assertEqual(a["status"], "adjusted")
        b = ans.answer(FACTS2)
        self.assertEqual(b["status"], "in_spec")
        self.assertEqual(b["contrast"]["new_setting"], 22)
        c = ans.answer(FACTS3)
        self.assertEqual(c["brightness"], {"action": "lower", "clicks": 5, "new_setting": -7})
        self.assertEqual(c["contrast"], {"action": "lower", "clicks": 1, "new_setting": 17})
        self.assertEqual(c["chroma"], {"action": "raise", "clicks": 3, "new_setting": 7})

    def test_valid_pass(self):
        for f in (FACTS1, FACTS2, FACTS3):
            case = make_case(f)
            self.assertEqual(check.check_grade(case, json.dumps(case["expected"])), [])

    def test_fenced_ok(self):
        case = make_case(FACTS1)
        out = "```json\n" + json.dumps(case["expected"]) + "\n```"
        self.assertEqual(check.check_grade(case, out), [])

    def test_bad_outputs_fail(self):
        case = make_case(FACTS1)
        good = case["expected"]
        bads = []
        d = json.loads(json.dumps(good)); del d["contrast"]; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["channel"] = "x"; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["channel"] = "Harbor Sports Remot"; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["brightness"]["clicks"] = "4"; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["brightness"]["clicks"] = 3; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["contrast"]["new_setting"] = 44; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["chroma"]["action"] = "lower"; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["black_target_ire"] = 0.0; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["status"] = "in_spec"; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["extra"] = 1; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["black_target_ire"] = "7.5"; bads.append(json.dumps(d))
        bads.append(json.dumps(good) + " junk")
        bads.append("")
        bads.append("{}")
        for b in bads:
            self.assertTrue(check.check_grade(case, b), b)

    def test_runtime_consistency(self):
        case = make_case(FACTS2)
        d = json.loads(json.dumps(case["expected"]))
        d["brightness"]["clicks"] = 2
        self.assertTrue(check.check_runtime(case["input"], json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
