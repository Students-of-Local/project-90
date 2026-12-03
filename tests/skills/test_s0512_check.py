import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0512" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "study_area": "Marlow County",
    "state_name": "Orrin State",
    "country_name": "Valdoria",
    "required_theme": "hydrology",
    "min_year": 2018,
    "datasets": [
        {"name": "Marlow Streams 2021", "coverage_area": "Marlow County", "theme": "hydrology", "release_year": 2021, "access": "open_download"},
        {"name": "Orrin Statewide Hydrography", "coverage_area": "Orrin State", "theme": "hydrology", "release_year": 2015, "access": "open_download"},
        {"name": "Valdoria Hydro Atlas", "coverage_area": "Valdoria", "theme": "hydrology", "release_year": 2018, "access": "paid_license"},
        {"name": "Marlow Parcels", "coverage_area": "Marlow County", "theme": "parcels", "release_year": 2023, "access": "request_required"},
    ],
}
INPUT = "Marlow Streams 2021; Orrin Statewide Hydrography; Valdoria Hydro Atlas; Marlow Parcels"


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}

    def test_expected_values(self):
        self.assertEqual(self.exp["match_count"], 2)
        self.assertEqual([d["action"] for d in self.exp["datasets"]], ["download", "none", "buy_license", "none"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.exp)), [])

    def test_wrong_action(self):
        bad = json.loads(json.dumps(self.exp))
        bad["datasets"][0]["action"] = "submit_request"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_match(self):
        bad = json.loads(json.dumps(self.exp))
        bad["datasets"][1]["match"] = "match"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field(self):
        bad = json.loads(json.dumps(self.exp))
        del bad["match_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = json.loads(json.dumps(self.exp))
        bad["match_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_name_changed(self):
        bad = json.loads(json.dumps(self.exp))
        bad["datasets"][0]["name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_junk_and_empty(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.exp) + " junk"))
        self.assertTrue(check.check_grade(self.case, ""))

    def test_reordered(self):
        bad = json.loads(json.dumps(self.exp))
        bad["datasets"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
