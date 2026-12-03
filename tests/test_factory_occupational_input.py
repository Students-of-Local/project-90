"""The preextracted-input gate: real 9b-narrower cases are refused; document-shaped rewrites that still
state every fact are accepted. Prompts tell the spec and generators to write occupational work artifacts."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from p90.factory.author import GATES, PROMPTS
from p90.factory.generate import GateFailed, answer_rows, named_fact_leaves, preextracted_input
from tests.factory_family_fixtures import test_sandbox
from tests.test_factory_answer_key import DEV_ROW, PROBE_ROW, rate_rows
from tests.test_factory_grounding import KIND, LINES, PERCENT, gate


# Real held-out rows that gemini-3.8-flash bound as RUBRIC 9b `narrower` (samples 71, 12, 116, 167, 52, 274, 159).
S0071_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["site", "items"],
    "properties": {
        "site": {"type": "string"},
        "items": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["category", "cost"],
            "properties": {
                "category": {"type": "string", "enum": ["repair", "preventive_maintenance"],
                             "x-cues": {"repair": ["repair", "corrective"],
                                        "preventive_maintenance": ["preventive", "scheduled maintenance"]}},
                "cost": {"type": "number"},
            },
        }},
    },
}
S0071_FACTS = {"site": "North Ridge", "items": [
    {"category": "repair", "cost": 28049}, {"category": "preventive_maintenance", "cost": 7106},
    {"category": "repair", "cost": 14739}, {"category": "preventive_maintenance", "cost": 23551},
]}
S0071_NARROW = (
    "At the North Ridge facility, the operations team managed a corrective cost of $28,049, "
    "a scheduled maintenance cost of $7,106, a repair cost of $14,739, a scheduled maintenance cost of $23,551."
)
S0071_DOCUMENT = """WORK ORDER PACKET — North Ridge wind plant

WO-4419  Corrective  Gearbox oil leak, nacelle 4
  Vendor invoice INV-8891
  Labor 16.5 h, parts per quote Q-77
  Amount due                          $28,049

WO-4422  Scheduled maintenance  Blades 2 and 3
  Contract line SM-12 (annual)
  Amount due                           $7,106

WO-4428  Repair  Yaw motor replacement
  Vendor invoice INV-8904
  Amount due                          $14,739

WO-4430  Scheduled maintenance  Transformer oil sample
  Contract line SM-18
  Amount due                          $23,551
"""

S0012_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["budget_limit", "transactions"],
    "properties": {
        "budget_limit": {"type": "number"},
        "transactions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["id", "category", "amount", "authorized"],
            "properties": {
                "id": {"type": "string"},
                "category": {"type": "string", "enum": ["payroll", "supplies", "equipment", "utilities", "other"],
                             "x-cues": {"payroll": ["payroll", "wages"], "supplies": ["supplies", "food stock"],
                                        "equipment": ["equipment"], "utilities": ["utilities"],
                                        "other": ["miscellaneous", "other"]}},
                "amount": {"type": "number"},
                "authorized": {"type": "string", "enum": ["yes", "no"],
                               "x-cues": {"yes": ["authorized"], "no": ["not authorized", "unauthorized"]}},
            },
        }},
    },
}
S0012_FACTS = {"budget_limit": 40992.0, "transactions": [
    {"id": "TXN-961", "category": "other", "amount": 1813, "authorized": "no"},
    {"id": "TXN-458", "category": "equipment", "amount": 643, "authorized": "yes"},
    {"id": "TXN-632", "category": "equipment", "amount": 418, "authorized": "yes"},
    {"id": "TXN-924", "category": "equipment", "amount": 1319, "authorized": "no"},
    {"id": "TXN-769", "category": "payroll", "amount": 1196, "authorized": "yes"},
]}
S0012_NARROW = (
    "The approved budget limit for the period is $40,992. The financial transactions are: "
    "Transaction TXN-961 for other was $1,813 and is unauthorized. "
    "Transaction TXN-458 for equipment was $643 and is authorized. "
    "Transaction TXN-632 for equipment was $418 and is authorized. "
    "Transaction TXN-924 for equipment was $1,319 and is unauthorized. "
    "Transaction TXN-769 for wages was $1,196 and is authorized."
)
S0012_DOCUMENT = """Adopted FY26 operating budget, Food Service
Total approved appropriation                         $40,992

