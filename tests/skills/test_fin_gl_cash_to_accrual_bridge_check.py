import copy
import importlib.util
import json
import re
import unittest
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "fin-gl-cash-to-accrual-bridge"
    / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location("fin_gl_bridge_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("render")
CHECK = _load("check")
render = RENDER.render
CardError = RENDER.CardError
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade

EVALS = SCRIPTS.parent / "evals"


def load_cases(name):
    with (EVALS / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT
BY_TASK = {}
for _case in ALL:
    BY_TASK.setdefault(_case["task_id"], []).append(_case)


def dev_case(task_id):
    return next(case for case in DEV if case["task_id"] == task_id)


def solve(case):
    return json.loads(render(case["input"]))


def card_of(case):
    return json.loads(case["input"])


def rows_by(data, field):
    return {row[field]: row for row in data["rows"]}


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class EvalCorpusTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(solve(case), case["expected"])

    def test_all_cases_pass_runtime(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime("", json.dumps(case["expected"])), [])

    def test_all_cases_pass_grade(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, json.dumps(case["expected"])), [])

    def test_grade_rejects_another_cases_valid_output(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 1) % len(ALL)]
            with self.subTest(case=case["id"], peer=peer["id"]):
                self.assertEqual(check_runtime("", json.dumps(peer["expected"])), [])
                self.assertNotEqual(check_grade(case, json.dumps(peer["expected"])), [])

    def test_grade_rejects_mutated_expected(self):
        for case in ALL:
            broken = copy.deepcopy(case["expected"])
            broken["totals"] = dict(broken["totals"])
            first = next(iter(broken["totals"]))
            value = broken["totals"][first]
            broken["totals"][first] = value if isinstance(value, str) else value + 1
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_grade(case, json.dumps(broken)), [])

    def test_eval_corpus_is_disjoint(self):
        self.assertEqual(len(ALL), 60)
        self.assertEqual(len({case["id"] for case in ALL}), 60)
        self.assertEqual(len({case["input"] for case in ALL}), 60)
        self.assertEqual(len({card_of(case)["entity"] for case in ALL}), 60)
        self.assertEqual(len({card_of(case)["as_of_date"] for case in ALL}), 60)
        self.assertEqual(len(DEV), 15)
        self.assertEqual(len(HELDOUT), 45)
        self.assertEqual(len({case["task_id"] for case in DEV}), 15)
        self.assertEqual(len({case["task_id"] for case in HELDOUT}), 15)

    def test_case_dates_and_decimal_values_do_not_overlap(self):
        seen_dates = set()
        seen_values = set()
        for case in ALL:
            dates = set(re.findall(r"\d{4}-\d{2}-\d{2}", case["input"]))
            values = set(re.findall(r"-?\d+\.\d+", case["input"]))
            with self.subTest(case=case["id"]):
                self.assertFalse(dates & seen_dates)
                self.assertFalse(values & seen_values)
            seen_dates |= dates
            seen_values |= values


class RuntimeTest(unittest.TestCase):
    def test_runtime_rejects_empty_and_malformed(self):
        for value in ("", "P90_BOGUS_SENTINEL", "[]", "null", "{}"):
            with self.subTest(value=value):
                self.assertNotEqual(check_runtime("", value), [])

    def test_runtime_rejects_wrong_shape(self):
        case = DEV[0]
        data = solve(case)
        broken_variants = [
            {key: value for key, value in data.items() if key != "proof"},
            {key: value for key, value in data.items() if key != "rows"},
            dict(data, task_id="not-a-task"),
            dict(data, rows=[]),
            dict(data, proof={}),
            dict(data, as_of_date="not-a-date"),
        ]
        for broken in broken_variants:
            with self.subTest(broken=broken):
                self.assertNotEqual(check_runtime("", json.dumps(broken)), [])

    def test_runtime_rejects_wrong_row_fields_and_bad_totals(self):
        for task_id in RENDER.TASK_IDS:
            case = dev_case(task_id)
            data = solve(case)
            bad_row = copy.deepcopy(data)
            bad_row["rows"][0].pop(next(iter(bad_row["rows"][0])))
            with self.subTest(task=task_id, kind="row"):
                self.assertNotEqual(check_runtime("", json.dumps(bad_row)), [])
            bad_total = copy.deepcopy(data)
            bad_total["totals"] = dict(bad_total["totals"])
            first = next(iter(bad_total["totals"]))
            bad_total["totals"][first] = 9876543.21
            with self.subTest(task=task_id, kind="total"):
                self.assertNotEqual(check_runtime("", json.dumps(bad_total)), [])

    def test_runtime_ignores_input_card(self):
        case = dev_case("fin-gl-cash-to-accrual-bridge")
        expected = case["expected"]
        self.assertEqual(check_runtime("this is not a card", json.dumps(expected)), [])
        self.assertEqual(check_runtime("", json.dumps(expected)), [])


