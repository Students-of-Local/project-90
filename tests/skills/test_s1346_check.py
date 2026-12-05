import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1346" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "DISPATCH QUEUE\n"
    "WO-24-0187 | Site TWR-0412 (Pine Ridge) | Replace sector antenna on face B\n"
    "WO-24-0188 | Site TWR-0999 (Cold Creek) | Line sweep\n"
    "WO-24-0190 | Site TWR-0077 (Old Mill) | Remove cabling\n"
    "MAP EXPORT\n"
    "TWR-0033 | Harbor Point | 41.20871 | -73.51234 | ACTIVE | paved road\n"
    "TWR-0412 | Pine Ridge North | 41.35502 | -73.80417 | ACTIVE | gravel road\n"
    "TWR-0077 | Old Mill Road | 41.11936 | -73.66008 | DECOMMISSIONED | 4WD trail\n"
)

FACTS = {
    "work_orders": [
        {"work_order_no": "WO-24-0187", "site_id": "TWR-0412", "site_name": "Pine Ridge", "job_note": "Replace sector antenna on face B"},
        {"work_order_no": "WO-24-0188", "site_id": "TWR-0999", "site_name": "Cold Creek", "job_note": "Line sweep"},
        {"work_order_no": "WO-24-0190", "site_id": "twr-0077", "site_name": "Old Mill", "job_note": "Remove cabling"},
    ],
    "sites": [
        {"site_id": "TWR-0033", "site_name": "Harbor Point", "latitude": 41.20871, "longitude": -73.51234, "record_state": "active", "access": "paved"},
        {"site_id": "TWR-0412", "site_name": "Pine Ridge North", "latitude": 41.35502, "longitude": -73.80417, "record_state": "active", "access": "gravel"},
        {"site_id": "TWR-0077", "site_name": "Old Mill Road", "latitude": 41.11936, "longitude": -73.66008, "record_state": "decommissioned", "access": "trail_4wd"},
    ],
}


class S1346Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        r = self.expected["results"]
        self.assertEqual(r[0]["latitude"], 41.35502)
        self.assertEqual(r[1]["match"], "not_in_map")
        self.assertEqual(r[2]["record_state"], "decommissioned")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_fenced(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_dropped_field(self):
        bad = json.loads(self.good)
        del bad["results"][0]["access"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_field_x(self):
        bad = json.loads(self.good)
        bad["results"][0]["work_order_no"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type(self):
        bad = json.loads(self.good)
        bad["results"][0]["latitude"] = "41.35502"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_neighbor_row_coordinates(self):
        bad = json.loads(self.good)
        bad["results"][0]["latitude"] = 41.20871
        bad["results"][0]["longitude"] = -73.51234
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_digit_changed(self):
        bad = json.loads(self.good)
        bad["results"][2]["longitude"] = -73.66009
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_missing_site_guessed(self):
        bad = json.loads(self.good)
        bad["results"][1] = dict(bad["results"][0], work_order_no="WO-24-0188")
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_decommissioned_dropped(self):
        bad = json.loads(self.good)
        del bad["results"][2]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_enum(self):
        bad = json.loads(self.good)
        bad["results"][2]["record_state"] = "active"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
