import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0723" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0723_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS = {"channel": "Studio B Feed 2", "fidelity_reading": 34, "fidelity_target": 40,
         "fidelity_tolerance": 3, "fidelity_setting": 52, "brightness_reading": 7.5,
         "brightness_target": 7.5, "brightness_tolerance": 1, "brightness_setting": 18,
         "contrast_reading": 104, "contrast_target": 100, "contrast_tolerance": 2,
         "contrast_setting": 61}
INPUT = ("Feed: Studio B Feed 2. Spec: chroma 40 +/-3, black 7.5 +/-1, white 100 +/-2. "
         "Scope: chroma 34, black 7.5, white 104. Console: chroma 52, black 18, gain 61.")
EXPECTED = answer_mod.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0723(unittest.TestCase):
    def test_answer_values(self):
        self.assertEqual([c["action"] for c in EXPECTED["controls"]], ["raise", "hold", "lower"])
        self.assertEqual([c["new_setting"] for c in EXPECTED["controls"]], [58, 18, 57])
        self.assertEqual(EXPECTED["adjustments_needed"], 2)
        self.assertEqual(EXPECTED["status"], "adjust")

    def test_equal_to_tolerance_holds(self):
        f = dict(FACTS, fidelity_reading=37)
        self.assertEqual(answer_mod.answer(f)["controls"][0]["action"], "hold")

    def test_decimal(self):
        f = dict(FACTS, brightness_reading=5, brightness_setting=20.5)
        c = answer_mod.answer(f)["controls"][1]
        self.assertEqual((c["action"], c["new_setting"], c["error"]), ("raise", 23, -2.5))

    def test_valid_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check_grade(CASE, out), [])
        self.assertEqual(check_runtime(INPUT, out), [])

    def test_fenced_passes(self):
        out = "```json\n" + json.dumps(EXPECTED) + "\n```"
        self.assertEqual(check_grade(CASE, out), [])

    def test_float_whole_ok(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["controls"][0]["new_setting"] = 58.0
        bad["adjustments_needed"] = 2.0
        self.assertEqual(check_grade(CASE, json.dumps(bad)), [])

    def _mut(self, fn):
        bad = json.loads(json.dumps(EXPECTED))
        fn(bad)
        return json.dumps(bad)

    def test_wrong_setting(self):
        self.assertTrue(check_grade(CASE, self._mut(lambda d: d["controls"][0].__setitem__("new_setting", 57))))

    def test_wrong_action(self):
        self.assertTrue(check_grade(CASE, self._mut(lambda d: d["controls"][1].__setitem__("action", "raise"))))

    def test_channel_x(self):
        self.assertTrue(check_grade(CASE, self._mut(lambda d: d.__setitem__("channel", "x"))))

    def test_dropped_field(self):
        self.assertTrue(check_grade(CASE, self._mut(lambda d: d.pop("status"))))

    def test_type_changes(self):
        self.assertTrue(check_grade(CASE, self._mut(lambda d: d.__setitem__("adjustments_needed", "2"))))
        self.assertTrue(check_grade(CASE, self._mut(lambda d: d.__setitem__("controls", "none"))))
        self.assertTrue(check_grade(CASE, self._mut(lambda d: d["controls"][0].__setitem__("new_setting", True))))

    def test_extra_key(self):
        self.assertTrue(check_grade(CASE, self._mut(lambda d: d.__setitem__("note", "ok"))))

    def test_order_swapped(self):
        self.assertTrue(check_grade(CASE, self._mut(lambda d: d["controls"].reverse())))

    def test_junk_and_empty(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " done"))
        self.assertTrue(check_grade(CASE, ""))
        self.assertTrue(check_grade(CASE, "{}"))

    def test_inconsistent_status(self):
        self.assertTrue(check_runtime(INPUT, self._mut(lambda d: d.__setitem__("status", "ready"))))


if __name__ == "__main__":
    unittest.main()
