import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1256" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1256_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)


CASE = {
    "input": "As of: 2026-03-10\nItems:\n- CL-2041 | open | due 2026-03-05 | next action 2026-03-12\n- CL-2042 | closed | due 2026-02-20 | next action 2026-02-20",
    "expected": {
        "open_count": 1,
        "overdue_count": 1,
        "items": [
            {"ref": "CL-2041", "overdue": "yes", "next_action_date": "2026-03-12"},
            {"ref": "CL-2042", "overdue": "no", "next_action_date": "2026-02-20"},
        ],
    },
}


class S1256CheckTest(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(chk.check_grade(CASE, json.dumps(CASE["expected"])), [])

    def test_wrong_overdue_flag_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["items"][1]["overdue"] = "yes"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["open_count"] = 2
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
