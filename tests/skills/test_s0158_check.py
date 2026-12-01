import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0158" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0158_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "Record REC-204 was delivered on time. 40 units logged; limit 50.",
    "expected": {"record_id": "REC-204", "status": "on_time", "quantity": 40, "policy_compliant": True},
}


class TestS0158(unittest.TestCase):
    def test_valid_output_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, good), [])

    def test_wrong_boolean_fails(self):
        bad = json.dumps({**CASE["expected"], "policy_compliant": "true"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_quantity_type_fails(self):
        bad = json.dumps({**CASE["expected"], "quantity": "40"})
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "note": "x"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_fenced_output_fails(self):
        bad = "```json\n" + json.dumps(CASE["expected"]) + "\n```"
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
