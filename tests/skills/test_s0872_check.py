import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0872" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load("check")
ans = _load("answer")

INPUT = (
    "SPEECH-LANGUAGE PROGRESS DATA - MARCH\n"
    "Client: Mara Ellison\n"
    "1. Produce /s/ in initial position of words | criterion 80% | baseline 40%\n"
    "2. Follow two-step directions | criterion 90% | baseline 60%\n"
    "Obj 1: 03/03 6/10 full; 03/05 4/5 left early; 03/10 8/10 full; 03/12 9/10 full\n"
    "Obj 2: 03/03 12/20 full; 03/10 12/20 full; 03/12 10/20 full\n"
)

FACTS = {
    "client": "Mara Ellison",
    "objectives": [
        {"label": "Produce /s/ in initial position of words", "target_percent": 80, "baseline_percent": 40,
         "sessions": [
             {"date": "03/03", "session_type": "full", "correct": 6, "trials": 10},
             {"date": "03/05", "session_type": "partial", "correct": 4, "trials": 5},
             {"date": "03/10", "session_type": "full", "correct": 8, "trials": 10},
             {"date": "03/12", "session_type": "full", "correct": 9, "trials": 10}]},
        {"label": "Follow two-step directions", "target_percent": 90, "baseline_percent": 60,
         "sessions": [
             {"date": "03/03", "session_type": "full", "correct": 12, "trials": 20},
             {"date": "03/10", "session_type": "full", "correct": 12, "trials": 20},
             {"date": "03/12", "session_type": "full", "correct": 10, "trials": 20}]},
    ],
}


class S0872Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        self.assertEqual(self.expected["met_count"], 1)
        self.assertEqual(self.expected["objectives"][0]["status"], "met")
        self.assertEqual(self.expected["objectives"][1]["latest_percent"], 50)
        self.assertEqual(self.expected["objectives"][1]["status"], "regressing")

    def test_rounding_half_up(self):
        f = {"client": "A B", "objectives": [{"label": "x", "target_percent": 90, "baseline_percent": 50,
             "sessions": [{"date": "1", "session_type": "full", "correct": 5, "trials": 8}]}]}
        r = ans.answer(f)
        self.assertEqual(r["objectives"][0]["latest_percent"], 63)
        self.assertEqual(r["objectives"][0]["status"], "progressing")

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(self.case, self.good), [])
        self.assertEqual(chk.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(chk.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def _mut(self, fn):
        d = json.loads(self.good)
        fn(d)
        return json.dumps(d)

    def test_bad_outputs_fail(self):
        bads = [
            "",
            self.good + " extra",
            self._mut(lambda d: d.pop("met_count")),
            self._mut(lambda d: d.update(client="x")),
            self._mut(lambda d: d["objectives"][0].update(objective="x")),
            self._mut(lambda d: d["objectives"][0].update(status="progressing")),
            self._mut(lambda d: d["objectives"][1].update(latest_percent=51)),
            self._mut(lambda d: d["objectives"][1].update(latest_percent="50")),
            self._mut(lambda d: d.update(met_count=2)),
            self._mut(lambda d: d.update(met_count=True)),
            self._mut(lambda d: d["objectives"].reverse()),
            self._mut(lambda d: d["objectives"][0].update(objective="Produce /s/ in initial position of word")),
            self._mut(lambda d: d["objectives"][1].update(latest_percent=50.5)),
        ]
        for b in bads:
            self.assertTrue(chk.check_grade(self.case, b), b)

    def test_runtime_fix_lines(self):
        fixes = chk.check_runtime(INPUT, self._mut(lambda d: d["objectives"][0].update(status="done")))
        self.assertTrue(fixes and fixes[0].startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
