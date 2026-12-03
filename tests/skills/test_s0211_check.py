import importlib.util
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0211" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0211_check", _path)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Report RPT-4417. Claims: 1,200.50; 340; 99.25. Status: submitted.",
    "expected": {"report_id": "RPT-4417", "claim_count": 3, "total_paid": 1639.75, "status": "submitted"},
}


class TestS0211(unittest.TestCase):
    def test_valid_passes(self):
        out = '{"report_id": "RPT-4417", "claim_count": 3, "total_paid": 1639.75, "status": "submitted"}'
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_total_fails(self):
        bad = '{"report_id": "RPT-4417", "claim_count": 3, "total_paid": 1639.7, "status": "submitted"}'
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_report_id_fails(self):
        bad = '{"report_id": "rpt-4417", "claim_count": 3, "total_paid": 1639.75, "status": "submitted"}'
        self.assertTrue(check_grade(CASE, bad))

    def test_string_count_fails(self):
        bad = '{"report_id": "RPT-4417", "claim_count": "3", "total_paid": 1639.75, "status": "submitted"}'
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
