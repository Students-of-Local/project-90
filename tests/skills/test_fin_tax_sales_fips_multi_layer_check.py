"""Unit tests for the fin-tax-sales-fips-multi-layer renderer and checker.

Proves all fifteen task solvers round-trip the fifteen dev and forty-five held-out
cases through the deterministic Decimal engine, that every tax rule holds at its
boundaries, that runtime tie-outs catch corrupted results, that grade rejects peer
answers, and that malformed cards and outputs fail with rule-only FIX lines.
"""

import copy
import importlib.util
import json
import re
import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.dont_write_bytecode = True

SKILL = Path(__file__).resolve().parents[2] / "skills" / "fin-tax-sales-fips-multi-layer"
SCRIPTS = SKILL / "scripts"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("fin_tax_sales_fips_render", SCRIPTS / "render.py")
CHECK = _load("fin_tax_sales_fips_check", SCRIPTS / "check.py")

render = RENDER.render
CardError = RENDER.CardError
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade

TASKS = [
    "fin-tax-sales-fips-multi-layer",
    "fin-tax-sales-origin-vs-dest",
    "fin-tax-sales-saas-digital-mat",
    "fin-tax-resale-cert-expiry-audit",
    "fin-tax-marketplace-facil-ded",
    "fin-tax-sales-tax-holiday-audit",
    "fin-tax-apparel-cap-ny-pa-nj-ma",
    "fin-tax-shipping-mixed-order",
    "fin-tax-vendor-timely-discount",
    "fin-tax-sales-gl-vs-return-tie",
    "fin-tax-use-tax-shortfall-audit",
    "fin-tax-uk-mtd-9box-vat-return",
    "fin-tax-eu-reverse-charge-b2b",
    "fin-tax-eu-oss-ioss-27country",
    "fin-tax-eu-intrastat-cn8-roll",
]
CUE = [
    ("stacked state county city district", TASKS[0]),
    ("warehouse origin", TASKS[1]),
    ("saas, digital download", TASKS[2]),
    ("resale certificate register", TASKS[3]),
    ("marketplace facilitator", TASKS[4]),
    ("tax holiday window", TASKS[5]),
    ("apparel and footwear thresholds", TASKS[6]),
    ("mixed taxable and exempt cart", TASKS[7]),
    ("prompt filing vendor discount", TASKS[8]),
    ("gl sales tax payable", TASKS[9]),
    ("vendor billed tax below", TASKS[10]),
    ("hmrc nine boxes", TASKS[11]),
    ("reverse charge input offset", TASKS[12]),
    ("eu oss ioss", TASKS[13]),
    ("intrastat cn8", TASKS[14]),
]
DEC_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _rows(DEV)
HELDOUT_CASES = _rows(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _task_from_brief(text):
    first = text.splitlines()[0].lower()
    for cue, task_id in CUE:
        if cue in first:
            return task_id
    raise AssertionError("no task cue")


def _card_from_brief(text):
    as_of = entity = None
    params, records, mode = [], [], None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("as_of:"):
            as_of = line.split(":", 1)[1].strip()
        elif line.startswith("entity:"):
            entity = line.split(":", 1)[1].strip()
        elif line == "params:":
            mode = "params"
        elif line == "records:":
            mode = "records"
        elif line and mode == "params":
            params.append(line)
        elif line and mode == "records":
            records.append(line)
    return {
        "task_id": _task_from_brief(text),
        "as_of_date": as_of,
        "entity": entity,
        "params": params,
        "records": records,
    }


def _card(task_id, params, records, as_of="2025-06-30", entity="Boundary Taxpayer"):
    return json.dumps(
        {
            "task_id": task_id,
            "as_of_date": as_of,
            "entity": entity,
            "params": params,
            "records": records,
        }
    )


def _render(task_id, params, records, as_of="2025-06-30", entity="Boundary Taxpayer"):
    return json.loads(render(_card(task_id, params, records, as_of, entity)))


def _case(task_id, offset=0):
    pool = [case for case in ALL_CASES if case["task_id"] == task_id]
    return pool[offset]


def _tamper(out, keys, value):
    clone = copy.deepcopy(out)
    node = clone
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = value
    return clone


class RoundTripTests(unittest.TestCase):
    def test_all_cases_round_trip(self):
        self.assertEqual(len(DEV_CASES), 15)
        self.assertEqual(len(HELDOUT_CASES), 45)
        per_task = {task: 0 for task in TASKS}
        for case in ALL_CASES:
            card = _card_from_brief(case["input"])
            self.assertEqual(card["task_id"], case["task_id"], case["id"])
            rendered = render(json.dumps(card))
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])
            self.assertEqual(check_runtime(case["input"], rendered), [], case["id"])
            self.assertEqual(check_grade(case, rendered), [], case["id"])
            self.assertTrue(all(value is True for value in case["expected"]["proof"].values()), case["id"])
            per_task[case["task_id"]] += 1
        self.assertEqual(set(per_task.values()), {4})

    def test_splits_are_disjoint_and_cases_are_unique(self):
        self.assertEqual(len({case["id"] for case in ALL_CASES}), 60)
        self.assertEqual(len({case["input"] for case in ALL_CASES}), 60)
        self.assertEqual(len({case["expected"]["entity"] for case in ALL_CASES}), 60)
        self.assertEqual(len({case["expected"]["as_of_date"] for case in ALL_CASES}), 60)
        self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}), 60)
        owners = {}
        date_owners = {}
        for case in ALL_CASES:
            for line in case["input"].splitlines():
                for date_text in DATE_RE.findall(line):
                    self.assertNotIn(date_text, date_owners, case["id"])
                    date_owners[date_text] = case["id"]
                for chunk in line.split("|"):
                    if "=" not in chunk:
                        continue
                    value = chunk.split("=", 1)[1].strip()
                    if DEC_RE.fullmatch(value) is None:
                        continue
                    number = Decimal(value)
                    if number == 0:
                        continue
                    key = str(number.normalize())
                    self.assertNotIn(key, owners, case["id"])
                    owners[key] = case["id"]

    def test_honesty_probes_are_distinct_and_disjoint(self):
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        probes = manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        rendered = [render(json.dumps(probe)) for probe in probes]
        self.assertNotEqual(rendered[0], rendered[1])
        eval_text = "\n".join(case["input"] for case in ALL_CASES)
        for probe in probes:
            self.assertNotIn(probe["entity"], eval_text)
            self.assertNotIn(probe["as_of_date"], eval_text)
        self.assertEqual(check_runtime("", rendered[0]), [])
        self.assertEqual(check_runtime("", rendered[1]), [])


