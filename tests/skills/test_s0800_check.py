import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0800" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "study_type": "nerve_conduction",
    "patient_id": "P-20418",
    "physician": "Dr. Alvarez",
    "delivery_preference": "fax",
    "critical_finding": "no",
    "findings": [
        {"parameter": "Median motor distal latency (ms)", "value": 4.9, "low": 3.0, "high": 4.5},
        {"parameter": "Median motor amplitude (mV)", "value": 6.2, "low": 4.0, "high": 15.0},
        {"parameter": "Ulnar F-wave latency (ms)", "value": 32.0, "low": 24.0, "high": 32.0},
    ],
}
TEXT = ("Patient ID: P-20418\nReferring physician: Dr. Alvarez\n"
        "Median motor distal latency (ms) | 4.9 | 3.0-4.5\n"
        "Median motor amplitude (mV) | 6.2 | 4.0-15.0\n"
        "Ulnar F-wave latency (ms) | 32.0 | 24.0-32.0\n")


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": TEXT, "expected": self.exp}

    def test_expected_values(self):
        self.assertEqual(self.exp["abnormal_count"], 1)
        self.assertEqual(self.exp["delivery"], "fax")
        self.assertEqual(self.exp["findings"][2]["status"], "within_range")

    def test_critical(self):
        f = dict(FACTS, critical_finding="yes", findings=[FACTS["findings"][1]])
        a = ans.answer(f)
        self.assertEqual(a["delivery"], "phone")
        self.assertEqual(a["overall"], "abnormal")
        self.assertEqual(a["abnormal_count"], 0)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.exp)), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + json.dumps(self.exp) + "\n```"), [])

    def test_bad_fail(self):
        e = self.exp
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, json.dumps(e) + " junk"))
        b = dict(e); del b["overall"]
        self.assertTrue(check.check_grade(self.case, json.dumps(b)))
        b = dict(e, patient_id="x")
        self.assertTrue(check.check_grade(self.case, json.dumps(b)))
        b = dict(e, abnormal_count="1")
        self.assertTrue(check.check_grade(self.case, json.dumps(b)))
        b = dict(e, abnormal_count=2)
        self.assertTrue(check.check_grade(self.case, json.dumps(b)))
        b = dict(e, delivery="portal")
        self.assertTrue(check.check_grade(self.case, json.dumps(b)))
        b = json.loads(json.dumps(e)); b["findings"][0]["status"] = "below_range"
        self.assertTrue(check.check_grade(self.case, json.dumps(b)))
        b = json.loads(json.dumps(e)); b["findings"][2]["status"] = "above_range"
        self.assertTrue(check.check_grade(self.case, json.dumps(b)))
        b = dict(e, physician="Dr. Alvare")
        self.assertTrue(check.check_grade(self.case, json.dumps(b)))


if __name__ == "__main__":
    unittest.main()