Purchasing and payroll register, PPE 11/15
Doc      Date    Description              PO / auth     Amount
TXN-458  11/10   equipment, mixer bowl    PO-4412        $643    authorized
TXN-632  11/12   equipment, lid gasket    PO-4418        $418    authorized
TXN-769  11/15   wages, food-service crew HR-batch 22  $1,196    authorized
TXN-924  11/16   equipment, used warmer   no PO        $1,319    unauthorized
TXN-961  11/18   other, petty cash        no PO        $1,813    unauthorized
"""

S0116_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["policy_number", "coverage_limit", "base_premium", "risk_rating", "hazard"],
    "properties": {
        "policy_number": {"type": "string"},
        "coverage_limit": {"type": "integer"},
        "base_premium": {"type": "integer"},
        "risk_rating": {"type": "string", "enum": ["acceptable", "marginal", "poor"],
                        "x-cues": {"acceptable": ["acceptable risk"], "marginal": ["marginal risk"],
                                   "poor": ["poor risk"]}},
        "hazard": {"type": "string", "enum": ["fire", "flood", "theft"],
                   "x-cues": {"fire": ["fire"], "flood": ["flood"], "theft": ["theft"]}},
    },
}
S0116_FACTS = {"policy_number": "POL-67024", "coverage_limit": 79111, "base_premium": 4558,
               "risk_rating": "poor", "hazard": "flood"}
S0116_NARROW = "Reviewing POL-67024: Coverage limit is $79,111. Current base premium is $4,558. Status: poor risk involving flood."
S0116_NARROW_LABEL = (
    "Underwriter note for POL-66749. Limit: $454,337; premium $1,442. "
    "The property presents as a acceptable risk with exposure to flood."
)
S0116_FACTS_LABEL = {"policy_number": "POL-66749", "coverage_limit": 454337, "base_premium": 1442,
                     "risk_rating": "acceptable", "hazard": "flood"}
S0116_DOCUMENT = """POLICY DECLARATIONS

Policy number: POL-67024
Insured: Harbor View Storage, LLC
Location: 14 Basin Road, Unit B

Coverage A — Building
  Limit of liability                         $79,111
  Deductible                                  $2,500

Rating worksheet, current term
  Territory 12, construction masonry
  Annual premium charged                      $4,558

Inspection 11/02: poor risk. Finished goods are stored at grade in a mapped flood zone;
the insured has no flood walls or elevated racking.
"""

S0167_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["shipment_id", "declared_value", "duty_rate_percent", "tariff_rate_percent"],
    "properties": {
        "shipment_id": {"type": "string"},
        "declared_value": {"type": "number"},
        "duty_rate_percent": {"type": "number", "x-percent": True},
        "tariff_rate_percent": {"type": "number", "x-percent": True},
    },
}
S0167_FACTS = {"shipment_id": "LOG-2666", "declared_value": 27645.0,
               "duty_rate_percent": 10.0, "tariff_rate_percent": 3.5}
S0167_NARROW = (
    "Shipment LOG-2666 has a declared value of $27,645.00. "
    "The base duty rate is 10.0% and the additional tariff rate is 3.5%."
)
S0167_NARROW_2 = (
    "Processing shipment LOG-9826: declared customs value is $39,786.00, "
    "duty rate stands at 7.5 percent, and the specific tariff rate is 12.0 percent."
)
S0167_FACTS_2 = {"shipment_id": "LOG-9826", "declared_value": 39786.0,
                 "duty_rate_percent": 7.5, "tariff_rate_percent": 12.0}
S0167_DOCUMENT = """COMMERCIAL INVOICE
Shipment: LOG-2666
Consignee: North Harbor Imports
Commodity: steel fittings, nesoi
Customs value declared: USD 27,645.00