class CueTests(unittest.TestCase):
    def test_every_prompt_selects_its_task(self):
        for case in ALL_CASES:
            self.assertEqual(_task_from_brief(case["input"]), case["task_id"], case["id"])

    def test_all_fifteen_cues_are_covered(self):
        self.assertEqual({task for _, task in CUE}, set(TASKS))


class ParserTests(unittest.TestCase):
    def test_pipe_record_in_params_is_routed_and_deduplicated(self):
        record = "kind=line|line_no=777|amount=10.00|taxable=yes"
        params = ["policy=per_invoice", "state_rate_pct=1", "county_rate_pct=1", "city_rate_pct=1", "district_rate_pct=1", record]
        records = [record]
        values, parsed = RENDER._split_card_lists(params, records)
        self.assertEqual(values["policy"], "per_invoice")
        self.assertNotIn("kind", values)
        self.assertEqual(parsed, [{"kind": "line", "line_no": "777", "amount": "10.00", "taxable": "yes"}])
        out = _render(TASKS[0], params, records)
        self.assertEqual(len(out["rows"]), 1)
        self.assertEqual(out["basis"]["policy"], "per_invoice")

    def test_colon_fields_in_records_are_accepted(self):
        out = _render(
            "fin-tax-sales-gl-vs-return-tie",
            ["opening_balance=0"],
            ["kind: collected|entry_no: G1|amount: 10.00"],
        )
        self.assertEqual(
            out["rows"],
            [{"kind": "collected", "entry_no": "G1", "amount": "10.00", "signed_effect": "10.00"}],
        )
        self.assertEqual(out["totals"]["ending_balance"], "10.00")

    def test_pipe_record_with_colon_fields_is_routed_from_params(self):
        record = "kind: collected|entry_no: G1|amount: 10.00"
        values, parsed = RENDER._split_card_lists(["opening_balance=0", record], [record])
        self.assertEqual(values, {"opening_balance": "0"})
        self.assertEqual(parsed, [{"kind": "collected", "entry_no": "G1", "amount": "10.00"}])

    def test_use_tax_kind_synonyms_are_normalized(self):
        for kind in ("bill", "ap_invoice", "Vendor Bill", "purchase-invoice"):
            out = _render(
                "fin-tax-use-tax-shortfall-audit",
                ["dest_rate_pct=6"],
                [f"kind={kind}|invoice_no=U1|amount=100.00|billed_rate_pct=5|taxable=yes"],
            )
            self.assertEqual(out["rows"][0]["shortfall"], "1.00", kind)

    def test_rejects_empty_reply(self):
        with self.assertRaises(CardError) as ctx:
            render("")
        self.assertIn("FIX:", str(ctx.exception))

    def test_rejects_empty_object(self):
        with self.assertRaises(CardError):
            render("{}")

    def test_rejects_fences(self):
        card = _card(TASKS[0], ["policy=per_line", "state_rate_pct=1", "county_rate_pct=1", "city_rate_pct=1", "district_rate_pct=1"], ["kind=line|line_no=1|amount=10.00|taxable=yes"])
        with self.assertRaises((CardError, ValueError)):
            render("```json\n" + card + "\n```")

    def test_rejects_extra_key(self):
        payload = json.loads(_card(TASKS[0], ["policy=per_line", "state_rate_pct=1", "county_rate_pct=1", "city_rate_pct=1", "district_rate_pct=1"], ["kind=line|line_no=1|amount=10.00|taxable=yes"]))
        payload["extra"] = "x"
        with self.assertRaises(CardError):
            render(json.dumps(payload))

    def test_rejects_unknown_task(self):
        with self.assertRaises(CardError):
            render(_card("fin-tax-not-a-task", ["A=1"], ["kind=line|line_no=1|amount=1.00|taxable=yes"]))

    def test_rejects_bad_date_and_duplicate_json_key(self):
        card = _card(TASKS[0], ["policy=per_line", "state_rate_pct=1", "county_rate_pct=1", "city_rate_pct=1", "district_rate_pct=1"], ["kind=line|line_no=1|amount=10.00|taxable=yes"], as_of="2025-02-30")
        with self.assertRaises(CardError):
            render(card)
        duplicated = (
            '{"task_id":"fin-tax-sales-fips-multi-layer","as_of_date":"2025-06-30",'
            '"entity":"A","params":["policy=per_line","state_rate_pct=1","county_rate_pct=1",'
            '"city_rate_pct=1","district_rate_pct=1"],"records":["kind=line|line_no=1|amount=10.00|taxable=yes"],'
            '"records":["kind=line|line_no=2|amount=20.00|taxable=yes"]}'
        )
        with self.assertRaises((CardError, ValueError)):
            render(duplicated)

    def test_rejects_empty_params_records_and_bad_amounts(self):
        with self.assertRaises(CardError):
            render(_card(TASKS[0], [], ["kind=line|line_no=1|amount=10.00|taxable=yes"]))
        with self.assertRaises(CardError):
            render(_card(TASKS[0], ["policy=per_line", "state_rate_pct=1", "county_rate_pct=1", "city_rate_pct=1", "district_rate_pct=1"], []))
        with self.assertRaises(CardError):
            render(_card(TASKS[0], ["policy=per_line", "state_rate_pct=abc", "county_rate_pct=1", "city_rate_pct=1", "district_rate_pct=1"], ["kind=line|line_no=1|amount=10.00|taxable=yes"]))
        with self.assertRaises(CardError):
            render(_card(TASKS[0], ["policy=per_line", "state_rate_pct=1", "county_rate_pct=1", "city_rate_pct=1", "district_rate_pct=1"], ["kind=line|line_no=1|amount=10.00|taxable=maybe"]))

    def test_rejects_unknown_record_kind_and_missing_param(self):
        with self.assertRaises(CardError):
            _render(TASKS[0], ["policy=per_line", "state_rate_pct=1", "county_rate_pct=1", "city_rate_pct=1", "district_rate_pct=1"], ["kind=other|line_no=1|amount=10.00|taxable=yes"])
        with self.assertRaises(CardError):
            _render(TASKS[0], ["policy=per_line", "state_rate_pct=1", "county_rate_pct=1", "city_rate_pct=1"], ["kind=line|line_no=1|amount=10.00|taxable=yes"])


