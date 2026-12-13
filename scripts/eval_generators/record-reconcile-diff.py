#!/usr/bin/env python3
"""Deterministic eval generator for the record-reconcile-diff Project 90 skill.

The generator owns its own reference reconciliation (id join, bucket partition,
cent-exact amounts, totals, net variance).  It renders two-source text from the
same records, so `expected` is computed from the records independently and is
never produced by running the skill, its renderer, or its checker.

Usage:
  python3 scripts/eval_generators/record-reconcile-diff.py --split dev
  python3 scripts/eval_generators/record-reconcile-diff.py --split heldout
  python3 scripts/eval_generators/record-reconcile-diff.py --split both
"""

from __future__ import annotations

import argparse
import json
import random
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS = ROOT / "skills" / "record-reconcile-diff" / "evals"

HUNDRED = Decimal("100")


def reconcile(
    source_a: list[tuple[str, int, str]],
    source_b: list[tuple[str, int, str]],
) -> dict[str, Any]:
    """Independent reference: join on id, then classify every record exactly."""
    a_map = {rec_id: (cents, status) for rec_id, cents, status in source_a}
    b_map = {rec_id: (cents, status) for rec_id, cents, status in source_b}
    a_ids = set(a_map)
    b_ids = set(b_map)
    matched_ids = sorted(a_ids & b_ids)

    amount_mismatches = []
    status_mismatches = []
    for rec_id in matched_ids:
        a_cents, a_status = a_map[rec_id]
        b_cents, b_status = b_map[rec_id]
        if a_cents != b_cents:
            amount_mismatches.append(
                {
                    "id": rec_id,
                    "a_amount": float(Decimal(a_cents) / HUNDRED),
                    "b_amount": float(Decimal(b_cents) / HUNDRED),
                    "delta": float(Decimal(a_cents - b_cents) / HUNDRED),
                }
            )
        if a_status != b_status:
            status_mismatches.append(
                {"id": rec_id, "a_status": a_status, "b_status": b_status}
            )

    total_a_cents = sum(cents for _id, cents, _status in source_a)
    total_b_cents = sum(cents for _id, cents, _status in source_b)
    return {
        "matched_ids": matched_ids,
        "only_in_a": sorted(a_ids - b_ids),
        "only_in_b": sorted(b_ids - a_ids),
        "amount_mismatches": amount_mismatches,
        "status_mismatches": status_mismatches,
        "total_a": float(Decimal(total_a_cents) / HUNDRED),
        "total_b": float(Decimal(total_b_cents) / HUNDRED),
        "net_variance": float(Decimal(total_a_cents - total_b_cents) / HUNDRED),
        "reconciled": not (
            (a_ids - b_ids) or (b_ids - a_ids) or amount_mismatches or status_mismatches
        ),
    }


def _with_commas(dec_text: str) -> str:
    whole, _, frac = dec_text.partition(".")
    whole = f"{int(whole):,}"
    return whole + ("." + frac if frac else "")


def format_amount(cents: int, style: str) -> str:
    text = f"{Decimal(cents) / HUNDRED:.2f}"
    negative = text.startswith("-")
    body = text.lstrip("-")
    if style == "plain":
        return text
    if style == "dollar":
        return ("-$" if negative else "$") + _with_commas(body)
    if style == "usd":
        return ("-USD " if negative else "USD ") + _with_commas(body)
    raise ValueError(f"unknown amount style: {style}")


def build_input(
    title: str,
    a_title: str,
    b_title: str,
    source_a: list[tuple[str, int, str]],
    source_b: list[tuple[str, int, str]],
    style: str,
) -> str:
    lines = ["RECONCILE: " + title, "COLUMNS: id | amount | status", ""]
    lines.append("SOURCE_A: " + a_title)
    for rec_id, cents, status in source_a:
        lines.append(f"{rec_id} | {format_amount(cents, style)} | {status}")
    lines.append("")
    lines.append("SOURCE_B: " + b_title)
    for rec_id, cents, status in source_b:
        lines.append(f"{rec_id} | {format_amount(cents, style)} | {status}")
    return "\n".join(lines)


