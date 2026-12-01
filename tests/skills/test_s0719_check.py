import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0719" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0719_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Console 4 mixer: channel bank has failed completely, major repair needed.",
    "expected": {
        "notify": True,
        "equipment": "Console 4 mixer",
        "urgency": "urgent",
        "message": "channel bank has failed completely",
    },
}
GOOD = '{"notify": true, "equipment": "Console 4 mixer", "urgency": "urgent", "message": "channel bank has failed completely"}'


class TestS0719Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_notify_type_fails(self):
        bad = GOOD.replace('"notify": true', '"notify": "true"')
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_urgency_fails(self):
        bad = GOOD.replace('"urgent"', '"routine"')
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = GOOD[:-1] + ', "extra": 1}'
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_markdown_fence_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
