import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "fin-ap-factoring-noa-routing"
    / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location("fin_ap_factoring_" + name, SCRIPTS / (name + ".py"))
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


def card(task_id, as_of, entity, params, records):
    return {"task_id": task_id, "as_of_date": as_of, "entity": entity, "params": params, "records": records}


def rows_by_id(data, field):
    return {row[field]: row for row in data["rows"]}


class EvalCorpusTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                data = solve(case)
                self.assertEqual(data, case["expected"])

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
            broken["totals"][first] = (value if isinstance(value, str) else value + 1)
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_grade(case, json.dumps(broken)), [])

    def test_eval_corpus_is_disjoint(self):
        self.assertEqual(len(ALL), 40)
        self.assertEqual(len({case["id"] for case in ALL}), 40)
        self.assertEqual(len({case["input"] for case in ALL}), 40)
        self.assertEqual(len({json.loads(case["input"])["entity"] for case in ALL}), 40)
        self.assertEqual(len({json.loads(case["input"])["as_of_date"] for case in ALL}), 40)
        self.assertEqual(len(DEV), 10)
        self.assertEqual(len(HELDOUT), 30)
        self.assertEqual(len({case["task_id"] for case in DEV}), 10)
        self.assertEqual(len({case["task_id"] for case in HELDOUT}), 10)


class RuntimeTest(unittest.TestCase):
    def test_runtime_rejects_empty_and_malformed(self):
        for value in ("", "P90_BOGUS_SENTINEL", "[]", "null", "{}"):
            with self.subTest(value=value):
                self.assertNotEqual(check_runtime("", value), [])

    def test_runtime_rejects_wrong_shape(self):
        case = DEV[0]
        data = solve(case)
        for broken in (
            {key: value for key, value in data.items() if key != "proof"},
            {key: value for key, value in data.items() if key != "rows"},
            dict(data, task_id="not-a-task"),
            dict(data, rows=[]),
            dict(data, proof={}),
        ):
            with self.subTest(keys=sorted(broken)):
                self.assertNotEqual(check_runtime("", json.dumps(broken)), [])

    def test_runtime_rejects_broken_tieout(self):
        case = dev_case("fin-ap-factoring-noa-routing")
        data = solve(case)
        data["totals"]["invoice_total"] = data["totals"]["invoice_total"] + 1
        self.assertNotEqual(check_runtime("", json.dumps(data)), [])

    def test_runtime_rejects_wrong_types_without_crashing(self):
        for task_id, cases in BY_TASK.items():
            base = copy.deepcopy(cases[0]["expected"])
            for field in base["rows"][0]:
                broken = copy.deepcopy(base)
                broken["rows"][0][field] = ["wrong-type"]
                with self.subTest(task=task_id, field=field):
                    errors = check_runtime("", json.dumps(broken))
                    self.assertIsInstance(errors, list)
                    self.assertNotEqual(errors, [])

    def test_runtime_accepts_every_task_output(self):
        for task_id, cases in BY_TASK.items():
            with self.subTest(task=task_id):
                self.assertEqual(check_runtime("", json.dumps(cases[0]["expected"])), [])