def build_case(
    case_id: str,
    title: str,
    a_title: str,
    b_title: str,
    source_a: list[tuple[str, int, str]],
    source_b: list[tuple[str, int, str]],
    style: str,
    note: str,
) -> dict[str, Any]:
    text = build_input(title, a_title, b_title, source_a, source_b, style)
    if note:
        text += "\n\n" + note
    return {"id": case_id, "input": text, "expected": reconcile(source_a, source_b)}


DEV_CASES: list[dict[str, Any]] = [
    build_case(
        "dev-invoice-po-register",
        "Invoice register (A) vs purchase order ledger (B)",
        "Invoice register",
        "Purchase order ledger",
        [
            ("INV-2401", 125000, "approved"),
            ("INV-2402", 98050, "approved"),
            ("INV-2403", 41275, "pending"),
            ("INV-2404", 227500, "approved"),
            ("INV-2405", 64000, "approved"),
        ],
        [
            ("INV-2401", 125000, "approved"),
            ("INV-2402", 98050, "approved"),
            ("INV-2403", 40275, "approved"),
            ("INV-2404", 227500, "approved"),
            ("INV-2406", 31800, "approved"),
        ],
        "dollar",
        "Vendor: Northbridge Supply Co. Payment terms net 30. Prepared by Accounts Payable.",
    ),
    build_case(
        "dev-bank-ledger-clean",
        "Bank statement (A) vs cash ledger (B)",
        "Bank statement",
        "Cash ledger",
        [
            ("TXN-8841", 245000, "cleared"),
            ("TXN-8842", 18750, "cleared"),
            ("TXN-8843", 96000, "cleared"),
            ("TXN-8844", 4320, "cleared"),
        ],
        [
            ("TXN-8844", 4320, "cleared"),
            ("TXN-8843", 96000, "cleared"),
            ("TXN-8842", 18750, "cleared"),
            ("TXN-8841", 245000, "cleared"),
        ],
        "plain",
        "Statement period 2026-02-01 to 2026-02-28. Account ending 8842.",
    ),
    build_case(
        "dev-shipment-packing-list",
        "Shipment manifest (A) vs packing list (B)",
        "Shipment manifest",
        "Packing list",
        [
            ("PKG-551", 4800, "packed"),
            ("PKG-552", 2400, "packed"),
            ("PKG-553", 1200, "packed"),
            ("PKG-554", 600, "packed"),
        ],
        [
            ("PKG-551", 4800, "packed"),
            ("PKG-552", 2000, "packed"),
            ("PKG-555", 1000, "packed"),
        ],
        "plain",
        "Dock 3 outbound. Carton counts verified by hand.",
    ),
    build_case(
        "dev-inventory-cycle-count",
        "Physical count (A) vs ERP on hand (B)",
        "Physical count",
        "ERP on hand",
        [
            ("BIN-07", 48, "ok"),
            ("BIN-08", 12, "ok"),
            ("BIN-09", 6, "hold"),
            ("BIN-10", 24, "ok"),
        ],
        [
            ("BIN-07", 48, "ok"),
            ("BIN-08", 10, "ok"),
            ("BIN-09", 6, "ok"),
            ("BIN-11", 18, "ok"),
        ],
        "plain",
        "Aisle 4 cycle count for week 11. Counted by two associates.",
    ),
    build_case(
        "dev-price-list-update",
        "Price list before update (A) vs after update (B)",
        "Price list before update",
        "Price list after update",
        [
            ("SKU-118", 1999, "active"),
            ("SKU-119", 2450, "active"),
            ("SKU-120", 875, "active"),
            ("SKU-121", 12000, "discontinued"),
        ],
        [
            ("SKU-118", 2199, "active"),
            ("SKU-119", 2450, "active"),
            ("SKU-121", 12000, "discontinued"),
            ("SKU-122", 3400, "active"),
        ],
        "dollar",
        "Effective 2026-04-01. Old list archived by Merchandising.",
    ),
    build_case(
        "dev-vendor-statement-ap",
        "Vendor statement (A) vs AP ledger (B)",
        "Vendor statement",
        "AP ledger",
        [
            ("VIN-3301", 145000, "paid"),
            ("VIN-3302", 76000, "open"),
            ("VIN-3303", 23850, "paid"),
            ("VIN-3304", 51200, "open"),
        ],
        [
            ("VIN-3301", 145000, "paid"),
            ("VIN-3302", 76000, "paid"),
            ("VIN-3304", 51200, "open"),
            ("VIN-3305", 9900, "open"),
        ],
        "usd",
        "Statement date 2026-03-01. Remit to PO Box 4412, Columbus OH.",
    ),
    build_case(
        "dev-budget-vs-actual",
        "Cost center budget (A) vs actual spend (B)",
        "Cost center budget",
        "Actual spend",
        [
            ("CC-410", 1200000, "approved"),
            ("CC-420", 480000, "approved"),
            ("CC-430", 260000, "approved"),
            ("CR-9001", -25000, "posted"),
        ],
        [
            ("CC-410", 1284500, "over"),
            ("CC-420", 480000, "approved"),
            ("CC-430", 244000, "approved"),
            ("CR-9001", -25000, "posted"),
        ],
        "dollar",
        "Fiscal year to date through 2026-03-31. Credit memo CR-9001 included.",
    ),
    build_case(
        "dev-receiving-log-asn",
        "Advance ship notice (A) vs receiving log (B)",
        "Advance ship notice",
        "Receiving log",
        [
            ("ASN-771", 3600, "shipped"),
            ("ASN-772", 1800, "shipped"),
            ("ASN-773", 900, "shipped"),
            ("ASN-774", 450, "in transit"),
        ],
        [
            ("ASN-771", 3600, "received"),
            ("ASN-772", 1800, "received"),
            ("ASN-773", 900, "received"),
        ],
        "plain",
        "Carrier: Bluewater Freight. Dock 3 receipt scan.",
    ),
]


