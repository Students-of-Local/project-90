import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0088" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0088_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade


EXPECTED = {
    "entity": "Harbor Supply Co",
    "period": "Q3 2025",
    "overall_compliant": True,
    "items": [{"name": "Minimum operating reserve", "status": "compliant"}],
}
CASE = {"input": "", "expected": EXPECTED}


class TestS0088Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, items=[{"name": "Minimum operating reserve", "status": "non_compliant"}])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_bool_type_fails(self):
        bad = dict(EXPECTED, overall_compliant="true")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_invalid_status_runtime_fails(self):
        bad = {"entity": "x", "period": "y", "overall_compliant": True, "items": [{"name": "a", "status": "ok"}]}
        self.assertTrue(check_runtime("", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
