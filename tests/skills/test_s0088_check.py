import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0088" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0088_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "entity": "Harbor Supply Co",
    "period": "FY2025 Q3",
    "reserve_checks": [
        {"name": "Operating Reserve", "status": "exceeds"},
        {"name": "Debt Service Reserve", "status": "meets"},
    ],
    "cash_flow_compliant": False,
    "all_requirements_met": False,
}
CASE = {"input": "packet", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0088(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_string_boolean_fails(self):
        bad = dict(EXPECTED, cash_flow_compliant="false")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["reserve_checks"][1]["status"] = "exceeds"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_changed_entity_case_fails(self):
        bad = dict(EXPECTED, entity="HARBOR SUPPLY CO")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(mod.check_runtime("packet", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
