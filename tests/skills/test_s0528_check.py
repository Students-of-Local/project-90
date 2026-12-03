import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0528" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0528", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {
    "title": "Commute Time and Well-Being Pilot",
    "table": [
        {"group": "Rail Commuters", "n": 48, "mean": 6.4},
        {"group": "Bus Commuters", "n": 52, "mean": 5.1},
    ],
    "fact_sheet": {"sample_size": 100, "highest_group": "Rail Commuters", "finding": "difference_found"},
    "report_summary": "Group means were compared on the outcome measure.",
}
CASE = {"input": "x", "expected": EXPECTED}


class TestS0528Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_bad_n_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["table"][0]["n"] = "48"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_finding_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["fact_sheet"]["finding"] = "no_difference"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["report_summary"]
        self.assertTrue(check.check_runtime("x", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
