import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0723" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

INPUT = (
    "CONSOLE QC SHEET - Studio Control 1\n"
    "Feed | Black | PeakWhite | Chroma | Audio\n"
    "Marlow Point Evening News | 7.4 | 99.0 | 101 | -20dB\n"
    "Tern Island Traffic Cam 2 | 10.5 | 94.5 | 108 | -22dB\n"
)
FACTS = {"feeds": [
    {"feed_name": "Marlow Point Evening News", "black_level": 7.4, "white_level": 99.0, "chroma_level": 101},
    {"feed_name": "Tern Island Traffic Cam 2", "black_level": 10.5, "white_level": 94.5, "chroma_level": 108},
]}


class S0723Test(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        f = self.expected["feeds"]
        self.assertEqual(f[0]["status"], "on_spec")
        self.assertEqual(f[1]["brightness_action"], "lower")
        self.assertAlmostEqual(f[1]["brightness_amount"], 3.0)
        self.assertEqual(f[1]["contrast_action"], "raise")
        self.assertAlmostEqual(f[1]["contrast_amount"], 5.5)
        self.assertEqual(f[1]["fidelity_action"], "lower")
        self.assertAlmostEqual(f[1]["fidelity_amount"], 8.0)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_whole_float_amount_ok(self):
        self.assertEqual(check.check_grade(self.case, self.good.replace("3.0", "3")), [])

    def test_fenced_ok(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_wrong_action(self):
        bad = json.loads(self.good)
        bad["feeds"][1]["contrast_action"] = "lower"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_amount(self):
        bad = json.loads(self.good)
        bad["feeds"][1]["contrast_amount"] = 5.4
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_status(self):
        bad = json.loads(self.good)
        bad["feeds"][0]["status"] = "adjust"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field(self):
        bad = json.loads(self.good)
        del bad["feeds"][0]["status"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_name_x(self):
        bad = json.loads(self.good)
        bad["feeds"][0]["feed_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = json.loads(self.good)
        bad["feeds"][1]["brightness_amount"] = "3.0"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad2 = json.loads(self.good)
        bad2["feeds"] = {}
        self.assertTrue(check.check_grade(self.case, json.dumps(bad2)))

    def test_junk_and_empty(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, "{}"))

    def test_missing_feed(self):
        bad = json.loads(self.good)
        bad["feeds"] = bad["feeds"][:1]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_does_not_leak(self):
        bad = json.loads(self.good)
        bad["feeds"][1]["contrast_action"] = "hold"
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(fixes)
        joined = " ".join(fixes)
        self.assertNotIn("raise", joined.replace("raise, lower, hold", "").replace("raise or lower", ""))
        self.assertNotIn("5.5", joined)

    def test_runtime_consistency(self):
        bad = json.loads(self.good)
        bad["feeds"][0]["brightness_amount"] = 1.0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["feeds"][0]["feed_name"] = "marlow point evening news"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
