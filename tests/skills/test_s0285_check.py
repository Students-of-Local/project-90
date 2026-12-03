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
ans = _load("answer")

INPUT = (
    "HANDOVER NOTES: Harbor Supply Co Order Gateway (doc version v2.3)\n"
    "1. Prerequisite (confirmed): Host runs Ubuntu 22.04 with 16 GB RAM.\n"
    "2. Interface (draft): REST API exposes /orders on port 8443.\n"
    "3. Install step (approved): Run sudo ./install.sh --prod.\n"
    "4. Contact (signed off): Escalate to the NOC at ext 4410.\n"
)
FACTS = {
    "system_name": "Harbor Supply Co Order Gateway",
    "doc_version": "v2.3",
    "entries": [
        {"text": "Host runs Ubuntu 22.04 with 16 GB RAM.", "category": "prerequisite", "status": "confirmed"},
        {"text": "REST API exposes /orders on port 8443.", "category": "interface", "status": "draft"},
        {"text": "Run sudo ./install.sh --prod.", "category": "install_step", "status": "confirmed"},
        {"text": "Escalate to the NOC at ext 4410.", "category": "contact", "status": "confirmed"},
    ],
}
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0285(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual(EXPECTED["design_count"], 1)
        self.assertEqual(EXPECTED["install_count"], 2)
        self.assertEqual(EXPECTED["info_count"], 1)
        self.assertEqual(EXPECTED["held_count"], 1)
        self.assertEqual(EXPECTED["entries"][2]["seq"], 2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        out = "```json\n" + json.dumps(EXPECTED) + "\n```"
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " extra"))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["held_count"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["system_name"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["design_count"] = "1"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["seq"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_char_change_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][1]["text"] = "REST API exposes /orders on port 8444."
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["doc_version"] = "v2.4"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_document_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][3]["document"] = "design_specification"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][1]["decision"] = "publish"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_reordered_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"] = list(reversed(bad["entries"]))
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_category_but_consistent_fails_grade(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][3]["category"] = "license"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