class MalformedCardTest(unittest.TestCase):
    def base(self):
        return card(
            "fin-ap-factoring-noa-routing",
            "2027-01-15",
            "Cedar Ridge Foods",
            ["currency=USD"],
            ["INV|INV-1|Vendor|10.00|2027-02-01|ACCT-1"],
        )

    def test_render_rejects_empty_and_non_json(self):
        for value in ("", "not json", "[]", "null"):
            with self.subTest(value=value):
                with self.assertRaises(CardError):
                    render(value)

    def test_render_rejects_bad_card_shape(self):
        bad_cards = []
        missing = self.base()
        del missing["entity"]
        bad_cards.append(missing)
        extra = self.base()
        extra["note"] = "x"
        bad_cards.append(extra)
        bad_cards.append(dict(self.base(), task_id="fin-ap-unknown"))
        bad_cards.append(dict(self.base(), as_of_date="2027-13-01"))
        bad_cards.append(dict(self.base(), params="currency=USD"))
        bad_cards.append(dict(self.base(), records=[]))
        bad_cards.append(dict(self.base(), records=[1]))
        for bad in bad_cards:
            with self.subTest(bad=bad):
                with self.assertRaises(CardError):
                    render(json.dumps(bad))

    def test_each_solver_rejects_a_bad_record(self):
        bad_cards = {
            "fin-ap-factoring-noa-routing": card("fin-ap-factoring-noa-routing", "2027-01-15", "E", [], ["INV|only-two|fields"]),
            "fin-ap-interco-ap-mirror-diff": card("fin-ap-interco-ap-mirror-diff", "2027-01-15", "E", ["fx.EUR=1.1"], ["AP|IC-1|-5.00|1|2027-01-01"]),
            "fin-ap-recurring-saas-escalate": card("fin-ap-recurring-saas-escalate", "2027-01-15", "E", [], ["SUB|C-1|V|10.00|5|11.00"]),
            "fin-ap-wire-bank-change-hold": card("fin-ap-wire-bank-change-hold", "2027-01-15", "E", [], ["PAY|P-1|V|10.00|CARD"]),
            "fin-ap-aging-buckets-dpo-calc": card("fin-ap-aging-buckets-dpo-calc", "2027-01-15", "E", ["annual_cogs=0"], ["BILL|B-1|V|10.00|2027-01-01"]),
            "fin-ap-unclaimed-escheat-state": card("fin-ap-unclaimed-escheat-state", "2027-01-15", "E", [], ["ITEM|I-1|P|CA|10.00|2020-01-01|check"]),
            "fin-ap-rma-restocking-fee-tie": card("fin-ap-rma-restocking-fee-tie", "2027-01-15", "E", [], ["RMA|R-1|V|10.00|150|0|10.00"]),
            "fin-ap-ltl-fuel-surcharge-audit": card("fin-ap-ltl-fuel-surcharge-audit", "2027-01-15", "E", [], ["SHIP|S-1|C|10.00|1.00|2027-01-01"]),
            "fin-ap-royalty-min-guarantee": card("fin-ap-royalty-min-guarantee", "2027-01-15", "E", [], ["SALES|D-1|10|1.00"]),
            "fin-ap-coop-mdf-claim-verify": card("fin-ap-coop-mdf-claim-verify", "2027-01-15", "E", ["eligible_types=display"], ["POOL|P-1|10.00|0.00", "CLAIM|C-1|P-1|display|1.00"]),
        }
        for task_id, bad in bad_cards.items():
            with self.subTest(task=task_id):
                with self.assertRaises(CardError):
                    render(json.dumps(bad))


class FactoringTest(unittest.TestCase):
    def test_factoring_routes_and_flags(self):
        data = solve(dev_case("fin-ap-factoring-noa-routing"))
        rows = rows_by_id(data, "invoice_id")
        self.assertEqual(rows["INV-8101"]["route"], "factor")
        self.assertEqual(rows["INV-8101"]["payee_account"], "FACTOR-ATLAS-01")
        self.assertEqual(rows["INV-8101"]["status"], "active_assignment")
        self.assertEqual(rows["INV-8102"]["status"], "expired_assignment")
        self.assertEqual(rows["INV-8102"]["payee_account"], "VENDOR-NORTHMILL-ACH")
        self.assertEqual(rows["INV-8103"]["status"], "no_assignment")
        self.assertEqual(rows["INV-8104"]["status"], "conflicting_assignment")
        self.assertEqual(data["totals"]["factor_total"], 4200.0)
        self.assertEqual(data["totals"]["conflict_vendor_count"], 1)

    def test_expiration_on_as_of_is_active(self):
        held = next(case for case in BY_TASK["fin-ap-factoring-noa-routing"] if json.loads(case["input"])["as_of_date"] == "2028-03-15")
        rows = rows_by_id(solve(held), "invoice_id")
        self.assertEqual(rows["INV-8205"]["route"], "factor")
        self.assertEqual(rows["INV-8206"]["status"], "no_assignment")


