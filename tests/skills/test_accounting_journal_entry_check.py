import importlib.util
import json
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SKILL = _ROOT / "skills" / "accounting-journal-entry"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load("accounting_journal_entry_check", _SKILL / "scripts" / "check.py")
render = _load("accounting_journal_entry_render", _SKILL / "scripts" / "render.py")

DEV_CASES = [
    json.loads(line)
    for line in (_SKILL / "evals" / "dev.jsonl")
    .read_text(encoding="utf-8")
    .splitlines()
    if line.strip()
]
BY_ID = {case["id"]: case for case in DEV_CASES}


def card_format(expected):
    return json.dumps(
        {
            "entry_date": expected["entry_date"],
            "memo": expected["memo"],
            "lines": expected["lines"],
        },
        ensure_ascii=False,
    )


def rendered(case):
    entry, fixes, _idx = render.render_card(card_format(case["expected"]))
    assert entry is not None, fixes
    return json.dumps(entry, ensure_ascii=False)


class TestAccountingJournalEntryHappyPath(unittest.TestCase):
    def test_every_dev_case_renders_and_passes_runtime_and_grade(self):
        for case in DEV_CASES:
            output = rendered(case)
            self.assertEqual(check.check_runtime(case["input"], output), [], case["id"])
            self.assertEqual(check.check_grade(case, output), [], case["id"])

    def test_student_style_card_with_aliases_is_canonicalized(self):
        case = BY_ID["dev-rent-paid-by-check"]
        raw = json.dumps(
            {
                "entry_date": "May 1, 2026",
                "memo": "may rent",
                "lines": [
                    {"account": "cash", "side": "CR", "amount": "$4,800.00"},
                    {"account": "5100", "side": "dr", "amount": "4800"},
                ],
            }
        )
        entry, fixes, _idx = render.render_card(raw)
        self.assertEqual(fixes, [])
        self.assertEqual(entry["entry_date"], "2026-05-01")
        self.assertEqual(
            entry["lines"][0],
            {"account": "5100 Rent Expense", "side": "debit", "amount": "4800.00"},
        )
        self.assertEqual(check.check_grade(case, json.dumps(entry)), [])

    def test_memo_wording_is_not_graded(self):
        case = BY_ID["dev-customer-payment-received"]
        data = json.loads(rendered(case))
        data["memo"] = "payment from customer"
        self.assertEqual(check.check_grade(case, json.dumps(data)), [])

    def test_credit_first_input_is_sorted_and_passes(self):
        case = BY_ID["dev-loan-payment-split"]
        raw = json.dumps(
            {
                "entry_date": "2026-08-05",
                "memo": "loan payment",
                "lines": [
                    {"account": "1000 Cash", "side": "credit", "amount": "2145.00"},
                    {
                        "account": "5600 Interest Expense",
                        "side": "debit",
                        "amount": "445.00",
                    },
                    {
                        "account": "2400 Notes Payable",
                        "side": "debit",
                        "amount": "1700.00",
                    },
                ],
            }
        )
        entry, fixes, _idx = render.render_card(raw)
        self.assertEqual(fixes, [])
        self.assertEqual(
            [line["account"] for line in entry["lines"]],
            ["2400 Notes Payable", "5600 Interest Expense", "1000 Cash"],
        )
        self.assertEqual(check.check_grade(case, json.dumps(entry)), [])