Harmonized Tariff Schedule excerpt (general duty + additional tariff)
7326.90.80  Other articles of iron or steel, flanged     4.0% + 1.0%
7326.90.86  Other articles of iron or steel, nesoi      10.0% + 3.5%
7326.90.90  Other articles of iron or steel, other       6.5% + 2.0%
"""

S0052_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["currency", "line_items"],
    "properties": {
        "currency": {"type": "string", "enum": ["USD", "EUR", "GBP"],
                     "x-cues": {"USD": ["USD", "dollars"], "EUR": ["EUR", "euros"], "GBP": ["GBP", "pounds"]}},
        "line_items": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["planned", "disbursed"],
            "properties": {"planned": {"type": "number"}, "disbursed": {"type": "number"}},
        }},
    },
}
S0052_FACTS = {"currency": "USD", "line_items": [
    {"planned": 22760, "disbursed": 25650}, {"planned": 16800, "disbursed": 1170},
    {"planned": 22870, "disbursed": 16350},
]}
S0052_NARROW = """Clinical Trial Protocol #CT-2793 Financial Summary:
The site budget is denominated in USD. The coordinator reviewed the following line items for the fiscal period:
Category: Participant recruitment and advertising | planned amount 22760 with actual disbursed 25650
- Patient travel stipends and hotel reimbursements: planned 16800, disbursed 1170
Item: Clinical coordinator effort and monitoring hours [planned: 22870, disbursed: 16350]
Please review the planned allocations versus disbursements.
"""
S0052_DOCUMENT = """FY26 site budget workbook (USD) — Protocol CT-2793

Account                              Approved
4400  Participant recruitment         22,760
4510  Patient travel stipends         16,800
5100  Coordinator effort / monitoring 22,870

Disbursement register, checks issued
04/12  ck 1182  recruitment ads, city transit    $25,650
05/03  ck 1201  hotel reimbursements, wave 1      $1,170
06/18  ck 1266  coordinator hours, Q2            $16,350
"""

S0274_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["lower_limit", "upper_limit", "records"],
    "properties": {
        "lower_limit": {"type": "number"},
        "upper_limit": {"type": "number"},
        "records": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["id", "value", "weight"],
            "properties": {"id": {"type": "string"}, "value": {"type": "number"}, "weight": {"type": "number"}},
        }},
    },
}
S0274_FACTS = {"lower_limit": 2.0, "upper_limit": 68.0, "records": [
    {"id": "REC-702", "value": 1.61, "weight": 4.24}, {"id": "REC-760", "value": 37.42, "weight": 1.93},
    {"id": "REC-274", "value": 51.06, "weight": 3.4}, {"id": "REC-772", "value": 62.12, "weight": 0.99},
    {"id": "REC-309", "value": 24.8, "weight": 4.35},
]}
S0274_NARROW = (
    "Processing task 274: Data must be within range 2 to 68. "
    "Record REC-702 has value 1.61 and weight 4.24. Record REC-760 has value 37.42 and weight 1.93. "
    "Record REC-274 has value 51.06 and weight 3.4. Record REC-772 has value 62.12 and weight 0.99. "
    "Record REC-309 has value 24.8 and weight 4.35. Please organize these records."
)
S0274_DOCUMENT = """FIELD SPEC  Survey wave 24
Valid inclusive bounds for item Q12: 2 ... 68