class IntercoTest(unittest.TestCase):
    def test_interco_categories_and_diff(self):
        data = solve(dev_case("fin-ap-interco-ap-mirror-diff"))
        rows = rows_by_id(data, "invoice_id")
        self.assertEqual(rows["IC-9001"]["category"], "amount_diff")
        self.assertEqual(rows["IC-9001"]["diff"], 45.0)
        self.assertEqual(rows["IC-9002"]["category"], "fx_timing")
        self.assertEqual(rows["IC-9002"]["diff"], 30.0)
        self.assertEqual(rows["IC-9003"]["category"], "unrecorded_in_ap")
        self.assertEqual(rows["IC-9004"]["category"], "unrecorded_in_ar")
        self.assertEqual(rows["IC-9005"]["category"], "quantity_dispute")
        self.assertEqual(rows["IC-9006"]["category"], "matched")
        self.assertEqual(data["totals"]["net_diff"], data["totals"]["ap_total"] - data["totals"]["ar_usd_total"])


class SaasTest(unittest.TestCase):
    def test_cpi_cap_applies_the_lower_uplift(self):
        data = solve(dev_case("fin-ap-recurring-saas-escalate"))
        rows = rows_by_id(data, "contract_id")
        self.assertEqual(rows["CT-3001"]["applied_pct"], 4.2)
        self.assertEqual(rows["CT-3001"]["status"], "within_cap")
        self.assertEqual(rows["CT-3002"]["applied_pct"], 2.5)
        self.assertEqual(rows["CT-3002"]["overcharge"], 100.0)
        self.assertEqual(rows["CT-3002"]["status"], "unauthorized_hike")
        self.assertEqual(rows["CT-3003"]["status"], "within_cap")
        self.assertEqual(data["totals"]["overcharge_total"], 100.0)


class WireTest(unittest.TestCase):
    def test_recent_change_holds_only_without_dual_verification(self):
        data = solve(dev_case("fin-ap-wire-bank-change-hold"))
        rows = rows_by_id(data, "payment_id")
        self.assertTrue(rows["PAY-4001"]["hold"])
        self.assertEqual(rows["PAY-4001"]["status"], "unverified_change_hold")
        self.assertFalse(rows["PAY-4002"]["hold"])
        self.assertEqual(rows["PAY-4002"]["status"], "verified_change_release")
        self.assertEqual(rows["PAY-4003"]["status"], "no_recent_change")
        self.assertEqual(rows["PAY-4004"]["status"], "no_recent_change")
        self.assertEqual(data["totals"]["held_amount"] + data["totals"]["released_amount"], data["totals"]["total_amount"])

    def test_thirty_day_boundary(self):
        held = next(case for case in BY_TASK["fin-ap-wire-bank-change-hold"] if json.loads(case["input"])["as_of_date"] == "2028-12-31")
        rows = rows_by_id(solve(held), "payment_id")
        self.assertEqual(rows["PAY-4101"]["days_since_change"], 30)
        self.assertTrue(rows["PAY-4101"]["hold"])
        self.assertEqual(rows["PAY-4102"]["days_since_change"], 31)
        self.assertFalse(rows["PAY-4102"]["hold"])


