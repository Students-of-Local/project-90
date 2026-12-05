import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0577" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0577_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Request from Harbor Supply Co for streamflow at GS-1182, March 2025.",
    "expected": {
        "requester": "Harbor Supply Co",
        "request_type": "streamflow",
        "station": "GS-1182",
        "period_start": "2025-03-01",
        "period_end": "2025-03-31",
        "record_count": 31,
        "total_volume": 4520.5,
    },
}

GOOD = json.dumps({
    "requester": "Harbor Supply Co",
    "request_type": "streamflow",
    "station": "GS-1182",
    "period_start": "2025-03-01",
    "period_end": "2025-03-31",
    "record_count": 31,
    "total_volume": 4520.5,
})


class TestS0577Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_requester_fails(self):
        bad = json.loads(GOOD)
        bad["requester"] = "harbor supply co"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(GOOD)
        bad["record_count"] = "31"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = json.loads(GOOD)
        bad["period_end"] = "March 31"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
