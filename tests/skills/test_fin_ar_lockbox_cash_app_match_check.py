import importlib.util
import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.dont_write_bytecode = True

_ROOT = Path(__file__).resolve().parents[2]
_SKILL = _ROOT / "skills" / "fin-ar-lockbox-cash-app-match"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("fin_ar_lockbox_render", _SKILL / "scripts" / "render.py")
check = _load("fin_ar_lockbox_check", _SKILL / "scripts" / "check.py")

DEV_CASES = [
    json.loads(line)
    for line in (_SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
HELDOUT_CASES = [
    json.loads(line)
    for line in (_SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
ALL_CASES = DEV_CASES + HELDOUT_CASES
BY_ID = {case["id"]: case for case in ALL_CASES}


def card_from_input(text):
    card = {"task_id": "", "as_of_date": "", "entity": "", "params": [], "records": []}
    for line in text.splitlines():
        if line.startswith("TASK: "):
            card["task_id"] = line[6:].strip()
        elif line.startswith("AS_OF: "):
            card["as_of_date"] = line[7:].strip()
        elif line.startswith("ENTITY: "):
            card["entity"] = line[8:].strip()
        elif line.startswith("PARAM: "):
            card["params"].append(line[7:].strip())
        elif line.startswith("RECORD: "):
            card["records"].append(line[8:].strip())
    return card


def rendered(card):
    return json.dumps(render.render_card(json.dumps(card)), ensure_ascii=False)


def report_for(case):
    return render.render_card(json.dumps(card_from_input(case["input"])))


def report_text(report):
    return json.dumps(report, ensure_ascii=False)


def base_card(task_id, records, params=None, entity="Test Entity", as_of="2026-01-31"):
    return {
        "task_id": task_id,
        "as_of_date": as_of,
        "entity": entity,
        "params": params or [],
        "records": records,
    }


class TestAllCasesRoundTrip(unittest.TestCase):
    def test_every_case_renders_and_matches_expected(self):
        self.assertEqual(len(DEV_CASES), 10)
        self.assertEqual(len(HELDOUT_CASES), 30)
        for case in ALL_CASES:
            with self.subTest(case=case["id"]):
                report = report_for(case)
                self.assertEqual(report, case["expected"])
                text = report_text(report)
                self.assertEqual(check.check_runtime(case["input"], text), [])
                self.assertEqual(check.check_grade(case, text), [])

    def test_each_task_has_dev_and_three_heldout_cases(self):
        counts = {}
        for case in ALL_CASES:
            counts.setdefault(case["task_id"], {"dev": 0, "heldout": 0})
            split = "dev" if case in DEV_CASES else "heldout"
            counts[case["task_id"]][split] += 1
        self.assertEqual(len(counts), 10)
        for task_id, count in counts.items():
            self.assertEqual(count["dev"], 1, task_id)
            self.assertEqual(count["heldout"], 3, task_id)

    def test_dev_and_heldout_inputs_are_disjoint(self):
        dev_inputs = {case["input"] for case in DEV_CASES}
        heldout_inputs = {case["input"] for case in HELDOUT_CASES}
        self.assertEqual(dev_inputs & heldout_inputs, set())
        self.assertEqual(len({case["id"] for case in ALL_CASES}), 40)


class TestLockboxSolver(unittest.TestCase):
    def test_dev_statuses_and_tie_outs(self):
        report = report_for(BY_ID["dev-01-lockbox-subset-short-unapplied"])
        statuses = {row["payment_id"]: row["status"] for row in report["payments"]}
        self.assertEqual(statuses["PMT-9001"], "matched_subset")
        self.assertEqual(statuses["PMT-9002"], "matched_exact")
        self.assertEqual(statuses["PMT-9003"], "unapplied")
        self.assertEqual(statuses["PMT-9004"], "short_pay")
        self.assertEqual(report["totals"]["applied_total"], "3000.00")
        self.assertEqual(report["totals"]["unapplied_total"], "100.00")
        self.assertEqual(report["totals"]["short_total"], "50.00")
        self.assertEqual(report["totals"]["invoice_open_total"], "50.00")

    def test_overpay_and_unapplied_card(self):
        card = base_card(
            "fin-ar-lockbox-cash-app-match",
            [
                "type=invoice | id=X-1 | amount=100.00",
                "type=payment | id=P-1 | amount=150.00 | ref=X-1",
                "type=payment | id=P-2 | amount=25.00",
            ],
        )
        totals = render.render_card(json.dumps(card))["totals"]
        self.assertEqual(totals["payment_total"], "175.00")
        self.assertEqual(totals["applied_total"], "100.00")
        self.assertEqual(totals["unapplied_total"], "75.00")
        self.assertEqual(totals["short_total"], "0.00")

    def test_subset_prefers_fewest_invoices(self):
        card = base_card(
            "fin-ar-lockbox-cash-app-match",
            [
                "type=invoice | id=B-2 | amount=30.00",
                "type=invoice | id=B-1 | amount=70.00",
                "type=invoice | id=B-3 | amount=100.00",
                "type=payment | id=Q-1 | amount=100.00",
            ],
        )
        report = render.render_card(json.dumps(card))
        self.assertEqual(report["payments"][0]["status"], "matched_exact")
        self.assertEqual(report["payments"][0]["invoice_ids"], ["B-3"])


class TestShortpaySolver(unittest.TestCase):
    def test_threshold_and_gl_mapping(self):
        report = report_for(BY_ID["dev-02-shortpay-gl-split"])
        self.assertEqual(
            report["totals"]["by_gl"],
            {"5100": "40.00", "5200": "40.00", "5300": "50.00", "5400": "50.00", "6100": "20.00"},
        )
        self.assertEqual(report["lines"][0]["category"], "small_balance_writeoff")
        self.assertEqual(report["lines"][1]["gl_account"], "5100")
        self.assertEqual(report["lines"][2]["gl_name"], "Freight Claim")
        self.assertEqual(report["lines"][3]["status"], "open_dispute")
        self.assertEqual(report["lines"][-1]["category"], "no_deduction")

    def test_exact_threshold_is_not_a_writeoff(self):
        card = base_card(
            "fin-ar-shortpay-reason-coding",
            [
                "type=invoice | id=T-1 | amount=100.00",
                "type=remittance | id=R-1 | invoice=T-1 | paid=75.00 | code=PROMO",
            ],
            params=["writeoff_threshold=25.00"],
        )
        line = render.render_card(json.dumps(card))["lines"][0]
        self.assertEqual(line["short"], "25.00")
        self.assertEqual(line["category"], "trade_promo")

    def test_journal_debits_equal_credits(self):
        report = report_for(BY_ID["heldout-04-shortpay-threshold-30"])
        debits = sum(Decimal(line["debit"]) for line in report["journal_lines"])
        credits = sum(Decimal(line["credit"]) for line in report["journal_lines"])
        self.assertEqual(debits, credits)
        self.assertEqual(debits, Decimal("1680.00"))


class TestCreditMemoSolver(unittest.TestCase):
    def test_proportional_tax_and_fee(self):
        report = report_for(BY_ID["dev-03-credit-memo-tax-fee"])
        first = report["credit_memos"][0]["lines"][0]
        self.assertEqual(first["merchandise_credit"], "300.00")
        self.assertEqual(first["tax_credit"], "24.00")
        self.assertEqual(first["restocking_fee"], "45.00")
        self.assertEqual(first["net_credit"], "279.00")
        self.assertEqual(report["totals"]["net_total"], "1106.00")

    def test_cent_rounding(self):
        report = report_for(BY_ID["heldout-09-rma-cent-rounding"])
        first = report["credit_memos"][0]["lines"][0]
        self.assertEqual(first["tax_credit"], "26.67")
        self.assertEqual(first["restocking_fee"], "83.33")
        self.assertEqual(first["net_credit"], "276.67")

    def test_full_return_reverses_all_tax(self):
        report = report_for(BY_ID["heldout-08-rma-full-tax"])
        self.assertEqual(report["totals"]["tax_total"], "70.00")
        self.assertEqual(report["totals"]["net_total"], "1070.00")


class TestDiscountSolver(unittest.TestCase):
    def test_authorized_unearned_and_short(self):
        report = report_for(BY_ID["dev-04-discount-window-claw"])
        statuses = {row["invoice_id"]: row["status"] for row in report["receipts"]}
        self.assertEqual(statuses["DINV-401"], "authorized_discount")
        self.assertEqual(statuses["DINV-402"], "unearned_discount")
        self.assertEqual(statuses["DINV-404"], "short_pay")
        notice = report["clawback_notices"][0]
        self.assertEqual(notice["invoice_id"], "DINV-402")
        self.assertEqual(notice["amount"], "40.00")
        self.assertEqual(notice["days_late"], 9)
        self.assertEqual(report["totals"]["authorized_discount_total"], "30.00")
        self.assertEqual(report["totals"]["balance_due_total"], "140.00")

    def test_deadline_day_is_authorized(self):
        report = report_for(BY_ID["heldout-10-discount-deadline"])
        self.assertEqual(report["receipts"][0]["status"], "authorized_discount")
        self.assertEqual(report["receipts"][1]["days_late"], 1)


class TestDunningSolver(unittest.TestCase):
    def test_boundaries_and_suppression(self):
        report = report_for(BY_ID["heldout-13-dunning-boundaries"])
        tiers = {row["account_id"]: row["tier"] for row in report["queue"]}
        self.assertEqual(tiers["WB-01"], "none")
        self.assertEqual(tiers["WB-02"], "tier_15")
        self.assertEqual(tiers["WB-03"], "tier_15")
        self.assertEqual(tiers["WB-04"], "tier_30")
        self.assertEqual(tiers["WB-05"], "tier_30")
        self.assertEqual(tiers["WB-06"], "tier_60")
        self.assertEqual(tiers["WB-07"], "tier_60")
        self.assertEqual(tiers["WB-08"], "tier_90")
        held = report_for(BY_ID["heldout-14-dunning-holds"])
        self.assertTrue(all(row["suppressed"] for row in held["queue"][:4]))
        self.assertEqual(held["queue"][3]["suppress_reasons"], ["dispute", "payment_plan"])
        self.assertEqual(held["totals"]["suppressed_balance"], "14000.00")

    def test_dev_tier_totals(self):
        totals = report_for(BY_ID["dev-05-dunning-tiers-and-holds"])["totals"]
        self.assertEqual(
            totals["tier_totals"],
            {"tier_15": "3000.00", "tier_30": "4200.00", "tier_60": "2600.00", "tier_90": "7000.00"},
        )
        self.assertEqual(totals["queued_count"], 4)
        self.assertEqual(totals["suppressed_count"], 3)


class TestCeclSolver(unittest.TestCase):
    def test_macro_and_increase(self):
        report = report_for(BY_ID["dev-06-cecl-roll-rate-reserve"])
        self.assertEqual(report["totals"]["base_reserve"], "46600.00")
        self.assertEqual(report["totals"]["macro_adjustment"], "3728.00")
        self.assertEqual(report["totals"]["required_allowance"], "50328.00")
        self.assertEqual(report["totals"]["adjustment"], "2328.00")
        self.assertEqual(report["totals"]["direction"], "increase")
        self.assertEqual(report["journal_lines"][0]["account"], "6300")

    def test_negative_macro_and_reversal(self):
        negative = report_for(BY_ID["heldout-16-cecl-negative-macro"])
        self.assertEqual(negative["totals"]["macro_adjustment"], "-1825.00")
        self.assertEqual(negative["totals"]["required_allowance"], "34675.00")
        reversal = report_for(BY_ID["heldout-18-cecl-reversal"])
        self.assertEqual(reversal["totals"]["direction"], "decrease")
        self.assertEqual(reversal["journal_lines"][0]["account"], "1290")
        self.assertEqual(reversal["journal_lines"][0]["debit"], "24900.00")


class TestWriteoffSolver(unittest.TestCase):
    def test_rollforward_and_pending(self):
        report = report_for(BY_ID["dev-07-writeoff-rollforward"])
        self.assertEqual(report["totals"]["opening_allowance"], "25000.00")
        self.assertEqual(report["totals"]["writeoffs_total"], "5500.00")
        self.assertEqual(report["totals"]["recoveries_total"], "800.00")
        self.assertEqual(report["totals"]["ending_allowance"], "32300.00")
        self.assertEqual(report["totals"]["pending_total"], "900.00")
        self.assertEqual([row["writeoff_id"] for row in report["pending_writeoffs"]], ["W-703"])
        self.assertEqual([row["seq"] for row in report["rollforward"]], [1, 2, 3, 4])

    def test_recovery_cannot_exceed_writeoff(self):
        card = base_card(
            "fin-ar-bad-debt-writeoff-recov",
            [
                "type=writeoff | id=W-1 | customer=C-1 | invoice=I-1 | amount=100.00 | approved=yes",
                "type=recovery | id=R-1 | customer=C-1 | invoice=I-1 | amount=101.00",
            ],
            params=["opening_allowance=500.00", "provision=0.00"],
        )
        with self.assertRaises(render.CardError):
            render.render_card(json.dumps(card))


class TestFifoSolver(unittest.TestCase):
    def test_oldest_first_and_disputed_skip(self):
        report = report_for(BY_ID["dev-08-unapplied-cash-fifo"])
        self.assertEqual(report["totals"]["applied_total"], "1050.00")
        self.assertEqual(report["totals"]["unapplied_total"], "50.00")
        self.assertEqual(report["totals"]["invoice_open_total"], "600.00")
        disputed = [row for row in report["invoices"] if row["disputed"]][0]
        self.assertEqual(disputed["status"], "disputed")
        self.assertEqual(disputed["applied"], "0.00")

    def test_partial_clears_later_invoice_only_after_older(self):
        report = report_for(BY_ID["heldout-24-fifo-partial"])
        applications = [(row["credit_id"], row["invoice_id"]) for row in report["applications"]]
        self.assertEqual(applications[0], ("HC-1", "HQ-1"))
        self.assertNotIn(("HC-1", "HQ-3"), applications)


class TestCreditLimitSolver(unittest.TestCase):
    def test_exposure_and_strict_triggers(self):
        report = report_for(BY_ID["dev-09-credit-limit-hold-queue"])
        rows = {row["customer_id"]: row for row in report["customers"]}
        self.assertEqual(rows["CUST-01"]["decision"], "release")
        self.assertEqual(rows["CUST-02"]["decision"], "hold")
        self.assertEqual(rows["CUST-02"]["hold_reasons"], ["credit_limit_exceeded"])
        self.assertEqual(rows["CUST-04"]["exposure"], "10000.00")
        self.assertEqual(rows["CUST-04"]["hold_reasons"], ["past_due_over_threshold"])
        self.assertEqual(report["totals"]["hold_count"], 3)

    def test_unapplied_cash_reduces_exposure(self):
        report = report_for(BY_ID["heldout-26-limit-threshold-45"])
        first = report["customers"][0]
        self.assertEqual(first["exposure"], "3000.00")
        self.assertEqual(first["available_credit"], "12000.00")


class TestDsoSolver(unittest.TestCase):
    def test_fractional_partial_month(self):
        report = report_for(BY_ID["heldout-28-dso-partial-month"])
        self.assertEqual(report["totals"]["dso_days"], "86.83")
        self.assertEqual(report["months"][2]["status"], "partially_consumed")
        self.assertEqual(report["months"][2]["days_counted"], "25.83")

    def test_unexhausted_ar(self):
        report = report_for(BY_ID["heldout-30-dso-unexhausted"])
        self.assertEqual(report["totals"]["dso_days"], "92.00")
        self.assertEqual(report["totals"]["unexhausted_ar"], "1300000.00")
        self.assertTrue(all(row["status"] == "fully_consumed" for row in report["months"]))

    def test_months_are_sorted_descending(self):
        card = base_card(
            "fin-ar-dso-countback-monthly",
            [
                "type=month | name=2026-01 | credit_sales=100.00 | days=31",
                "type=month | name=2026-03 | credit_sales=100.00 | days=31",
                "type=month | name=2026-02 | credit_sales=100.00 | days=28",
            ],
            params=["ending_ar=150.00"],
        )
        report = render.render_card(json.dumps(card))
        self.assertEqual([row["month"] for row in report["months"]], ["2026-03", "2026-02", "2026-01"])
        self.assertEqual(report["totals"]["dso_days"], "45.00")


class TestRuntimeLayer(unittest.TestCase):
    def test_accepts_every_expected_and_rejects_blank_shapes(self):
        for case in ALL_CASES:
            text = report_text(case["expected"])
            self.assertEqual(check.check_runtime("", text), [], case["id"])
            self.assertEqual(check.check_runtime("ignored input text", text), [], case["id"])
            for bad in ("", "   ", "null", "[]", "{}", "P90_BOGUS", '{"only": "one"}'):
                self.assertNotEqual(check.check_runtime(case["input"], bad), [], (case["id"], bad))

    def test_runtime_accepts_other_task_reports(self):
        for left in ALL_CASES:
            for right in (ALL_CASES[0], ALL_CASES[25]):
                self.assertEqual(check.check_runtime(left["input"], report_text(right["expected"])), [])

    def test_runtime_rejects_tampered_totals(self):
        case = BY_ID["dev-01-lockbox-subset-short-unapplied"]
        data = json.loads(report_text(case["expected"]))
        data["totals"]["applied_total"] = "2999.99"
        self.assertNotEqual(check.check_runtime(case["input"], json.dumps(data)), [])

    def test_runtime_rejects_bad_status_and_duplicate_keys(self):
        case = BY_ID["dev-01-lockbox-subset-short-unapplied"]
        data = json.loads(report_text(case["expected"]))
        data["payments"][0]["status"] = "short_pay"
        self.assertNotEqual(check.check_runtime(case["input"], json.dumps(data)), [])
        duplicated = '{"task_id": "fin-ar-dso-countback-monthly", "task_id": "fin-ar-dso-countback-monthly"}'
        self.assertNotEqual(check.check_runtime("", duplicated), [])

    def test_runtime_rejects_extra_key(self):
        case = BY_ID["dev-10-dso-countback"]
        data = json.loads(report_text(case["expected"]))
        data["extra"] = "x"
        self.assertNotEqual(check.check_runtime("", json.dumps(data)), [])

    def test_runtime_rejects_unknown_task(self):
        data = json.loads(report_text(BY_ID["dev-10-dso-countback"]["expected"]))
        data["task_id"] = "fin-ar-unknown-task"
        self.assertNotEqual(check.check_runtime("", json.dumps(data)), [])


class TestGradeLayer(unittest.TestCase):
    def test_grade_accepts_expected_and_rejects_peer(self):
        for case in ALL_CASES:
            self.assertEqual(check.check_grade(case, report_text(case["expected"])), [], case["id"])
        case = BY_ID["dev-01-lockbox-subset-short-unapplied"]
        peer = BY_ID["heldout-01-lockbox-subset-overpay"]
        self.assertNotEqual(check.check_grade(case, report_text(peer["expected"])), [])

    def test_grade_rejects_single_field_change(self):
        case = BY_ID["dev-06-cecl-roll-rate-reserve"]
        data = json.loads(report_text(case["expected"]))
        data["totals"]["required_allowance"] = "50329.00"
        problems = check.check_grade(case, json.dumps(data))
        self.assertNotEqual(problems, [])
        self.assertTrue(all(problem.startswith("FIX: ") for problem in problems))

    def test_grade_rejects_cross_task_report(self):
        case = BY_ID["dev-01-lockbox-subset-short-unapplied"]
        other = BY_ID["heldout-28-dso-partial-month"]
        self.assertEqual(check.check_runtime(case["input"], report_text(other["expected"])), [])
        self.assertNotEqual(check.check_grade(case, report_text(other["expected"])), [])

    def test_grade_rejects_missing_expected(self):
        case = {key: value for key, value in BY_ID["dev-10-dso-countback"].items() if key != "expected"}
        self.assertNotEqual(check.check_grade(case, report_text(BY_ID["dev-10-dso-countback"]["expected"])), [])

    def test_grade_rejects_corrupt_expected(self):
        case = dict(BY_ID["dev-10-dso-countback"])
        case["expected"] = {"task_id": "fin-ar-dso-countback-monthly"}
        self.assertNotEqual(check.check_grade(case, report_text(BY_ID["dev-10-dso-countback"]["expected"])), [])


class TestMalformedCards(unittest.TestCase):
    def assert_rejected(self, raw):
        with self.assertRaises(render.CardError) as caught:
            render.render_card(raw)
        self.assertTrue(str(caught.exception).startswith("FIX: "))

    def test_bad_json_and_shapes(self):
        self.assert_rejected("")
        self.assert_rejected("not json")
        self.assert_rejected("[]")
        self.assert_rejected("{}")
        self.assert_rejected('{"task_id": "fin-ar-dso-countback-monthly"}')

    def test_extra_or_missing_keys(self):
        card = base_card("fin-ar-dso-countback-monthly", ["type=month | name=2026-01 | credit_sales=100.00 | days=31"], ["ending_ar=50.00"])
        extra = dict(card)
        extra["note"] = "x"
        self.assert_rejected(json.dumps(extra))
        missing = dict(card)
        del missing["entity"]
        self.assert_rejected(json.dumps(missing))
        wrong_type = dict(card)
        wrong_type["params"] = "ending_ar=50.00"
        self.assert_rejected(json.dumps(wrong_type))

    def test_bad_date_entity_and_task(self):
        card = base_card("fin-ar-dso-countback-monthly", ["type=month | name=2026-01 | credit_sales=100.00 | days=31"], ["ending_ar=50.00"])
        for bad in ("2026-13-01", "01/31/2026", "2026-1-1"):
            broken = dict(card)
            broken["as_of_date"] = bad
            self.assert_rejected(json.dumps(broken))
        broken = dict(card)
        broken["entity"] = "   "
        self.assert_rejected(json.dumps(broken))
        broken = dict(card)
        broken["task_id"] = "fin-ar-other"
        self.assert_rejected(json.dumps(broken))

    def test_bad_record_lines_and_amounts(self):
        card = base_card("fin-ar-lockbox-cash-app-match", ["type=invoice id=I-1 amount=10.00"])
        self.assert_rejected(json.dumps(card))
        card = base_card(
            "fin-ar-lockbox-cash-app-match",
            ["type=invoice | id=I-1 | amount=10.001", "type=payment | id=P-1 | amount=10.00"],
        )
        self.assert_rejected(json.dumps(card))
        card = base_card(
            "fin-ar-lockbox-cash-app-match",
            ["type=invoice | id=I-1 | amount=10.00 | amount=20.00", "type=payment | id=P-1 | amount=10.00"],
        )
        self.assert_rejected(json.dumps(card))
        card = base_card(
            "fin-ar-lockbox-cash-app-match",
            ["type=invoice | id=I-1 | amount=-5.00", "type=payment | id=P-1 | amount=5.00"],
        )
        self.assert_rejected(json.dumps(card))

    def test_duplicate_json_keys_are_rejected(self):
        raw = (
            '{"task_id": "fin-ar-dso-countback-monthly", "as_of_date": "2026-01-31",'
            ' "entity": "A", "params": ["ending_ar=1.00"], "records": [], "records": []}'
        )
        self.assert_rejected(raw)

    def test_missing_required_task_data(self):
        self.assert_rejected(json.dumps(base_card("fin-ar-cecl-rollrate-allowance", [])))
        self.assert_rejected(
            json.dumps(
                base_card(
                    "fin-ar-cecl-rollrate-allowance",
                    ["type=bucket | name=Current | balance=100.00 | loss_rate_pct=1"],
                    ["existing_allowance=0.00", "macro_adjustment_pct=0"],
                )
            )
        )
        self.assert_rejected(
            json.dumps(
                base_card(
                    "fin-ar-unearned-discount-claw",
                    [
                        "type=invoice | id=I-1 | amount=100.00 | discount_pct=2 | discount_days=10 | invoice_date=2026-01-01",
                    ],
                )
            )
        )

    def test_renderer_accepts_currency_formatting(self):
        card = base_card(
            "fin-ar-lockbox-cash-app-match",
            ["type=invoice | id=I-1 | amount=$1,200.00", "type=payment | id=P-1 | amount=1200.00 | ref=I-1"],
        )
        report = render.render_card(json.dumps(card))
        self.assertEqual(report["invoices"][0]["amount"], "1200.00")


class TestHonestyProbes(unittest.TestCase):
    def test_two_schema_valid_probes_render_distinct_reports(self):
        manifest = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))
        pins = manifest["honesty_probe_inputs"]
        self.assertEqual(len(pins), 2)
        first = render.render_card(json.dumps(pins[0]))
        second = render.render_card(json.dumps(pins[1]))
        self.assertNotEqual(first, second)
        self.assertEqual(check.check_runtime("", report_text(first)), [])
        self.assertEqual(check.check_runtime("", report_text(second)), [])
        eval_expected = {json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}
        for report in (first, second):
            self.assertNotIn(json.dumps(report, sort_keys=True), eval_expected)


class TestManifestContract(unittest.TestCase):
    def test_fulfills_all_ten_task_ids(self):
        manifest = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))
        expected = [
            "fin-ar-lockbox-cash-app-match",
            "fin-ar-shortpay-reason-coding",
            "fin-ar-credit-memo-tax-calc",
            "fin-ar-unearned-discount-claw",
            "fin-ar-dunning-tier-queue-gen",
            "fin-ar-cecl-rollrate-allowance",
            "fin-ar-bad-debt-writeoff-recov",
            "fin-ar-unapplied-cash-fifo-map",
            "fin-ar-credit-limit-order-hold",
            "fin-ar-dso-countback-monthly",
        ]
        self.assertEqual(manifest["fulfills"], expected)
        self.assertEqual(manifest["output_schema"]["properties"]["task_id"]["enum"], expected)
        self.assertEqual(len(render.SOLVERS), 10)
        self.assertEqual(len(check.VALIDATORS), 10)
        self.assertEqual(len(check.GRADERS), 10)


if __name__ == "__main__":
    unittest.main()
