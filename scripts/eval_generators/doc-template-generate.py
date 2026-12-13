#!/usr/bin/env python3
"""Deterministic heldout generator for the doc-template-generate Project 90 skill.

Each case is a source record: a real-world document brief (type, title, date, owner,
status, one summary fact, three or four facts, two or three action items). The
generator renders the brief text from that record and computes `expected` directly
from the record with its own local keyword extractor. It never imports or runs the
skill, its checker, or its renderer.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = ROOT / "skills" / "doc-template-generate" / "evals"

STOP = {
    "this",
    "that",
    "these",
    "those",
    "with",
    "from",
    "have",
    "has",
    "had",
    "will",
    "were",
    "was",
    "are",
    "and",
    "the",
    "for",
    "into",
    "over",
    "under",
    "until",
    "after",
    "before",
    "when",
    "they",
    "their",
    "them",
    "there",
    "then",
    "than",
    "also",
    "both",
    "each",
    "only",
    "more",
    "most",
    "must",
    "shall",
    "should",
    "could",
    "would",
    "about",
    "above",
    "below",
    "across",
    "again",
    "once",
    "every",
    "some",
    "such",
    "very",
    "just",
    "been",
    "being",
    "does",
    "done",
    "its",
    "our",
    "out",
    "off",
    "per",
    "via",
    "all",
    "any",
    "tells",
    "tell",
    "took",
    "made",
    "make",
    "like",
    "keep",
    "kept",
    "here",
    "what",
    "which",
    "while",
    "where",
    "within",
    "without",
}


def keys(text: str, limit: int = 4) -> list[str]:
    """Distinctive match keys: up to two numbers first, then content-word prefixes."""
    toks = re.findall(r"[a-z0-9]+", text.casefold())
    out: list[str] = ["kw:" + t for t in toks if t.isdigit() and len(t) >= 2][:2]
    for tok in toks:
        if len(tok) < 4 or tok in STOP or tok.isdigit():
            continue
        key = "kw:" + tok[:5]
        if key not in out:
            out.append(key)
        if len(out) == limit:
            break
    return out


def record(
    case_id: str,
    doc_type: str,
    type_phrase: str,
    title: str,
    date: str,
    owner: str,
    status: str,
    summary: str,
    bullets: list[str],
    actions: list[tuple[str, str, str]],
) -> dict[str, Any]:
    return {
        "id": case_id,
        "doc_type": doc_type,
        "type_phrase": type_phrase,
        "title": title,
        "date": date,
        "owner": owner,
        "status": status,
        "summary": summary,
        "bullets": bullets,
        "actions": actions,
    }


def brief(rec: dict[str, Any]) -> str:
    lines = [
        f"Document type: {rec['type_phrase']}",
        f"Title: {rec['title']}",
        f"Date: {rec['date']}",
        f"Owner: {rec['owner']}",
        f"Status: {rec['status']}",
        f"Summary fact: {rec['summary']}",
        "Facts:",
    ]
    lines.extend("- " + b for b in rec["bullets"])
    lines.append("Action items:")
    lines.extend(f"- {owner} | {task} | {due}" for owner, task, due in rec["actions"])
    return "\n".join(lines)


def expected(rec: dict[str, Any]) -> dict[str, Any]:
    return {
        "doc_type": rec["doc_type"],
        "title": rec["title"],
        "date": rec["date"],
        "owner": rec["owner"],
        "status": rec["status"],
        "summary_keywords": keys(rec["summary"], limit=5),
        "bullets": [keys(b) for b in rec["bullets"]],
        "action_items": [
            {"owner": owner, "due": due, "task_keywords": keys(task)}
            for owner, task, due in rec["actions"]
        ],
    }


LABELS = {
    "release_note": "Release Note",
    "incident_report": "Incident Report",
    "exec_memo": "Executive Memo",
    "sop": "Standard Operating Procedure",
    "meeting_minutes": "Meeting Minutes",
    "vendor_notice": "Vendor Notice",
}
SECTIONS = {
    "release_note": "What Changed",
    "incident_report": "Impact",
    "exec_memo": "Key Points",
    "sop": "Procedure",
    "meeting_minutes": "Discussion",
    "vendor_notice": "Notice Details",
}
STATUS = {"draft": "Draft", "review": "In Review", "final": "Final"}


def reference_markdown(rec: dict[str, Any]) -> str:
    """Independent rendering of the published format, from the record only."""
    doc_type = rec["doc_type"]
    blocks = ["# " + rec["title"]]
    blocks.append(
        "\n".join(
            (
                "- **Document:** " + LABELS[doc_type],
                "- **Date:** " + rec["date"],
                "- **Owner:** " + rec["owner"],
                "- **Status:** " + STATUS[rec["status"]],
            )
        )
    )
    blocks.append("## Summary")
    blocks.append(rec["summary"])
    blocks.append("## " + SECTIONS[doc_type])
    if doc_type == "sop":
        blocks.append(
            "\n".join(f"{i}. {b}" for i, b in enumerate(rec["bullets"], start=1))
        )
    else:
        blocks.append("\n".join("- " + b for b in rec["bullets"]))
    blocks.append("## Action Items")
    rows = ["| # | Owner | Task | Due |", "| --- | --- | --- | --- |"]
    for i, (owner, task, due) in enumerate(rec["actions"], start=1):
        rows.append(f"| {i} | {owner} | {task} | {due} |")
    blocks.append("\n".join(rows))
    return "\n\n".join(blocks) + "\n"


def build_case(rec: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": rec["id"],
        "input": brief(rec),
        "expected": expected(rec),
        "reference_output": reference_markdown(rec),
    }


def build_cases() -> list[dict[str, Any]]:
    records = [
        record(
            "heldout-release-sso",
            "release_note",
            "changelog",
            "Release 12.0.0 - single sign-on for admin console",
            "2026-10-21",
            "Identity Team",
            "final",
            "Admin console sign-in now goes through the company identity provider with hardware key support.",
            [
                "SAML sign-in replaces the local admin password",
                "Hardware security keys are required for billing roles",
                "Session timeout shortened to 30 minutes",
            ],
            [
                ("Tessa Nguyen", "Update the admin onboarding guide", "2026-10-28"),
                ("Igor Petrov", "Register the new signing certificate", "2026-11-04"),
            ],
        ),
        record(
            "heldout-release-batch-labels",
            "release_note",
            "release note",
            "Release 5.2.0 - batch label printing",
            "2026-09-30",
            "Warehouse Systems",
            "draft",
            "Pickers can now print up to 40 shipping labels in one batch from the packing screen.",
            [
                "Batch printing handles 40 labels per request",
                "Label preview shows the carrier barcode",
                "Failed labels retry on the next batch",
            ],
            [
                ("Mia Chen", "Train pickers on batch printing", "2026-10-07"),
                ("Devon Price", "Add barcode scan tests", "2026-10-14"),
            ],
        ),
        record(
            "heldout-release-payment-retry",
            "release_note",
            "release notes",
            "Release 3.6.1 - payment retry fix",
            "2026-11-05",
            "Payments Core",
            "final",
            "Declined card payments now retry on the same day instead of waiting three days.",
            [
                "Retry schedule moves to day zero and day two",
                "Customers get one email per retry attempt",
                "The retry log now records decline codes",
            ],
            [
                ("Sofia Marchetti", "Confirm retry emails with support", "2026-11-12"),
                ("Kenji Watanabe", "Backfill decline codes for October", "2026-11-19"),
            ],
        ),
        record(
            "heldout-incident-scanner-outage",
            "incident_report",
            "incident report",
            "Warehouse scanner outage on 7 October 2026",
            "2026-10-07",
            "Logistics IT",
            "final",
            "A certificate expiry took 62 handheld scanners offline for 95 minutes during the morning shift.",
            [
                "Scanners failed from 06:40 to 08:15 local time",
                "The device certificate expired at midnight",
                "Staff used paper pick lists for 41 orders",
            ],
            [
                ("Ruth Adler", "Add certificate expiry monitoring", "2026-10-14"),
                ("Caleb Nunes", "Automate scanner certificate renewal", "2026-10-28"),
            ],
        ),
        record(
            "heldout-incident-payroll-reject",
            "incident_report",
            "postmortem",
            "Payroll file rejection on 28 November 2026",
            "2026-11-28",
            "People Systems",
            "review",
            "A malformed bank file blocked payroll for 1,240 employees until a corrected file was sent at 16:20.",
            [
                "The bank rejected the file at 09:05 with error code 47",
                "An account number field contained a trailing space",
                "Corrected payroll cleared the same evening",
            ],
            [
                ("Amara Diallo", "Add file validation before upload", "2026-12-05"),
                ("Peter Voss", "Write the bank rejection runbook", "2026-12-12"),
                ("Nina Kaur", "Reconcile the cleared payroll totals", "2026-12-01"),
            ],
        ),
        record(
            "heldout-incident-login-loop",
            "incident_report",
            "incident",
            "Customer portal login loop on 12 September 2026",
            "2026-09-12",
            "Web Platform",
            "final",
            "A cookie domain mismatch sent 3,800 customers into a login loop for 38 minutes.",
            [
                "Logins failed from 11:22 to 12:00 UTC",
                "A deploy set the cookie domain to the wrong host",
                "The rollback cleared the loop at 12:00 UTC",
            ],
            [
                ("Hugo Lindqvist", "Add a cookie domain smoke test", "2026-09-19"),
                ("Priyanka Rao", "Review the deploy checklist", "2026-09-26"),
            ],
        ),
        record(
            "heldout-memo-lisbon-hub",
            "exec_memo",
            "executive memo",
            "Decision on the Lisbon support hub",
            "2026-10-16",
            "Chief Operating Officer",
            "final",
            "We will open a 40 seat support hub in Lisbon in March 2027 instead of expanding the Dublin office.",
            [
                "Lisbon saves 620,000 euros a year in occupancy cost",
                "The hub opens with 40 seats in March 2027",
                "Dublin keeps the engineering and finance teams",
            ],
            [
                ("Marta Oliveira", "Sign the Lisbon lease", "2026-10-30"),
                ("James Whitlock", "Approve the relocation budget", "2026-11-13"),
            ],
        ),
        record(
            "heldout-memo-warehouse-consolidation",
            "exec_memo",
            "exec memo",
            "Proposal to consolidate three data warehouses",
            "2026-12-02",
            "Data Office",
            "draft",
            "Consolidating three warehouses into one platform would cut annual license spend by 380,000 dollars.",
            [
                "Three separate warehouse contracts expire in June 2027",
                "The migration needs nine months and four engineers",
                "Reporting downtime is limited to two weekends",
            ],
            [
                ("Anika Sharma", "Size the migration team", "2026-12-16"),
                ("Tobias Reinhardt", "Model the license savings", "2026-12-09"),
            ],
        ),
        record(
            "heldout-memo-safety-budget",
            "exec_memo",
            "memo",
            "Approval of the 2027 safety training budget",
            "2026-11-11",
            "Plant Leadership",
            "final",
            "The plant will spend 145,000 dollars on safety training in 2027, a 12 percent increase over 2026.",
            [
                "Every operator completes 16 hours of training",
                "Two new forklift trainers join in February",
                "The training budget rises 12 percent",
            ],
            [
                ("Rosa Delgado", "Book the forklift trainer course", "2026-12-04"),
                ("Erik Sandberg", "Publish the 2027 training calendar", "2026-12-18"),
            ],
        ),
        record(
            "heldout-sop-cold-chain",
            "sop",
            "standard operating procedure",
            "Cold chain temperature excursion procedure",
            "2026-09-22",
            "Distribution Quality",
            "final",
            "This procedure tells warehouse staff how to respond when a cold room leaves the 2 to 8 degree range.",
            [
                "Check the logger reading every 30 minutes",
                "Move affected pallets to the backup cold room",
                "Quarantine the load and label it for review",
                "Notify the quality lead within one hour",
            ],
            [
                ("Bianca Rossi", "Train the night shift on the steps", "2026-09-29"),
                ("Yusuf Demir", "Replace the logger batteries monthly", "2026-10-06"),
            ],
        ),
        record(
            "heldout-sop-supplier-onboarding",
            "sop",
            "SOP",
            "New supplier onboarding procedure",
            "2026-10-09",
            "Procurement Operations",
            "final",
            "This procedure explains how to register a new supplier and collect the required tax documents.",
            [
                "Collect the signed supplier registration form",
                "Verify the tax number against the registry",
                "Create the supplier record in the finance system",
                "Send the payment terms letter to the supplier",
            ],
            [
                ("Clara Bennett", "Update the supplier form template", "2026-10-16"),
                ("Arjun Mehta", "Audit five new supplier records", "2026-10-23"),
            ],
        ),
        record(
            "heldout-sop-backup-recovery",
            "sop",
            "runbook",
            "Failed nightly backup recovery procedure",
            "2026-11-19",
            "Infrastructure",
            "review",
            "This runbook explains how to recover the nightly database backup when the job fails.",
            [
                "Confirm the failure in the backup job log",
                "Restore the last good snapshot to the staging host",
                "Run the row count check on three core tables",
                "Escalate to the database lead after two failed attempts",
            ],
            [
                ("Freya Johansson", "Test the restore on staging", "2026-11-26"),
                ("Miguel Santos", "Document the row count queries", "2026-12-03"),
            ],
        ),
        record(
            "heldout-minutes-safety",
            "meeting_minutes",
            "meeting minutes",
            "Safety committee meeting on 6 October 2026",
            "2026-10-06",
            "Safety Committee",
            "final",
            "The committee reviewed two near misses and approved a new forklift speed limit for the loading dock.",
            [
                "Two near misses were reported in September",
                "The loading dock speed limit drops to 5 mph",
                "The next drill is scheduled for 3 November",
            ],
            [
                ("Helena Brandt", "Post the new speed limit signs", "2026-10-13"),
                ("Owen Fletcher", "Schedule the November drill", "2026-10-20"),
            ],
        ),
        record(
            "heldout-minutes-roadmap",
            "meeting_minutes",
            "minutes",
            "Product roadmap review on 14 November 2026",
            "2026-11-14",
            "Product Team",
            "draft",
            "The team cut two roadmap items and moved the reporting redesign to the second quarter.",
            [
                "Two roadmap items are cut from the first quarter",
                "The reporting redesign moves to April",
                "The mobile release keeps its January date",
            ],
            [
                ("Yuki Tanaka", "Update the roadmap board", "2026-11-18"),
                ("Daniel Osei", "Confirm the April reporting scope", "2026-11-25"),
            ],
        ),
        record(
            "heldout-minutes-vendor-review",
            "meeting_minutes",
            "meeting minutes",
            "Quarterly vendor review on 2 December 2026",
            "2026-12-02",
            "Vendor Management",
            "review",
            "The review kept two vendors on watch status and ended the contract with a third for late deliveries.",
            [
                "Two vendors stay on watch status for one quarter",
                "The packaging vendor contract ends on 31 December",
                "On time delivery fell to 82 percent in November",
            ],
            [
                (
                    "Ingrid Halvorsen",
                    "Send the contract termination notice",
                    "2026-12-09",
                ),
                ("Rahul Verma", "Set the watch status review date", "2026-12-16"),
            ],
        ),
        record(
            "heldout-vendor-print-termination",
            "vendor_notice",
            "vendor notice",
            "Notice of contract termination to Northwind Print",
            "2026-10-27",
            "Procurement",
            "final",
            "The print supply contract with Northwind Print ends on 31 December 2026 because of repeated late deliveries.",
            [
                "The contract ends on 31 December 2026",
                "Northwind delivered 18 percent of orders late",
                "Final invoices must arrive by 15 January 2027",
            ],
            [
                ("Louise Marchand", "Send the termination letter", "2026-11-03"),
                (
                    "George Antoniou",
                    "Close the Northwind purchase orders",
                    "2026-12-15",
                ),
            ],
        ),
        record(
            "heldout-vendor-price-increase",
            "vendor_notice",
            "supplier notice",
            "Notice of price increase to Cedar Packaging",
            "2026-11-06",
            "Supply Chain",
            "final",
            "Cedar Packaging raised corrugated box prices by 9 percent effective 1 January 2027, above the 4 percent cap in the agreement.",
            [
                "The increase takes effect on 1 January 2027",
                "The agreement caps annual increases at 4 percent",
                "We request a revised price list by 30 November",
            ],
            [
                ("Lucia Ferraro", "Request the revised price list", "2026-11-13"),
                ("Martin Kessler", "Review the contract cap clause", "2026-11-20"),
            ],
        ),
        record(
            "heldout-vendor-security-review",
            "vendor_notice",
            "vendor notice",
            "Notice of security review to Apex Cloud Services",
            "2026-12-08",
            "Security Office",
            "draft",
            "Apex Cloud Services must complete a security questionnaire and provide a penetration test report by 9 January 2027.",
            [
                "The security questionnaire is due on 9 January 2027",
                "A penetration test report from 2026 is required",
                "The review covers the payment data environment",
            ],
            [
                ("Nadia Petrescu", "Send the questionnaire link", "2026-12-15"),
                ("Simon Barrett", "Book the review meeting", "2026-12-22"),
            ],
        ),
    ]
    return [build_case(rec) for rec in records]


def write_splits() -> None:
    EVALS_DIR.mkdir(parents=True, exist_ok=True)
    rows = build_cases()
    out_path = EVALS_DIR / "heldout.jsonl"
    out_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(rows)} cases to {out_path}")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Generate heldout JSONL evals for doc-template-generate."
    )
    ap.add_argument("--write", action="store_true", help="Write evals/heldout.jsonl")
    args = ap.parse_args()
    if not args.write:
        ap.error("Pass --write to generate evals/heldout.jsonl")
    write_splits()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