class AgingTest(unittest.TestCase):
    def test_buckets_and_dpo(self):
        data = solve(dev_case("fin-ap-aging-buckets-dpo-calc"))
        rows = rows_by_id(data, "bill_id")
        self.assertEqual(rows["B-5001"]["bucket"], "Current")
        self.assertEqual(rows["B-5003"]["bucket"], "1-30")
        self.assertEqual(rows["B-5004"]["bucket"], "31-60")
        self.assertEqual(rows["B-5005"]["bucket"], "61-90")
        self.assertEqual(rows["B-5007"]["bucket"], "90+")
        self.assertEqual(data["totals"]["total_ap"], 28000.0)
        self.assertEqual(data["totals"]["dpo_days"], 4.26)

    def test_bucket_boundaries(self):
        held = next(case for case in BY_TASK["fin-ap-aging-buckets-dpo-calc"] if json.loads(case["input"])["as_of_date"] == "2029-04-30")
        rows = rows_by_id(solve(held), "bill_id")
        self.assertEqual(rows["B-5103"]["days_past_due"], 1)
        self.assertEqual(rows["B-5103"]["bucket"], "1-30")
        self.assertEqual(rows["B-5104"]["days_past_due"], 60)
        self.assertEqual(rows["B-5104"]["bucket"], "31-60")
        self.assertEqual(rows["B-5105"]["days_past_due"], 90)
        self.assertEqual(rows["B-5105"]["bucket"], "61-90")
        self.assertEqual(rows["B-5106"]["days_past_due"], 91)
        self.assertEqual(rows["B-5106"]["bucket"], "90+")


class EscheatTest(unittest.TestCase):
    def test_dormancy_statuses(self):
        data = solve(dev_case("fin-ap-unclaimed-escheat-state"))
        rows = rows_by_id(data, "item_id")
        self.assertEqual(rows["E-6001"]["status"], "state_remittance")
        self.assertEqual(rows["E-6002"]["status"], "due_diligence")
        self.assertEqual(rows["E-6003"]["status"], "active")
        self.assertEqual(rows["E-6004"]["status"], "due_diligence")

    def test_leap_day_rolls_to_february_28(self):
        held = next(case for case in BY_TASK["fin-ap-unclaimed-escheat-state"] if json.loads(case["input"])["as_of_date"] == "2029-08-31")
        rows = rows_by_id(solve(held), "item_id")
        self.assertEqual(rows["E-6107"]["remittance_due"], "2027-02-28")
        self.assertEqual(rows["E-6107"]["status"], "state_remittance")


class RmaTest(unittest.TestCase):
    def test_net_recovery_and_credit_variance(self):
        data = solve(dev_case("fin-ap-rma-restocking-fee-tie"))
        rows = rows_by_id(data, "rma_id")
        self.assertEqual(rows["R-7001"]["status"], "exact")
        self.assertEqual(rows["R-7001"]["net_recovery"], 800.0)
        self.assertEqual(rows["R-7002"]["status"], "short_credit")
        self.assertEqual(rows["R-7002"]["variance"], -70.0)
        self.assertEqual(rows["R-7003"]["status"], "over_credit")
        self.assertEqual(data["totals"]["shortfall_total"], 70.0)

    def test_negative_net_recovery_is_allowed(self):
        held = next(case for case in BY_TASK["fin-ap-rma-restocking-fee-tie"] if json.loads(case["input"])["as_of_date"] == "2029-09-30")
        rows = rows_by_id(solve(held), "rma_id")
        self.assertEqual(rows["R-7101"]["net_recovery"], -50.0)
        self.assertEqual(rows["R-7101"]["status"], "over_credit")


