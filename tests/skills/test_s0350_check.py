import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0350" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0350_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "report_month": "2026-03-01",
    "network_name": "Harbor Campus Network",
    "network_availability_percent": 98.61,
    "total_outage_minutes": 1245,
    "total_incidents": 4,
    "devices": [
        {"device_name": "Core Router 1", "availability_percent": 99.9, "status": "stable"},
        {"device_name": "Access Switch 4", "availability_percent": 97.31, "status": "degraded"},
    ],
}
CASE = {"input": "log", "expected": EXPECTED}

GOOD = (
    '{"report_month": "2026-03-01", "network_name": "Harbor Campus Network", '
    '"devices": [{"device_name": "Core Router 1", "availability_percent": 99.9, "status": "stable"}, '
    '{"device_name": "Access Switch 4", "availability_percent": 97.31, "status": "degraded"}], '
    '"network_availability_percent": 98.61, "total_outage_minutes": 1245, "total_incidents": 4}'
)


class TestS0350Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_bad_month_fails(self):
        bad = GOOD.replace("2026-03-01", "2026-03-15")
        self.assertTrue(check_grade(CASE, bad))

    def test_bad_network_name_fails(self):
        bad = GOOD.replace("Harbor Campus Network", "harbor campus network")
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_total_fails(self):
        bad = GOOD.replace("1245", "1246")
        self.assertTrue(check_grade(CASE, bad))

    def test_bad_status_enum_fails(self):
        bad = GOOD.replace("degraded", "bad")
        self.assertTrue(check_runtime("log", bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
