import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0816" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0816_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Prenatal visit for PT-4471.",
    "expected": {
        "summary": "Thirty-two week gestation, reports mild ankle swelling.",
        "patient_id": "PT-4471",
        "visit_type": "prenatal",
        "key_findings": ["blood pressure 118/76", "fetal heart rate 140 bpm"],
    },
}


class TestS0816Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, self.good()), [])

    def test_wrong_patient_fails(self):
        bad = dict(CASE["expected"], patient_id="PT-4472")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_extra_finding_fails(self):
        bad = dict(CASE["expected"], key_findings=CASE["expected"]["key_findings"] + ["x"])
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_fence_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
