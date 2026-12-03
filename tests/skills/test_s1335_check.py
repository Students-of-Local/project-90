import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1335" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1335_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "work_order_id": "WO-40721",
    "site": "Harbor Supply Co",
    "equipment": "Projector PJ-220",
    "service_type": "maintenance",
    "test_result": "pass",
    "readings": [{"parameter": "Lamp hours", "value": 1420, "unit": "h"}],
    "maintenance_items": ["Cleaned air filter"],
}
CASE = {"input": "packet", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS1335Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_site_fails(self):
        bad = dict(EXPECTED, site="Harbor Supply")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, readings=[{"parameter": "Lamp hours", "value": "1420", "unit": "h"}])
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
