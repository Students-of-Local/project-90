import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0383" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {"project_name": "Northgate Pumping Station", "study_type": "existing", "growth_percent": 10,
         "circuits": [{"circuit_id": "F-1", "rated_amps": 200, "readings_amps": [150, 162, 158]},
                      {"circuit_id": "F-2", "rated_amps": 400, "readings_amps": [210, 205, 190]},
                      {"circuit_id": "F-3", "rated_amps": 100, "readings_amps": [96, 91, 99]}]}
INPUT = ("Load Study Data Sheet - Northgate Pumping Station (existing installation)\n"
         "Growth 10%\nF-1 200 A: 150, 162, 158\nF-2 400 A: 210, 205, 190\nF-3 100 A: 96, 91, 99")


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}

    def test_expected_values(self):
        self.assertEqual(self.exp["total_projected_amps"], 518.1)
        self.assertEqual(self.exp["circuits"][1]["utilization_percent"], 57.8)
        self.assertEqual(self.exp["recommendation"], "upgrade")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.exp)), [])

    def test_bad_outputs_fail(self):
        bad = json.loads(json.dumps(self.exp))
        cases = []
        b = json.loads(json.dumps(bad)); del b["recommendation"]; cases.append(b)
        b = json.loads(json.dumps(bad)); b["project_name"] = "x"; cases.append(b)
        b = json.loads(json.dumps(bad)); b["total_rated_amps"] = "700"; cases.append(b)
        b = json.loads(json.dumps(bad)); b["circuits"][0]["projected_amps"] = 178.1; cases.append(b)
        b = json.loads(json.dumps(bad)); b["circuits"][0]["status"] = "ok"; cases.append(b)
        b = json.loads(json.dumps(bad)); b["study_type"] = "potential"; cases.append(b)
        b = json.loads(json.dumps(bad)); b["overloaded_count"] = True; cases.append(b)
        for c in cases:
            self.assertTrue(check.check_grade(self.case, json.dumps(c)))
        self.assertTrue(check.check_grade(self.case, json.dumps(self.exp) + " junk"))
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, "```json\n" + json.dumps(self.exp) + "\n```"))


if __name__ == "__main__":
    unittest.main()