HELDOUT_SCENARIOS: list[dict[str, Any]] = [
    {
        "slug": "invoice-po",
        "title": "Invoice register (A) vs purchase order ledger (B)",
        "a_title": "Invoice register",
        "b_title": "Purchase order ledger",
        "prefix": "INV",
        "start": 5200,
        "statuses": ("approved", "pending", "on hold"),
        "style": "dollar",
        "note": "Prepared by Accounts Payable for the March close.",
    },
    {
        "slug": "bank-ledger",
        "title": "Bank statement (A) vs cash ledger (B)",
        "a_title": "Bank statement",
        "b_title": "Cash ledger",
        "prefix": "TXN",
        "start": 9100,
        "statuses": ("cleared", "pending", "posted"),
        "style": "plain",
        "note": "Statement cycle ends 2026-04-30. Account ending 2211.",
    },
    {
        "slug": "shipment-packing",
        "title": "Shipment manifest (A) vs packing list (B)",
        "a_title": "Shipment manifest",
        "b_title": "Packing list",
        "prefix": "CTN",
        "start": 6400,
        "statuses": ("packed", "sealed", "open"),
        "style": "plain",
        "note": "Trailer 17 departs the north dock at 06:30.",
    },
    {
        "slug": "inventory-count",
        "title": "Physical count (A) vs ERP on hand (B)",
        "a_title": "Physical count",
        "b_title": "ERP on hand",
        "prefix": "BIN",
        "start": 330,
        "statuses": ("ok", "hold", "damaged"),
        "style": "plain",
        "note": "Cycle count for aisle 7, counted by two associates.",
    },
    {
        "slug": "price-list",
        "title": "Price list before update (A) vs after update (B)",
        "a_title": "Price list before update",
        "b_title": "Price list after update",
        "prefix": "SKU",
        "start": 770,
        "statuses": ("active", "discontinued"),
        "style": "dollar",
        "note": "Effective the first of next month. Merchandising owns this list.",
    },
    {
        "slug": "vendor-ap",
        "title": "Vendor statement (A) vs AP ledger (B)",
        "a_title": "Vendor statement",
        "b_title": "AP ledger",
        "prefix": "VIN",
        "start": 8800,
        "statuses": ("paid", "open", "disputed"),
        "style": "usd",
        "note": "Statement received by email. Remit to the lockbox address.",
    },
    {
        "slug": "budget-actual",
        "title": "Cost center budget (A) vs actual spend (B)",
        "a_title": "Cost center budget",
        "b_title": "Actual spend",
        "prefix": "CC",
        "start": 610,
        "statuses": ("approved", "over", "frozen"),
        "style": "dollar",
        "note": "Fiscal year to date. Credit memos are negative amounts.",
    },
]


