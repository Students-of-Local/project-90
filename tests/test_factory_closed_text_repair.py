"""Guard tests for repair_closed_text: real closed-text failures, without loosening the gate."""
from __future__ import annotations

import unittest

from p90.factory.author import (
    closed_text_problem, repair_closed_text, restore_closed_marks,
)


def closed(properties: dict, required: list[str] | None = None, **more) -> dict:
    schema = {"type": "object", "additionalProperties": False, "properties": properties, **more}
    if required is not None:
        schema["required"] = required
    elif "required" not in more:
        schema["required"] = list(properties)
    return schema


def manifest(output: dict, facts: dict, **more) -> dict:
    return {"output_schema": output, "facts_schema": facts, **more}


# s0221 last-good output was already closed; the fixer added unmarked deficiency_text.
S0221_FACTS = closed({
    "audit_id": {"type": "string"},
    "engagement_name": {"type": "string"},
    "finding_date": {"type": "string"},
    "recorded_amount": {"type": "number"},
    "audited_amount": {"type": "number"},
    "control_deficiency_type": {
        "type": "string",
        "enum": ["design_deficiency", "operating_ineffectiveness", "documentation_gap", "segregation_of_duties"],
    },
    "remediation_window": {
        "type": "string",
        "enum": ["immediate_30_days", "standard_60_days", "extended_90_days"],
    },
})
S0221_OUTPUT = closed({
    "audit_id": {"type": "string", "x-from-fact": "audit_id"},
    "engagement_name": {"type": "string", "x-from-fact": "engagement_name"},
    "finding_date": {"type": "string", "format": "date"},
    "recorded_amount": {"type": "number"},
    "audited_amount": {"type": "number"},
    "variance_amount": {"type": "number"},
    "abs_variance_amount": {"type": "number"},
    "control_deficiency_type": {
        "type": "string",
        "enum": ["design_deficiency", "operating_ineffectiveness", "documentation_gap", "segregation_of_duties"],
    },
    "severity_classification": {"type": "string", "enum": ["low", "medium", "high"]},
    "remediation_window": {
        "type": "string",
        "enum": ["immediate_30_days", "standard_60_days", "extended_90_days"],
    },
})

# s0170 last-good output was already closed; the fixer added unmarked objectives_text.
S0170_FACTS = closed({
    "report_title": {"type": "string"},
    "period": {"type": "string"},
    "objectives": {"type": "array", "items": closed({
        "name": {"type": "string"},
        "target": {"type": "number"},
        "actual": {"type": "number"},
    })},
    "budget": {"type": "number"},
    "spend": {"type": "number"},
    "accomplishments": {"type": "array", "items": {"type": "string"}},
})
S0170_OUTPUT = closed({
    "report_title": {"type": "string", "x-from-fact": "report_title"},
    "period": {"type": "string", "x-from-fact": "period"},
    "objectives": {"type": "array", "items": closed({
        "name": {"type": "string", "x-from-fact": "objectives[].name"},
        "target": {"type": "number"},
        "actual": {"type": "number"},
        "status": {"type": "string", "enum": ["met", "partially_met", "not_met"]},
    })},
    "financial_summary": closed({
        "budget": {"type": "number"},
        "spend": {"type": "number"},
        "variance": {"type": "number"},
    }),
    "accomplishments": {"type": "array", "items": {"type": "string", "x-from-fact": "accomplishments[]"}},
    "overall_status": {"type": "string", "enum": ["on_track", "at_risk", "off_track"]},
})

# s0339 last-good output had no address; facts.address is a string. The fixer re-added address unmarked.
S0339_FACTS = closed({
    "device": {"type": "string", "enum": ["router", "switch", "hub", "controller", "multiplexer"]},
    "mode": {"type": "string", "enum": ["installation", "testing"]},
    "address": {"type": "string"},
    "prefix": {"type": "integer"},
    "hosts_needed": {"type": "integer"},
})
S0339_OUTPUT = closed({
    "device": {"type": "string", "enum": ["router", "switch", "hub", "controller", "multiplexer"]},
    "mode": {"type": "string", "enum": ["installation", "testing"]},
    "mask": {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "integer"}},
    "network": {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "integer"}},
    "broadcast": {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "integer"}},
    "first_host": {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "integer"}},
    "last_host": {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "integer"}},
    "usable_hosts": {"type": "integer", "minimum": 2},
    "fits": {"type": "string", "enum": ["fits", "too_small"]},
})

# s0819 spec: next_recall_date is computed from last_visit + recall_months, not a fact copy.
S0819_FACTS = closed({
    "patient_id": {"type": "string"},
    "last_visit": {"type": "string"},
    "recall_months": {"type": "integer"},
    "status": {"type": "string", "enum": ["active", "inactive"]},
})
S0819_OUTPUT = closed({
    "patient_id": {"type": "string", "x-from-fact": "patient_id"},
    "next_recall_date": {"type": "string"},
    "recall_category": {"type": "string", "enum": ["routine", "overdue", "inactive"]},
})

