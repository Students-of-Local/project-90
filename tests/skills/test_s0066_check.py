import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0066" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

INPUT = (
    "Harbor Growth Fund Q3 Fact Sheet (draft for compliance review)\n"
    "Distribution: general public\n"
    "Slide 1: Fund returned 14.2% over the last year, net of fees and expenses; 1-, 5- and 10-year returns in the table.\n"
    "Slide 2: Guaranteed to protect your principal.\n"
    "Slide 3: A low risk strategy that keeps your money safe.\n"
    "Slide 4: Ranked #1 by our own research. No source cited.\n"
)
EXPECTED = {
    "document_title": "Harbor Growth Fund Q3 Fact Sheet",
    "document_type": "marketing_material",
    "audience": "retail",
    "findings": [
        {"ref": "Slide 1", "rule_area": "performance_presentation", "decision": "approve"},
        {"ref": "Slide 2", "rule_area": "prohibited_claims", "decision": "remove"},
        {"ref": "Slide 3", "rule_area": "risk_disclosure", "decision": "revise"},
        {"ref": "Slide 4", "rule_area": "substantiation", "decision": "revise"},
    ],
    "issue_count": 3,
    "removal_count": 1,
    "overall": "do_not_release",
}
CASE = {"input": INPUT, "expected": EXPECTED}


def dump(obj):
    return json.dumps(obj)


class S0066Test(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, dump(EXPECTED)), [])
        self.assertEqual(check_runtime(INPUT, dump(EXPECTED)), [])

    def test_answer_matches_expected(self):
        facts = {
            "document_title": "Harbor Growth Fund Q3 Fact Sheet",
            "document_type": "marketing_material",
            "audience": "retail",
            "items": [
                {"ref": "Slide 1", "feature": "net_performance_with_periods"},
                {"ref": "Slide 2", "feature": "guarantee_language"},
                {"ref": "Slide 3", "feature": "risk_downplayed"},
                {"ref": "Slide 4", "feature": "unsourced_claim"},
            ],
        }
        self.assertEqual(answer_mod.answer(facts), EXPECTED)
        self.assertEqual(check_grade(CASE, dump(answer_mod.answer(facts))), [])

    def test_offering_rules(self):
        facts = {
            "document_title": "X",
            "document_type": "offering_document",
            "audience": "qualified_investors",
            "items": [
                {"ref": "A", "feature": "risk_downplayed"},
                {"ref": "B", "feature": "hypothetical_projection"},
                {"ref": "C", "feature": "section_absent"},
            ],
        }
        out = answer_mod.answer(facts)
        self.assertEqual([f["decision"] for f in out["findings"]], ["remove", "revise", "add_section"])
        self.assertEqual(out["overall"], "do_not_release")

    def test_dropped_field(self):
        bad = dict(EXPECTED)
        del bad["overall"]
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_first_text_field_x(self):
        bad = dict(EXPECTED, document_title="x")
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_type_change(self):
        bad = dict(EXPECTED, issue_count="3")
        self.assertTrue(check_grade(CASE, dump(bad)))
        bad = dict(EXPECTED, issue_count=True)
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_one_char_change(self):
        bad = dict(EXPECTED, document_title="Harbor Growth Fund Q3 Fact Sheeu")
        self.assertTrue(check_grade(CASE, dump(bad)))
        bad = dict(EXPECTED, issue_count=2)
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_junk_appended(self):
        self.assertTrue(check_grade(CASE, dump(EXPECTED) + " extra"))

    def test_empty(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_decision(self):
        bad = json.loads(dump(EXPECTED))
        bad["findings"][2]["decision"] = "remove"
        self.assertTrue(check_grade(CASE, dump(bad)))
        bad = json.loads(dump(EXPECTED))
        bad["findings"][0]["decision"] = "revise"
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_dropped_finding(self):
        bad = json.loads(dump(EXPECTED))
        bad["findings"].pop()
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + dump(EXPECTED) + "\n```"))


if __name__ == "__main__":
    unittest.main()