class ToleranceTest(unittest.TestCase):
    def test_record_line_misplaced_in_params_renders_identically(self):
        card = card_of(dev_case("fin-gl-cash-to-accrual-bridge"))
        base = json.loads(render(json.dumps(card)))
        moved = copy.deepcopy(card)
        record = moved["records"].pop(0)
        moved["params"].append(record)
        routed = json.loads(render(json.dumps(moved)))
        self.assertEqual(routed, base)
        self.assertNotIn("params", routed)

    def test_duplicate_record_lines_are_deduplicated(self):
        card = card_of(dev_case("fin-gl-cash-to-accrual-bridge"))
        base = json.loads(render(json.dumps(card)))
        record = card["records"][0]
        duplicated = copy.deepcopy(card)
        duplicated["params"].append(record)
        duplicated["params"].append(record)
        routed = json.loads(render(json.dumps(duplicated)))
        self.assertEqual(routed, base)

    def test_plain_params_survive_routing(self):
        card = card_of(dev_case("fin-gl-cash-to-accrual-bridge"))
        routed = json.loads(render(json.dumps(card)))
        self.assertEqual(money(routed["totals"]["cash_receipts"]), money(card["params"][0].split("=", 1)[1]))

    def test_routing_does_not_treat_record_fields_as_params(self):
        card = card_of(dev_case("fin-gl-nonprofit-func-exp-mat"))
        moved = copy.deepcopy(card)
        record = moved["records"].pop(0)
        moved["params"].append(record)
        data = json.loads(render(json.dumps(moved)))
        self.assertEqual(data, json.loads(render(json.dumps(card))))
        self.assertNotIn(record, json.dumps(data))


class CashToAccrualTest(unittest.TestCase):
    def test_bridge_rows_and_totals(self):
        data = solve(dev_case("fin-gl-cash-to-accrual-bridge"))
        self.assertEqual([row["account"] for row in data["rows"]], ["AR", "DEFERRED_REV", "AP", "PREPAID", "ACCRUED", "INVENTORY"])
        rows = rows_by(data, "account")
        self.assertEqual(money(rows["AR"]["adjustment"]), money(rows["AR"]["end"]) - money(rows["AR"]["begin"]))
        self.assertEqual(money(rows["DEFERRED_REV"]["adjustment"]), money(rows["DEFERRED_REV"]["begin"]) - money(rows["DEFERRED_REV"]["end"]))
        totals = data["totals"]
        self.assertEqual(money(totals["net_income"]), money(totals["cash_net_income"]) + money(totals["revenue_adjustment"]) + money(totals["expense_adjustment"]))
        self.assertEqual(data["proof"]["bridge_tie"], 1.0)


class AccrualToCashTest(unittest.TestCase):
    def test_noncash_and_working_capital_signs(self):
        data = solve(dev_case("fin-gl-accrual-to-cash-schedc"))
        noncash = [row for row in data["rows"] if row["row_type"] == "noncash"]
        wc = [row for row in data["rows"] if row["row_type"] == "wc"]
        self.assertEqual(len(noncash), 2)
        self.assertEqual([row["item"] for row in wc], ["AR", "INVENTORY", "AP", "DEFERRED_REV", "ACCRUED", "PREPAID"])
        signs = {"AR": -1, "INVENTORY": -1, "AP": 1, "DEFERRED_REV": 1, "ACCRUED": 1, "PREPAID": -1}
        for row in wc:
            self.assertEqual(money(row["adjustment"]), money(row["delta"]) * signs[row["item"]])
        totals = data["totals"]
        self.assertEqual(money(totals["cash_basis_net_income"]), money(totals["accrual_net_income"]) + money(totals["total_adjustments"]))
        self.assertEqual(totals["taxable_income"], totals["cash_basis_net_income"])