RAW FILE excerpt (tab-separated)
id        Q12    wt
REC-702   1.61   4.24
REC-760   37.42  1.93
REC-274   51.06  3.4
REC-772   62.12  0.99
REC-309   24.8   4.35
"""


RATE_METRICS_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["metric_id", "metric_type", "numerator", "denominator"],
    "properties": {
        "metric_id": {"type": "string"},
        "metric_type": {"type": "string",
                        "enum": ["on_time_delivery_rate", "order_fulfillment_rate", "inventory_turns",
                                 "defect_percentage", "average_defects_per_unit"],
                        "x-cues": {"on_time_delivery_rate": ["on-time delivery rate", "on time delivery", "OTD rate"],
                                   "order_fulfillment_rate": ["order fulfillment rate", "fill rate", "order fill rate"],
                                   "inventory_turns": ["inventory turns", "inventory turnover", "turnover ratio"],
                                   "defect_percentage": ["defect percentage", "defect rate percent", "percent defective"],
                                   "average_defects_per_unit": ["average defects per unit", "average defect count",
                                                                "mean defects per unit"]}},
        "numerator": {"type": "number"},
        "denominator": {"type": "number"},
    },
}

RATE_NARROW = "The on time delivery entry h-159-05-93620942 lists 133 as the numerator and 165 as the denominator."
RATE_NARROW_FACTS = {"metric_id": "h-159-05-93620942", "metric_type": "on_time_delivery_rate",
                     "numerator": 133, "denominator": 165}
RATE_NARROW_OUT_OF = "Metric ID h-159-00-1c1733c9: the OTD rate was 196 out of 304."
RATE_NARROW_OUT_FACTS = {"metric_id": "h-159-00-1c1733c9", "metric_type": "on_time_delivery_rate",
                         "numerator": 196, "denominator": 304}
RATE_NARROW_USING = "For metric h-159-01-f9f26747, report the inventory turns using 541 and 177."
RATE_NARROW_USING_FACTS = {"metric_id": "h-159-01-f9f26747", "metric_type": "inventory_turns",
                           "numerator": 541, "denominator": 177}
RATE_DOCUMENT = """Distribution center weekly close — week of 11/16
Metric file: h-159-05-93620942