class FipsTests(unittest.TestCase):
    def test_per_line_and_per_invoice_rounding_differ(self):
        params = ["policy=per_line", "state_rate_pct=6", "county_rate_pct=1", "city_rate_pct=0.5", "district_rate_pct=0.25"]
        records = [f"kind=line|line_no={i}|amount=0.10|taxable=yes" for i in (1, 2, 3)]
        per_line = _render(TASKS[0], params, records)
        self.assertEqual(per_line["totals"]["tax_total"], "0.03")
        per_invoice = _render(TASKS[0], [line.replace("per_line", "per_invoice") for line in params], records)
        self.assertEqual(per_invoice["totals"]["tax_total"], "0.02")

    def test_exempt_lines_and_cent_rounding(self):
        out = _render(
            TASKS[0],
            ["policy=per_line", "state_rate_pct=6", "county_rate_pct=1", "city_rate_pct=0.5", "district_rate_pct=0.25"],
            ["kind=line|line_no=1|amount=100.00|taxable=yes", "kind=line|line_no=2|amount=50.00|taxable=no"],
        )
        self.assertEqual(out["basis"]["combined_rate_pct"], "7.75")
        self.assertEqual(out["rows"][0]["tax"], "7.75")
        self.assertEqual(out["rows"][1]["tax"], "0.00")
        self.assertEqual(out["totals"], {"amount_total": "150.00", "taxable_total": "100.00", "tax_total": "7.75"})


