import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "subscription-bill-ledger"
    / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "subscription_bill_ledger_" + name, SCRIPTS / (name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECK = _load("check")
RENDER = _load("render")
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
render = RENDER.render
CardError = RENDER.CardError


def card_for(case):
    ledger_id = ""
    as_of = ""
    lines = []
    in_bills = False
    for line in case["input"].split("\n"):
        if not in_bills:
            if line.startswith("LEDGER_ID:"):
                ledger_id = line.split(":", 1)[1].strip()
                continue
            if line.startswith("AS_OF:"):
                as_of = line.split(":", 1)[1].strip()
                continue
            if line.strip() == "BILLS:":
                in_bills = True
            continue
        if line.strip():
            lines.append(line.strip())
    if not ledger_id or not as_of or not lines:
        raise AssertionError("eval input is missing the ledger header or BILLS lines")
    return json.dumps({"ledger_id": ledger_id, "as_of_date": as_of, "bill_lines": lines})


def card(lines, ledger_id="TEST-1", as_of="2026-01-01"):
    return json.dumps({"ledger_id": ledger_id, "as_of_date": as_of, "bill_lines": lines})


def render_lines(lines, ledger_id="TEST-1", as_of="2026-01-01"):
    return json.loads(render(card(lines, ledger_id, as_of)))


def load_cases(name):
    path = SCRIPTS.parent / "evals" / (name + ".jsonl")
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def case_by_id(case_id):
    for case in load_cases("dev") + load_cases("heldout"):
        if case["id"] == case_id:
            return case
    raise AssertionError("unknown case " + case_id)


class RoundTripTest(unittest.TestCase):
    def test_dev_cards_round_trip(self):
        cases = load_cases("dev")
        self.assertEqual(len(cases), 10)
        for case in cases:
            with self.subTest(case=case["id"]):
                out = render(card_for(case))
                self.assertEqual(check_runtime(case["input"], out), [])
                self.assertEqual(check_grade(case, out), [])
                self.assertEqual(
                    check_grade(case, json.dumps(case["expected"], ensure_ascii=False)),
                    [],
                )

    def test_heldout_cards_round_trip(self):
        cases = load_cases("heldout")
        self.assertEqual(len(cases), 18)
        for case in cases:
            with self.subTest(case=case["id"]):
                out = render(card_for(case))
                self.assertEqual(check_runtime(case["input"], out), [])
                self.assertEqual(check_grade(case, out), [])

    def test_all_expected_outputs_are_distinct(self):
        cases = load_cases("dev") + load_cases("heldout")
        seen = set()
        for case in cases:
            key = json.dumps(case["expected"], sort_keys=True)
            self.assertNotIn(key, seen, case["id"])
            seen.add(key)


class RendererTest(unittest.TestCase):
    def test_each_cycle_converts_exactly(self):
        out = render_lines(
            [
                "Monthly Co | 120.00 | monthly | 2026-01-10 | Utility | yes",
                "Quarter Co | 120.00 | quarterly | 2026-01-10 | Utility | yes",
                "Annual Co | 120.00 | annual | 2026-01-10 | Utility | yes",
                "Weekly Co | 120.00 | weekly | 2026-01-10 | Utility | yes",
                "Biweek Co | 120.00 | biweekly | 2026-01-10 | Utility | yes",
            ]
        )
        rows = {bill["vendor"]: bill for bill in out["bills"]}
        self.assertEqual(rows["Monthly Co"]["monthly_equivalent"], 120.0)
        self.assertEqual(rows["Quarter Co"]["monthly_equivalent"], 40.0)
        self.assertEqual(rows["Annual Co"]["monthly_equivalent"], 10.0)
        self.assertEqual(rows["Weekly Co"]["monthly_equivalent"], 520.0)
        self.assertEqual(rows["Biweek Co"]["monthly_equivalent"], 260.0)
        self.assertEqual(rows["Monthly Co"]["annual_total"], 1440.0)
        self.assertEqual(rows["Quarter Co"]["annual_total"], 480.0)
        self.assertEqual(rows["Annual Co"]["annual_total"], 120.0)
        self.assertEqual(rows["Weekly Co"]["annual_total"], 6240.0)
        self.assertEqual(rows["Biweek Co"]["annual_total"], 3120.0)

    def test_monthly_equivalent_rounds_to_cents(self):
        out = render_lines(
            [
                "Weekly Ten | 10.00 | weekly | 2026-01-10 | News | yes",
                "Annual Hundred | 100.00 | annual | 2026-01-10 | Insurance | yes",
            ]
        )
        rows = {bill["vendor"]: bill for bill in out["bills"]}
        self.assertEqual(rows["Weekly Ten"]["monthly_equivalent"], 43.33)
        self.assertEqual(rows["Annual Hundred"]["monthly_equivalent"], 8.33)

    def test_due_flags_at_the_boundaries(self):
        out = render_lines(
            [
                "Overdue Manual | 10.00 | monthly | 2025-12-31 | Boundary | no",
                "Due Today Auto | 20.00 | monthly | 2026-01-01 | Boundary | yes",
                "Due Day Seven | 30.00 | monthly | 2026-01-08 | Boundary | no",
                "Due Day Eight | 40.00 | monthly | 2026-01-09 | Boundary | yes",
            ]
        )
        rows = {bill["vendor"]: bill for bill in out["bills"]}
        self.assertEqual(rows["Overdue Manual"]["days_until_due"], -1)
        self.assertTrue(rows["Overdue Manual"]["overdue"])
        self.assertFalse(rows["Overdue Manual"]["due_within_7_days"])
        self.assertFalse(rows["Overdue Manual"]["manual_pay_due_soon"])
        self.assertEqual(rows["Due Today Auto"]["days_until_due"], 0)
        self.assertTrue(rows["Due Today Auto"]["due_within_7_days"])
        self.assertFalse(rows["Due Today Auto"]["manual_pay_due_soon"])
        self.assertEqual(rows["Due Day Seven"]["days_until_due"], 7)
        self.assertTrue(rows["Due Day Seven"]["due_within_7_days"])
        self.assertTrue(rows["Due Day Seven"]["manual_pay_due_soon"])
        self.assertEqual(rows["Due Day Eight"]["days_until_due"], 8)
        self.assertFalse(rows["Due Day Eight"]["due_within_7_days"])
        self.assertFalse(rows["Due Day Eight"]["manual_pay_due_soon"])

    def test_category_totals_sort_alphabetically_and_sum(self):
        out = render_lines(
            [
                "Zeta Co | 10.00 | monthly | 2026-01-10 | zeta | yes",
                "Alpha Co | 30.00 | quarterly | 2026-01-10 | Alpha | yes",
                "Mu Co | 24.00 | annual | 2026-01-10 | mu | yes",
                "Beta Co | 12.00 | monthly | 2026-01-10 | Beta | yes",
            ]
        )
        self.assertEqual(
            [row["category"] for row in out["category_totals"]],
            ["Alpha", "Beta", "mu", "zeta"],
        )
        totals = {row["category"]: row for row in out["category_totals"]}
        self.assertEqual(totals["Alpha"]["monthly_total"], 10.0)
        self.assertEqual(totals["Alpha"]["annual_total"], 120.0)
        self.assertEqual(totals["mu"]["monthly_total"], 2.0)
        self.assertEqual(totals["mu"]["annual_total"], 24.0)

    def test_burn_totals_equal_the_bill_columns(self):
        out = render_lines(
            [
                "One | 19.99 | monthly | 2026-01-10 | A | yes",
                "Two | 60.00 | quarterly | 2026-01-10 | B | no",
                "Three | 120.00 | annual | 2026-01-10 | A | yes",
                "Four | 10.00 | weekly | 2026-01-10 | C | no",
            ]
        )
        monthly = round(sum(bill["monthly_equivalent"] for bill in out["bills"]), 2)
        annual = round(sum(bill["annual_total"] for bill in out["bills"]), 2)
        self.assertEqual(out["total_monthly_burn"], monthly)
        self.assertEqual(out["total_annual_burn"], annual)
        self.assertEqual(
            out["total_monthly_burn"],
            round(sum(row["monthly_total"] for row in out["category_totals"]), 2),
        )
        self.assertEqual(
            out["total_annual_burn"],
            round(sum(row["annual_total"] for row in out["category_totals"]), 2),
        )

    def test_upcoming_list_excludes_overdue_and_sorts_ties_by_vendor(self):
        out = render_lines(
            [
                "Zulu | 10.00 | monthly | 2026-01-05 | A | yes",
                "Alpha | 20.00 | monthly | 2026-01-05 | A | no",
                "Past | 30.00 | monthly | 2025-12-30 | B | yes",
                "Later | 40.00 | monthly | 2026-02-01 | C | yes",
            ]
        )
        self.assertEqual(
            [row["vendor"] for row in out["upcoming_bills"]],
            ["Alpha", "Zulu", "Later"],
        )
        self.assertEqual(
            [row["days_until_due"] for row in out["upcoming_bills"]],
            [4, 4, 31],
        )

    def test_currency_commas_and_cycle_aliases_are_accepted(self):
        out = render_lines(
            [
                "Comma Co | $1,234.50 | Bi-Weekly | 2026-01-10 | Bills | true",
                "Year Co | 12.00 | yearly | 2026-01-10 | Bills | Manual",
            ]
        )
        rows = {bill["vendor"]: bill for bill in out["bills"]}
        self.assertEqual(rows["Comma Co"]["amount"], 1234.5)
        self.assertEqual(rows["Comma Co"]["cycle"], "biweekly")
        self.assertTrue(rows["Comma Co"]["autopay"])
        self.assertEqual(rows["Year Co"]["cycle"], "annual")
        self.assertFalse(rows["Year Co"]["autopay"])

    def test_ledger_id_and_as_of_are_normalized_from_outer_space(self):
        out = json.loads(
            render(
                json.dumps(
                    {
                        "ledger_id": "  LEDGER-9  ",
                        "as_of_date": "2026-01-01",
                        "bill_lines": ["One | 1.00 | monthly | 2026-01-02 | A | yes"],
                    }
                )
            )
        )
        self.assertEqual(out["ledger_id"], "LEDGER-9")
        self.assertEqual(out["as_of_date"], "2026-01-01")


class RendererRejectTest(unittest.TestCase):
    def assert_card_error(self, raw):
        with self.assertRaises(CardError):
            render(raw)

    def test_rejects_empty_and_blank_cards(self):
        self.assert_card_error("")
        self.assert_card_error("   ")

    def test_rejects_empty_object(self):
        self.assert_card_error("{}")

    def test_rejects_malformed_json_and_non_object(self):
        self.assert_card_error('{"ledger_id": ')
        self.assert_card_error("[]")
        self.assert_card_error("null")

    def test_rejects_missing_extra_and_wrong_typed_keys(self):
        lines = ["One | 1.00 | monthly | 2026-01-02 | A | yes"]
        self.assert_card_error(json.dumps({"ledger_id": "L", "bill_lines": lines}))
        self.assert_card_error(
            json.dumps(
                {
                    "ledger_id": "L",
                    "as_of_date": "2026-01-01",
                    "bill_lines": lines,
                    "extra": 1,
                }
            )
        )
        self.assert_card_error(
            json.dumps({"ledger_id": "", "as_of_date": "2026-01-01", "bill_lines": lines})
        )
        self.assert_card_error(
            json.dumps({"ledger_id": "L", "as_of_date": "01/01/2026", "bill_lines": lines})
        )
        self.assert_card_error(
            json.dumps({"ledger_id": "L", "as_of_date": "2026-02-30", "bill_lines": lines})
        )
        self.assert_card_error(
            json.dumps({"ledger_id": "L", "as_of_date": "2026-01-01", "bill_lines": []})
        )
        self.assert_card_error(
            json.dumps({"ledger_id": "L", "as_of_date": "2026-01-01", "bill_lines": [1]})
        )

    def test_rejects_bad_bill_lines(self):
        bad_lines = [
            "",
            "One | 1.00 | monthly | 2026-01-02 | A",
            "One | 1.00 | monthly | 2026-01-02 | A | yes | extra",
            " | 1.00 | monthly | 2026-01-02 | A | yes",
            "One | 0 | monthly | 2026-01-02 | A | yes",
            "One | -2.00 | monthly | 2026-01-02 | A | yes",
            "One | 1.234 | monthly | 2026-01-02 | A | yes",
            "One | 1.00 | daily | 2026-01-02 | A | yes",
            "One | 1.00 | monthly | 01/02/2026 | A | yes",
            "One | 1.00 | monthly | 2026-01-02 | A | maybe",
            "One | 1.00 | monthly | 2026-01-02 |  | yes",
        ]
        for line in bad_lines:
            with self.subTest(line=line):
                with self.assertRaises(CardError):
                    render(
                        json.dumps(
                            {
                                "ledger_id": "L",
                                "as_of_date": "2026-01-01",
                                "bill_lines": [line],
                            }
                        )
                    )

    def test_rejects_a_column_header_line(self):
        self.assert_card_error(
            card(["Vendor | Amount | Cycle | NextDue | Category | AutoPay"])
        )


class CheckerRejectTest(unittest.TestCase):
    def setUp(self):
        self.case = case_by_id("dev-mixed-five-cycles")
        self.good = render(card_for(self.case))

    def mutate(self, action):
        data = json.loads(self.good)
        action(data)
        return json.dumps(data)

    def assert_runtime_rejects(self, raw):
        issues = check_runtime(self.case["input"], raw)
        self.assertTrue(issues)
        self.assertTrue(all(line.startswith("FIX:") for line in issues), issues)

    def test_accepts_the_exact_rendered_output(self):
        self.assertEqual(check_runtime(self.case["input"], self.good), [])
        self.assertEqual(check_grade(self.case, self.good), [])

    def test_rejects_empty_and_malformed_output(self):
        self.assert_runtime_rejects("")
        self.assert_runtime_rejects("{}")
        self.assert_runtime_rejects("not json")
        self.assert_runtime_rejects("```json\n" + self.good + "\n```")
        self.assert_runtime_rejects("null")

    def test_rejects_wrong_key_sets(self):
        self.assert_runtime_rejects(self.mutate(lambda d: d.pop("bills")))
        self.assert_runtime_rejects(self.mutate(lambda d: d.__setitem__("extra", 1)))

    def test_rejects_wrong_bill_count(self):
        self.assert_runtime_rejects(self.mutate(lambda d: d.__setitem__("bill_count", d["bill_count"] + 1)))

    def test_rejects_a_changed_source_field(self):
        self.assert_runtime_rejects(self.mutate(lambda d: d["bills"][0].__setitem__("vendor", "Other")))
        self.assert_runtime_rejects(self.mutate(lambda d: d["bills"][0].__setitem__("cycle", "annual")))
        self.assert_runtime_rejects(self.mutate(lambda d: d["bills"][0].__setitem__("next_due", "2026-11-21")))
        self.assert_runtime_rejects(self.mutate(lambda d: d["bills"][0].__setitem__("category", "Other")))
        self.assert_runtime_rejects(self.mutate(lambda d: d["bills"][0].__setitem__("autopay", False)))

    def test_rejects_wrong_conversions(self):
        self.assert_runtime_rejects(
            self.mutate(lambda d: d["bills"][1].__setitem__("monthly_equivalent", 21.41))
        )
        self.assert_runtime_rejects(
            self.mutate(lambda d: d["bills"][1].__setitem__("annual_total", 257.0))
        )

    def test_rejects_wrong_days_and_flags(self):
        self.assert_runtime_rejects(self.mutate(lambda d: d["bills"][0].__setitem__("days_until_due", 5)))
        self.assert_runtime_rejects(
            self.mutate(lambda d: d["bills"][0].__setitem__("due_within_7_days", False))
        )
        self.assert_runtime_rejects(self.mutate(lambda d: d["bills"][1].__setitem__("overdue", False)))
        self.assert_runtime_rejects(
            self.mutate(lambda d: d["bills"][0].__setitem__("manual_pay_due_soon", True))
        )
        self.assert_runtime_rejects(
            self.mutate(lambda d: d["bills"][1].__setitem__("manual_pay_due_soon", True))
        )

    def test_rejects_wrong_category_totals_and_order(self):
        self.assert_runtime_rejects(
            self.mutate(lambda d: d["category_totals"][0].__setitem__("monthly_total", 999.0))
        )
        self.assert_runtime_rejects(self.mutate(lambda d: d["category_totals"].reverse()))

    def test_rejects_wrong_burn_totals(self):
        self.assert_runtime_rejects(
            self.mutate(lambda d: d.__setitem__("total_monthly_burn", round(d["total_monthly_burn"] + 0.01, 2)))
        )
        self.assert_runtime_rejects(
            self.mutate(lambda d: d.__setitem__("total_annual_burn", d["total_annual_burn"] + 1))
        )

    def test_rejects_broken_upcoming_list(self):
        self.assert_runtime_rejects(self.mutate(lambda d: d["upcoming_bills"].pop()))
        self.assert_runtime_rejects(
            self.mutate(lambda d: d["upcoming_bills"].__setitem__(0, copy.deepcopy(d["upcoming_bills"][1])))
        )
        self.assert_runtime_rejects(self.mutate(lambda d: d["upcoming_bills"].reverse()))
        self.assert_runtime_rejects(
            self.mutate(lambda d: d["upcoming_bills"][0].__setitem__("amount", 1.0))
        )

    def test_runtime_diagnostics_do_not_depend_on_the_case(self):
        other = case_by_id("heldout-all-overdue")
        for raw in ("", "{}", "P90_BOGUS_TOKEN", '{"p90_probe": "x"}'):
            with self.subTest(raw=raw):
                self.assertEqual(
                    check_runtime(self.case["input"], raw),
                    check_runtime(other["input"], raw),
                )

    def test_grade_rejects_a_different_cases_answer(self):
        peer = case_by_id("heldout-mixed-autopay")
        peer_output = render(card_for(peer))
        issues = check_grade(self.case, peer_output)
        self.assertTrue(issues)

    def test_grade_rejects_a_single_changed_field(self):
        data = json.loads(self.good)
        data["total_monthly_burn"] = round(data["total_monthly_burn"] + 0.01, 2)
        issues = check_grade(self.case, json.dumps(data))
        self.assertTrue(issues)
        self.assertTrue(any("total_monthly_burn" in line for line in issues))

    def test_runtime_rejects_a_bad_input_ledger(self):
        issues = check_runtime("NO LEDGER HERE", self.good)
        self.assertTrue(issues)
        self.assertTrue(all(line.startswith("FIX:") for line in issues))


class CliTest(unittest.TestCase):
    def run_main(self, content):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "card.json"
            path.write_text(content, encoding="utf-8")
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = RENDER.main(["--input", str(path)])
            return code, buffer.getvalue()

    def test_valid_card_exits_zero_and_prints_json(self):
        code, output = self.run_main(
            card(["One | 1.00 | monthly | 2026-01-02 | A | yes"])
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["bill_count"], 1)

    def test_empty_object_exits_one_with_a_fix_line(self):
        code, output = self.run_main("{}")
        self.assertEqual(code, 1)
        self.assertTrue(output.startswith("FIX:"))
        self.assertNotIn("Traceback", output)

    def test_empty_file_exits_one_with_a_fix_line(self):
        code, output = self.run_main("")
        self.assertEqual(code, 1)
        self.assertTrue(output.startswith("FIX:"))

    def test_malformed_json_exits_one_with_a_fix_line(self):
        code, output = self.run_main('{"ledger_id":')
        self.assertEqual(code, 1)
        self.assertTrue(output.startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
