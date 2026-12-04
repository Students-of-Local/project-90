import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1212" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1212_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "job_id": "JO-2210",
    "work_type": "binding",
    "quantity": 233000,
    "unit": "pages",
    "materials": [{"name": "Quillon Cover Board", "quantity": 12000}],
}
CASE = {"input": "Order JO-2210 calls for binding of 233,000 pages.", "expected": EXPECTED}


class S1212CheckTest(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_quantity_fails(self):
        bad = dict(EXPECTED, quantity=23300)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_quantity_fails(self):
        bad = dict(EXPECTED, quantity="233000")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_lowercased_name_fails(self):
        bad = dict(EXPECTED, materials=[{"name": "quillon cover board", "quantity": 12000}])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + json.dumps(EXPECTED) + "\n```"))

    def test_dropped_material_fails(self):
        bad = dict(EXPECTED, materials=[])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
