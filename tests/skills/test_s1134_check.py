import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1134" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1134_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "job_name": "Spring Catalog Layout",
    "review_state": "revisions_requested",
    "revision_count": 3,
    "latest_instruction": "Enlarge the product callouts on page 7.",
    "latest_date": "2026-03-14",
}
CASE = {"input": "x", "expected": EXPECTED}


def _good() -> str:
    return json.dumps(EXPECTED)


class TestS1134(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_not_json_fails(self):
        self.assertTrue(check_runtime("x", "not json"))

    def test_wrong_state_fails(self):
        bad = dict(EXPECTED, review_state="approved")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_count_as_string_fails(self):
        bad = dict(EXPECTED, revision_count="3")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(EXPECTED, latest_date="14 March 2026")
        self.assertTrue(check_runtime("x", json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_runtime("x", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
