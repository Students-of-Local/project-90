"""The P90 dispatcher must route common intents to the right engine, and say when it is missing."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "p90_dispatch", ROOT / "skill" / "scripts" / "dispatch.py"
)
assert SPEC is not None and SPEC.loader is not None
dispatch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dispatch)


class DispatchRoutes(unittest.TestCase):
    def route(self, query: str) -> dict:
        return dispatch.route(query, ROOT)

    def test_chart(self) -> None:
        self.assertEqual(
            self.route("make a chart of revenue by region")["skill"], "chart-builder"
        )

    def test_csv(self) -> None:
        self.assertEqual(
            self.route("clean this dirty csv")["skill"], "csv-table-normalize"
        )

    def test_calculation(self) -> None:
        self.assertEqual(
            self.route("prorate the annual fee for 47 days")["skill"],
            "business-formula-calc",
        )

    def test_reconcile(self) -> None:
        self.assertEqual(
            self.route("reconcile the bank csv against the ledger")["skill"],
            "record-match-reconcile",
        )

    def test_schema_map(self) -> None:
        self.assertEqual(
            self.route("map crm import fields to the target schema")["skill"],
            "schema-field-map",
        )

    def test_policy(self) -> None:
        self.assertEqual(
            self.route("check the expense policy against the rules")["skill"],
            "policy-rule-audit",
        )

    def test_extract(self) -> None:
        self.assertEqual(
            self.route("extract invoice fields from this email")["skill"],
            "json-card-extract",
        )

    def test_find(self) -> None:
        self.assertEqual(
            self.route("find the renewal notice in the contracts")["skill"], "doc-find"
        )

    def test_spreadsheet(self) -> None:
        self.assertEqual(
            self.route("build an xlsx workbook with formulas")["skill"],
            "spreadsheet-builder",
        )

    def test_multi_step(self) -> None:
        self.assertEqual(
            self.route("make a chart then build a workbook")["skill"],
            "multi-step-runner",
        )

    def test_data_question(self) -> None:
        self.assertEqual(
            self.route("how many orders by region")["skill"], "dataset-query"
        )

    def test_card_shape(self) -> None:
        card = self.route("extract invoice fields from this email")
        for key in (
            "tool",
            "query",
            "task_id",
            "mechanism",
            "skill",
            "skill_path",
            "available",
            "rule",
        ):
            self.assertIn(key, card)
        self.assertTrue(card["skill_path"].endswith("/SKILL.md"))


if __name__ == "__main__":
    unittest.main()