class OriginTests(unittest.TestCase):
    def test_origin_sourced_and_destination_orders(self):
        out = _render(
            TASKS[1],
            ["origin_rate_pct=8", "dest_rate_pct=6"],
            [
                "kind=order|order_no=1|origin_state=TX|dest_state=TX|amount=100.00",
                "kind=order|order_no=2|origin_state=TX|dest_state=CA|amount=200.00",
                "kind=order|order_no=3|origin_state=CA|dest_state=CA|amount=300.00",
            ],
        )
        self.assertEqual([row["sourcing"] for row in out["rows"]], ["origin", "destination", "destination"])
        self.assertEqual([row["tax"] for row in out["rows"]], ["8.00", "12.00", "18.00"])
        self.assertEqual(out["totals"]["tax_total"], "38.00")


class SaasTests(unittest.TestCase):
    def test_new_york_partial_digital_and_service(self):
        out = _render(
            TASKS[2],
            ["state=NY", "customer_type=b2c", "resale_cert=no", "rate_pct=10"],
            [
                "kind=item|sku=1|category=saas|amount=100.00",
                "kind=item|sku=2|category=digital|amount=50.00",
                "kind=item|sku=3|category=service|amount=25.00",
            ],
        )
        self.assertEqual([row["taxable_fraction_pct"] for row in out["rows"]], ["80", "100", "100"])
        self.assertEqual([row["tax"] for row in out["rows"]], ["8.00", "5.00", "2.50"])
        self.assertEqual(out["totals"]["taxable_total"], "155.00")
        self.assertEqual(out["totals"]["tax_total"], "15.50")

    def test_b2b_resale_exemption_and_exempt_state(self):
        exempt = _render(
            TASKS[2],
            ["state=MA", "customer_type=b2b", "resale_cert=yes", "rate_pct=10"],
            ["kind=item|sku=1|category=saas|amount=100.00", "kind=item|sku=2|category=digital|amount=50.00"],
        )
        self.assertEqual({row["status"] for row in exempt["rows"]}, {"resale"})
        self.assertEqual(exempt["totals"]["tax_total"], "0.00")
        state_exempt = _render(
            TASKS[2],
            ["state=CA", "customer_type=b2c", "resale_cert=no", "rate_pct=10"],
            ["kind=item|sku=1|category=saas|amount=100.00", "kind=item|sku=2|category=digital|amount=50.00"],
        )
        self.assertEqual({row["status"] for row in state_exempt["rows"]}, {"ex_state"})