On time delivery log, outbound trailers
Trailer  Window start  Arrived   On time?
T-104    06:00         05:48     yes
T-109    08:30         09:10     no
T-118    11:00         10:54     yes
...
On-time trailers counted: 133
Trailers closed this week: 165
"""


def _leaves(facts, schema):
    leaves = named_fact_leaves(facts, schema)
    assert leaves is not None
    return leaves


def decide(facts, schema, row_input) -> bool:
    return preextracted_input(row_input, _leaves(facts, schema))


def accepted(facts, schema, row_input) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "answer.py").write_text("def answer(facts):\n    return 1\n")
        try:
            answer_rows([{"id": "d-1", "sample_no": 10, "input": row_input, "facts": facts}],
                        Path(tmp) / "answer.py", schema, test_sandbox, {"type": "integer"})
        except GateFailed as refused:
            return str(refused)
    return "accepted"


REFUSED = "gate preextracted input failed: row 1"
MISSING = "gate fact not in input failed: row 1"


class RealNarrowerCases(unittest.TestCase):
    """Guard tests built from the held-out inputs that coverage bound as narrower."""

    def test_s0071_prelabeled_operating_costs_are_refused(self) -> None:
        self.assertTrue(decide(S0071_FACTS, S0071_SCHEMA, S0071_NARROW))
        self.assertEqual(accepted(S0071_FACTS, S0071_SCHEMA, S0071_NARROW), REFUSED)

    def test_s0071_work_order_packet_is_accepted(self) -> None:
        self.assertFalse(decide(S0071_FACTS, S0071_SCHEMA, S0071_DOCUMENT))
        self.assertEqual(accepted(S0071_FACTS, S0071_SCHEMA, S0071_DOCUMENT), "accepted")

    def test_s0012_announced_budget_and_transactions_are_refused(self) -> None:
        self.assertTrue(decide(S0012_FACTS, S0012_SCHEMA, S0012_NARROW))
        self.assertEqual(accepted(S0012_FACTS, S0012_SCHEMA, S0012_NARROW), REFUSED)

    def test_s0012_budget_and_register_are_accepted(self) -> None:
        self.assertFalse(decide(S0012_FACTS, S0012_SCHEMA, S0012_DOCUMENT))
        self.assertEqual(accepted(S0012_FACTS, S0012_SCHEMA, S0012_DOCUMENT), "accepted")

    def test_s0116_prelabeled_underwriting_is_refused(self) -> None:
        self.assertTrue(decide(S0116_FACTS, S0116_SCHEMA, S0116_NARROW))
        self.assertEqual(accepted(S0116_FACTS, S0116_SCHEMA, S0116_NARROW), REFUSED)
        self.assertTrue(decide(S0116_FACTS_LABEL, S0116_SCHEMA, S0116_NARROW_LABEL))

    def test_s0116_policy_file_is_accepted(self) -> None:
        self.assertFalse(decide(S0116_FACTS, S0116_SCHEMA, S0116_DOCUMENT))
        self.assertEqual(accepted(S0116_FACTS, S0116_SCHEMA, S0116_DOCUMENT), "accepted")

    def test_s0167_announced_duty_rates_are_refused(self) -> None:
        self.assertTrue(decide(S0167_FACTS, S0167_SCHEMA, S0167_NARROW))
        self.assertEqual(accepted(S0167_FACTS, S0167_SCHEMA, S0167_NARROW), REFUSED)
        self.assertTrue(decide(S0167_FACTS_2, S0167_SCHEMA, S0167_NARROW_2))

    def test_s0167_invoice_and_hts_excerpt_are_accepted(self) -> None:
        self.assertFalse(decide(S0167_FACTS, S0167_SCHEMA, S0167_DOCUMENT))
        self.assertEqual(accepted(S0167_FACTS, S0167_SCHEMA, S0167_DOCUMENT), "accepted")

    def test_s0052_planned_versus_disbursed_snippets_are_refused(self) -> None:
        self.assertTrue(decide(S0052_FACTS, S0052_SCHEMA, S0052_NARROW))
        self.assertEqual(accepted(S0052_FACTS, S0052_SCHEMA, S0052_NARROW), REFUSED)

    def test_s0052_budget_workbook_and_register_are_accepted(self) -> None:
        self.assertFalse(decide(S0052_FACTS, S0052_SCHEMA, S0052_DOCUMENT))
        self.assertEqual(accepted(S0052_FACTS, S0052_SCHEMA, S0052_DOCUMENT), "accepted")

    def test_s0274_has_value_and_weight_records_are_refused(self) -> None:
        self.assertTrue(decide(S0274_FACTS, S0274_SCHEMA, S0274_NARROW))
        self.assertEqual(accepted(S0274_FACTS, S0274_SCHEMA, S0274_NARROW), REFUSED)

    def test_s0274_codebook_and_raw_file_are_accepted(self) -> None:
        self.assertFalse(decide(S0274_FACTS, S0274_SCHEMA, S0274_DOCUMENT))
        self.assertEqual(accepted(S0274_FACTS, S0274_SCHEMA, S0274_DOCUMENT), "accepted")

    def test_rate_metrics_preextracted_operands_are_refused(self) -> None:
        self.assertTrue(decide(RATE_NARROW_FACTS, RATE_METRICS_SCHEMA, RATE_NARROW))
        self.assertTrue(decide(RATE_NARROW_OUT_FACTS, RATE_METRICS_SCHEMA, RATE_NARROW_OUT_OF))
        self.assertTrue(decide(RATE_NARROW_USING_FACTS, RATE_METRICS_SCHEMA, RATE_NARROW_USING))
        self.assertEqual(accepted(RATE_NARROW_FACTS, RATE_METRICS_SCHEMA, RATE_NARROW), REFUSED)

    def test_rate_metrics_delivery_log_is_accepted(self) -> None:
        self.assertFalse(decide(RATE_NARROW_FACTS, RATE_METRICS_SCHEMA, RATE_DOCUMENT))
        self.assertEqual(accepted(RATE_NARROW_FACTS, RATE_METRICS_SCHEMA, RATE_DOCUMENT), "accepted")


class GateOrderAndExistingFixtures(unittest.TestCase):
    def test_a_document_that_drops_a_fact_still_fails_fact_not_in_input(self) -> None:
        missing = S0167_DOCUMENT.replace("10.0%", "8.0%")
        self.assertEqual(accepted(S0167_FACTS, S0167_SCHEMA, missing), MISSING)

    def test_a_single_numeric_fact_is_not_this_gate(self) -> None:
        self.assertFalse(decide({"numerator": 1344}, {"type": "object", "additionalProperties": False,
                                                     "required": ["numerator"],
                                                     "properties": {"numerator": {"type": "integer"}}},
                                "1,344 of 1,962 units"))
        self.assertEqual(gate({"numerator": 1344}, {"numerator": {"type": "integer"}}, "1,344 of 1,962 units"),
                         "accepted")

    def test_existing_invoice_and_rate_phrases_still_pass(self) -> None:
        self.assertEqual(gate({"discount_pct": 5}, {"discount_pct": PERCENT}, "Paper $12.50, 5% discount, 10% tax"),
                         "accepted")
        self.assertEqual(gate({"lines": [{"quantity": 5, "unit_price": 239.88}]}, {"lines": LINES},
                              "5x Hardware 97 at 239.88"), "accepted")
        self.assertEqual(gate({"kind": "on_time"}, {"kind": KIND},
                              "1344 of 1962 units arrived on or before the promised date"), "accepted")

    def test_dev_and_probe_rate_rows_still_answer(self) -> None:
        filled = rate_rows([DEV_ROW, PROBE_ROW])
        self.assertEqual(len(filled), 2)

    def test_gate_is_named_in_the_scoreboard_and_prompts(self) -> None:
        self.assertIn("preextracted input", GATES)
        self.assertEqual(GATES[GATES.index("fact not in input") + 1], "preextracted input")
        for name in ("spec", "generator_a", "generator_b", "generator_c"):
            with self.subTest(name):
                text = (PROMPTS / f"{name}.md").read_text(encoding="utf-8")
                self.assertIn("preextracted input", text)
                self.assertIn("realistic work artifact", text)


if __name__ == "__main__":
    unittest.main()


S0167_REGISTER = """Port of Tacoma customs entry register, week 47
Entry    Shipment  Importer              Goods                  Entered value  General duty  Add-on tariff
E-4410   LOG-2631  Cedar Bay Supply      copper tubing          USD 8,120.00   3.0%          0.0%
E-4411   LOG-2666  North Harbor Imports  steel fittings, nesoi  USD 27,645.00  10.0%         3.5%
E-4412   LOG-2690  Ridgeway Tools        hand saws              USD 4,310.00   5.5%          1.0%
"""
S0167_PROSE = ("North Harbor Imports booked LOG-2666 through the east port on Tuesday. The broker put the customs value "
               "of the steel fittings at $27,645.00, and the schedule line for those fittings carries a 10.0% general "
               "duty plus a 3.5% additional tariff, which the importer has asked the broker to confirm before release.")
S0167_FORM = ("ENTRY FORM\nShipment ID: LOG-2666\nDeclared value: $27,645.00\nDuty rate: 10.0%\n"
              "Tariff rate: 3.5%\nSigned: broker")


class GeneratorALayouts(unittest.TestCase):
    """generator_a.md names 3 layouts for dev rows and warns that a bare labeled form is refused; both hold."""

    def test_each_named_layout_passes_the_row_gates(self) -> None:
        for name, text in (("register", S0167_REGISTER), ("prose", S0167_PROSE), ("packet", S0167_DOCUMENT)):
            with self.subTest(layout=name):
                self.assertEqual(accepted(S0167_FACTS, S0167_SCHEMA, text), "accepted")

    def test_a_bare_labeled_form_is_refused(self) -> None:
        self.assertTrue(decide(S0167_FACTS, S0167_SCHEMA, S0167_FORM))
        self.assertEqual(accepted(S0167_FACTS, S0167_SCHEMA, S0167_FORM), REFUSED)
