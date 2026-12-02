import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0872" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0872_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Client CL-4471. Obj 1: target 80%, measured 84.5%, criterion met.",
    "expected": {
        "client_code": "CL-4471",
        "objectives": [
            {"objective_id": "Obj 1", "status": "met", "documentation": "Objective met at target criterion."}
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0872Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.dumps({
            "client_code": "CL-4471",
            "objectives": [{"objective_id": "Obj 1", "status": "progressing",
                            "documentation": "Objective progressing toward target criterion."}],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_altered_client_code_fails(self):
        bad = json.dumps({
            "client_code": "cl-4471",
            "objectives": CASE["expected"]["objectives"],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, GOOD + " extra"))


if __name__ == "__main__":
    unittest.main()
