import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "policy-rule-audit" / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "policy_rule_audit_" + name, SCRIPTS / (name + ".py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
check_grade = CHECK.check_grade
check_runtime = CHECK.check_runtime

DOC = {
    "rules": [
        {
            "id": "R1",
            "when": "expense_type == 'meal'",
            "require": "amount <= 75",
            "message": "meal cap",
        },
        {"id": "R2", "require": "amount >= 0", "message": "nonnegative"},
        {"id": "R3", "require": "manager_approval != null", "message": "approval"},
    ],
    "record": {"id": "C-1", "expense_type": "meal", "amount": 92.4},
}
INPUT = json.dumps(DOC)

EXPECTED = {
    "findings": [
        {
            "rule": "R1",
            "record_id": "C-1",
            "pass": False,
            "evidence": "amount=92.4, expense_type=meal",
        },
        {"rule": "R2", "record_id": "C-1", "pass": True, "evidence": "amount=92.4"},
    ],
    "passed": 1,
    "failed": 1,
    "skipped": ["R3@C-1"],
}

CSV_DOC = {
    "rules": [
        {"id": "R1", "when": "status == 'open'", "require": "days_open <= 30"},
        {"id": "R2", "require": "days_open >= 0"},
    ],
    "records_csv": "id,status,days_open\nA-1,open,12\nA-2,open,45\n",
}
CSV_INPUT = json.dumps(CSV_DOC)
CSV_EXPECTED = {
    "findings": [
        {
            "rule": "R1",
            "record_id": "A-1",
            "pass": True,
            "evidence": "days_open=12, status=open",
        },
        {"rule": "R2", "record_id": "A-1", "pass": True, "evidence": "days_open=12"},
        {
            "rule": "R1",
            "record_id": "A-2",
            "pass": False,
            "evidence": "days_open=45, status=open",
        },
        {"rule": "R2", "record_id": "A-2", "pass": True, "evidence": "days_open=45"},
    ],
    "passed": 3,
    "failed": 1,
    "skipped": [],
}


def make_case(input_text=INPUT, expected=None):
    return {"input": input_text, "expected": dict(expected or EXPECTED)}


def dump(value):
    return json.dumps(value)


def copy(value):
    return json.loads(json.dumps(value))


class PolicyRuleAuditPositiveTests(unittest.TestCase):
    def test_exact_answer_passes_both_layers(self):
        self.assertEqual(check_runtime(INPUT, dump(EXPECTED)), [])
        self.assertEqual(check_grade(make_case(), dump(EXPECTED)), [])

    def test_evidence_numeric_and_spacing_normalization_is_accepted(self):
        answer = copy(EXPECTED)
        answer["findings"][0]["evidence"] = "amount = 92.40,  expense_type = 'meal'"
        self.assertEqual(check_grade(make_case(), dump(answer)), [])

    def test_csv_records_pass(self):
        answer = copy(CSV_EXPECTED)
        self.assertEqual(check_runtime(CSV_INPUT, dump(answer)), [])
        self.assertEqual(
            check_grade(make_case(CSV_INPUT, CSV_EXPECTED), dump(answer)), []
        )

    def test_record_without_id_uses_null(self):
        doc = {
            "rules": [{"id": "R1", "require": "amount > 10"}],
            "record": {"amount": 5},
        }
        input_text = json.dumps(doc)
        expected = {
            "findings": [
                {"rule": "R1", "record_id": None, "pass": False, "evidence": "amount=5"}
            ],
            "passed": 0,
            "failed": 1,
            "skipped": [],
        }
        self.assertEqual(
            check_grade(make_case(input_text, expected), dump(expected)), []
        )

    def test_when_false_is_a_pass_finding(self):
        doc = {
            "rules": [
                {"id": "R1", "when": "kind == 'travel'", "require": "amount <= 1000"}
            ],
            "record": {"id": "X-1", "kind": "supplies", "amount": 40},
        }
        input_text = json.dumps(doc)
        expected = {
            "findings": [
                {
                    "rule": "R1",
                    "record_id": "X-1",
                    "pass": True,
                    "evidence": "amount=40, kind=supplies",
                }
            ],
            "passed": 1,
            "failed": 0,
            "skipped": [],
        }
        self.assertEqual(
            check_grade(make_case(input_text, expected), dump(expected)), []
        )


class PolicyRuleAuditNegativeTests(unittest.TestCase):
    def test_wrong_pass_flag_fails(self):
        answer = copy(EXPECTED)
        answer["findings"][1]["pass"] = False
        answer["passed"] = 0
        answer["failed"] = 2
        self.assertEqual(check_runtime(INPUT, dump(answer)), [])
        errors = check_grade(make_case(), dump(answer))
        self.assertTrue(any("pass" in error for error in errors), errors)

    def test_missing_rule_finding_fails(self):
        answer = copy(EXPECTED)
        del answer["findings"][1]
        answer["passed"] = 1
        answer["failed"] = 0
        errors = check_grade(make_case(), dump(answer))
        self.assertTrue(errors, "a missing rule finding must fail")
        self.assertFalse(any(error.startswith("FAIL: findings[0]") for error in errors))

    def test_ungrounded_evidence_fails(self):
        answer = copy(EXPECTED)
        answer["findings"][0]["evidence"] = "amount=55, expense_type=meal"
        errors = check_grade(make_case(), dump(answer))
        self.assertTrue(any("evidence" in error for error in errors), errors)

    def test_wrong_counts_fail(self):
        answer = copy(EXPECTED)
        answer["passed"] = 2
        answer["failed"] = 0
        errors = check_grade(make_case(), dump(answer))
        self.assertTrue(any("passed" in error for error in errors), errors)

    def test_unknown_rule_id_fails(self):
        answer = copy(EXPECTED)
        answer["findings"][1]["rule"] = "R9"
        errors = check_grade(make_case(), dump(answer))
        self.assertTrue(any("rule" in error for error in errors), errors)

    def test_duplicate_pair_fails(self):
        answer = copy(EXPECTED)
        answer["findings"][1] = copy(answer["findings"][0])
        errors = check_grade(make_case(), dump(answer))
        self.assertTrue(any("duplicate" in error for error in errors), errors)

    def test_missing_skipped_entry_fails(self):
        answer = copy(EXPECTED)
        answer["skipped"] = []
        errors = check_grade(make_case(), dump(answer))
        self.assertTrue(any("skipped" in error for error in errors), errors)

    def test_wrong_record_id_fails(self):
        answer = copy(EXPECTED)
        answer["findings"][0]["record_id"] = "C-2"
        errors = check_grade(make_case(), dump(answer))
        self.assertTrue(any("record_id" in error for error in errors), errors)

    def test_fenced_and_empty_output_fail(self):
        self.assertTrue(check_runtime(INPUT, ""))
        self.assertTrue(check_runtime(INPUT, "```json\n" + dump(EXPECTED) + "\n```"))
        answer = copy(EXPECTED)
        answer["extra"] = 1
        self.assertTrue(check_runtime(INPUT, dump(answer)))

    def test_another_cases_correct_answer_fails(self):
        self.assertEqual(
            check_grade(make_case(CSV_INPUT, CSV_EXPECTED), dump(CSV_EXPECTED)), []
        )
        errors = check_grade(make_case(), dump(CSV_EXPECTED))
        self.assertTrue(errors, "a different case's answer must not grade as correct")


if __name__ == "__main__":
    unittest.main()