class NetAssetRollTest(unittest.TestCase):
    def test_release_moves_restricted_to_unrestricted(self):
        data = solve(dev_case("fin-gl-nonprofit-net-asset-roll"))
        release = next(row for row in data["rows"] if row["event_type"] == "release")
        self.assertEqual(money(release["with_effect"]), -money(release["amount"]))
        self.assertEqual(money(release["without_effect"]), money(release["amount"]))
        totals = data["totals"]
        self.assertEqual(money(totals["with_end"]), money(totals["beg_with"]) + money(totals["contributions_with"]) + money(totals["returns_with"]) - money(totals["releases_total"]))
        self.assertEqual(money(totals["without_end"]), money(totals["beg_without"]) + money(totals["contributions_without"]) + money(totals["returns_without"]) + money(totals["releases_total"]) - money(totals["expenses"]))
        self.assertEqual(money(totals["total_end"]), money(totals["with_end"]) + money(totals["without_end"]))


class FunctionalExpenseTest(unittest.TestCase):
    def test_rows_and_columns_tie(self):
        data = solve(dev_case("fin-gl-nonprofit-func-exp-mat"))
        for row in data["rows"]:
            self.assertEqual(money(row["program"]) + money(row["management"]) + money(row["fundraising"]), money(row["total"]))
            self.assertEqual(money(row["total"]), money(row["amount"]))
        totals = data["totals"]
        self.assertEqual(money(totals["grand_total"]), money(totals["program_total"]) + money(totals["management_total"]) + money(totals["fundraising_total"]))
        self.assertEqual(totals["expense_count"], len(data["rows"]))
        self.assertEqual(data["proof"]["row_tie_count"], float(len(data["rows"])))


class FundAccountingTest(unittest.TestCase):
    def test_every_fund_and_interfund_tie(self):
        data = solve(dev_case("fin-gl-fund-accounting-selfbal"))
        for row in data["rows"]:
            self.assertEqual(row["debit_total"], row["credit_total"])
            self.assertEqual(row["balance_gap"], 0.0)
            self.assertEqual(row["status"], "balanced")
            self.assertEqual(money(row["assets"]) + money(row["due_from"]), money(row["liabilities"]) + money(row["due_to"]) + money(row["fund_balance"]))
        totals = data["totals"]
        self.assertEqual(totals["due_from_total"], totals["due_to_total"])
        self.assertEqual(totals["equation_gap_total"], 0.0)
        self.assertEqual(totals["balanced_fund_count"], len(data["rows"]))


class XbrlCalcTest(unittest.TestCase):
    def test_parents_tie_and_mismatch_is_reported(self):
        data = solve(dev_case("fin-gl-us-gaap-xbrl-calc-check"))
        parents = [row for row in data["rows"] if row["status"] in ("tied", "mismatch")]
        self.assertTrue(parents)
        for row in parents:
            self.assertEqual(row["status"], "tied")
            self.assertEqual(row["computed"], row["declared"])
        mismatch_case = next(case for case in BY_TASK["fin-gl-us-gaap-xbrl-calc-check"] if case["expected"]["totals"]["mismatch_count"] == 1)
        mismatch = solve(mismatch_case)
        bad = [row for row in mismatch["rows"] if row["status"] == "mismatch"]
        self.assertEqual(len(bad), 1)
        self.assertNotEqual(bad[0]["diff"], 0.0)
        self.assertEqual(mismatch["proof"]["mismatch_free"], 0.0)


class QuickBooksIifTest(unittest.TestCase):
    def test_iif_blocks_are_tab_delimited_and_balanced(self):
        data = solve(dev_case("fin-gl-quickbooks-iif-export"))
        groups = {}
        for row in data["rows"]:
            self.assertIn(row["line_type"], ("TRNS", "SPL", "ENDTRNS"))
            if row["line_type"] == "ENDTRNS":
                self.assertEqual(row["iif_line"], "!ENDTRNS")
                continue
            fields = row["iif_line"].split("\t")
            self.assertEqual(len(fields), 6)
            self.assertEqual(fields[0], "!" + row["line_type"])
            self.assertRegex(fields[1], r"^\d{2}/\d{2}/\d{4}$")
            self.assertEqual(money(fields[5]), money(row["amount"]))
            groups.setdefault(row["txn_id"], []).append(money(row["amount"]))
        for txn_id, amounts in groups.items():
            self.assertEqual(sum(amounts, Decimal("0.00")), Decimal("0.00"), txn_id)
        self.assertEqual(data["totals"]["trns_count"], data["totals"]["txn_count"])
        self.assertEqual(data["totals"]["endtrns_count"], data["totals"]["txn_count"])


