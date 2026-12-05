import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1378" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1378_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


class TestS1378Check(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "Batch B-2041 ...",
            "expected": {"batch_id": "B-2041", "calc_type": "requirement", "value_kg": 781.25},
        }

    def test_valid_passes(self):
        out = json.dumps({"batch_id": "B-2041", "calc_type": "requirement", "value_kg": 781.25})
        self.assertEqual(check_grade(self.case, out), [])

    def test_wrong_value_fails(self):
        out = json.dumps({"batch_id": "B-2041", "calc_type": "requirement", "value_kg": 500.0})
        self.assertTrue(check_grade(self.case, out))

    def test_string_number_fails(self):
        out = json.dumps({"batch_id": "B-2041", "calc_type": "requirement", "value_kg": "781.25"})
        self.assertTrue(check_grade(self.case, out))

    def test_wrong_batch_id_fails(self):
        out = json.dumps({"batch_id": "b-2041", "calc_type": "requirement", "value_kg": 781.25})
        self.assertTrue(check_grade(self.case, out))

    def test_fenced_output_fails(self):
        out = "```json\n{\"batch_id\": \"B-2041\", \"calc_type\": \"requirement\", \"value_kg\": 781.25}\n```"
        self.assertTrue(check_runtime(self.case["input"], out))

    def test_empty_fails(self):
        self.assertTrue(check_grade(self.case, ""))


if __name__ == "__main__":
    unittest.main()
