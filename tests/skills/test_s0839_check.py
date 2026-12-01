import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0839" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0839_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Plan PL-4471. Wedge filter to shape dose gradient, in beam path.",
    "expected": {
        "plan_id": "PL-4471",
        "devices": [{"device": "wedge_filter", "purpose": "dose_gradient_shaping", "placement": "in_beam_path"}],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0839Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_changed_plan_id_fails(self):
        bad = json.dumps({**CASE["expected"], "plan_id": "x"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_device_fails(self):
        bad = json.loads(GOOD)
        bad["devices"][0]["device"] = "shield"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_device_fails(self):
        bad = json.loads(GOOD)
        bad["devices"] = []
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(GOOD)
        bad["note"] = "x"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