class TestAccountingJournalEntryRejections(unittest.TestCase):
    def test_wrong_amount_fails_grade(self):
        case = BY_ID["dev-utilities-bill-accrual"]
        data = json.loads(rendered(case))
        data["lines"][0]["amount"] = "824.10"
        errors = check.check_grade(case, json.dumps(data))
        self.assertTrue(errors)

    def test_wrong_account_fails_grade(self):
        case = BY_ID["dev-service-invoice-on-account"]
        data = json.loads(rendered(case))
        data["lines"][2]["account"] = "4000 Sales Revenue"
        errors = check.check_grade(case, json.dumps(data))
        self.assertTrue(any("lines" in error for error in errors))

    def test_missing_field_fails_runtime(self):
        case = BY_ID["dev-depreciation-monthly"]
        data = json.loads(rendered(case))
        del data["total_credits"]
        errors = check.check_grade(case, json.dumps(data))
        self.assertTrue(errors)

    def test_extra_field_fails_runtime(self):
        case = BY_ID["dev-deferred-revenue-collected"]
        data = json.loads(rendered(case))
        data["reference"] = "GL-2300"
        errors = check.check_grade(case, json.dumps(data))
        self.assertTrue(any("unexpected" in error for error in errors))

    def test_malformed_output_fails_runtime(self):
        case = BY_ID["dev-prepaid-insurance-purchase"]
        for broken in (
            "",
            "not json at all",
            "```json\n{}\n```",
            '{"entry_date": "2026-06-01",',
        ):
            self.assertTrue(check.check_runtime(case["input"], broken), broken)

    def test_cross_case_answer_fails_grade(self):
        source = BY_ID["dev-insurance-amortization"]
        target = BY_ID["dev-revenue-recognized"]
        errors = check.check_grade(target, rendered(source))
        self.assertTrue(errors)

    def test_wrong_side_ordering_fails_runtime(self):
        case = BY_ID["dev-refund-with-tax"]
        data = json.loads(rendered(case))
        data["lines"] = list(reversed(data["lines"]))
        errors = check.check_runtime(case["input"], json.dumps(data))
        self.assertTrue(any("Order" in error for error in errors))

    def test_invented_amount_fails_runtime(self):
        case = BY_ID["dev-vendor-bill-supplies"]
        data = json.loads(rendered(case))
        data["lines"][0]["amount"] = "3155.00"
        data["lines"][1]["amount"] = "3155.00"
        data["total_debits"] = "3155.00"
        data["total_credits"] = "3155.00"
        errors = check.check_runtime(case["input"], json.dumps(data))
        self.assertTrue(any("not an amount written" in error for error in errors))

    def test_unbalanced_card_is_refused_with_fix(self):
        raw = json.dumps(
            {
                "entry_date": "2026-05-01",
                "memo": "rent",
                "lines": [
                    {
                        "account": "5100 Rent Expense",
                        "side": "debit",
                        "amount": "4800.00",
                    },
                    {"account": "1000 Cash", "side": "credit", "amount": "4000.00"},
                ],
            }
        )
        entry, fixes, _idx = render.render_card(raw)
        self.assertIsNone(entry)
        self.assertTrue(
            any(fix.startswith("FIX:") and "balance" in fix for fix in fixes)
        )

    def test_negative_amount_is_refused_with_fix(self):
        raw = json.dumps(
            {
                "entry_date": "2026-05-01",
                "memo": "rent",
                "lines": [
                    {
                        "account": "5100 Rent Expense",
                        "side": "debit",
                        "amount": "-4800.00",
                    },
                    {"account": "1000 Cash", "side": "credit", "amount": "-4800.00"},
                ],
            }
        )
        entry, fixes, _idx = render.render_card(raw)
        self.assertIsNone(entry)
        self.assertTrue(any("positive" in fix for fix in fixes))

    def test_unknown_account_is_refused_with_fix(self):
        raw = json.dumps(
            {
                "entry_date": "2026-05-01",
                "memo": "rent",
                "lines": [
                    {"account": "Advertising Expense", "side": "debit", "amount": "4800.00"},
                    {"account": "1000 Cash", "side": "credit", "amount": "4800.00"},
                ],
            }
        )
        entry, fixes, _idx = render.render_card(raw)
        self.assertIsNone(entry)
        self.assertTrue(any("chart of accounts" in fix for fix in fixes))

    def test_renderer_rejects_empty_and_malformed_input(self):
        for broken in ("", "{}", "<<<P90_MALFORMED>>>", '{"entry_date": "x"}'):
            entry, fixes, _idx = render.render_card(broken)
            self.assertIsNone(entry, broken)
            self.assertTrue(fixes, broken)


if __name__ == "__main__":
    unittest.main()
