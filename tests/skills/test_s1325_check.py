import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s1325" / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


check = load("check")
ans = load("answer")

FACTS = {
    "site_name": "Tarn Hollow Exchange",
    "records": [
        {"asset_tag": "B-2001", "db_model": "Veltra R5", "db_serial": "VR5-10442", "db_rack": "Rack 03", "field_status": "found", "field_model": "Veltra R5", "field_serial": "vr5-10442", "field_rack": "Rack 03"},
        {"asset_tag": "B-2002", "db_model": "Okrin M2", "db_serial": "OM2-5521", "db_rack": "Rack 04", "field_status": "found", "field_model": "Okrin M2", "field_serial": "OM2-5512", "field_rack": "Rack 04"},
        {"asset_tag": "B-2003", "db_model": "Pellor X1", "db_serial": "PX1-0077", "db_rack": "Rack 09", "field_status": "not_found", "field_model": "-", "field_serial": "-", "field_rack": "-"},
        {"asset_tag": "B-2004", "db_model": "Dunmar T7", "db_serial": "DT7-3310", "db_rack": "Rack 11", "field_status": "found", "field_model": "Dunmar T9", "field_serial": "DT7-3310", "field_rack": "Rack 14"},
    ],
}
INPUT = "Site: Tarn Hollow Exchange\n" + " ".join(r["asset_tag"] for r in FACTS["records"])
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class T(unittest.TestCase):
    def test_expected_values(self):
        d = [r["decision"] for r in EXPECTED["results"]]
        self.assertEqual(d, ["verified", "serial_mismatch", "not_found_in_field", "multiple_mismatch"])
        self.assertEqual(EXPECTED["verified_count"], 1)
        self.assertEqual(EXPECTED["exception_count"], 3)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_decision(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][1]["decision"] = "verified"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_swapped_decision_consistent_counts(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][1]["decision"] = "model_mismatch"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_field(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["site"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_text_x(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["site"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["verified_count"] = "1"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_junk_and_empty(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " junk"))
        self.assertTrue(check.check_grade(CASE, ""))

    def test_char_change(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][0]["asset_tag"] = "B-2009"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
