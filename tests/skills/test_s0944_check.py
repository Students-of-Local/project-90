import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0944" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0944_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANS = _load("answer")

FACTS = {
    "rooms": [
        {"room_number": 101, "wing": "women", "beds": 2, "occupied": 1, "accessible": "yes", "floor": "standard"},
        {"room_number": 102, "wing": "women", "beds": 2, "occupied": 0, "accessible": "no", "floor": "quiet"},
        {"room_number": 103, "wing": "women", "beds": 3, "occupied": 3, "accessible": "no", "floor": "standard"},
        {"room_number": 201, "wing": "men", "beds": 2, "occupied": 0, "accessible": "no", "floor": "standard"},
        {"room_number": 202, "wing": "men", "beds": 2, "occupied": 1, "accessible": "no", "floor": "quiet"},
        {"room_number": 301, "wing": "inclusive", "beds": 2, "occupied": 0, "accessible": "yes", "floor": "quiet"},
        {"room_number": 302, "wing": "inclusive", "beds": 1, "occupied": 0, "accessible": "no", "floor": "standard"},
    ],
    "students": [
        {"name": "Priya Nair", "wing": "women", "accessible_need": "no", "quiet_pref": "quiet"},
        {"name": "Tom Okafor", "wing": "men", "accessible_need": "no", "quiet_pref": "any"},
        {"name": "Ana Soto", "wing": "women", "accessible_need": "yes", "quiet_pref": "any"},
        {"name": "Lee Chen", "wing": "inclusive", "accessible_need": "no", "quiet_pref": "quiet"},
        {"name": "Omar Haddad", "wing": "inclusive", "accessible_need": "yes", "quiet_pref": "quiet"},
        {"name": "Jo Park", "wing": "women", "accessible_need": "yes", "quiet_pref": "any"},
    ],
}

INPUT = (
    "Room | Wing | Beds | Filled | Accessible | Floor\n"
    "101 | Women's | 2 | 1 | yes | standard\n102 | Women's | 2 | 0 | no | quiet\n"
    "103 | Women's | 3 | 3 | no | standard\n201 | Men's | 2 | 0 | no | standard\n"
    "202 | Men's | 2 | 1 | no | quiet\n301 | all-gender | 2 | 0 | yes | quiet\n"
    "302 | all-gender | 1 | 0 | no | standard\n\n"
    "Priya Nair, Tom Okafor, Ana Soto, Lee Chen, Omar Haddad, Jo Park\n"
)


class TestS0944(unittest.TestCase):
    def setUp(self):
        self.expected = ANS.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        rooms = [a["room"] for a in self.expected["assignments"]]
        self.assertEqual(rooms, [102, 201, 101, 302, 301, 0])

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])
        self.assertEqual(CHECK.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(CHECK.check_grade(self.case, ""))

    def test_junk_fails(self):
        self.assertTrue(CHECK.check_grade(self.case, self.good + " done"))

    def test_wrong_room_fails(self):
        bad = json.loads(self.good)
        bad["assignments"][0]["room"] = 101
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(self.good)
        bad["assignments"][5]["status"] = "assigned"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = json.loads(self.good)
        bad["assignments"][0]["student"] = "x"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_string_room_fails(self):
        bad = json.loads(self.good)
        bad["assignments"][1]["room"] = "201"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["assignments"][2]["status"]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_dropped_student_fails(self):
        bad = json.loads(self.good)
        bad["assignments"].pop()
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_float_whole_ok_fraction_fails(self):
        ok = json.loads(self.good)
        ok["assignments"][0]["room"] = 102.0
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(ok)), [])
        bad = json.loads(self.good)
        bad["assignments"][0]["room"] = 102.5
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(bad)))

    def test_runtime_waitlist_needs_zero(self):
        bad = json.loads(self.good)
        bad["assignments"][5]["room"] = 101
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
