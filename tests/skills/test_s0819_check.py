import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0819" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "report_date": "2025-06-10",
    "patients": [
        {"chart_no": "10442", "name": "Marta Reyes", "last_visit": "2024-12-14", "interval_months": 6, "status": "active"},
        {"chart_no": "20817", "name": "Tom Okafor", "last_visit": "2025-01-31", "interval_months": 3, "status": "active"},
        {"chart_no": "30555", "name": "Lena Park", "last_visit": "2024-02-29", "interval_months": 12, "status": "active"},
        {"chart_no": "40120", "name": "Priya Nair", "last_visit": "2025-03-03", "interval_months": 6, "status": "appointment_booked"},
        {"chart_no": "50233", "name": "Sam Du Bois", "last_visit": "2023-05-20", "interval_months": 6, "status": "opted_out"},
        {"chart_no": "60718", "name": "Ana Cruz", "last_visit": "2025-05-02", "interval_months": 4, "status": "active"},
    ],
}


def make_case():
    lines = ["Harbor Dental Care - Hygiene Recall Register", "Report date: " + FACTS["report_date"]]
    for p in FACTS["patients"]:
        lines.append("Chart %s | %s | last visit %s | recall %d mo | %s" % (
            p["chart_no"], p["name"], p["last_visit"], p["interval_months"], p["status"]))
    return {"input": "\n".join(lines), "expected": ans.answer(FACTS)}


class RecallCheckTest(unittest.TestCase):
    def test_answer_values(self):
        exp = ans.answer(FACTS)
        self.assertEqual([r["action"] for r in exp["patients"]],
                         ["send_reminder", "call_patient", "final_notice", "no_action", "remove_from_recall", "not_yet_due"])
        self.assertEqual([r["next_due"] for r in exp["patients"]],
                         ["2025-06-14", "2025-04-30", "2025-02-28", "2025-09-03", "2023-11-20", "2025-09-02"])
        self.assertEqual(exp["contact_count"], 3)

    def test_valid_passes(self):
        case = make_case()
        out = json.dumps(case["expected"])
        self.assertEqual(check.check_grade(case, out), [])
        self.assertEqual(check.check_runtime(case["input"], out), [])

    def test_bad_outputs_fail(self):
        case = make_case()
        good = case["expected"]
        bads = []
        d = copy.deepcopy(good)
        del d["contact_count"]
        bads.append(json.dumps(d))
        d = copy.deepcopy(good)
        d["patients"][0]["action"] = "call_patient"
        bads.append(json.dumps(d))
        d = copy.deepcopy(good)
        d["contact_count"] = "3"
        bads.append(json.dumps(d))
        d = copy.deepcopy(good)
        d["patients"][1]["next_due"] = "2025-04-29"
        bads.append(json.dumps(d))
        d = copy.deepcopy(good)
        d["patients"][0]["chart_no"] = "x"
        bads.append(json.dumps(d))
        d = copy.deepcopy(good)
        d["patients"] = d["patients"][:-1]
        bads.append(json.dumps(d))
        bads.append(json.dumps(good) + " done")
        bads.append("")
        for b in bads:
            self.assertTrue(check.check_grade(case, b))

    def test_runtime_flags_inconsistent_count(self):
        case = make_case()
        d = copy.deepcopy(case["expected"])
        d["contact_count"] = 5
        self.assertTrue(check.check_runtime(case["input"], json.dumps(d)))

    def test_month_end_clamp(self):
        facts = {"report_date": "2026-01-05", "patients": [
            {"chart_no": "C-1", "name": "Jo Whitfield", "last_visit": "2025-08-31", "interval_months": 6, "status": "active"}]}
        self.assertEqual(ans.answer(facts)["patients"][0]["next_due"], "2026-02-28")
        self.assertEqual(ans.answer(facts)["patients"][0]["action"], "not_yet_due")


if __name__ == "__main__":
    unittest.main()
