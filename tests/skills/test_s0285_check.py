import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0285" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "system_name": "Harbor Supply Co Inventory Portal",
    "notes": [
        {"text": "Dana Whitfield, platform team", "kind": "contact"},
        {"text": "Support 400 concurrent users", "kind": "requirement"},
        {"text": "Install Java 17 on the host", "kind": "prerequisite"},
        {"text": "Run setup.sh --prod", "kind": "install_step"},
        {"text": "Open /health and confirm status OK", "kind": "verify_step"},
        {"text": "Reports are slow after midnight", "kind": "known_issue"},
    ],
}
INPUT = (
    "SYSTEM BUILD NOTES - Harbor Supply Co Inventory Portal\n"
    "- Owner: Dana Whitfield, platform team\n"
    "- Requirement: Support 400 concurrent users\n"
    "1. Prereq: Install Java 17 on the host\n"
    "2. Step: Run setup.sh --prod\n"
    "3. Verify: Open /health and confirm status OK\n"
    "- Known issue: Reports are slow after midnight\n"
)


class S0285Test(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([x["step_no"] for x in e["entries"]], [0, 0, 1, 2, 3, 0])
        self.assertEqual((e["design_count"], e["install_count"], e["info_count"]), (1, 3, 2))

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.expected)), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + json.dumps(self.expected) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " junk"))

    def test_dropped_field_fails(self):
        bad = dict(self.expected)
        del bad["info_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_section_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][1]["section"] = "system_information"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_step_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][3]["step_no"] = 3
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["install_count"] = "3"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_changed_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][0]["text"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_reordered_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][0], bad["entries"][1] = bad["entries"][1], bad["entries"][0]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_name_case_fails(self):
        bad = json.loads(json.dumps(self.expected))
        bad["system_name"] = bad["system_name"].lower()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