class ResaleTests(unittest.TestCase):
    def test_valid_missing_expired_and_future_certificates(self):
        out = _render(
            TASKS[3],
            ["cert_scope=ship_to"],
            [
                "kind=cert|customer=Acme|state=NY|issued=2025-01-01|expires=2025-06-30",
                "kind=order|order_no=1|customer=Acme|state=NY|date=2025-03-01|amount=100.00|rate_pct=10",
                "kind=order|order_no=2|customer=Beta|state=NY|date=2025-03-02|amount=50.00|rate_pct=10",
                "kind=order|order_no=3|customer=Acme|state=NY|date=2025-07-01|amount=25.00|rate_pct=10",
                "kind=order|order_no=4|customer=Acme|state=NY|date=2024-12-31|amount=10.00|rate_pct=10",
            ],
        )
        self.assertEqual([row["cert_status"] for row in out["rows"]], ["valid", "missing", "expired", "future"])
        self.assertEqual([row["exposure_base"] for row in out["rows"]], ["0.00", "50.00", "25.00", "10.00"])
        self.assertEqual([row["exposure_tax"] for row in out["rows"]], ["0.00", "5.00", "2.50", "1.00"])
        self.assertEqual(out["totals"]["certified_base"], "100.00")
        self.assertEqual(out["totals"]["exposure_tax"], "8.50")


class MarketplaceTests(unittest.TestCase):
    def test_facilitator_orders_are_deducted(self):
        out = _render(
            TASKS[4],
            ["state=WA", "rate_pct=10"],
            [
                "kind=sale|order_no=1|channel=direct|state=WA|amount=100.00",
                "kind=sale|order_no=2|channel=amazon|state=WA|amount=200.00",
                "kind=sale|order_no=3|channel=etsy|state=WA|amount=50.00",
            ],
        )
        self.assertEqual([row["facilitator"] for row in out["rows"]], [False, True, True])
        self.assertEqual(out["totals"]["gross_sales"], "350.00")
        self.assertEqual(out["totals"]["facilitator_deduction"], "250.00")
        self.assertEqual(out["totals"]["direct_taxable_sales"], "100.00")
        self.assertEqual(out["totals"]["tax_due"], "10.00")


class HolidayTests(unittest.TestCase):
    def test_window_cap_and_variance(self):
        out = _render(
            TASKS[5],
            ["state=TX", "holiday_start=2025-08-01", "holiday_end=2025-08-03", "item_cap=100.00", "rate_pct=8.25"],
            [
                "kind=txn|txn_no=1|date=2025-08-02|item_price=100.00|qty=1|charged_tax=0.00",
                "kind=txn|txn_no=2|date=2025-08-02|item_price=100.01|qty=1|charged_tax=8.25",
                "kind=txn|txn_no=3|date=2025-08-04|item_price=50.00|qty=2|charged_tax=4.00",
                "kind=txn|txn_no=4|date=2025-08-03|item_price=200.00|qty=1|charged_tax=16.50",
            ],
        )
        self.assertEqual([row["holiday_eligible"] for row in out["rows"]], [True, False, False, False])
        self.assertEqual([row["status"] for row in out["rows"]], ["correct", "correct", "under", "correct"])
        self.assertEqual(out["rows"][2]["variance"], "-4.25")
        self.assertEqual(out["totals"]["expected_tax"], "33.00")
        self.assertEqual(out["totals"]["charged_tax"], "28.75")
        self.assertEqual(out["totals"]["under_count"], 1)


class ApparelTests(unittest.TestCase):
    def test_new_york_threshold_is_full_price(self):
        out = _render(
            TASKS[6],
            ["state=NY", "rate_pct=5"],
            ["kind=item|item_no=1|price=110.00|formalwear=no", "kind=item|item_no=2|price=110.01|formalwear=no"],
        )
        self.assertEqual([row["taxable_base"] for row in out["rows"]], ["0.00", "110.01"])
        self.assertEqual([row["tax"] for row in out["rows"]], ["0.00", "5.50"])

    def test_massachusetts_excess_only(self):
        out = _render(
            TASKS[6],
            ["state=MA", "rate_pct=5"],
            ["kind=item|item_no=1|price=175.00|formalwear=no", "kind=item|item_no=2|price=275.00|formalwear=no"],
        )
        self.assertEqual([row["taxable_base"] for row in out["rows"]], ["0.00", "100.00"])
        self.assertEqual([row["status"] for row in out["rows"]], ["exempt", "excess"])
        self.assertEqual(out["rows"][1]["tax"], "5.00")

    def test_pennsylvania_and_new_jersey_formalwear(self):
        pa = _render(
            TASKS[6],
            ["state=PA", "rate_pct=6"],
            ["kind=item|item_no=1|price=200.00|formalwear=yes", "kind=item|item_no=2|price=300.00|formalwear=no"],
        )
        self.assertEqual([row["tax"] for row in pa["rows"]], ["12.00", "0.00"])
        nj = _render(
            TASKS[6],
            ["state=NJ", "rate_pct=6"],
            ["kind=item|item_no=1|price=120.00|formalwear=yes", "kind=item|item_no=2|price=500.00|formalwear=no"],
        )
        self.assertEqual([row["tax"] for row in nj["rows"]], ["7.20", "0.00"])