def make_heldout() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for index in range(16):
        scenario = HELDOUT_SCENARIOS[index % len(HELDOUT_SCENARIOS)]
        rng = random.Random(7100 + index)
        count = rng.randint(3, 6)
        base = scenario["start"] + index * 37
        statuses = scenario["statuses"]

        source_a: list[tuple[str, int, str]] = []
        for step in range(count):
            rec_id = f"{scenario['prefix']}-{base + step}"
            cents = rng.randint(1500, 450000)
            source_a.append((rec_id, cents, rng.choice(statuses)))

        if index % 6 == 5:
            source_b = list(source_a)
            rng.shuffle(source_b)
        else:
            only_a_count = rng.randint(0, 2)
            drop = set(
                rng.sample(
                    [row[0] for row in source_a], min(only_a_count, len(source_a) - 1)
                )
            )
            source_b = [row for row in source_a if row[0] not in drop]

            only_b_count = rng.randint(0, 2)
            for step in range(only_b_count):
                rec_id = f"{scenario['prefix']}-{base + count + step}"
                cents = rng.randint(1500, 450000)
                source_b.append((rec_id, cents, rng.choice(statuses)))

            rebuilt: list[tuple[str, int, str]] = []
            changed_amounts = 0
            changed_statuses = 0
            for rec_id, cents, status in source_b:
                new_cents = cents
                new_status = status
                if rng.random() < 0.28 and changed_amounts < 2:
                    delta = rng.choice([-1, 1]) * rng.randint(100, 6000)
                    if cents + delta > 0:
                        new_cents = cents + delta
                        changed_amounts += 1
                if rng.random() < 0.22 and changed_statuses < 2:
                    alternatives = [s for s in statuses if s != status]
                    if alternatives:
                        new_status = rng.choice(alternatives)
                        changed_statuses += 1
                rebuilt.append((rec_id, new_cents, new_status))
            source_b = rebuilt
            if (
                changed_amounts == 0
                and changed_statuses == 0
                and not drop
                and only_b_count == 0
            ):
                rec_id, cents, status = source_b[0]
                source_b[0] = (rec_id, cents + 500, status)
            rng.shuffle(source_b)

        cases.append(
            build_case(
                f"heldout-{index + 1:02d}-{scenario['slug']}",
                scenario["title"],
                scenario["a_title"],
                scenario["b_title"],
                source_a,
                source_b,
                scenario["style"],
                scenario["note"],
            )
        )
    return cases


def write_cases(path: Path, cases: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for case in cases:
            handle.write(json.dumps(case, ensure_ascii=False) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "heldout", "both"], default="heldout")
    args = ap.parse_args()
    if args.split in {"dev", "both"}:
        write_cases(EVALS / "dev.jsonl", DEV_CASES)
        print(f"wrote {len(DEV_CASES)} dev cases")
    if args.split in {"heldout", "both"}:
        heldout = make_heldout()
        write_cases(EVALS / "heldout.jsonl", heldout)
        print(f"wrote {len(heldout)} heldout cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
