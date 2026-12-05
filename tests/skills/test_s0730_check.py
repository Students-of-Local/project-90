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
    "frame_rate": "24",
    "clips": [
        {"clip_name": "Harbor Pier Wide", "key_number_cut": "KJ 23 4567 8901+12", "key_number_lab": "KJ 23 4567 8901+12", "tc_in": "01:02:03:04", "tc_out": "01:02:05:10", "tc_duration": "00:00:02:06"},
        {"clip_name": "Dock Crane Close", "key_number_cut": "KJ 23 4567 8911+12", "key_number_lab": "KJ 23 4567 8901+12", "tc_in": "00:10:00:05", "tc_out": "00:10:03:30", "tc_duration": "00:00:03:25"},
        {"clip_name": "Net Loft Insert", "key_number_cut": "kj 23 4570 0100+03", "key_number_lab": "KJ 23 4570 0100+03", "tc_in": "00:20:00:00", "tc_out": "00:20:02:00", "tc_duration": "00:00:02:00"},
        {"clip_name": "Boat Ramp Low", "key_number_cut": "KJ 23 4575 2200+07", "key_number_lab": "KJ 23 4575 2200+07", "tc_in": "00:30:05:00", "tc_out": "00:30:05:00", "tc_duration": "00:00:00:00"},
        {"clip_name": "Salt Shed Door", "key_number_cut": "KJ 23 4580 3300+15", "key_number_lab": "KJ 23 4580 3300+15", "tc_in": "00:40:00:00", "tc_out": "00:40:03:00", "tc_duration": "00:00:02:20"},
        {"clip_name": "Pump House", "key_number_cut": "KJ 23 4590 3300+16", "key_number_lab": "KJ 23 4590 3300+16", "tc_in": "00:50:00:00", "tc_out": "00:50:01:00", "tc_duration": "00:00:01:00"},
    ],
}


def _case():
    text = "CUT LIST 24 fps\n" + "\n".join(c["clip_name"] for c in FACTS["clips"])
    return {"input": text, "expected": ans.answer(FACTS)}


class TestS0730(unittest.TestCase):
    def test_answer_values(self):
        got = [(c["key_number_status"], c["timecode_status"]) for c in ans.answer(FACTS)["clips"]]
        self.assertEqual(got, [
            ("match", "ok"), ("mismatch", "invalid_code"), ("malformed", "ok"),
            ("match", "out_before_in"), ("match", "duration_error"), ("malformed", "ok"),
        ])

    def test_valid_passes(self):
        case = _case()
        self.assertEqual(check.check_grade(case, json.dumps(case["expected"])), [])
        self.assertEqual(check.check_runtime(case["input"], json.dumps(case["expected"])), [])

    def test_bad_outputs_fail(self):
        case = _case()
        good = case["expected"]
        bads = []
        bads.append("")
        bads.append(json.dumps(good) + " x")
        b = json.loads(json.dumps(good)); b["clips"][0]["clip_name"] = "x"; bads.append(json.dumps(b))
        b = json.loads(json.dumps(good)); b["clips"][1]["timecode_status"] = "ok"; bads.append(json.dumps(b))
        b = json.loads(json.dumps(good)); b["clips"][2]["key_number_status"] = "mismatch"; bads.append(json.dumps(b))
        b = json.loads(json.dumps(good)); del b["clips"][0]["key_number_status"]; bads.append(json.dumps(b))
        b = json.loads(json.dumps(good)); b["clips"][0]["clip_name"] = 5; bads.append(json.dumps(b))
        b = json.loads(json.dumps(good)); b["clips"] = b["clips"][:-1]; bads.append(json.dumps(b))
        b = json.loads(json.dumps(good)); b["clips"][0]["clip_name"] = "Harbor Pier Wid"; bads.append(json.dumps(b))
        for bad in bads:
            self.assertTrue(check.check_grade(case, bad))


if __name__ == "__main__":
    unittest.main()
