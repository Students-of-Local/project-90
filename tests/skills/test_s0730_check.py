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


chk = _load("check")
ans = _load("answer")
check_grade = chk.check_grade

FACTS = {
    "reel": "Reel 2 Night Harbor",
    "frame_rate": 24,
    "clips": [
        {"clip_id": "SC12-TK3", "log_key_number": "KJ 23 4567 1234+08", "material_key_number": "KJ 23 4567 1234+08", "log_tc_in": "01:02:10:05", "log_tc_out": "01:02:18:12", "material_tc_in": "01:02:10:05", "material_tc_out": "01:02:18:12"},
        {"clip_id": "SC12-TK4", "log_key_number": "KJ 23 4567 1250+02", "material_key_number": "KJ 23 4567 1205+02", "log_tc_in": "01:03:00:00", "log_tc_out": "01:03:07:10", "material_tc_in": "01:03:00:00", "material_tc_out": "01:03:07:10"},
        {"clip_id": "SC14-TK1", "log_key_number": "KJ 23 4567 2001+00", "material_key_number": "KJ 23 4567 2001+00", "log_tc_in": "01:05:00:00", "log_tc_out": "01:05:09:10", "material_tc_in": "01:05:00:00", "material_tc_out": "01:05:09:30"},
        {"clip_id": "SC15-TK2", "log_key_number": "KJ 23 4568 0010+11", "material_key_number": "KJ 23 4568 0010+12", "log_tc_in": "01:06:20:08", "log_tc_out": "01:06:25:00", "material_tc_in": "01:06:20:08", "material_tc_out": "01:06:24:23"},
    ],
}


def make_input(f):
    lines = ["REEL CHECK SHEET - %s - %d fps" % (f["reel"], f["frame_rate"]), "LAB LOG"]
    for c in f["clips"]:
        lines.append("%s  %s  %s  %s" % (c["clip_id"], c["log_key_number"], c["log_tc_in"], c["log_tc_out"]))
    lines.append("READ-BACK")
    for c in f["clips"]:
        lines.append("%s  %s  %s  %s" % (c["clip_id"], c["material_key_number"], c["material_tc_in"], c["material_tc_out"]))
    return chr(10).join(lines)


class S0730Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": make_input(FACTS), "expected": self.expected}

    def test_answer_values(self):
        v = [c["verdict"] for c in self.expected["clips"]]
        self.assertEqual(v, ["verified", "fix_key_number", "fix_timecode", "fix_both"])
        self.assertEqual(self.expected["verified_count"], 1)
        self.assertEqual(self.expected["clips"][2]["timecode_status"], "invalid")
        self.assertEqual(self.expected["clips"][3]["timecode_status"], "mismatch")

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, json.dumps(self.expected)), [])

    def test_fenced_passes(self):
        out = "```json" + chr(10) + json.dumps(self.expected) + chr(10) + "```"
        self.assertEqual(check_grade(self.case, out), [])

    def test_wrong_verdict_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["clips"][1]["verdict"] = "verified"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_status_consistent_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["clips"][2]["timecode_status"] = "mismatch"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(self.expected))
        del bad["verified_count"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_text_changed_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["reel"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(self.expected))
        bad["clips"][0]["clip_id"] = "SC12-TK4"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_type_changes_fail(self):
        bad = json.loads(json.dumps(self.expected))
        bad["verified_count"] = "1"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad["verified_count"] = True
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check_grade(self.case, json.dumps(self.expected) + " x"))
        self.assertTrue(check_grade(self.case, ""))

    def test_order_swapped_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["clips"].reverse()
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_runtime_count_mismatch(self):
        bad = json.loads(json.dumps(self.expected))
        bad["verified_count"] = 3
        self.assertTrue(chk.check_runtime(self.case["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
