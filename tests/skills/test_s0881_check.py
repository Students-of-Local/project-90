import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "s0881" / "scripts"
NL = chr(10)


def _load(name):
    spec = importlib.util.spec_from_file_location("s0881_" + name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANSWER = _load("answer")

FACTS = {
    "site": "Harbor Supply Co",
    "guard": "Dana Whitfield",
    "shift_date": "2026-03-31",
    "entries": [
        {"time": "22:05", "location": "North Gate", "event": "routine_patrol", "loss_value": 0, "action_taken": "none"},
        {"time": "22:40", "location": "Dock 3", "event": "access_control", "loss_value": 0, "action_taken": "none"},
        {"time": "23:15", "location": "Warehouse B", "event": "property_damage", "loss_value": 350.0, "action_taken": "supervisor_notified"},
        {"time": "01:20", "location": "Yard", "event": "theft", "loss_value": 6200.0, "action_taken": "police_called"},
    ],
}

TEXT = NL.join([
    "SHIFT LOG - Harbor Supply Co",
    "Officer: Dana Whitfield   Date: 2026-03-31",
    "22:05 | North Gate | Rounds completed, all secure | loss $0.00 | no action needed",
    "22:40 | Dock 3 | Delivery received | loss $0.00 | nothing further",
    "23:15 | Warehouse B | Window broken | loss $350.00 | supervisor notified",
    "01:20 | Yard | Copper wire stolen | loss $6,200.00 | police called",
])


def make_case(facts=FACTS, text=TEXT):
    return {"input": text, "expected": ANSWER.answer(facts)}


class S0881Tests(unittest.TestCase):
    def setUp(self):
        self.case = make_case()
        self.good = copy.deepcopy(self.case["expected"])

    def test_answer_values(self):
        a = self.good
        self.assertEqual(a["irregularity_count"], 2)
        self.assertAlmostEqual(a["total_loss"], 6550.0)
        self.assertEqual(a["highest_severity"], "critical")
        self.assertEqual(a["overall_status"], "escalate")
        self.assertEqual(a["report_due"], "2026-04-01")
        self.assertEqual([e["severity"] for e in a["entries"]], ["none", "none", "minor", "critical"])

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(self.good)), [])
        self.assertEqual(CHECK.check_runtime(TEXT, json.dumps(self.good)), [])

    def test_fenced_valid_passes(self):
        out = "```json" + NL + json.dumps(self.good) + NL + "```"
        self.assertEqual(CHECK.check_grade(self.case, out), [])

    def test_quiet_shift(self):
        facts = {"site": "Quillon Depot", "guard": "Marcus Odell", "shift_date": "2026-02-28",
                 "entries": [{"time": "18:10", "location": "Main Lobby", "event": "access_control",
                              "loss_value": 0, "action_taken": "none"}]}
        text = "Quillon Depot Marcus Odell 2026-02-28 18:10 Main Lobby"
        case = make_case(facts, text)
        self.assertEqual(case["expected"]["report_due"], "2026-02-28")
        self.assertEqual(case["expected"]["overall_status"], "all_routine")
        self.assertEqual(CHECK.check_grade(case, json.dumps(case["expected"])), [])

    def test_major_without_critical(self):
        facts = copy.deepcopy(FACTS)
        facts["entries"][3]["loss_value"] = 800.0
        facts["entries"][3]["action_taken"] = "supervisor_notified"
        facts["entries"][3]["event"] = "equipment_damage"
        a = ANSWER.answer(facts)
        self.assertEqual(a["highest_severity"], "major")
        self.assertEqual(a["overall_status"], "irregularities_logged")

    def test_bad_outputs_fail(self):
        bads = []
        d = copy.deepcopy(self.good)
        del d["total_loss"]
        bads.append(json.dumps(d))
        d = copy.deepcopy(self.good)
        d["site"] = "x"
        bads.append(json.dumps(d))
        d = copy.deepcopy(self.good)
        d["irregularity_count"] = "2"
        bads.append(json.dumps(d))
        d = copy.deepcopy(self.good)
        d["irregularity_count"] = True
        bads.append(json.dumps(d))
        d = copy.deepcopy(self.good)
        d["total_loss"] = 6500.0
        bads.append(json.dumps(d))
        d = copy.deepcopy(self.good)
        d["report_due"] = "2026-04-02"
        bads.append(json.dumps(d))
        d = copy.deepcopy(self.good)
        d["entries"][2]["severity"] = "major"
        bads.append(json.dumps(d))
        d = copy.deepcopy(self.good)
        d["entries"] = d["entries"][:3]
        bads.append(json.dumps(d))
        d = copy.deepcopy(self.good)
        d["entries"][0], d["entries"][1] = d["entries"][1], d["entries"][0]
        bads.append(json.dumps(d))
        bads.append(json.dumps(self.good).replace('"critical"', '"critica"', 1))
        bads.append(json.dumps(self.good) + " extra")
        bads.append("")
        for bad in bads:
            self.assertTrue(CHECK.check_grade(self.case, bad), bad[:80])

    def test_runtime_catches_inconsistency(self):
        d = copy.deepcopy(self.good)
        d["overall_status"] = "all_routine"
        self.assertTrue(CHECK.check_runtime(TEXT, json.dumps(d)))
        d = copy.deepcopy(self.good)
        d["guard"] = "dana whitfield"
        self.assertTrue(CHECK.check_runtime(TEXT, json.dumps(d)))

    def test_whole_float_count_ok(self):
        d = copy.deepcopy(self.good)
        d["irregularity_count"] = 2.0
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(d)), [])
        d["irregularity_count"] = 2.4
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
