import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0730" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "reel": "Reel R07",
    "film_format": "35mm",
    "frame_rate": "24",
    "items": [
        {"clip": "Harbor Rd 12A", "key_log": "KJ 23 4410+07", "key_mat": "KJ 23 4410+07", "tc_in": "01:02:10:05", "tc_out": "01:02:12:05", "logged_frames": 48},
        {"clip": "Dock Pan 14", "key_log": "KJ 23 4415+02", "key_mat": "KJ 23 4415+05", "tc_in": "01:05:00:00", "tc_out": "01:05:03:12", "logged_frames": 84},
        {"clip": "Alley Wide 3", "key_log": "KJ 23 4420+12", "key_mat": "KJ 24 4420+12", "tc_in": "01:07:00:10", "tc_out": "01:07:01:30", "logged_frames": 44},
        {"clip": "Roof Tilt 9", "key_log": "KJ 23 4430+03", "key_mat": "KJ 23 4430+18", "tc_in": "01:09:05:00", "tc_out": "01:09:04:10", "logged_frames": 20},
        {"clip": "Gate Close 2", "key_log": "KJ 23 4440+00", "key_mat": "KJ 23 4440+00", "tc_in": "01:10:00:00", "tc_out": "01:10:01:06", "logged_frames": 32},
    ],
}

FACTS16 = {
    "reel": "Quillon Lab Roll 12",
    "film_format": "16mm",
    "frame_rate": "25",
    "items": [
        {"clip": "Pier Walk 5", "key_log": "EN 07 0312+39", "key_mat": "EN 07 0312+39", "tc_in": "00:14:20:10", "tc_out": "00:14:22:10", "logged_frames": 50},
        {"clip": "Porch Cu 8", "key_log": "EN 07 0318+10", "key_mat": "EN 07 0317+30", "tc_in": "00:15:00:00", "tc_out": "00:15:04:00", "logged_frames": 100},
    ],
}


def make_case(facts):
    text = "CHECK SHEET %s %s %s fps\n" % (facts["reel"], facts["film_format"], facts["frame_rate"])
    for it in facts["items"]:
        text += " | ".join(str(v) for v in it.values()) + "\n"
    return {"input": text, "expected": ans.answer(facts)}


class TestAnswer(unittest.TestCase):
    def test_example_values(self):
        a = ans.answer(FACTS)
        st = [(i["key_status"], i["tc_status"], i["key_offset_frames"], i["duration_frames"]) for i in a["items"]]
        self.assertEqual(st, [
            ("match", "ok", 0, 48),
            ("count_differs", "ok", 3, 84),
            ("prefix_differs", "invalid_code", 0, 0),
            ("bad_frame_count", "out_before_in", 0, 0),
            ("match", "duration_mismatch", 0, 30),
        ])
        self.assertEqual(a["items_to_fix"], 4)
        self.assertEqual(a["release"], "hold")

    def test_16mm(self):
        a = ans.answer(FACTS16)
        self.assertEqual(a["items"][1]["key_offset_frames"], -20)
        self.assertEqual(a["items_to_fix"], 1)

    def test_release(self):
        f = copy.deepcopy(FACTS16)
        f["items"] = f["items"][:1]
        a = ans.answer(f)
        self.assertEqual(a["release"], "release")
        self.assertEqual(a["items_to_fix"], 0)


class TestCheck(unittest.TestCase):
    def setUp(self):
        self.cases = [make_case(FACTS), make_case(FACTS16)]

    def test_valid_passes(self):
        for c in self.cases:
            out = json.dumps(c["expected"])
            self.assertEqual(check.check_grade(c, out), [])
            self.assertEqual(check.check_runtime(c["input"], out), [])

    def test_empty_fails(self):
        for c in self.cases:
            self.assertTrue(check.check_grade(c, ""))

    def test_junk_appended_fails(self):
        for c in self.cases:
            self.assertTrue(check.check_grade(c, json.dumps(c["expected"]) + " ok"))

    def test_dropped_field_fails(self):
        for c in self.cases:
            bad = copy.deepcopy(c["expected"])
            del bad["release"]
            self.assertTrue(check.check_grade(c, json.dumps(bad)))
            bad = copy.deepcopy(c["expected"])
            del bad["items"][0]["tc_status"]
            self.assertTrue(check.check_grade(c, json.dumps(bad)))

    def test_text_changed_fails(self):
        c = self.cases[0]
        bad = copy.deepcopy(c["expected"])
        bad["reel"] = "x"
        self.assertTrue(check.check_grade(c, json.dumps(bad)))
        bad = copy.deepcopy(c["expected"])
        bad["items"][1]["clip"] = "Dock Pan 15"
        self.assertTrue(check.check_grade(c, json.dumps(bad)))

    def test_wrong_status_fails(self):
        c = self.cases[0]
        bad = copy.deepcopy(c["expected"])
        bad["items"][1]["key_status"] = "match"
        self.assertTrue(check.check_grade(c, json.dumps(bad)))

    def test_number_off_by_one_fails(self):
        c = self.cases[0]
        bad = copy.deepcopy(c["expected"])
        bad["items"][4]["duration_frames"] = 31
        self.assertTrue(check.check_grade(c, json.dumps(bad)))
        bad = copy.deepcopy(c["expected"])
        bad["items"][1]["key_offset_frames"] = -3
        self.assertTrue(check.check_grade(c, json.dumps(bad)))

    def test_wrong_type_fails(self):
        c = self.cases[0]
        bad = copy.deepcopy(c["expected"])
        bad["items_to_fix"] = "4"
        self.assertTrue(check.check_grade(c, json.dumps(bad)))
        bad = copy.deepcopy(c["expected"])
        bad["items"][0]["duration_frames"] = True
        self.assertTrue(check.check_grade(c, json.dumps(bad)))

    def test_inconsistent_runtime_fix(self):
        c = self.cases[0]
        bad = copy.deepcopy(c["expected"])
        bad["release"] = "release"
        fixes = check.check_runtime(c["input"], json.dumps(bad))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))

    def test_extra_key_fails(self):
        c = self.cases[1]
        bad = copy.deepcopy(c["expected"])
        bad["note"] = "hello"
        self.assertTrue(check.check_grade(c, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
