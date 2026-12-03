import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0427" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0427_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "facts",
    "expected": {
        "controller": "Line Four Controller",
        "backups": [
            {"name": "weld_seq_a.job", "kind": "program", "revision": 4, "status": "verified"},
            {"name": "servo_gain.cfg", "kind": "parameter", "revision": 2, "status": "failed_checksum"},
        ],
    },
}


class TestS0427Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["backups"][1]["status"] = "verified"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_revision_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["backups"][0]["revision"] = "4"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_dropped_file_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["backups"] = bad["backups"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
