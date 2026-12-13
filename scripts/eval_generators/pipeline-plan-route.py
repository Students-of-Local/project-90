#!/usr/bin/env python3
"""Deterministic heldout generator for the pipeline-plan-route Project 90 skill.

Each source record is a workflow scenario: a request line, the ordered skill chain a
human would use, and a catalog drawn from one description table. The expected plan is
projected from that record (step ids, input_from chain, output keys, checkpoint keys).
The skill and its checker are never imported, run, or consulted.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SEED = 20261213
CASE_COUNT = 17
DECOY_COUNT = 4

DESC = {
    "json-card-extract": "extract labeled fields from free text into one JSON card",
    "datetime-normalize": "normalize a date or time phrase into one RFC 3339 timestamp",
    "csv-table-normalize": "clean a dirty CSV into canonical columns and value formats",
    "formula-calc-engine": "evaluate arithmetic formulas over JSON values and return results",
    "spreadsheet-formula-build": "build spreadsheet row formulas from a header list",
    "editorial-chart-spec": "choose a chart type and encode data into a chart spec",
    "record-reconcile-diff": "compare two record sets and list added, removed, and changed rows",
    "omni-filter-triage": "route a mixed inbox of items into queues by rules",
    "json-repair-validate": "repair malformed JSON and validate it against a schema",
    "branch-name-gen": "create a git branch name from a ticket or issue title",
    "html-head-audit": "audit HTML heading and meta tags",
    "shipping-tracking-extract": "extract carrier and tracking number from shipping text",
    "invoice-extract": "extract invoice number, vendor, and total only from invoice text",
    "crm-lead-qualify": "score a sales lead from company and contact fields",
    "tax-1099-extract": "extract 1099 tax form boxes and amounts",
    "chmod-symbolic-calc": "convert between symbolic and numeric file permission modes",
    "ssh-config-entry": "write an SSH config Host block from connection fields",
}

# (id, request, ordered chain). A human assigns the chain; nothing computes it by running the skill.
SCENARIOS = [
    (
        "heldout-client-intake",
        "Turn the client intake email into a JSON card of labeled fields, then write the consultation date phrase as an RFC 3339 timestamp.",
        ["json-card-extract", "datetime-normalize"],
    ),
    (
        "heldout-order-clean-math-chart",
        "Normalize the messy order export CSV into clean columns, evaluate the discount formulas per row, and encode the monthly totals into a chart spec.",
        ["csv-table-normalize", "formula-calc-engine", "editorial-chart-spec"],
    ),
    (
        "heldout-parcel-log",
        "Read each parcel notice for the carrier and tracking number, fix the broken JSON lines, then convert the promised delivery date phrase into an RFC 3339 timestamp.",
        ["shipping-tracking-extract", "json-repair-validate", "datetime-normalize"],
    ),
    (
        "heldout-ledger-reconcile-chart",
        "Reconcile the two ledger exports and list the added, removed, and changed rows, then encode the difference counts into a chart spec.",
        ["record-reconcile-diff", "editorial-chart-spec"],
    ),
    (
        "heldout-support-queue",
        "Sort the support inbox into queues by rule, extract the labeled fields from each queued ticket into a JSON card, then normalize the promised reply dates into RFC 3339 timestamps.",
        ["omni-filter-triage", "json-card-extract", "datetime-normalize"],
    ),
    (
        "heldout-claims-pipeline",
        "Repair the broken claims JSON export, pull the labeled fields into a JSON card, evaluate the reimbursement formulas, build the summary spreadsheet formulas, and choose a chart type for the totals.",
        [
            "json-repair-validate",
            "json-card-extract",
            "formula-calc-engine",
            "spreadsheet-formula-build",
            "editorial-chart-spec",
        ],
    ),
    (
        "heldout-lead-territory",
        "Score the inbound sales leads from their company and contact fields, then clean the territory roster CSV into canonical columns.",
        ["crm-lead-qualify", "csv-table-normalize"],
    ),
    (
        "heldout-tax-schedule",
        "Pull the 1099 boxes and amounts from the forms, evaluate the total income formulas, then build spreadsheet row formulas for the schedule.",
        ["tax-1099-extract", "formula-calc-engine", "spreadsheet-formula-build"],
    ),
    (
        "heldout-release-prep",
        "Generate a git branch name from the ticket title, then write an SSH config Host block for the build box.",
        ["branch-name-gen", "ssh-config-entry"],
    ),
    (
        "heldout-archive-resume",
        "Fix the corrupted JSON archive, then rewrite the archived deadline phrase as an RFC 3339 timestamp.",
        ["json-repair-validate", "datetime-normalize"],
    ),
    (
        "heldout-inbox-books",
        "Triage the shared inbox into queues by rule, then reconcile the two bookkeeping extracts and list every added, removed, and changed row.",
        ["omni-filter-triage", "record-reconcile-diff"],
    ),
    (
        "heldout-menu-math",
        "Clean the messy menu CSV into canonical columns, evaluate the margin formulas, then build spreadsheet row formulas for the pricing tab.",
        ["csv-table-normalize", "formula-calc-engine", "spreadsheet-formula-build"],
    ),
    (
        "heldout-ticket-card",
        "Extract the labeled fields from the help-desk email into a JSON card, repair the malformed JSON payload, then normalize the escalation deadline phrase into an RFC 3339 timestamp.",
        ["json-card-extract", "json-repair-validate", "datetime-normalize"],
    ),
    (
        "heldout-shipping-chart",
        "Extract the carrier and tracking number from the delivery notices, then choose a chart type and encode the on-time counts into a chart spec.",
        ["shipping-tracking-extract", "editorial-chart-spec"],
    ),
    (
        "heldout-audit-then-branch",
        "Audit the HTML heading tags in the report, then generate a git branch name from the follow-up ticket title.",
        ["html-head-audit", "branch-name-gen"],
    ),
    (
        "heldout-permissions-handoff",
        "Convert the symbolic file permission modes to numeric, then write an SSH config Host block from the connection fields.",
        ["chmod-symbolic-calc", "ssh-config-entry"],
    ),
    (
        "heldout-invoice-register",
        "Pull the labeled fields from the invoice email into a JSON card, evaluate the line total formulas, then build spreadsheet row formulas for the register.",
        ["json-card-extract", "formula-calc-engine", "spreadsheet-formula-build"],
    ),
]


def expected_plan(chain: list[str]) -> dict:
    step_ids = [f"s{i + 1}" for i in range(len(chain))]
    input_from = ["user_input"] + step_ids[:-1]
    output_keys = [f"{sid}_out" for sid in step_ids]
    return {
        "skills": list(chain),
        "input_from": input_from,
        "output_keys": output_keys,
        "checkpoint_keys": output_keys,
    }


def catalog_for(index: int, chain: list[str]) -> list[str]:
    pool = [sid for sid in DESC if sid not in chain]
    chosen: list[str] = []
    cursor = (index * 3) % len(pool)
    while len(chosen) < DECOY_COUNT and len(chosen) < len(pool):
        candidate = pool[cursor % len(pool)]
        if candidate not in chosen:
            chosen.append(candidate)
        cursor += 1
    return sorted(set(chain) | set(chosen))


def build(count: int = CASE_COUNT) -> list[dict]:
    rows: list[dict] = []
    for index in range(count):
        cid, request, chain = SCENARIOS[index % len(SCENARIOS)]
        suffix = "" if index < len(SCENARIOS) else f"-{index // len(SCENARIOS) + 1}"
        catalog = catalog_for(index, chain)
        lines = [f"REQUEST: {request}", "CATALOG:"]
        lines.extend(f"- {sid}: {DESC[sid]}" for sid in catalog)
        rows.append(
            {
                "id": cid + suffix,
                "input": "\n".join(lines),
                "expected": expected_plan(chain),
            }
        )
    return rows


def self_check(rows: list[dict]) -> None:
    assert len(rows) >= 15
    for row in rows:
        chain = row["expected"]["skills"]
        assert 2 <= len(chain) <= 5, row["id"]
        assert len(set(chain)) == len(chain), row["id"]
        catalog = {
            line[2:].split(":", 1)[0]
            for line in row["input"].splitlines()
            if line.startswith("- ")
        }
        assert set(chain) <= catalog, row["id"]
        assert all(sid in catalog for sid in chain), row["id"]
        assert row["expected"]["checkpoint_keys"] == row["expected"]["output_keys"], (
            row["id"]
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--count", type=int, default=CASE_COUNT)
    args = ap.parse_args()
    out = (
        Path(args.out)
        if args.out
        else Path(__file__).resolve().parents[2]
        / "skills"
        / "pipeline-plan-route"
        / "evals"
        / "heldout.jsonl"
    )
    rows = build(args.count)
    self_check(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} heldout cases to {out}")


if __name__ == "__main__":
    main()