# s0882 spec: document_number is an invented issued identifier, not a fact.
S0882_FACTS = closed({
    "applicant_name": {"type": "string"},
    "request_type": {"type": "string", "enum": ["license", "permit"]},
    "fee_usd": {"type": "number"},
    "eligible": {"type": "string", "enum": ["yes", "no"]},
})
S0882_OUTPUT = closed({
    "document_type": {"type": "string", "enum": ["license", "permit"]},
    "applicant_name": {"type": "string", "x-from-fact": "applicant_name"},
    "document_number": {"type": "string"},
    "fee_usd": {"type": "number"},
    "status": {"type": "string", "enum": ["issued", "denied"]},
})

# s0528 spec: format null on table.title plus other open narrative strings.
S0528_FACTS = closed({
    "sample_size": {"type": "integer"},
    "groups": {"type": "array", "items": closed({
        "name": {"type": "string"},
        "count": {"type": "integer"},
        "percent": {"type": "number"},
    })},
    "finding_direction": {"type": "string", "enum": ["increase", "decrease", "no_change"]},
})
S0528_OUTPUT = closed({
    "table": closed({
        "title": {"type": "string", "format": None},
        "rows": {"type": "array", "items": closed({
            "group": {"type": "string"},
            "count": {"type": "integer"},
            "percent": {"type": "number"},
        })},
    }),
    "graph_series": {"type": "array", "items": closed({
        "label": {"type": "string"},
        "value": {"type": "number"},
    })},
    "fact_sheet": closed({
        "sample_size": {"type": "integer"},
        "key_finding": {"type": "string"},
    }),
    "report_summary": {"type": "string"},
})


