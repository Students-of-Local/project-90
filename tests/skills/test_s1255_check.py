import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1255" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1255_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "OF-204 | file | Harbor Supply Co Order | 2026-03-02 | 3",
    "expected": {"items": [
        {"item_id": "OF-204", "action": "file", "subject": "Harbor Supply Co Order",
         "date": "2026-03-02", "count": 3, "result": "completed"},
    ]},
}


class TestS1255Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_result_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["items"][0]["result"] = "pending"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["items"][0]["count"] = "3"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
