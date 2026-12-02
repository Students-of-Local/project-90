import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0467" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0467_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


GOOD = {
    "project": "Harbor Lane",
    "standard": "NEC-2020",
    "drawing_sheets_reviewed": 14,
    "nonconforming_sheets": 2,
    "estimate_total": 2240.0,
    "recomputed_total": 2240.0,
    "arithmetic_accurate": True,
    "verdict": "inaccurate",
}
CASE = {"input": "irrelevant", "expected": GOOD}


class TestS0467Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_missing_key_fails(self):
        bad = dict(GOOD)
        del bad["verdict"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(GOOD, arithmetic_accurate="true")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bool_not_int(self):
        bad = dict(GOOD, drawing_sheets_reviewed=True)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_verdict_fails(self):
        bad = dict(GOOD, verdict="accurate")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_project_changed_fails(self):
        bad = dict(GOOD, project="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(None, "not json"))

    def test_extra_key_fails(self):
        bad = dict(GOOD, note="x")
        self.assertTrue(check_runtime(None, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
