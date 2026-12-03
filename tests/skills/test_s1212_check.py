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


CASE = {
    "input": "Job Order JO-1032. Print 2,500 sheets for Harbor Supply Co. Materials: Bond paper 20lb x 2600, Toner cartridge x 2.",
    "expected": {
        "order_number": "JO-1032",
        "work_type": "printing",
        "quantity": 2500,
        "unit": "sheets",
        "materials": [{"name": "Bond paper 20lb", "amount": 2600}, {"name": "Toner cartridge", "amount": 2}],
    },
}

GOOD = json.dumps({
    "order_number": "JO-1032",
    "work_type": "printing",
    "quantity": 2500,
    "unit": "sheets",
    "materials": [{"name": "Bond paper 20lb", "amount": 2600}, {"name": "Toner cartridge", "amount": 2}],
})


class TestS1212Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fences_fail(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_string_quantity_fails(self):
        bad = json.loads(GOOD)
        bad["quantity"] = "2500"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_work_type_fails(self):
        bad = json.loads(GOOD)
        bad["work_type"] = "copying"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_amount_fails(self):
        bad = json.loads(GOOD)
        bad["materials"][1]["amount"] = 3
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = json.loads(GOOD)
        del bad["unit"]
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
