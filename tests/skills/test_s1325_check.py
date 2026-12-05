import copy
import importlib.util
import json
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "skills" / "s1325" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1325_check", CHECK)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

INPUT = (
    "DATABASE EXTRACT\n"
    "NID-0412 | FT4821A | R12-U07 | in service\n"
    "ONT-7731 | ZX99014 | Cabinet North Annex | in service\n"
    "MUX-0090 | QA55120 | R03-U02 | in service\n"
    "FIELD SHEET\n"
    "NID-0412: label read ft4821a at R12-U07\n"
    "ONT-7731: label read ZX99041 at Cabinet North Annex\n"
    "MUX-0090: not found on site\n"
)
EXPECTED = {
    "results": [
        {"asset_tag": "NID-0412", "decision": "verified"},
        {"asset_tag": "ONT-7731", "decision": "serial_mismatch"},
        {"asset_tag": "MUX-0090", "decision": "missing_in_field"},
    ],
    "verified_count": 1,
    "exception_count": 2,
    "database_status": "needs_correction",
}
CASE = {"input": INPUT, "expected": EXPECTED}


class S1325Test(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " extra"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad["database_status"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["results"][1]["decision"] = "verified"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_consistent_but_wrong_decision_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["results"][1]["decision"] = "location_mismatch"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_tag_changed_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["results"][0]["asset_tag"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_one_char_tag_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["results"][0]["asset_tag"] = "NID-0413"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["verified_count"] = "1"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))
        bad2 = copy.deepcopy(EXPECTED)
        bad2["verified_count"] = True
        self.assertTrue(check_grade(CASE, json.dumps(bad2)))

    def test_count_inconsistent_runtime(self):
        bad = copy.deepcopy(EXPECTED)
        bad["exception_count"] = 3
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))

    def test_reordered_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["results"].reverse()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["note"] = "ok"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
