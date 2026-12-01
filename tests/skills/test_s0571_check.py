import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0571" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0571_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

INPUT = "Client C-1042. Individual session on March 3, 2024, 50 minutes."
EXPECTED = {
    "client_id": "C-1042",
    "session_date": "March 3, 2024",
    "session_type": "individual",
    "duration_minutes": 50,
    "presenting_concern": "sleep disruption after a work transition",
    "interventions": ["cognitive_behavioral", "psychoeducation"],
    "status": "complete",
    "next_session": "scheduled",
}
CASE = {"input": INPUT, "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0571Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_runtime(INPUT, GOOD), [])
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(INPUT, "```json\n" + GOOD + "\n```"))

    def test_string_duration_fails(self):
        bad = dict(EXPECTED, duration_minutes="50")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_text_fails(self):
        bad = dict(EXPECTED, client_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, notes="extra")
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