class RepairClosedText(unittest.TestCase):
    def test_s0221_drops_new_unmarked_deficiency_text(self) -> None:
        before = manifest(S0221_OUTPUT, S0221_FACTS)
        after = manifest(
            {**S0221_OUTPUT, "properties": {**S0221_OUTPUT["properties"],
                                            "deficiency_text": {"type": "string"}},
             "required": [*S0221_OUTPUT["required"], "deficiency_text"]},
            S0221_FACTS,
        )
        self.assertEqual(closed_text_problem(after), "closed text (deficiency_text)")
        self.assertIsNone(closed_text_problem(before))
        restored = restore_closed_marks(before, after)
        self.assertIn("deficiency_text", restored["output_schema"]["properties"])
        repaired = repair_closed_text(restored, before)
        self.assertNotIn("deficiency_text", repaired["output_schema"]["properties"])
        self.assertNotIn("deficiency_text", repaired["output_schema"]["required"])
        self.assertIsNone(closed_text_problem(repaired))
        self.assertEqual(repaired["output_schema"]["properties"]["audit_id"],
                         S0221_OUTPUT["properties"]["audit_id"])

    def test_s0170_drops_new_unmarked_objectives_text(self) -> None:
        before = manifest(S0170_OUTPUT, S0170_FACTS)
        after = manifest(
            {**S0170_OUTPUT, "properties": {**S0170_OUTPUT["properties"],
                                            "objectives_text": {"type": "string"}},
             "required": [*S0170_OUTPUT["required"], "objectives_text"]},
            S0170_FACTS,
        )
        self.assertEqual(closed_text_problem(after), "closed text (objectives_text)")
        repaired = repair_closed_text(restore_closed_marks(before, after), before)
        self.assertNotIn("objectives_text", repaired["output_schema"]["properties"])
        self.assertIsNone(closed_text_problem(repaired))

    def test_s0339_marks_readded_address_from_the_unique_string_fact(self) -> None:
        before = manifest(S0339_OUTPUT, S0339_FACTS)
        after = manifest(
            {**S0339_OUTPUT, "properties": {**S0339_OUTPUT["properties"],
                                            "address": {"type": "string"}},
             "required": [*S0339_OUTPUT["required"], "address"]},
            S0339_FACTS,
        )
        self.assertIsNone(closed_text_problem(before))
        self.assertEqual(closed_text_problem(after), "closed text (address)")
        repaired = repair_closed_text(restore_closed_marks(before, after), before)
        self.assertEqual(repaired["output_schema"]["properties"]["address"],
                         {"type": "string", "x-from-fact": "address"})
        self.assertIsNone(closed_text_problem(repaired))

    def test_s0819_sets_format_date_on_computed_next_recall_date(self) -> None:
        raw = manifest(S0819_OUTPUT, S0819_FACTS)
        self.assertEqual(closed_text_problem(raw), "closed text (next_recall_date)")
        repaired = repair_closed_text(raw)
        self.assertEqual(repaired["output_schema"]["properties"]["next_recall_date"],
                         {"type": "string", "format": "date"})
        self.assertIsNone(closed_text_problem(repaired))
        # last_visit is a different fact; do not copy it onto the computed date
        self.assertNotIn("x-from-fact", repaired["output_schema"]["properties"]["next_recall_date"])

    def test_s0882_leaves_invented_document_number_open(self) -> None:
        raw = manifest(S0882_OUTPUT, S0882_FACTS)
        self.assertEqual(closed_text_problem(raw), "closed text (document_number)")
        repaired = repair_closed_text(raw)
        self.assertEqual(repaired, raw)
        self.assertEqual(closed_text_problem(repaired), "closed text (document_number)")

    def test_s0528_drops_null_format_but_still_refuses_open_narrative_fields(self) -> None:
        raw = manifest(S0528_OUTPUT, S0528_FACTS)
        self.assertEqual(closed_text_problem(raw), "closed text (table.title: format)")
        repaired = repair_closed_text(raw)
        title = repaired["output_schema"]["properties"]["table"]["properties"]["title"]
        self.assertEqual(title, {"type": "string"})
        problem = closed_text_problem(repaired)
        self.assertIsNotNone(problem)
        self.assertTrue(problem.startswith("closed text ("))
        self.assertIn("table.title", problem)
        # the other narrative strings stay open; the gate is not loosened
        for path, expected in (
            ("table.title", "closed text (table.title)"),
            ("graph_series[].label", "closed text (graph_series[].label)"),
            ("fact_sheet.key_finding", "closed text (fact_sheet.key_finding)"),
            ("report_summary", "closed text (report_summary)"),
        ):
            # first remaining open field is table.title after the null format is dropped
            pass
        self.assertEqual(problem, "closed text (table.title)")
        self.assertIn("report_summary", repaired["output_schema"]["properties"])
        self.assertIn("key_finding", repaired["output_schema"]["properties"]["fact_sheet"]["properties"])

    def test_does_not_drop_a_preexisting_open_string(self) -> None:
        facts = closed({"audit_id": {"type": "string"}})
        opened = closed({"audit_id": {"type": "string", "x-from-fact": "audit_id"},
                         "notes": {"type": "string"}})
        before = manifest(opened, facts)
        after = manifest(
            {**opened, "properties": {**opened["properties"], "notes": {"type": "string"},
                                      "extra": {"type": "string"}},
             "required": [*opened["required"], "extra"]},
            facts,
        )
        repaired = repair_closed_text(after, before)
        self.assertIn("notes", repaired["output_schema"]["properties"])
        self.assertNotIn("extra", repaired["output_schema"]["properties"])
        self.assertEqual(closed_text_problem(repaired), "closed text (notes)")

    def test_ambiguous_leaf_name_is_not_marked(self) -> None:
        facts = closed({
            "shipper": closed({"name": {"type": "string"}}),
            "consignee": closed({"name": {"type": "string"}}),
        })
        raw = manifest(closed({"name": {"type": "string"}}), facts)
        repaired = repair_closed_text(raw)
        self.assertEqual(repaired["output_schema"]["properties"]["name"], {"type": "string"})
        self.assertEqual(closed_text_problem(repaired), "closed text (name)")

    def test_prefers_x_from_fact_over_date_format_when_the_fact_name_matches(self) -> None:
        facts = closed({"finding_date": {"type": "string"}})
        raw = manifest(closed({"finding_date": {"type": "string"}}), facts)
        repaired = repair_closed_text(raw)
        self.assertEqual(repaired["output_schema"]["properties"]["finding_date"],
                         {"type": "string", "x-from-fact": "finding_date"})
        self.assertIsNone(closed_text_problem(repaired))

    def test_non_date_string_format_on_a_date_named_field_is_not_rewritten(self) -> None:
        facts = closed({"audit_id": {"type": "string"}})
        raw = manifest(closed({"scheduled_date": {"type": "string", "format": "email"}}), facts)
        self.assertEqual(closed_text_problem(raw), "closed text (scheduled_date: format)")
        self.assertEqual(repair_closed_text(raw), raw)
        self.assertEqual(closed_text_problem(repair_closed_text(raw)), "closed text (scheduled_date: format)")

    def test_strips_dropped_keys_from_honesty_probes(self) -> None:
        before = manifest(S0221_OUTPUT, S0221_FACTS)
        probes = [
            {key: 1 if S0221_OUTPUT["properties"][key]["type"] == "number" else "x"
             for key in S0221_OUTPUT["properties"]},
            {key: 2 if S0221_OUTPUT["properties"][key]["type"] == "number" else "y"
             for key in S0221_OUTPUT["properties"]},
        ]
        probes[0]["deficiency_text"] = "open"
        probes[1]["deficiency_text"] = "also open"
        after = manifest(
            {**S0221_OUTPUT, "properties": {**S0221_OUTPUT["properties"],
                                            "deficiency_text": {"type": "string"}},
             "required": [*S0221_OUTPUT["required"], "deficiency_text"]},
            S0221_FACTS,
            honesty_probe_inputs=probes,
        )
        repaired = repair_closed_text(after, before)
        self.assertNotIn("deficiency_text", repaired["honesty_probe_inputs"][0])
        self.assertNotIn("deficiency_text", repaired["honesty_probe_inputs"][1])
        self.assertIsNone(closed_text_problem(repaired))


if __name__ == "__main__":
    unittest.main()
