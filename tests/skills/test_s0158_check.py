import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0158" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0158_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

INPUT = "Record R-1042, shipped 3 March 2024, quantity 1,250, origin Riverside DC, destination North Hub. Policy: quantity under 1000."
EXPECTED = {
    "record_id": "R-1042",
    "shipment_date": "2024-03-03",
    "quantity": 1250,
    "origin": "Riverside DC",
    "destination": "North Hub",
    "policy_compliant": False,
    "violations": ["quantity must be under 1000 per shipment"],
}
CASE = {"input": INPUT, "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0158Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_runtime(INPUT, GOOD), [])
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(INPUT, "```json\n" + GOOD + "\n```"))

    def test_quantity_as_string_fails(self):
        bad = dict(EXPECTED, quantity="1250")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_compliance_as_string_fails(self):
        bad = dict(EXPECTED, policy_compliant="false")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_record_id_fails(self):
        bad = dict(EXPECTED, record_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="extra")
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))

    def test_inconsistent_compliance_fails(self):
        bad = dict(EXPECTED, policy_compliant=True)
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(INPUT, ""))


if __name__ == "__main__":
    unittest.main()