class FscTest(unittest.TestCase):
    def test_tier_lookup_and_overage(self):
        data = solve(dev_case("fin-ap-ltl-fuel-surcharge-audit"))
        rows = rows_by_id(data, "shipment_id")
        self.assertEqual(rows["S-8001"]["bracket_pct"], 12.0)
        self.assertEqual(rows["S-8001"]["status"], "overbilled")
        self.assertEqual(rows["S-8001"]["overage"], 20.0)
        self.assertEqual(rows["S-8002"]["status"], "within_contract")
        self.assertEqual(rows["S-8003"]["status"], "missing_index")
        self.assertEqual(rows["S-8004"]["status"], "missing_bracket")

    def test_bracket_upper_bound_is_inclusive(self):
        held = next(case for case in BY_TASK["fin-ap-ltl-fuel-surcharge-audit"] if json.loads(case["input"])["as_of_date"] == "2029-12-31")
        rows = rows_by_id(solve(held), "shipment_id")
        self.assertEqual(rows["S-8104"]["diesel_price"], 2.5)
        self.assertEqual(rows["S-8104"]["bracket_pct"], 10.0)
        self.assertEqual(rows["S-8105"]["diesel_price"], 2.0)
        self.assertEqual(rows["S-8105"]["bracket_pct"], 5.0)


class RoyaltyTest(unittest.TestCase):
    def test_recoupment_and_incremental_payable(self):
        data = solve(dev_case("fin-ap-royalty-min-guarantee"))
        rows = rows_by_id(data, "deal_id")
        self.assertEqual(rows["D-9001"]["status"], "recouping")
        self.assertEqual(rows["D-9001"]["applied_to_recoup"], 10000.0)
        self.assertEqual(rows["D-9001"]["incremental_payable"], 0.0)
        self.assertEqual(rows["D-9002"]["status"], "payable")
        self.assertEqual(rows["D-9002"]["incremental_payable"], 6000.0)
        self.assertEqual(rows["D-9003"]["status"], "fully_recouped")
        self.assertEqual(data["totals"]["earned_total"], data["totals"]["applied_total"] + data["totals"]["payable_total"])


class MdfTest(unittest.TestCase):
    def test_pool_ceiling_and_eligibility(self):
        data = solve(dev_case("fin-ap-coop-mdf-claim-verify"))
        rows = rows_by_id(data, "claim_id")
        self.assertEqual(rows["C-1101"]["status"], "approved")
        self.assertEqual(rows["C-1101"]["approved_amount"], 2000.0)
        self.assertEqual(rows["C-1102"]["status"], "pool_capped")
        self.assertEqual(rows["C-1102"]["approved_amount"], 500.0)
        self.assertEqual(rows["C-1102"]["shortfall"], 1000.0)
        self.assertEqual(rows["C-1103"]["status"], "ineligible_type")
        self.assertEqual(data["totals"]["approved_total"], 2500.0)
        self.assertEqual(data["totals"]["ending_pool_total"], 10000.0)

    def test_pool_exhaustion(self):
        held = next(case for case in BY_TASK["fin-ap-coop-mdf-claim-verify"] if json.loads(case["input"])["as_of_date"] == "2030-06-30")
        rows = rows_by_id(solve(held), "claim_id")
        self.assertEqual(rows["C-1201"]["approved_amount"], 10000.0)
        self.assertEqual(rows["C-1202"]["approved_amount"], 0.0)
        self.assertEqual(rows["C-1202"]["status"], "pool_capped")


class GradeDiagnosticsTest(unittest.TestCase):
    def test_runtime_fix_lines_are_rule_only(self):
        case = dev_case("fin-ap-factoring-noa-routing")
        data = solve(case)
        data["totals"]["invoice_total"] = 999999.99
        errors = check_runtime("", json.dumps(data))
        self.assertTrue(errors)
        joined = "\n".join(errors).lower()
        for answer in ("cedar ridge foods", "lantern packaging", "4200"):
            self.assertNotIn(answer, joined)

    def test_grade_reports_mismatch_without_crashing(self):
        case = dev_case("fin-ap-coop-mdf-claim-verify")
        broken = copy.deepcopy(case["expected"])
        broken["rows"][0]["approved_amount"] = 0.0
        errors = check_grade(case, json.dumps(broken))
        self.assertTrue(errors)
        self.assertTrue(all(line.startswith("FIX:") for line in errors))


if __name__ == "__main__":
    unittest.main()