class ShippingTests(unittest.TestCase):
    def test_price_prorata_and_largest_remainder(self):
        out = _render(
            TASKS[7],
            ["state=TX", "shipping_amount=10.00", "allocation=price", "shipping_rule=proportional", "rate_pct=10"],
            [
                "kind=item|item_no=1|price=100.00|weight=1|taxable=yes",
                "kind=item|item_no=2|price=300.00|weight=1|taxable=no",
            ],
        )
        self.assertEqual(out["rows"][0]["shipping_allocated"], "2.50")
        self.assertEqual(out["rows"][0]["taxable_base"], "102.50")
        self.assertEqual(out["rows"][0]["tax"], "10.25")
        self.assertEqual(out["totals"]["shipping_taxable"], "2.50")

    def test_weight_prorata_splits_residual_cents(self):
        out = _render(
            TASKS[7],
            ["state=TX", "shipping_amount=10.00", "allocation=weight", "shipping_rule=proportional", "rate_pct=10"],
            [
                "kind=item|item_no=1|price=100.00|weight=1|taxable=yes",
                "kind=item|item_no=2|price=100.00|weight=1|taxable=yes",
                "kind=item|item_no=3|price=100.00|weight=1|taxable=no",
            ],
        )
        self.assertEqual(out["totals"]["shipping_taxable"], "6.67")
        self.assertEqual([row["shipping_allocated"] for row in out["rows"]], ["3.34", "3.33", "0.00"])

    def test_exempt_shipping(self):
        out = _render(
            TASKS[7],
            ["state=CA", "shipping_amount=10.00", "allocation=price", "shipping_rule=exempt", "rate_pct=10"],
            ["kind=item|item_no=1|price=100.00|weight=1|taxable=yes"],
        )
        self.assertEqual(out["totals"]["shipping_taxable"], "0.00")
        self.assertEqual(out["rows"][0]["taxable_base"], "100.00")


class DiscountTests(unittest.TestCase):
    def test_percent_and_cap_bind(self):
        out = _render(
            TASKS[8],
            ["discount_pct=2", "cap_amount=5.00"],
            ["kind=return|period=2025-01|collected=1000.00", "kind=return|period=2025-02|collected=100.00"],
        )
        self.assertEqual([row["discount"] for row in out["rows"]], ["5.00", "2.00"])
        self.assertEqual([row["net_due"] for row in out["rows"]], ["995.00", "98.00"])
        self.assertEqual(out["totals"], {"collected": "1100.00", "discount": "7.00", "net_due": "1093.00"})


class GlTests(unittest.TestCase):
    def test_ending_balance_equation(self):
        out = _render(
            TASKS[9],
            ["opening_balance=50.00"],
            [
                "kind=collected|entry_no=1|amount=100.00",
                "kind=discount|entry_no=2|amount=2.00",
                "kind=remit|entry_no=3|amount=90.00",
            ],
        )
        self.assertEqual(out["totals"]["ending_balance"], "58.00")
        self.assertEqual(out["rows"][2]["signed_effect"], "-90.00")

    def test_over_remittance_can_leave_a_debit(self):
        out = _render(
            TASKS[9],
            ["opening_balance=0.00"],
            [
                "kind=collected|entry_no=1|amount=100.00",
                "kind=discount|entry_no=2|amount=1.00",
                "kind=remit|entry_no=3|amount=150.00",
            ],
        )
        self.assertEqual(out["totals"]["ending_balance"], "-51.00")


