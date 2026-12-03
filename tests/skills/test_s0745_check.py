import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0745" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0745_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


CASE = {
    "input": "Archive: Harbor Supply Co\nReview date: 2026-03-14\n- poster_spring_v2.psd, layout, filed, 12,450 KB\n",
    "expected": {
        "archive_name": "Harbor Supply Co",
        "review_date": "2026-03-14",
        "entries": [
            {"file_name": "poster_spring_v2.psd", "kind": "work_product", "status": "filed", "size_kb": 12450},
        ],
        "filed_count": 1,
        "renamed_count": 0,
        "retired_count": 0,
        "total_kb": 12450,
    },
}


class TestS0745Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_commas_in_size_fail(self):
        bad = json.loads(self.good())
        bad["entries"][0]["size_kb"] = "12,450"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = json.loads(self.good())
        bad["total_kb"] = 12451
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(self.good())
        bad["entries"][0]["status"] = "retired"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_runtime_flags_fence(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
