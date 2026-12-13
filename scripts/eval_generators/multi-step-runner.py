#!/usr/bin/env python3
"""Deterministic generator for the multi-step-runner heldout split.

Each record is a composite request (goal, starting artifact, workdir, ordered certified skills,
one output file per skill). The expected plan is built here by applying the documented rules
directly to the record: one step per skill in order, produces = workdir + "/" + outputs[i],
step 1 reads the starting artifact, every later step reads the previous step's artifact, the two
fixed verify lines, and resume = workdir + "/state.json".

The expected value is never produced by running the skill, its renderer, or its checker.
Writes skills/multi-step-runner/evals/heldout.jsonl.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "skills" / "multi-step-runner" / "evals" / "heldout.jsonl"

VERIFY = ["check each step's artifact exists", "re-run the final checker"]

# (case id, goal, inputs, workdir, skills, outputs)
RECORDS: list[tuple[str, str, dict[str, str], str, list[str], list[str]]] = [
    (
        "held-csv-chart-region",
        "clean the regional sales export, then chart revenue by region",
        {"csv": "/tmp/intake/2026-10/regional-sales.csv"},
        "/tmp/runs/regional-chart",
        ["csv-table-normalize", "chart-builder"],
        ["regional-sales.csv", "revenue-by-region.png"],
    ),
    (
        "held-chart-report-signups",
        "chart weekly signups, then write the growth readout",
        {"series": "/srv/analytics/signups-weekly.json"},
        "/srv/runs/signups-readout",
        ["chart-builder", "report-builder"],
        ["signups-weekly.png", "growth-readout.md"],
    ),
    (
        "held-invoice-sheet",
        "pull the vendor invoice, then build the payables workbook",
        {"pdf": "/tmp/ap/inbox/vendor-88213.pdf"},
        "/tmp/runs/ap-vendor",
        ["invoice-extract", "spreadsheet-builder"],
        ["vendor-88213.json", "payables.xlsx"],
    ),
    (
        "held-json-repair-csv",
        "repair the broken JSON export, then flatten it to a clean CSV",
        {"json": "/tmp/exports/broken-orders.json"},
        "/tmp/runs/orders-flatten",
        ["json-repair-validate", "csv-table-normalize"],
        ["orders.json", "orders.csv"],
    ),
    (
        "held-invoice-formula-sheet",
        "extract the invoice, compute the line totals, then assemble the workbook",
        {"pdf": "/tmp/ap/inbox/harbor-4471.pdf"},
        "/tmp/runs/harbor-ap",
        ["invoice-extract", "formula-builder", "spreadsheet-builder"],
        ["harbor-4471.json", "line-totals.json", "harbor-ap.xlsx"],
    ),
    (
        "held-csv-chart-report-q3",
        "tidy the Q3 pipeline export, chart it, then write the review",
        {"csv": "/srv/crm/export/q3-pipeline.csv"},
        "/srv/runs/q3-review",
        ["csv-table-normalize", "chart-builder", "report-builder"],
        ["q3-pipeline.csv", "pipeline-stage.png", "q3-review.md"],
    ),
    (
        "held-json-formula-sheet",
        "extract the lead cards, compute the score totals, then build the tracker",
        {"notes": "/tmp/intake/lead-cards.md"},
        "/tmp/runs/lead-tracker",
        ["json-card-extract", "formula-builder", "spreadsheet-builder"],
        ["lead-cards.json", "score-totals.json", "lead-tracker.xlsx"],
    ),
    (
        "held-dates-csv-chart",
        "normalize the send dates, clean the table, then chart the cadence",
        {"csv": "/tmp/campaign/raw-sends.csv"},
        "/tmp/runs/send-cadence",
        ["datetime-normalize", "csv-table-normalize", "chart-builder"],
        ["send-dates.csv", "sends.csv", "send-cadence.png"],
    ),
    (
        "held-1099-formula-sheet",
        "pull the 1099 totals, compute the withholding, then build the filing workbook",
        {"scan": "/tmp/tax/1099-nec-2026.json"},
        "/tmp/runs/1099-filing",
        ["tax-1099-extract", "formula-builder", "spreadsheet-builder"],
        ["1099-nec-2026.json", "withholding.json", "filing.xlsx"],
    ),
    (
        "held-shipping-csv-report",
        "extract the tracking events, clean the table, then write the carrier report",
        {"page": "/tmp/carrier/tracking-1z999.html"},
        "/tmp/runs/carrier-report",
        ["shipping-tracking-extract", "csv-table-normalize", "report-builder"],
        ["tracking-events.json", "tracking-events.csv", "carrier-report.md"],
    ),
    (
        "held-ap-full-chain",
        "extract the invoice, total it, build the workbook, then write the summary",
        {"pdf": "/tmp/ap/inbox/meridian-2026-09.pdf"},
        "/tmp/runs/meridian-ap",
        ["invoice-extract", "formula-builder", "spreadsheet-builder", "report-builder"],
        [
            "meridian-2026-09.json",
            "meridian-totals.json",
            "meridian-ap.xlsx",
            "meridian-summary.md",
        ],
    ),
    (
        "held-json-csv-chart-report",
        "extract the cohort cards, clean the table, chart retention, then write the memo",
        {"notes": "/srv/growth/cohort-notes.md"},
        "/srv/runs/cohort-memo",
        ["json-card-extract", "csv-table-normalize", "chart-builder", "report-builder"],
        ["cohorts.json", "cohorts.csv", "retention.png", "cohort-memo.md"],
    ),
    (
        "held-invoice-repair-sheet-report",
        "extract the invoice, repair the JSON, build the workbook, then write the note",
        {"pdf": "/tmp/ap/inbox/northline-778.pdf"},
        "/tmp/runs/northline-ap",
        [
            "invoice-extract",
            "json-repair-validate",
            "spreadsheet-builder",
            "report-builder",
        ],
        [
            "northline-778.json",
            "northline-778-fixed.json",
            "northline.xlsx",
            "northline-note.md",
        ],
    ),
    (
        "held-dates-csv-formula-sheet",
        "normalize the enrollment dates, clean the roster, compute the counts, then build the roster workbook",
        {"csv": "/srv/registrar/enrollment-raw.csv"},
        "/srv/runs/enrollment-roster",
        [
            "datetime-normalize",
            "csv-table-normalize",
            "formula-builder",
            "spreadsheet-builder",
        ],
        [
            "enrollment-dates.csv",
            "enrollment.csv",
            "counts.json",
            "enrollment-roster.xlsx",
        ],
    ),
    (
        "held-five-step-ap",
        "extract the invoice, clean the table, total the lines, build the workbook, then write the summary",
        {"pdf": "/srv/finance/inbox/atlas-4410.pdf"},
        "/srv/runs/atlas-ap",
        [
            "invoice-extract",
            "csv-table-normalize",
            "formula-builder",
            "spreadsheet-builder",
            "report-builder",
        ],
        [
            "atlas-4410.json",
            "atlas-4410.csv",
            "atlas-totals.json",
            "atlas-ap.xlsx",
            "atlas-summary.md",
        ],
    ),
    (
        "held-five-step-tax",
        "pull the 1099 totals, clean the table, chart the payments, build the workbook, then write the memo",
        {"scan": "/srv/tax/2026/1099-nec-batch.json"},
        "/srv/runs/1099-batch",
        [
            "tax-1099-extract",
            "csv-table-normalize",
            "chart-builder",
            "spreadsheet-builder",
            "report-builder",
        ],
        [
            "1099-nec-batch.json",
            "1099-nec-batch.csv",
            "payments.png",
            "1099-batch.xlsx",
            "1099-memo.md",
        ],
    ),
]


def join(base: str, name: str) -> str:
    return base.rstrip("/") + "/" + name


def build_plan(
    source: str, workdir: str, skills: list[str], outputs: list[str]
) -> dict:
    """Apply the documented rules to one record. No skill code is executed."""
    steps = []
    for index, skill in enumerate(skills):
        upstream = source if index == 0 else join(workdir, outputs[index - 1])
        steps.append(
            {
                "n": index + 1,
                "skill": skill,
                "input": {"source": upstream},
                "produces": [join(workdir, outputs[index])],
            }
        )
    return {
        "steps": steps,
        "verify": list(VERIFY),
        "resume": join(workdir, "state.json"),
    }


def build_case(
    record: tuple[str, str, dict[str, str], str, list[str], list[str]],
) -> dict:
    case_id, goal, inputs, workdir, skills, outputs = record
    if len(skills) != len(outputs):
        raise ValueError(f"{case_id}: {len(skills)} skills but {len(outputs)} outputs")
    if len(set(skills)) != len(skills):
        raise ValueError(f"{case_id}: a skill is listed twice")
    if len(set(outputs)) != len(outputs):
        raise ValueError(f"{case_id}: an output file name is repeated")
    if len(inputs) != 1:
        raise ValueError(f"{case_id}: exactly one starting artifact is allowed")
    if not workdir.startswith("/") or workdir.endswith("/"):
        raise ValueError(f"{case_id}: workdir must be absolute with no trailing slash")
    source = next(iter(inputs.values()))
    request = {
        "goal": goal,
        "inputs": dict(inputs),
        "workdir": workdir,
        "skills": list(skills),
        "outputs": list(outputs),
    }
    return {
        "id": case_id,
        "input": json.dumps(request, ensure_ascii=False),
        "expected": build_plan(source, workdir, list(skills), list(outputs)),
    }


def main() -> int:
    cases = [build_case(record) for record in RECORDS]
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate heldout case ids")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(cases)} heldout cases to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
