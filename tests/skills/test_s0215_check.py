import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0215" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0215_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Schedule: Regional Licensing Schedule 2026. Base fee: 150 dollars. Harbor Supply Co (wholesale, 10%, on time). Quillon Foods LLC (retail, 5%, filed late).",
    "expected": {
        "schedule_name": "Regional Licensing Schedule 2026",
        "applications": [
            {"applicant": "Harbor Supply Co", "fee": 165.0},
            {"applicant": "Quillon Foods LLC", "fee": 182.5},
        ],
        "total_to_collect": 347.5,
    },
}

GOOD = json.dumps({
    "schedule_name": "Regional Licensing Schedule 2026",
    "applications": [
        {"applicant": "Harbor Supply Co", "fee": 165.0},
        {"applicant": "Quillon Foods LLC", "fee": 182.5},
    ],
    "total_to_collect": 347.5,
})


class TestS0215Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_missing_late_penalty_fails(self):
        bad = json.dumps({
            "schedule_name": "Regional Licensing Schedule 2026",
            "applications": [
                {"applicant": "Harbor Supply Co", "fee": 165.0},
                {"applicant": "Quillon Foods LLC", "fee": 157.5},
            ],
            "total_to_collect": 322.5,
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_total_fails(self):
        bad = GOOD.replace("347.5", "347.4")
        self.assertTrue(check_grade(CASE, bad))

    def test_fence_is_rejected(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_extra_key_fails_runtime(self):
        obj = json.loads(GOOD)
        obj["note"] = "x"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(obj)))


if __name__ == "__main__":
    unittest.main()
