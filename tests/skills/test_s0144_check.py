import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0144" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0144_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "subject_line: Your order ORD-4821 has shipped\nbody_text: Thank you for your purchase.",
    "expected": {
        "subject": "Your order ORD-4821 has shipped",
        "body": "Thank you for your purchase.",
    },
}


class TestS0144Check(unittest.TestCase):
    def test_valid_output_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check_runtime(CASE["input"], good), [])
        self.assertEqual(check_grade(CASE, good), [])

    def test_fenced_output_fails(self):
        bad = "```json\n" + json.dumps(CASE["expected"]) + "\n```"
        self.assertTrue(check_grade(CASE, bad))

    def test_altered_subject_fails(self):
        bad = json.dumps({"subject": "x", "body": CASE["expected"]["body"]})
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "note": "extra"})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