class UseTaxTests(unittest.TestCase):
    def test_shortfall_overpayment_and_exempt(self):
        out = _render(
            TASKS[10],
            ["dest_rate_pct=10"],
            [
                "kind=invoice|invoice_no=1|amount=100.00|billed_rate_pct=5|taxable=yes",
                "kind=invoice|invoice_no=2|amount=100.00|billed_rate_pct=0|taxable=no",
                "kind=invoice|invoice_no=3|amount=100.00|billed_rate_pct=12|taxable=yes",
            ],
        )
        self.assertEqual([row["shortfall"] for row in out["rows"]], ["5.00", "0.00", "0.00"])
        self.assertEqual([row["overpaid"] for row in out["rows"]], ["0.00", "0.00", "2.00"])
        self.assertEqual(out["totals"], {"expected_tax": "20.00", "billed_tax": "17.00", "shortfall": "5.00", "overpaid": "2.00"})


class UkVatTests(unittest.TestCase):
    def test_boxes_one_to_nine(self):
        out = _render(
            TASKS[11],
            ["period=2025-Q2"],
            [
                "kind=sale|invoice_no=1|net=1000.00|rate=standard",
                "kind=sale|invoice_no=2|net=200.00|rate=reduced",
                "kind=sale|invoice_no=3|net=50.00|rate=zero",
                "kind=sale|invoice_no=4|net=30.00|rate=exempt",
                "kind=purchase|invoice_no=5|net=400.00|rate=standard|pva=yes",
                "kind=purchase|invoice_no=6|net=100.00|rate=reduced|pva=no",
            ],
        )
        self.assertEqual(
            out["totals"],
            {
                "box1": "210.00",
                "box2": "80.00",
                "box3": "290.00",
                "box4": "85.00",
                "box5": "205.00",
                "box6": "1280.00",
                "box7": "500.00",
                "box8": "0.00",
                "box9": "400.00",
            },
        )


class ReverseChargeTests(unittest.TestCase):
    def test_valid_cross_border_same_country_and_invalid_id(self):
        out = _render(
            TASKS[12],
            ["supplier_country=DE", "rate_pct=19"],
            [
                "kind=invoice|invoice_no=1|net=100.00|customer_country=FR|vat_id=FR12345678901",
                "kind=invoice|invoice_no=2|net=50.00|customer_country=DE|vat_id=DE123456789",
                "kind=invoice|invoice_no=3|net=100.00|customer_country=FR|vat_id=FR123",
            ],
        )
        self.assertEqual([row["status"] for row in out["rows"]], ["reverse", "domestic", "domestic"])
        self.assertEqual([row["output_vat"] for row in out["rows"]], ["19.00", "9.50", "19.00"])
        self.assertEqual([row["input_vat"] for row in out["rows"]], ["19.00", "0.00", "0.00"])
        self.assertEqual(out["totals"]["net_payable"], "28.50")


class OssTests(unittest.TestCase):
    def test_grouped_country_and_rate_type(self):
        out = _render(
            TASKS[13],
            ["period=2025-Q2"],
            [
                "kind=order|order_no=1|country=FR|net=100.00|rate_type=standard",
                "kind=order|order_no=2|country=FR|net=100.00|rate_type=reduced",
                "kind=order|order_no=3|country=DE|net=200.00|rate_type=standard",
            ],
        )
        rows = {(row["country"], row["rate_type"]): row for row in out["rows"]}
        self.assertEqual(rows[("FR", "standard")]["tax"], "20.00")
        self.assertEqual(rows[("FR", "reduced")]["tax"], "5.50")
        self.assertEqual(rows[("DE", "standard")]["tax"], "38.00")
        self.assertEqual(out["totals"]["country_count"], 2)
        self.assertEqual(out["totals"]["tax_total"], "63.50")


class IntrastatTests(unittest.TestCase):
    def test_cn8_aggregation_and_threshold(self):
        out = _render(
            TASKS[14],
            ["flow=both", "threshold=100.00"],
            [
                "kind=movement|ref=1|flow=dispatch|cn8=84713010|partner=NL|mass_kg=10.500|stat_value=150.00",
                "kind=movement|ref=2|flow=dispatch|cn8=84713010|partner=NL|mass_kg=5.250|stat_value=50.00",
                "kind=movement|ref=3|flow=arrival|cn8=94036010|partner=DE|mass_kg=2.000|stat_value=80.00",
            ],
        )
        self.assertEqual(out["totals"]["group_count"], 2)
        self.assertEqual(out["totals"]["included_groups"], 1)
        self.assertEqual(out["totals"]["dispatch_value"], "200.00")
        self.assertEqual(out["totals"]["arrival_value"], "0.00")
        self.assertEqual(out["totals"]["mass_kg"], "15.750")


