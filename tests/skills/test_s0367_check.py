import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0367" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0367_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {"findings": [{
    "finding_id": "PT-014",
    "title": "Default credentials on admin console",
    "affected_asset": "mgmt-02.lab.example:9090",
    "severity": "critical",
    "status": "exploited",
    "cvss_score": 9.8,
    "evidence_ref": "evd-0142.png",
    "remediation": "patch",
}]}
CASE = {"input": "notes", "expected": EXPECTED}


def _good():
    return json.dumps(EXPECTED)


class S0367CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, _good()), [])

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_not_json_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n{}\n```"))

    def test_wrong_severity_fails(self):
        bad = json.loads(_good())
        bad["findings"][0]["severity"] = "high"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(_good())
        bad["findings"][0]["status"] = "open"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_score_type_changed_fails(self):
        bad = json.loads(_good())
        bad["findings"][0]["cvss_score"] = "9.8"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_score_off_by_digit_fails(self):
        bad = json.loads(_good())
        bad["findings"][0]["cvss_score"] = 9.1
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_missing_field_fails(self):
        bad = json.loads(_good())
        del bad["findings"][0]["evidence_ref"]
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_altered_title_fails(self):
        bad = json.loads(_good())
        bad["findings"][0]["title"] = "x"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_missing_finding_fails(self):
        self.assertTrue(mod.check_grade(CASE, json.dumps({"findings": []})))


if __name__ == "__main__":
    unittest.main()