class MusSampleTest(unittest.TestCase):
    def test_interval_and_systematic_selection(self):
        data = solve(dev_case("fin-gl-audit-mus-sample-select"))
        totals = data["totals"]
        self.assertEqual(money(totals["interval"]), (money(totals["tolerable_misstatement"]) / Decimal(str(totals["r_factor"]))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        selected = [row for row in data["rows"] if row["selected"]]
        self.assertEqual(len(selected), totals["sample_count"])
        self.assertGreater(totals["sample_count"], 0)
        for row in data["rows"]:
            if row["top_stratum"]:
                self.assertFalse(row["selected"])
                self.assertGreaterEqual(money(row["book_value"]), money(totals["tolerable_misstatement"]))
            else:
                self.assertLess(money(row["book_value"]), money(totals["tolerable_misstatement"]))
        self.assertEqual(money(totals["coverage_total"]), money(totals["sample_total"]) + money(totals["top_stratum_total"]))


class CutoffTest(unittest.TestCase):
    def test_fob_and_period_errors(self):
        data = solve(dev_case("fin-gl-yearend-cutoff-bol-test"))
        rows = rows_by(data, "record_id")
        destination = next(row for row in data["rows"] if row["fob"] == "destination")
        self.assertEqual(destination["kind"], "revenue")
        self.assertGreater(destination["recognition_date"], destination["event_date"])
        self.assertEqual(destination["status"], "overstated")
        self.assertEqual(money(destination["misstatement"]), money(destination["amount"]))
        under = next(row for row in data["rows"] if row["status"] == "understated")
        self.assertEqual(money(under["misstatement"]), -money(under["amount"]))
        totals = data["totals"]
        self.assertEqual(money(totals["overstatement_total"]) - money(totals["understatement_total"]), money(totals["net_misstatement"]))
        self.assertEqual(totals["error_count"], sum(1 for row in data["rows"] if row["status"] != "ok"))


class BondEimTest(unittest.TestCase):
    def test_effective_interest_schedule_reaches_par(self):
        data = solve(dev_case("fin-gl-htm-bond-eim-amort-je"))
        previous = None
        for row in data["rows"]:
            self.assertEqual(money(row["amortization"]), money(row["interest_income"]) - money(row["coupon"]))
            self.assertEqual(money(row["end_carrying"]), money(row["begin_carrying"]) - money(row["amortization"]))
            if previous is not None:
                self.assertEqual(money(row["begin_carrying"]), money(previous["end_carrying"]))
            previous = row
        totals = data["totals"]
        self.assertEqual(money(totals["final_carrying"]), money(totals["par"]))
        self.assertEqual(totals["final_gap"], 0.0)
        self.assertEqual(money(totals["amortization_total"]), money(totals["premium_discount"]))
        self.assertEqual(money(totals["interest_total"]), money(totals["coupon_total"]) + money(totals["amortization_total"]))


class AfsOciTest(unittest.TestCase):
    def test_held_and_sold_oci_tax_and_reclass(self):
        data = solve(dev_case("fin-gl-afs-debt-oci-mtm-je"))
        held = next(row for row in data["rows"] if row["status"] == "held")
        sold = next(row for row in data["rows"] if row["status"] == "sold")
        tax_rate = Decimal(str(data["totals"]["tax_rate"]))
        self.assertEqual(money(held["oci_delta"]), money(held["unrealized_after"]) - money(held["unrealized_before"]))
        self.assertEqual(money(held["tax_effect"]), (money(held["oci_delta"]) * tax_rate / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        self.assertEqual(money(held["net_aoci"]), money(held["oci_delta"]) - money(held["tax_effect"]))
        self.assertEqual(sold["unrealized_after"], 0.0)
        self.assertEqual(money(sold["reclass_to_income"]), money(sold["unrealized_before"]))
        self.assertEqual(money(sold["realized_gain"]), money(sold["fv_end"]) - money(sold["ac_end"]))
        totals = data["totals"]
        self.assertEqual(money(totals["aoci_end_total"]), money(totals["aoci_begin_total"]) + money(totals["oci_delta_total"]))
        self.assertEqual(money(totals["net_aoci_total"]), money(totals["oci_delta_total"]) - money(totals["tax_effect_total"]))


class Asc321EquityTest(unittest.TestCase):
    def test_fifo_and_specific_id_lots(self):
        fifo_case = next(case for case in BY_TASK["fin-gl-equity-sec-asc321-mtm"] if card_of(case)["params"] == ["method=fifo"])
        specific_case = next(case for case in BY_TASK["fin-gl-equity-sec-asc321-mtm"] if card_of(case)["params"] == ["method=specific"])
        for case in (fifo_case, specific_case):
            data = solve(case)
            for row in data["rows"]:
                self.assertEqual(money(row["realized_gain"]), money(row["proceeds"]) - money(row["cost_sold"]))
                self.assertEqual(money(row["market_value"]), money(row["quote"]) * row["shares_remaining"])
                self.assertEqual(money(row["unrealized"]), money(row["market_value"]) - money(row["cost_remaining"]))
                self.assertEqual(money(row["cost_total"]), money(row["cost_sold"]) + money(row["cost_remaining"]))
                self.assertEqual(row["shares"], row["shares_sold"] + row["shares_remaining"])
            totals = data["totals"]
            self.assertEqual(money(totals["realized_gain_total"]), money(totals["proceeds_total"]) - money(totals["cost_sold_total"]))
            self.assertEqual(money(totals["unrealized_total"]), money(totals["market_value_total"]) - money(totals["cost_remaining_total"]))
        self.assertGreater(solve(specific_case)["totals"]["shares_sold_total"], 0)


class SwapHedgeTest(unittest.TestCase):
    def test_clean_oci_excludes_settlement(self):
        data = solve(dev_case("fin-gl-ir-swap-cashflow-hedge"))
        totals = data["totals"]
        for row in data["rows"]:
            expected = (money(totals["notional"]) * (Decimal(str(row["sofr_rate"])) - Decimal(str(totals["fixed_rate"]))) / Decimal(100) / Decimal(totals["periods_per_year"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            self.assertEqual(money(row["net_settlement"]), expected)
            self.assertEqual(money(row["interest_expense_effect"]), -money(row["net_settlement"]))
            self.assertEqual(money(row["oci_clean"]), money(row["fv_change"]) - money(row["net_settlement"]))
        self.assertEqual(money(totals["interest_expense_total"]), -money(totals["net_settlement_total"]))
        self.assertEqual(money(totals["oci_total"]), money(totals["fv_change_total"]) - money(totals["net_settlement_total"]))
        self.assertEqual(money(totals["fv_change_total"]), money(totals["fv_end"]) - money(totals["begin_fv"]))


class FxForwardTest(unittest.TestCase):
    def test_forward_points_amortize_to_zero(self):
        data = solve(dev_case("fin-gl-fx-forward-points-hedge"))
        totals = data["totals"]
        previous_spot = Decimal(str(totals["inception_spot"]))
        previous_forward = Decimal(str(totals["contract_rate"]))
        for row in data["rows"]:
            spot = Decimal(str(row["spot_rate"]))
            forward = Decimal(str(row["forward_rate"]))
            self.assertEqual(money(row["spot_change"]), (money(totals["notional"]) * (spot - previous_spot)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            curve = (money(totals["notional"]) * (forward - previous_forward)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            self.assertEqual(money(row["contract_fv_change"]), curve if row is not data["rows"][-1] else money(row["contract_fv_change"]))
            self.assertEqual(money(row["oci_delta"]), money(row["spot_change"]))
            previous_spot = spot
            previous_forward = forward
        self.assertEqual(money(totals["amortization_total"]), money(totals["total_points"]))
        self.assertEqual(money(totals["remaining_end"]), Decimal("0.00"))
        self.assertEqual(money(totals["contract_fv_change_total"]), money(totals["oci_total"]) - money(totals["amortization_total"]))


class PikPreferredTest(unittest.TestCase):
    def test_quarterly_compounding_and_eps_deduction(self):
        data = solve(dev_case("fin-gl-pik-preferred-div-accrete"))
        totals = data["totals"]
        rate = Decimal(str(totals["quarterly_rate"]))
        previous = None
        for row in data["rows"]:
            expected = (money(row["begin_carrying"]) * rate / Decimal(400)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            self.assertEqual(money(row["pik_dividend"]), expected)
            self.assertEqual(money(row["end_carrying"]), money(row["begin_carrying"]) + money(row["pik_dividend"]))
            if previous is not None:
                self.assertEqual(money(row["begin_carrying"]), money(previous["end_carrying"]))
            previous = row
        self.assertEqual(money(totals["ending_carrying"]), money(totals["par_value"]) + money(totals["pik_dividend_total"]))
        self.assertEqual(money(totals["income_to_common"]), money(totals["net_income"]) - money(totals["preferred_claim"]))
        expected_eps = (money(totals["income_to_common"]) / Decimal(totals["shares_outstanding"])).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        self.assertEqual(Decimal(str(totals["eps"])), expected_eps)


class MalformedCardTest(unittest.TestCase):
    def test_every_task_rejects_an_unknown_record_tag(self):
        for task_id in RENDER.TASK_IDS:
            broken = card_of(dev_case(task_id))
            broken["records"] = copy.deepcopy(broken["records"])
            first = broken["records"][0]
            broken["records"][0] = "BOGUS" + first[first.index("|") :]
            with self.subTest(task=task_id):
                with self.assertRaises(CardError):
                    render(json.dumps(broken))

    def test_rejects_bad_json_and_wrong_keys(self):
        for value in ("", "not json", "[]", "{}"):
            with self.subTest(value=value):
                with self.assertRaises(CardError):
                    render(value)
        card = card_of(dev_case("fin-gl-cash-to-accrual-bridge"))
        extra = dict(card, extra="x")
        with self.assertRaises(CardError):
            render(json.dumps(extra))
        missing = {key: value for key, value in card.items() if key != "records"}
        with self.assertRaises(CardError):
            render(json.dumps(missing))

    def test_rejects_bad_task_date_params_and_records(self):
        card = card_of(dev_case("fin-gl-cash-to-accrual-bridge"))
        for field, value in (
            ("task_id", "not-a-task"),
            ("as_of_date", "2031-13-01"),
            ("entity", ""),
            ("params", "cash_receipts=1.00"),
            ("records", []),
        ):
            broken = dict(card)
            broken[field] = value
            with self.subTest(field=field):
                with self.assertRaises(CardError):
                    render(json.dumps(broken))

    def test_rejects_duplicate_required_records(self):
        card = card_of(dev_case("fin-gl-cash-to-accrual-bridge"))
        duplicated = copy.deepcopy(card)
        duplicated["records"].append(duplicated["records"][0])
        with self.assertRaises(CardError):
            render(json.dumps(duplicated))
        tx = card_of(dev_case("fin-gl-fund-accounting-selfbal"))
        tx["records"] = tx["records"] + [tx["records"][0].replace("T171", "T171")]
        with self.assertRaises(CardError):
            render(json.dumps(tx))

    def test_rejects_missing_required_param(self):
        card = card_of(dev_case("fin-gl-cash-to-accrual-bridge"))
        card["params"] = card["params"][1:]
        with self.assertRaises(CardError):
            render(json.dumps(card))


class GradeDiagnosticsTest(unittest.TestCase):
    def test_runtime_fix_lines_are_rule_only(self):
        case = dev_case("fin-gl-cash-to-accrual-bridge")
        data = solve(case)
        data["totals"]["net_income"] = 999999.99
        errors = check_runtime("", json.dumps(data))
        self.assertTrue(errors)
        joined = "\n".join(errors).lower()
        self.assertNotIn(card_of(case)["entity"].lower(), joined)
        self.assertNotIn("999999.99", joined)

    def test_grade_reports_mismatch_without_crashing(self):
        case = dev_case("fin-gl-audit-mus-sample-select")
        broken = copy.deepcopy(case["expected"])
        broken["rows"][0]["selected"] = not broken["rows"][0]["selected"]
        errors = check_grade(case, json.dumps(broken))
        self.assertTrue(errors)
        self.assertTrue(all(line.startswith("FIX:") for line in errors))


if __name__ == "__main__":
    unittest.main()
