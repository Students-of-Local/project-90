import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0813" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "patient_id": "Ward-0417-B",
    "age_years": 40,
    "tests": [
        {"test": "accommodation_amplitude_d", "value": 2.5},
        {"test": "npc_break_cm", "value": 12},
        {"test": "near_deviation_pd", "value": 8},
    ],
}
INPUT = (
    "Binocular Vision Clinic | ID Ward-0417-B | Patient aged 40\n"
    "Push-up amplitude of accommodation: 2.5 D\nNPC break 12 cm\n"
    "Prism cover test at 33 cm: +8 PD\n"
)


class TestS0813(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_answer_values(self):
        self.assertEqual([r["interpretation"] for r in self.expected["results"]],
                         ["abnormal", "abnormal", "borderline"])
        self.assertEqual(self.expected["overall"], "refer_ophthalmologist")

    def test_edges(self):
        self.assertEqual(ans.classify("npc_break_cm", 6, 10), "normal")
        self.assertEqual(ans.classify("npc_break_cm", 10, 10), "borderline")
        self.assertEqual(ans.classify("distance_deviation_pd", -12, 10), "abnormal")
        self.assertEqual(ans.classify("va_worse_eye_logmar", 0.3, 10), "borderline")
        self.assertEqual(ans.classify("accommodation_amplitude_d", 12.75, 9), "normal")
        self.assertEqual(ans.classify("accommodation_amplitude_d", 10.75, 9), "borderline")
        self.assertEqual(ans.classify("accommodation_amplitude_d", 10.5, 9), "abnormal")

    def test_good_passes(self):
        out = json.dumps(self.expected)
        self.assertEqual(check.check_grade(self.case, out), [])
        self.assertEqual(check.check_runtime(INPUT, out), [])

    def test_fenced_passes(self):
        out = "```json\n" + json.dumps(self.expected) + "\n```"
        self.assertEqual(check.check_grade(self.case, out), [])

    def test_bad_outputs_fail(self):
        e = self.expected
        bads = []
        b = json.loads(json.dumps(e)); b["results"][2]["interpretation"] = "normal"; bads.append(b)
        b = json.loads(json.dumps(e)); del b["overall"]; bads.append(b)
        b = json.loads(json.dumps(e)); b["patient_id"] = "x"; bads.append(b)
        b = json.loads(json.dumps(e)); b["abnormal_count"] = "2"; bads.append(b)
        b = json.loads(json.dumps(e)); b["abnormal_count"] = 3; bads.append(b)
        b = json.loads(json.dumps(e)); b["results"] = b["results"][:2]; bads.append(b)
        b = json.loads(json.dumps(e)); b["results"].reverse(); bads.append(b)
        b = json.loads(json.dumps(e)); b["patient_id"] = "ward-0417-b"; bads.append(b)
        b = json.loads(json.dumps(e)); b["overall"] = "recheck_3_months"; bads.append(b)
        for bad in bads:
            self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, json.dumps(e) + " x"))
        self.assertTrue(check.check_grade(self.case, "not json"))

    def test_runtime_hints(self):
        b = json.loads(json.dumps(self.expected))
        b["borderline_count"] = 0
        fixes = check.check_runtime(INPUT, json.dumps(b))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))


if __name__ == "__main__":
    unittest.main()
