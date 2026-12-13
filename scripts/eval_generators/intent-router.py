#!/usr/bin/env python3
"""Deterministic generator for intent-router heldout cases.

Each case is a hand-recorded routing record: a request, the CHOICES card, the matched skills and
the primary skill. The expected route is computed from that record alone (CHOICES order, one entry
per matched skill, primary marked highest confidence), never by running the skill or reading dev.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = ROOT / "skills" / "intent-router" / "evals"

CHART = ("chart-builder", "chart/plot/graph")
SHEET = ("spreadsheet-builder", "xlsx/workbook")
CSV = ("csv-table-normalize", "clean csv")
INVOICE = ("invoice-extract", "invoice/receipt")
JSONR = ("json-repair-validate", "broken json")
DT = ("datetime-normalize", "date/time format")
SHIP = ("shipping-tracking-extract", "tracking number/carrier")
BRANCH = ("branch-name-gen", "branch name/slug")
COMMIT = ("conventional-commit", "commit message")
SSH = ("ssh-config-entry", "ssh host block")

# (request, CHOICES in card order, matched skills in CHOICES order, primary skill)
CASES: list[tuple[str, list[tuple[str, str]], list[str], str]] = [
    (
        "plot the monthly signups as a line chart",
        [CHART, SHEET],
        ["chart-builder"],
        "chart-builder",
    ),
    (
        "put these totals into an xlsx workbook",
        [SHEET, CHART],
        ["spreadsheet-builder"],
        "spreadsheet-builder",
    ),
    (
        "normalize this csv so every row has the same columns",
        [CSV, SHEET],
        ["csv-table-normalize"],
        "csv-table-normalize",
    ),
    (
        "read this receipt and give me the vendor and total as json",
        [INVOICE, CSV],
        ["invoice-extract"],
        "invoice-extract",
    ),
    (
        "fix the malformed json in this config file",
        [JSONR, DT],
        ["json-repair-validate"],
        "json-repair-validate",
    ),
    (
        "convert these timestamps to UTC",
        [DT, JSONR],
        ["datetime-normalize"],
        "datetime-normalize",
    ),
    (
        "get the carrier and tracking number off this label",
        [SHIP, INVOICE],
        ["shipping-tracking-extract"],
        "shipping-tracking-extract",
    ),
    (
        "give me a git branch slug for ticket OPS-77",
        [BRANCH, COMMIT],
        ["branch-name-gen"],
        "branch-name-gen",
    ),
    (
        "turn this diff into a conventional commit message",
        [COMMIT, BRANCH],
        ["conventional-commit"],
        "conventional-commit",
    ),
    (
        "add a host block to my ssh config",
        [SSH, CSV],
        ["ssh-config-entry"],
        "ssh-config-entry",
    ),
    (
        "draw a bar chart of quarterly revenue and then put the same numbers into an xlsx workbook",
        [SHEET, CHART],
        ["spreadsheet-builder", "chart-builder"],
        "chart-builder",
    ),
    (
        "clean this csv table and then repair the broken json metadata file",
        [JSONR, CSV],
        ["json-repair-validate", "csv-table-normalize"],
        "csv-table-normalize",
    ),
    (
        "pull the line items out of this invoice and normalize its dates to YYYY-MM-DD",
        [DT, INVOICE],
        ["datetime-normalize", "invoice-extract"],
        "invoice-extract",
    ),
    (
        "read the tracking number off this label and put it into a workbook",
        [SHIP, SHEET],
        ["shipping-tracking-extract", "spreadsheet-builder"],
        "shipping-tracking-extract",
    ),
    (
        "write a commit message for this diff, name a branch for ticket OPS-12, and add an ssh host block for the new server",
        [BRANCH, SSH, COMMIT],
        ["branch-name-gen", "ssh-config-entry", "conventional-commit"],
        "conventional-commit",
    ),
    (
        "fix this broken json, convert its date fields to ISO dates, and plot the result as a bar chart",
        [CHART, JSONR, DT],
        ["chart-builder", "json-repair-validate", "datetime-normalize"],
        "json-repair-validate",
    ),
]


def build_case(
    index: int, entry: tuple[str, list[tuple[str, str]], list[str], str]
) -> dict[str, Any]:
    request, choices, matched, primary = entry
    choice_skills = [skill for skill, _when in choices]
    assert request.strip(), "request is empty"
    assert len(choice_skills) == len(set(choice_skills)), "CHOICES repeats a skill"
    assert matched, "matched is empty"
    assert len(matched) == len(set(matched)), "matched repeats a skill"
    assert set(matched) <= set(choice_skills), "matched is not a subset of CHOICES"
    assert primary in matched, "primary is not in matched"
    assert matched == [skill for skill in choice_skills if skill in matched], (
        "matched is not in CHOICES order"
    )
    route = [
        {"skill": skill, "confidence": 0.95 if skill == primary else 0.90}
        for skill in matched
    ]
    expected = {"route": route, "primary": primary, "multi_step": len(matched) >= 2}
    payload = {
        "REQUEST": request,
        "CHOICES": [{"skill": skill, "when": when} for skill, when in choices],
    }
    return {
        "id": f"heldout-{index:02d}",
        "input": json.dumps(payload, ensure_ascii=False),
        "expected": expected,
    }


def build_cases() -> list[dict[str, Any]]:
    cases = [build_case(index, entry) for index, entry in enumerate(CASES, start=1)]
    assert 14 <= len(cases) <= 18, "heldout must hold 14 to 18 cases"
    assert len({case["input"] for case in cases}) == len(cases), (
        "duplicate heldout inputs"
    )
    return cases


def main() -> None:
    cases = build_cases()
    EVALS_DIR.mkdir(parents=True, exist_ok=True)
    target = EVALS_DIR / "heldout.jsonl"
    target.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {target} ({len(cases)} cases)")


if __name__ == "__main__":
    main()
