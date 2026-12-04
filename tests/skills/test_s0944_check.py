import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0944" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load("check")
ans = _load("answer")

FACTS = {
    "rooms": [
        {"room": "101", "wing": "female", "room_type": "standard", "beds": 2, "filled": 1},
        {"room": "102", "wing": "female", "room_type": "accessible", "beds": 2, "filled": 0},
        {"room": "201", "wing": "male", "room_type": "standard", "beds": 3, "filled": 2},
        {"room": "202", "wing": "male", "room_type": "standard", "beds": 2, "filled": 2},
    ],
    "students": [
        {"name": "Maya Ortiz", "gender": "female", "accessibility": "not_required"},
        {"name": "Lena Park", "gender": "female", "accessibility": "required"},
        {"name": "Tom Reyes", "gender": "male", "accessibility": "not_required"},
        {"name": "Jon Bell", "gender": "male", "accessibility": "not_required"},
        {"name": "Ana Cruz", "gender": "female", "accessibility": "not_required"},
    ],
}
INPUT = (
    "Room 101 Women's Wing standard 2 beds 1 filled; Room 102 Women's Wing accessible; "
    "Maya Ortiz, Lena Park, Tom Reyes, Jon Bell, Ana Cruz"
)


class TestS0944(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_answer_values(self):
        pos = [a["room_position"] for a in self.expected["assignments"]]
        self.assertEqual(pos, [1, 2, 3, 0, 0])

    def test_valid_passes(self):
        out = json.dumps(self.expected)
        self.assertEqual(chk.check_grade(self.case, out), [])
        self.assertEqual(chk.check_runtime(INPUT, out), [])

    def test_float_whole_ok(self):
        out = json.dumps(self.expected).replace("\"room_position\": 1}", "\"room_position\": 1.0}")
        self.assertEqual(chk.check_grade(self.case, out), [])

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(self.case, ""))

    def test_wrong_position_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["assignments"][0]["room_position"] = 2
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_string_position_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["assignments"][0]["room_position"] = "1"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_bool_position_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["assignments"][3]["room_position"] = False
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["assignments"][0]["student"] = "x"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(self.expected))
        del bad["assignments"][1]["room_position"]
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_dropped_entry_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["assignments"].pop()
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_junk_appended_fails(self):
        self.assertTrue(chk.check_grade(self.case, json.dumps(self.expected) + " extra"))

    def test_char_change_fails(self):
        out = json.dumps(self.expected).replace("Maya Ortiz", "Maya Ortis")
        self.assertTrue(chk.check_grade(self.case, out))

    def test_extra_key_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["note"] = "ok"
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_second_example_facts(self):
        facts = {
            "rooms": [
                {"room": "B12", "wing": "male", "room_type": "accessible", "beds": 1, "filled": 0},
                {"room": "B14", "wing": "male", "room_type": "standard", "beds": 2, "filled": 0},
                {"room": "C03", "wing": "female", "room_type": "standard", "beds": 4, "filled": 3},
            ],
            "students": [
                {"name": "Omar Haddad", "gender": "male", "accessibility": "required"},
                {"name": "Eli Novak", "gender": "male", "accessibility": "not_required"},
                {"name": "Priya Nair", "gender": "female", "accessibility": "not_required"},
                {"name": "Zoe Hart", "gender": "female", "accessibility": "not_required"},
                {"name": "Sam Lowe", "gender": "male", "accessibility": "not_required"},
            ],
        }
        pos = [a["room_position"] for a in ans.answer(facts)["assignments"]]
        self.assertEqual(pos, [1, 2, 3, 0, 2])


if __name__ == "__main__":
    unittest.main()
