import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0350" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0350_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "report_month": "2026-02-01",
    "sites": [{"site": "Harbor Supply Co", "uptime_percent": 99.87}],
    "incidents_by_severity": {"critical": 2, "major": 5, "minor": 11},
    "peak_link": "WAN-East-2",
    "peak_utilization_percent": 91.6,
}
CASE = {"input": "export", "expected": EXPECTED}


class TestS0350Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_severity_fails(self):
        bad = dict(EXPECTED, incidents_by_severity={"critical": 3, "major": 5, "minor": 11})
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_renamed_site_fails(self):
        bad = dict(EXPECTED, sites=[{"site": "harbor supply co", "uptime_percent": 99.87}])
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_runtime("export", "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
