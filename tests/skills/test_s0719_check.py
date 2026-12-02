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
    "Eastgate Studio B - Equipment Check. Supervisor on duty: Marcus Teller\n"
    "Policy: a repair is major when the estimate is $500.00 or more, or when the fault is a safety hazard.\n"
    "AV-101 | Harbor Mixer Console | worn fader caps | est $120.00\n"
    "AV-114 | Main Stage Projector | failed lamp driver | est $640.00\n"
    "AV-120 | Rack Power Strip | burning smell at outlet | est $45.00\n"
)

EXPECTED = {
    "supervisor": "Marcus Teller",
    "notify_supervisor": True,
    "major_count": 2,
    "major_cost_total": 685.0,
    "items": [
        {"equipment": "Harbor Mixer Console", "asset_tag": "AV-101", "major_repair": False, "priority": "none"},
        {"equipment": "Main Stage Projector", "asset_tag": "AV-114", "major_repair": True, "priority": "standard"},
        {"equipment": "Rack Power Strip", "asset_tag": "AV-120", "major_repair": True, "priority": "immediate"},
    ],
}
CASE = {"input": INPUT, "expected": EXPECTED}


def dump(o):
    return json.dumps(o)


class TestS0719(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, dump(EXPECTED)), [])
        self.assertEqual(check_runtime(INPUT, dump(EXPECTED)), [])

    def test_int_total_ok(self):
        o = json.loads(dump(EXPECTED))
        o["major_cost_total"] = 685
        self.assertEqual(check_grade(CASE, dump(o)), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, dump(EXPECTED) + " x"))

    def test_fenced_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + dump(EXPECTED) + "\n```"))

    def test_dropped_field_fails(self):
        o = json.loads(dump(EXPECTED))
        del o["major_count"]
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_text_x_fails(self):
        o = json.loads(dump(EXPECTED))
        o["supervisor"] = "x"
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_wrong_type_fails(self):
        o = json.loads(dump(EXPECTED))
        o["notify_supervisor"] = "true"
        self.assertTrue(check_grade(CASE, dump(o)))
        o = json.loads(dump(EXPECTED))
        o["major_count"] = "2"
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_wrong_total_fails(self):
        o = json.loads(dump(EXPECTED))
        o["major_cost_total"] = 685.1
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_wrong_priority_fails(self):
        o = json.loads(dump(EXPECTED))
        o["items"][2]["priority"] = "standard"
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_inconsistent_flags_fail(self):
        o = json.loads(dump(EXPECTED))
        o["items"][0]["major_repair"] = True
        self.assertTrue(check_runtime(INPUT, dump(o)))

    def test_name_case_change_fails(self):
        o = json.loads(dump(EXPECTED))
        o["items"][1]["equipment"] = "main stage projector"
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_extra_key_fails(self):
        o = json.loads(dump(EXPECTED))
        o["note"] = "ok"
        self.assertTrue(check_grade(CASE, dump(o)))

    def test_missing_item_fails(self):
        o = json.loads(dump(EXPECTED))
        o["items"].pop()
        self.assertTrue(check_grade(CASE, dump(o)))


if __name__ == "__main__":
    unittest.main()
