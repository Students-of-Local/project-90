import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0467" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0467_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Drawing DWG-207. Stated total 8300.5. Line items sum to 8350.5. Outlet missing on sheet 3.",
    "expected": {
        "drawing_id": "DWG-207",
        "verdict": "discrepancies_found",
        "estimate_total": 8300.5,
        "discrepancy_count": 2,
        "discrepancies": [
            {"category": "estimate", "item": "line_item"},
            {"category": "drawing", "item": "outlet"},
        ],
    },
}

GOOD = {
    "drawing_id": "DWG-207",
    "verdict": "discrepancies_found",
    "estimate_total": 8300.5,
    "discrepancy_count": 2,
    "discrepancies": [
        {"category": "estimate", "item": "line_item"},
        {"category": "drawing", "item": "outlet"},
    ],
}


def _dump(obj):
    return json.dumps(obj)


class TestS0467Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check.check_grade(CASE, _dump(GOOD)), [])

    def test_dropped_key_fails(self):
        bad = dict(GOOD)
        del bad["discrepancy_count"]
        self.assertTrue(check.check_grade(CASE, _dump(bad)))

    def test_wrong_drawing_id_fails(self):
        bad = dict(GOOD, drawing_id="x")
        self.assertTrue(check.check_grade(CASE, _dump(bad)))

    def test_string_number_fails(self):
        bad = dict(GOOD, estimate_total="8300.5")
        self.assertTrue(check.check_grade(CASE, _dump(bad)))

    def test_changed_total_fails(self):
        bad = dict(GOOD, estimate_total=8300.6)
        self.assertTrue(check.check_grade(CASE, _dump(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, _dump(GOOD) + " extra"))

    def test_wrong_discrepancy_fails(self):
        bad = dict(GOOD, discrepancies=[{"category": "standard", "item": "panel"}, {"category": "drawing", "item": "outlet"}])
        self.assertTrue(check.check_grade(CASE, _dump(bad)))


if __name__ == "__main__":
    unittest.main()
