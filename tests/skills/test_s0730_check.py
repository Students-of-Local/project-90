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
    "gauge": "35mm",
    "fps": 24,
    "clips": [
        {"clip": "Harbor Wide 03", "tc_in": "01:00:10:12", "tc_out": "01:00:12:04", "key_in": "KJ 23 0100+04", "key_out": "KJ 23 0102+12"},
        {"clip": "Dock Insert 7", "tc_in": "01:02:00:00", "tc_out": "01:02:05:00", "key_in": "KJ 23 0200+00", "key_out": "KJ 23 0207+09"},
        {"clip": "Pier Cutaway", "tc_in": "01:10:04:02", "tc_out": "01:10:06:26", "key_in": "KJ 23 0300+00", "key_out": "KJ 23 0300+08"},
        {"clip": "Rail Yard 2", "tc_in": "01:05:00:00", "tc_out": "01:05:01:00", "key_in": "KJ 23 0400+00", "key_out": "KL 23 0401+08"},
    ],
}

DOC = (
    "Cut list - Harbor Supply Co reel 4. Gauge: 35mm 4-perf. Frame rate: 24 fps.\n"
    "Harbor Wide 03 | 01:00:10:12 | 01:00:12:04 | KJ 23 0100+04 | KJ 23 0102+12\n"
    "Dock Insert 7 | 01:02:00:00 | 01:02:05:00 | KJ 23 0200+00 | KJ 23 0207+09\n"
    "Pier Cutaway | 01:10:04:02 | 01:10:06:26 | KJ 23 0300+00 | KJ 23 0300+08\n"
    "Rail Yard 2 | 01:05:00:00 | 01:05:01:00 | KJ 23 0400+00 | KL 23 0401+08\n"
)


class TestS0730(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": DOC, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["frames_per_foot"], 16)
        self.assertEqual([c["status"] for c in e["clips"]],
                         ["ok", "length_mismatch", "invalid_timecode", "key_prefix_mismatch"])
        self.assertEqual(e["clips"][1]["key_frames"], 121)
        self.assertEqual(e["clips"][2]["key_frames"], 8)
        self.assertEqual(e["flagged_count"], 3)

    def test_16mm(self):
        f = {"gauge": "16mm", "fps": 25, "clips": [
            {"clip": "Mill Pond 01", "tc_in": "10:00:00:10", "tc_out": "10:00:02:00", "key_in": "KS 08 0050+10", "key_out": "KS 08 0051+10"},
            {"clip": "Weir Gate", "tc_in": "10:03:00:00", "tc_out": "10:03:01:00", "key_in": "KS 08 0070+45", "key_out": "KS 08 0071+10"}]}
        e = ans.answer(f)
        self.assertEqual(e["frames_per_foot"], 40)
        self.assertEqual(e["clips"][0]["status"], "ok")
        self.assertEqual(e["clips"][1]["status"], "invalid_key_number")
        self.assertEqual(e["clips"][1]["key_frames"], -1)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(DOC, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field(self):
        o = json.loads(self.good)
        del o["flagged_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        del o["clips"][0]["status"]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_text_x(self):
        o = json.loads(self.good)
        o["clips"][0]["clip"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_type(self):
        o = json.loads(self.good)
        o["clips"][0]["tc_frames"] = "40"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["flagged_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_one_char_change(self):
        o = json.loads(self.good)
        o["clips"][1]["key_frames"] = 120
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = json.loads(self.good)
        o["clips"][3]["clip"] = "Rail Yard 3"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_status(self):
        o = json.loads(self.good)
        o["clips"][3]["status"] = "length_mismatch"
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_runtime_does_not_leak(self):
        o = json.loads(self.good)
        o["clips"][1]["key_frames"] = 999
        fixes = check.check_runtime(DOC, json.dumps(o))
        self.assertTrue(fixes)
        for line in fixes:
            self.assertNotIn("121", line)


if __name__ == "__main__":
    unittest.main()
