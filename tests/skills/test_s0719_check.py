import importlib.util
import json
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "skills" / "s0719" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0719_check", PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

INPUT = (
    "EASTGATE BROADCAST CENTER - Equipment Fault Log\n"
    "Policy: major when estimate is $5,000 or more, or manufacturer repair. Report to supervisor Dana Whitlock.\n"
    "1. Studio B Mixing Console - crackles; still working; in-house reseat; est $350\n"
    "2. Camera 3 Sensor Block - no picture; down; factory depot repair; est $2,800\n"
    "3. Lobby Display Wall - degraded; in-house swap; est $5,000\n"
)

EXPECTED = {
    "supervisor": "Dana Whitlock",
    "overall": "notify_supervisor",
    "notify_count": 2,
    "items": [
        {"equipment": "Studio B Mixing Console", "decision": "no_notice", "reason": "not_major", "priority": "none"},
        {"equipment": "Camera 3 Sensor Block", "decision": "notify_supervisor", "reason": "vendor_service_required", "priority": "urgent"},
        {"equipment": "Lobby Display Wall", "decision": "notify_supervisor", "reason": "cost_at_or_over_threshold", "priority": "routine"},
    ],
}

CASE = {"input": INPUT, "expected": EXPECTED}


def good():
    return json.dumps(EXPECTED)


class TestS0719(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, good()), [])
        self.assertEqual(check_runtime(INPUT, good()), [])

    def test_fenced_passes(self):
        self.assertEqual(check_grade(CASE, "```json\n" + good() + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended(self):
        self.assertTrue(check_grade(CASE, good() + " extra"))

    def test_dropped_field(self):
        d = json.loads(good())
        del d["overall"]
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_first_text_x(self):
        d = json.loads(good())
        d["supervisor"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_type_change(self):
        d = json.loads(good())
        d["notify_count"] = "2"
        self.assertTrue(check_grade(CASE, json.dumps(d)))
        d = json.loads(good())
        d["notify_count"] = True
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_char_change(self):
        d = json.loads(good())
        d["items"][0]["equipment"] = "Studio B Mixing Consolf"
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_wrong_decision(self):
        d = json.loads(good())
        d["items"][2]["decision"] = "no_notice"
        d["items"][2]["reason"] = "not_major"
        d["items"][2]["priority"] = "none"
        d["notify_count"] = 1
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_wrong_priority(self):
        d = json.loads(good())
        d["items"][1]["priority"] = "routine"
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_runtime_inconsistent_count(self):
        d = json.loads(good())
        d["notify_count"] = 3
        self.assertTrue(check_runtime(INPUT, json.dumps(d)))

    def test_missing_item(self):
        d = json.loads(good())
        d["items"].pop()
        self.assertTrue(check_grade(CASE, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