class RuntimeTests(unittest.TestCase):
    TAMPERS = {
        TASKS[0]: (("totals", "tax_total"), "999.99"),
        TASKS[1]: (("rows", 0, "tax"), "0.01"),
        TASKS[2]: (("rows", 0, "taxable_fraction_pct"), "50"),
        TASKS[3]: (("rows", 0, "exposure_tax"), "1.00"),
        TASKS[4]: (("rows", 0, "facilitator"), True),
        TASKS[5]: (("rows", 0, "variance"), "1.00"),
        TASKS[6]: (("rows", 0, "taxable_base"), "0.01"),
        TASKS[7]: (("rows", 0, "shipping_allocated"), "0.01"),
        TASKS[8]: (("rows", 0, "net_due"), "0.01"),
        TASKS[9]: (("totals", "ending_balance"), "0.01"),
        TASKS[10]: (("rows", 0, "shortfall"), "0.01"),
        TASKS[11]: (("totals", "box5"), "0.01"),
        TASKS[12]: (("rows", 0, "input_vat"), "0.01"),
        TASKS[13]: (("rows", 0, "rate_pct"), "1.00"),
        TASKS[14]: (("rows", -1, "included"), False),
    }

    def test_runtime_rejects_tampered_result_for_every_task(self):
        for task_id in TASKS:
            case = _case(task_id)
            out = copy.deepcopy(case["expected"])
            keys, value = self.TAMPERS[task_id]
            tampered = _tamper(out, keys, value)
            issues = check_runtime("", json.dumps(tampered))
            self.assertTrue(issues, task_id)
            self.assertTrue(all(line.startswith("FIX:") for line in issues), task_id)

    def test_runtime_rejects_malformed_output(self):
        for bad in ("", "{}", "<<<not json>>>", '{"task_id":1}'):
            issues = check_runtime("", bad)
            self.assertTrue(issues)
        fenced = "```json\n" + json.dumps(_case(TASKS[0])["expected"]) + "\n```"
        self.assertTrue(check_runtime("", fenced))

    def test_runtime_grounds_entity_and_date_in_case_input(self):
        case = DEV_CASES[0]
        rendered = render(json.dumps(_card_from_brief(case["input"])))
        self.assertEqual(check_runtime(case["input"], rendered), [])
        peer = DEV_CASES[1]
        self.assertNotEqual(peer["input"], case["input"])
        self.assertEqual(check_runtime(peer["input"], rendered), [CHECK.INPUT_MISMATCH_FIX])

    def test_runtime_invalid_output_diagnostics_do_not_depend_on_input(self):
        bad = "{}"
        self.assertEqual(check_runtime("a prompt about TX", bad), check_runtime("a prompt about EU VAT", bad))


class GradeTests(unittest.TestCase):
    def test_grade_rejects_every_peer_answer(self):
        for task_id in TASKS:
            first = _case(task_id)
            second = _case(task_id, offset=1)
            issues = check_grade(first, json.dumps(second["expected"]))
            self.assertTrue(issues, task_id)

    def test_grade_rejects_wrong_task_id_and_missing_expected(self):
        case = _case(TASKS[0])
        out = copy.deepcopy(case["expected"])
        out["task_id"] = TASKS[1]
        self.assertTrue(check_grade(case, json.dumps(out)))
        self.assertTrue(check_grade({"task_id": TASKS[0], "input": ""}, json.dumps(case["expected"])))

    def test_grade_rejects_corrupted_total_that_runtime_cannot_see(self):
        case = _case(TASKS[3])
        out = copy.deepcopy(case["expected"])
        out["totals"]["certified_base"] = "0.00"
        out["totals"]["exposure_base"] = out["totals"]["order_base"]
        self.assertTrue(check_grade(case, json.dumps(out)))


if __name__ == "__main__":
    unittest.main()
