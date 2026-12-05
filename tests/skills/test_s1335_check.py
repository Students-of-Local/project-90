import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1335" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1335_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {"records": [{
    "order_number": "WO-40217", "site": "Harbor Hall A", "equipment": "Projector PX-220",
    "opened_on": "2026-02-03", "status": "closed", "technician": "Dana Okafor",
    "reports": [{"report_type": "test", "report_date": "2026-02-04", "result": "pass", "reading": 48.5}],
}]}
CASE = {"input": "x", "expected": EXPECTED}


class S1335CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["records"][0]["status"] = "open"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_reading_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["records"][0]["reports"][0]["reading"] = 48.4
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_bad_date_format_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["records"][0]["opened_on"] = "3 Feb 2026"
        self.assertTrue(check_runtime("x", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
