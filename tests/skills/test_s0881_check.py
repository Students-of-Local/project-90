import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0881" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load("check")
ans = _load("answer")

FACTS = {
    "site": "Harbor Supply Co",
    "officer": "Dana Whitfield",
    "shift_date": "2025-03-31",
    "shift_start": "18:00",
    "entries": [
        {"time": "18:10", "location": "Main Gate", "note": "Opening round of lot A completed", "category": "patrol_round", "loss_usd": 0, "action": "none"},
        {"time": "21:45", "location": "Dock 4", "note": "Two pallet jacks reported missing from cage", "category": "theft", "loss_usd": 1800, "action": "police_called"},
        {"time": "00:20", "location": "Lobby", "note": "Man without badge found in stairwell", "category": "unauthorized_person", "loss_usd": 0, "action": "supervisor_notified"},
        {"time": "02:05", "location": "Server Room", "note": "Door card reader cracked", "category": "equipment_damage", "loss_usd": 240.5, "action": "facilities_called"},
    ],
}


def make_input(f):
    lines = ["Site: %s   Officer: %s   Date: %s   Shift start: %s" % (f["site"], f["officer"], f["shift_date"], f["shift_start"]),
             "Time | Post | Code | Narrative | Loss | Action"]
    for e in f["entries"]:
        lines.append("%s | %s | %s | %s | $%s | %s" % (e["time"], e["location"], e["category"].upper(), e["note"], e["loss_usd"], e["action"]))
    return "\n".join(lines)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": make_input(FACTS), "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(self.case, self.good), [])
        self.assertEqual(chk.check_runtime(self.case["input"], self.good), [])

    def test_rollover(self):
        self.assertEqual(self.expected["entries"][2]["logged_at"], "2025-04-01T00:20:00Z")
        self.assertEqual(self.expected["irregularity_count"], 3)
        self.assertEqual(self.expected["total_loss_usd"], 2040.5)

    def test_fenced_ok(self):
        self.assertEqual(chk.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(chk.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(chk.check_grade(self.case, self.good + " extra"))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad["site"]
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_text_x(self):
        bad = copy.deepcopy(self.expected)
        bad["site"] = "x"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = copy.deepcopy(self.expected)
        bad["irregularity_count"] = "3"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["entries"][0]["loss_usd"] = False
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_wrong_day(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][2]["logged_at"] = "2025-03-31T00:20:00Z"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_one_char_loss(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][3]["loss_usd"] = 240.6
        bad["total_loss_usd"] = 2040.6
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_wrong_priority(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][3]["priority"] = "urgent"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_one_char_narrative(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][1]["narrative"] = bad["entries"][1]["narrative"][:-1] + "s"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_dropped_entry(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"].pop(0)
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_activity_only(self):
        f = copy.deepcopy(FACTS)
        f["entries"] = f["entries"][:1] * 3
        out = ans.answer(f)
        self.assertEqual(out["report_type"], "activity_only")
        case = {"input": make_input(f), "expected": out}
        self.assertEqual(chk.check_grade(case, json.dumps(out)), [])


if __name__ == "__main__":
    unittest.main()
