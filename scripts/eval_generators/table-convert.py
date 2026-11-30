#!/usr/bin/env python3
"""Seeded deterministic eval generator for the table-convert Project 90 skill.

Generates:
  - skills/table-convert/evals/dev.jsonl     (12 cases, random.Random(1001))
  - skills/table-convert/evals/heldout.jsonl (12 cases, random.Random(9001))

Both splits cover 3 difficulty tiers (4 cases each = 12 per split):
  Tier 1: Realistic messy inputs (ASCII box/pipe tables, prose lists, chatter)
  Tier 2: Harsher adversarial cases (mid-message overrides, drops, stale decoys,
          Unicode names, zero/negative values, leap dates, ties, pipe/comma escapes)
  Tier 3: Seeded randomized compositional stress cases (shuffled fields/lines,
          Slack/email/log wrappers, delimiter variants, sorting + overrides)

DEV_POOL, HELDOUT_POOL, and SKILL.md example entities are strictly disjoint.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = ROOT / "skills" / "table-convert" / "evals"

NUMERIC_RE = re.compile(r"^[+-]?[$€£]?\s*\d[\d,]*(?:\.\d+)?%?$|^[$€£]\s*[+-]?\d[\d,]*(?:\.\d+)?%?$|^[+-]?\.\d+%?$")
LEADING_ZERO_CODE_RE = re.compile(r"^0\d+$")


def _parse_numeric(cell: str) -> Decimal | None:
    s = cell.strip()
    if not s or not NUMERIC_RE.match(s):
        return None
    cleaned = s.replace(",", "").replace("$", "").replace("€", "").replace("£", "").replace("%", "").replace(" ", "")
    if LEADING_ZERO_CODE_RE.match(cleaned.lstrip("+-")):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _sort_rows(rows: list[list[str]], columns: list[str], sort_by: str | None, sort_desc: bool) -> list[list[str]]:
    if not sort_by:
        return rows
    idx = columns.index(sort_by)
    non_empty = [r for r in rows if r[idx] != ""]
    empty = [r for r in rows if r[idx] == ""]
    nums = [_parse_numeric(r[idx]) for r in non_empty]
    if non_empty and all(n is not None for n in nums):
        paired = list(zip(non_empty, nums))
        paired.sort(key=lambda item: item[1], reverse=sort_desc)  # type: ignore[arg-type]
        return [item[0] for item in paired] + empty
    return sorted(non_empty, key=lambda r: (r[idx].casefold(), r[idx]), reverse=sort_desc) + empty


def render_expected(fmt: str, columns: list[str], rows: list[list[str]]) -> str:
    if fmt == "markdown":
        esc_cols = [c.replace("|", "\\|") for c in columns]
        esc_rows = [[c.replace("|", "\\|") for c in r] for r in rows]
        ncols = len(esc_cols)
        widths = [max(3, len(esc_cols[j]), *(len(r[j]) for r in esc_rows)) for j in range(ncols)]
        lines = [
            "| " + " | ".join(esc_cols[j].ljust(widths[j]) for j in range(ncols)) + " |",
            "| " + " | ".join("-" * widths[j] for j in range(ncols)) + " |",
        ]
        for r in esc_rows:
            lines.append("| " + " | ".join(r[j].ljust(widths[j]) for j in range(ncols)) + " |")
        return "\n".join(lines)
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        w.writerow(columns)
        for r in rows:
            w.writerow(r)
        return buf.getvalue().rstrip("\n")
    if fmt == "json":
        return json.dumps([{columns[j]: r[j] for j in range(len(columns))} for r in rows], ensure_ascii=False)
    raise ValueError(f"Unsupported format: {fmt}")


# ---------------------------------------------------------------------------
# Strictly Disjoint DEV_POOL (Random(1001)) & HELDOUT_POOL (Random(9001))
# ---------------------------------------------------------------------------

DEV_POOL: dict[str, Any] = {
    "t1_servers": {
        "cols": ["Hostname", "Region", "Memory", "Status"],
        "rows": [
            ["app-01", "us-east", "16 GB", "Active"],
            ["worker-04", "eu-west", "32 GB", "Draining"],
            ["cache-02", "ap-south", "8 GB", "Active"],
            ["queue-07", "us-west", "24 GB", "Standby"],
        ],
    },
    "t1_roster": {
        "cols": ["Member", "Squad", "Location", "Ext"],
        "rows": [
            ["Priya Nair", "Platform", "Austin", "4102"],
            ["Marcus Cole", "Payments", "Chicago", "4188"],
            ["Elena Vance", "Security", "Seattle", "4215"],
            ["Kenji Sato", "Search", "Denver", "4290"],
        ],
    },
    "t1_inventory": {
        "cols": ["SKU", "Product", "Unit Price", "Stock"],
        "rows": [
            ["HW-201", "Hex Wrench Set", "$24.50", "18"],
            ["HW-305", "Copper Coupling", "$6.75", "140"],
            ["HW-412", "Bench Clamp", "$39.00", "25"],
            ["HW-518", "Brass Valve", "$15.25", "62"],
        ],
    },
    "t1_workshops": {
        "cols": ["Code", "Topic", "Instructor", "Seats"],
        "rows": [
            ["WS-10", "SQL Indexing", "Hana Park", "24"],
            ["WS-20", "Async Queues", "Devon Brooks", "18"],
            ["WS-30", "Log Parsing", "Rohan Mehta", "30"],
            ["WS-40", "Cache Tuning", "Grace Wu", "15"],
        ],
    },
    "t2_invoices": {
        "cols": ["Vendor", "City", "Balance", "Due"],
        "rows": [
            ["Renée Laurent", "Lyon, France", "-145.50", "2024-02-29"],
            ["Søren Kjeldsen", "Aarhus", "0.00", "2024-03-15"],
            ["Pinecrest Mill", "Boise", "210.00", "2024-04-01"],
            ["Łukasz Nowak", "Gdansk", "580.25", "2024-02-29"],
        ],
        "drop": "Pinecrest Mill",
        "update": ("Søren Kjeldsen", "Balance", "320.00"),
    },
    "t2_tickets": {
        "cols": ["Ticket", "Category", "Owner", "Priority"],
        "rows": [
            ["TKT-408", "Auth | OAuth", "", "Medium"],
            ["TKT-412", "Billing | Tax", "Nadia Okafor", "High"],
            ["TKT-419", "Webhook Retry", "Tariq Mansour", "Low"],
        ],
        "update": ("TKT-408", "Priority", "High"),
    },
    "t2_batches": {
        "cols": ["Batch", "Weight", "Arrival", "Notes"],
        "rows": [
            ["B-701", "12.5", "2024-02-29", "Fragile optics"],
            ["B-702", "0", "2024-03-01", ""],
            ["B-703", "12.5", "2024-03-04", "Cleared by José Méndez"],
            ["B-704", "-2.5", "2024-03-05", "Credit tare adjustment"],
        ],
    },
    "t2_licenses": {
        "cols": ["Asset", "Seat Owner", "Expires", "Tier"],
        "rows": [
            ["LIC-81", "Maya Lin", "2025-11-30", "Standard"],
            ["LIC-82", "Owen Gallagher", "2025-09-15", "Pro"],
            ["LIC-82", "Owen Gallagher", "2025-09-15", "Pro"],
            ["LIC-83", "Amina Farah", "2026-01-20", "Standard"],
        ],
        "update": ("Maya Lin", "Tier", "Enterprise"),
    },
    "t3_services": {
        "cols": ["Service", "Env", "Port", "Owner"],
        "pool": [
            ["auth-svc", "prod", "8443", "Inès Chevalier"],
            ["mailer-svc", "staging", "8025", "Liam Foster"],
            ["billing-svc", "prod", "9090", "Omar Haddad"],
            ["search-svc", "dev", "9200", "Tarek Zayd"],
            ["ingest-svc", "prod", "7070", "Priya Nair"],
        ],
        "override_vals": ["8445", "9100"],
        "noise": ["@devops_bot:", "From: ops-alerts@devmail.example", "Subject: Port inventory"],
    },
    "t3_samples": {
        "cols": ["Sample", "Site", "Temp", "Grade"],
        "pool": [
            ["SMP-11", "Lab B, Wing 2", "4.2", "Pass"],
            ["SMP-14", "Dock C, Bay 9", "-18.5", "Hold"],
            ["SMP-19", "Lab A, Floor 3", "21.0", "Pass"],
            ["SMP-23", "Annex D, West", "0.0", "Review"],
            ["SMP-28", "Vault E, North", "-4.5", "Pass"],
        ],
        "noise": ["2026-03-11T09:12:00Z INFO", "2026-03-11T09:13:04Z WARN"],
    },
    "t3_accounts": {
        "cols": ["Account", "Level", "Renewal", "Contact"],
        "pool": [
            ["Northwind Labs", "Gold", "2026-05-01", "Inès Chevalier"],
            ["Brightpath Freight", "Silver", "2026-08-19", ""],
            ["Crestline Bio", "Bronze", "2026-02-28", "Kenji Sato"],
            ["Harborview Textile", "Gold", "2026-11-12", "Elena Vance"],
            ["Summit Grid", "Silver", "2026-06-30", "Marcus Cole"],
        ],
        "noise": ["From: partner-desk@devmail.example", "Subject: Account review list"],
    },
    "t3_bins": {
        "cols": ["Bin", "Zone", "Item", "Count"],
        "pool": [
            ["BIN-A1", "North", "Copper Coil", "42"],
            ["BIN-B4", "South", "Steel Gasket", "0"],
            ["BIN-C2", "East", "Relay Switch", "-3"],
            ["BIN-D8", "West", "Fiber Spool", "115"],
            ["BIN-E5", "Central", "Sensor Cap", "19"],
            ["BIN-F3", "North", "Clamp Bracket", "19"],
        ],
        "override_vals": ["58", "64"],
    },
}

HELDOUT_POOL: dict[str, Any] = {
    "t1_switches": {
        "cols": ["Switch", "Rack", "Speed", "Firmware"],
        "rows": [
            ["sw-core-1", "R12", "10G", "v4.2.1"],
            ["sw-edge-3", "R04", "25G", "v4.3.0"],
            ["sw-dist-2", "R09", "40G", "v4.2.1"],
            ["sw-leaf-5", "R16", "100G", "v4.4.0"],
        ],
    },
    "t1_visits": {
        "cols": ["Patient", "Clinic", "Time", "Room"],
        "rows": [
            ["Clara Bennett", "Northgate", "09:15", "B104"],
            ["Victor Alvarez", "Riverview", "10:30", "C210"],
            ["Hannah Osei", "Midtown", "13:45", "A112"],
            ["Simon Cho", "Oakside", "15:00", "B108"],
        ],
    },
    "t1_containers": {
        "cols": ["Container", "Cargo", "Mass", "Dock"],
        "rows": [
            ["MSKU-4410", "Solar Panels", "14200 kg", "Pier 3"],
            ["TCLU-8821", "Grain Sacks", "19500 kg", "Pier 7"],
            ["CMAU-3109", "Glass Sheets", "11800 kg", "Pier 2"],
            ["HLXU-7745", "Paper Rolls", "16400 kg", "Pier 5"],
        ],
    },
    "t1_sessions": {
        "cols": ["Session", "Track", "Speaker", "Hall"],
        "rows": [
            ["CFP-101", "Compilers", "Nils Lindholm", "Cedar"],
            ["CFP-204", "Storage", "Meera Kapoor", "Maple"],
            ["CFP-308", "Networking", "Gideon Hart", "Spruce"],
            ["CFP-415", "Consensus", "Bram Vermeer", "Birch"],
        ],
    },
    "t2_grants": {
        "cols": ["Grant", "Lead", "Allocation", "Closing"],
        "rows": [
            ["Civic Art, Phase 2", "Céline Moreau", "-280.00", "2020-02-29"],
            ["Trail Repair", "Åsa Bergström", "0.00", "2020-03-18"],
            ["Ridgeway Fund", "Dante Morales", "410.00", "2020-04-05"],
            ["Youth Choir", "Tomás Vega", "750.50", "2020-02-29"],
        ],
        "drop": "Ridgeway Fund",
        "update": ("Åsa Bergström", "Allocation", "640.00"),
    },
    "t2_flags": {
        "cols": ["Flag", "Module", "Maintainer", "State"],
        "rows": [
            ["ff-checkout", "Cart | Coupon", "", "Paused"],
            ["ff-ledger", "Ledger | Export", "Yuki Tanaka", "Enabled"],
            ["ff-search", "Faceted Index", "Lukas Weber", "Disabled"],
        ],
        "update": ("ff-checkout", "State", "Enabled"),
    },
    "t2_sensors": {
        "cols": ["Sensor", "Reading", "Calibrated", "Remarks"],
        "rows": [
            ["SEN-901", "42.5", "2020-02-29", "Roof mount"],
            ["SEN-902", "0", "2020-03-02", ""],
            ["SEN-903", "42.5", "2020-03-06", "Checked by Chloé Dupont"],
            ["SEN-904", "-8.25", "2020-03-08", "Zero offset drift"],
        ],
    },
    "t2_kits": {
        "cols": ["Kit", "Assignee", "Issued", "Stage"],
        "rows": [
            ["KIT-51", "Dario Rossi", "2025-07-12", "Pending"],
            ["KIT-52", "Freya Lindqvist", "2025-08-03", "Deployed"],
            ["KIT-52", "Freya Lindqvist", "2025-08-03", "Deployed"],
            ["KIT-53", "Kofi Boateng", "2025-10-19", "Pending"],
        ],
        "update": ("Dario Rossi", "Stage", "Verified"),
    },
    "t3_shards": {
        "cols": ["Shard", "Cluster", "Capacity", "Steward"],
        "pool": [
            ["sh-alpha", "eu-central", "512", "Mireille Girard"],
            ["sh-beta", "us-north", "256", "Mateo Ruiz"],
            ["sh-gamma", "ap-east", "1024", "Anja Horvat"],
            ["sh-delta", "sa-west", "128", "Rafael Costa"],
            ["sh-omega", "eu-north", "768", "Sora Takahashi"],
        ],
        "override_vals": ["640", "896"],
        "noise": ["@noc_relay:", "From: infra-notices@ho-mail.example", "Subject: Shard capacity"],
    },
    "t3_probes": {
        "cols": ["Probe", "Station", "Voltage", "Label"],
        "pool": [
            ["PRB-01", "Station 4, Ridge", "3.3", "Nominal"],
            ["PRB-04", "Basin 2, Creek", "-1.2", "Alert"],
            ["PRB-07", "Tower 9, Mesa", "12.0", "Nominal"],
            ["PRB-12", "Depot 6, Valley", "0.0", "Idle"],
            ["PRB-15", "Gate 3, Canyon", "5.5", "Nominal"],
        ],
        "noise": ["2025-11-04T14:20:00Z INFO", "2025-11-04T14:21:19Z WARN"],
    },
    "t3_contracts": {
        "cols": ["Contract", "Band", "Term End", "Rep"],
        "pool": [
            ["Alder Creek Transit", "Band-A", "2027-03-15", "Mireille Girard"],
            ["Bluebell Hydro", "Band-B", "2027-07-22", ""],
            ["Cairn Minerals", "Band-C", "2027-01-31", "Dario Rossi"],
            ["Driftwood Marine", "Band-A", "2027-09-09", "Hannah Osei"],
            ["Estuary Timber", "Band-B", "2027-04-18", "Simon Cho"],
        ],
        "noise": ["From: contracts-desk@ho-mail.example", "Subject: Active contracts"],
    },
    "t3_crates": {
        "cols": ["Crate", "Aisle", "Commodity", "Units"],
        "pool": [
            ["CRT-10", "Aisle-1", "Dried Lentils", "65"],
            ["CRT-22", "Aisle-4", "Olive Oil", "0"],
            ["CRT-35", "Aisle-2", "Sea Salt", "-4"],
            ["CRT-48", "Aisle-7", "Rolled Oats", "130"],
            ["CRT-59", "Aisle-3", "Canned Beans", "28"],
            ["CRT-64", "Aisle-5", "Brown Rice", "28"],
        ],
        "override_vals": ["84", "92"],
    },
}


def _make_shuffled_kv_line(
    rng: random.Random,
    cols: list[str],
    row: list[str],
    sep: str,
    kv_sep: str,
    prefix: str,
    wrap_quote_idx: int | None = None,
) -> str:
    indices = list(range(len(cols)))
    rng.shuffle(indices)
    parts: list[str] = []
    for idx in indices:
        val = row[idx]
        if idx == wrap_quote_idx or ("," in val and sep == ","):
            val_fmt = f'"{val}"'
        elif rng.random() < 0.2 and val:
            val_fmt = f"**{val}**"
        else:
            val_fmt = val
        parts.append(f"{cols[idx]}{kv_sep}{val_fmt}")
    return f"{prefix}{sep.join(parts)}"


def _build_split(split_name: str, pool: dict[str, Any], seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    prefix = "dev" if split_name == "dev" else "ho"
    cases: list[dict[str, Any]] = []

    # --- Tier 1: 4 Realistic Messy Cases ---
    # 1.1 Ragged ASCII box table -> Markdown
    s1 = pool["t1_servers" if split_name == "dev" else "t1_switches"]
    cols1 = s1["cols"]
    rows1 = s1["rows"]
    box_lines = [
        "+-------------+-----------+--------+----------+",
        f"| **{cols1[0]}** |  {cols1[1]}  | {cols1[2]} |  {cols1[3]} |",
        "+===========+=========+=======+==========+",
        f'| "{rows1[0][0]}" |   {rows1[0][1]}   | {rows1[0][2]} | **{rows1[0][3]}** |',
        f"|  {rows1[1][0]} | {rows1[1][1]}  |  {rows1[1][2]} | {rows1[1][3]}   |",
        f"| {rows1[2][0]}  |   {rows1[2][1]} | {rows1[2][2]}  |  `{rows1[2][3]}` |",
        f"| {rows1[3][0]} | {rows1[3][1]}   | {rows1[3][2]} | {rows1[3][3]}  |",
        "+-------------+-----------+--------+----------+",
    ]
    cases.append(
        {
            "id": f"{prefix}-t1-markdown-ascii",
            "input": (
                "Hey team, please convert this messy box table to an aligned Markdown table.\n\n"
                + "\n".join(box_lines)
                + "\n\nThanks!"
            ),
            "expected": render_expected("markdown", cols1, rows1),
        }
    )

    # 1.2 Bulleted prose list -> CSV
    s2 = pool["t1_roster" if split_name == "dev" else "t1_visits"]
    cols2 = s2["cols"]
    rows2 = s2["rows"]
    bullets2 = [
        f"- {cols2[0]}:  **{r[0]}**  |  {cols2[1]}: {r[1]}  |  {cols2[2]}: \"{r[2]}\"  |  {cols2[3]}: {r[3]}"
        for r in rows2
    ]
    cases.append(
        {
            "id": f"{prefix}-t1-csv-prose",
            "input": (
                "Hi ops,\nHere is the updated list. Output format: csv\n\n"
                + "\n".join(bullets2)
                + "\n\nBest,\nCoordinator"
            ),
            "expected": render_expected("csv", cols2, rows2),
        }
    )

    # 1.3 Whitespace/pipe ragged table -> JSON
    s3 = pool["t1_inventory" if split_name == "dev" else "t1_containers"]
    cols3 = s3["cols"]
    rows3 = s3["rows"]
    ragged3 = [
        f"  {cols3[0]}   | {cols3[1]}    |   {cols3[2]} | {cols3[3]}",
        "---------|-----------------|------------|-------",
        f"{rows3[0][0]} |  {rows3[0][1]}   | {rows3[0][2]} |  {rows3[0][3]}",
        f" {rows3[1][0]} | {rows3[1][1]} | {rows3[1][2]}  | {rows3[1][3]}",
        f"{rows3[2][0]}  | {rows3[2][1]}     |   {rows3[2][2]} | {rows3[2][3]}",
        f"{rows3[3][0]} | {rows3[3][1]}    | {rows3[3][2]} |   {rows3[3][3]}",
    ]
    cases.append(
        {
            "id": f"{prefix}-t1-json-ascii",
            "input": (
                "Convert this table to a JSON table:\n\n"
                + "\n".join(ragged3)
            ),
            "expected": render_expected("json", cols3, rows3),
        }
    )

    # 1.4 Numbered prose list -> Markdown
    s4 = pool["t1_workshops" if split_name == "dev" else "t1_sessions"]
    cols4 = s4["cols"]
    rows4 = s4["rows"]
    lines4 = [
        f"{i}) {cols4[0]}: {r[0]};  {cols4[1]}: '{r[1]}';  {cols4[2]}: {r[2]};  {cols4[3]}: {r[3]}"
        for i, r in enumerate(rows4, start=1)
    ]
    cases.append(
        {
            "id": f"{prefix}-t1-markdown-prose",
            "input": (
                "Format: markdown\nSchedule notes for next week:\n"
                + "\n".join(lines4)
                + "\n\nReply once published."
            ),
            "expected": render_expected("markdown", cols4, rows4),
        }
    )

    # --- Tier 2: 4 Harsher-than-Realistic Adversarial Cases ---
    # 2.1 Override + Drop + Unicode + Negative + Zero + Leap Date + Comma -> CSV
    s5 = pool["t2_invoices" if split_name == "dev" else "t2_grants"]
    cols5 = s5["cols"]
    rows5_raw = [list(r) for r in s5["rows"]]
    decoy5 = (
        f"Old Q1 draft (ignore): {cols5[0]} | {cols5[1]} | {cols5[2]} | {cols5[3]} / "
        f"Legacy Co | Oldtown | 99.00 | 2021-01-01"
        if split_name == "dev"
        else f"Old 2023 draft (ignore): {cols5[0]} | {cols5[1]} | {cols5[2]} | {cols5[3]} / "
        f"GR-00 | Test Lead | 50.00 | 2022-05-01"
    )
    table5_lines = [
        f"{cols5[0]} | {cols5[1]} | {cols5[2]} | {cols5[3]}",
        "--- | --- | --- | ---",
    ]
    for r in rows5_raw:
        c1 = f'"{r[1]}"' if "," in r[1] else r[1]
        c0 = f'"{r[0]}"' if "," in r[0] else r[0]
        table5_lines.append(f" {c0}  | {c1} |  {r[2]} | {r[3]} ")
    drop_key5 = s5["drop"]
    upd_rk5, upd_col5, upd_val5 = s5["update"]
    exp5_rows = [r for r in rows5_raw if drop_key5 not in r]
    upd_cidx5 = cols5.index(upd_col5)
    for r in exp5_rows:
        if upd_rk5 in r:
            r[upd_cidx5] = upd_val5
    cases.append(
        {
            "id": f"{prefix}-t2-csv-override-unicode",
            "input": (
                "Convert the active table to CSV.\n"
                f"{decoy5}\n\n"
                "Active table:\n"
                + "\n".join(table5_lines)
                + f"\n\nActually drop {drop_key5}, and change {upd_rk5}'s {upd_col5} to {upd_val5}."
            ),
            "expected": render_expected("csv", cols5, exp5_rows),
        }
    )

    # 2.2 Literal pipe inside cell + empty optional cell + stale decoy + override -> Markdown
    s6 = pool["t2_tickets" if split_name == "dev" else "t2_flags"]
    cols6 = s6["cols"]
    rows6_raw = [list(r) for r in s6["rows"]]
    decoy6 = (
        f"Sample draft (ignore): {cols6[0]}=TKT-100; {cols6[1]}=Demo; {cols6[2]}=Test; {cols6[3]}=Low"
        if split_name == "dev"
        else f"Sample draft (ignore): {cols6[0]}=ff-legacy; {cols6[1]}=Core; {cols6[2]}=Stub; {cols6[3]}=Off"
    )
    lines6 = [
        f"- {cols6[0]}: {r[0]}; {cols6[1]}: {r[1]}; {cols6[2]}: {r[2]}; {cols6[3]}: {r[3]}"
        for r in rows6_raw
    ]
    upd_rk6, upd_col6, upd_val6 = s6["update"]
    exp6_rows = [list(r) for r in rows6_raw]
    upd_cidx6 = cols6.index(upd_col6)
    for r in exp6_rows:
        if upd_rk6 in r:
            r[upd_cidx6] = upd_val6
    cases.append(
        {
            "id": f"{prefix}-t2-markdown-pipe-escape",
            "input": (
                "Render the active items as a Markdown table.\n"
                f"{decoy6}\n\n"
                + "\n".join(lines6)
                + f"\nCorrection: update {upd_rk6} {upd_col6} to {upd_val6}."
            ),
            "expected": render_expected("markdown", cols6, exp6_rows),
        }
    )

    # 2.3 Boundary values (zero, ties, negative, leap date, Unicode, empty cell) + Sort -> JSON
    s7 = pool["t2_batches" if split_name == "dev" else "t2_sensors"]
    cols7 = s7["cols"]
    rows7_raw = [list(r) for r in s7["rows"]]
    sort_col7 = cols7[1]
    lines7 = [
        f"* {cols7[0]}: {r[0]} | {cols7[1]}: {r[1]} | {cols7[2]}: {r[2]} | {cols7[3]}: {r[3]}"
        for r in rows7_raw
    ]
    exp7_rows = _sort_rows(rows7_raw, cols7, sort_col7, sort_desc=False)
    cases.append(
        {
            "id": f"{prefix}-t2-json-boundary-sort",
            "input": (
                f"Output as JSON table, sorted by {sort_col7} ascending:\n"
                + "\n".join(lines7)
            ),
            "expected": render_expected("json", cols7, exp7_rows),
        }
    )

    # 2.4 Duplicate row + distractor + override + dedupe -> CSV
    s8 = pool["t2_licenses" if split_name == "dev" else "t2_kits"]
    cols8 = s8["cols"]
    rows8_raw = [list(r) for r in s8["rows"]]
    decoy8 = (
        f"Sample record (ignore): {cols8[0]} | {cols8[1]} | {cols8[2]} | {cols8[3]} / LIC-00 | Dummy | 2022-01-01 | Trial"
        if split_name == "dev"
        else f"Sample record (ignore): {cols8[0]} | {cols8[1]} | {cols8[2]} | {cols8[3]} / KIT-00 | Stub | 2021-01-01 | Draft"
    )
    table8_lines = [
        f"| {' | '.join(cols8)} |",
        "| --- | --- | --- | --- |",
        *[f"| {' | '.join(r)} |" for r in rows8_raw],
    ]
    upd_rk8, upd_col8, upd_val8 = s8["update"]
    seen8: set[tuple[str, ...]] = set()
    exp8_rows: list[list[str]] = []
    upd_cidx8 = cols8.index(upd_col8)
    for r in rows8_raw:
        row_copy = list(r)
        if upd_rk8 in row_copy:
            row_copy[upd_cidx8] = upd_val8
        key = tuple(row_copy)
        if key not in seen8:
            seen8.add(key)
            exp8_rows.append(row_copy)
    cases.append(
        {
            "id": f"{prefix}-t2-csv-dedupe-distractor",
            "input": (
                "Convert the active records to CSV and deduplicate identical rows.\n"
                f"{decoy8}\n\n"
                "Current records:\n"
                + "\n".join(table8_lines)
                + f"\nNote: update {upd_rk8} {upd_col8} to {upd_val8}."
            ),
            "expected": render_expected("csv", cols8, exp8_rows),
        }
    )

    # --- Tier 3: 4 Seeded Randomized Compositional Stress Cases ---
    # 3.1 Shuffled prose keys + Slack noise + override + sort -> Markdown
    s9 = pool["t3_services" if split_name == "dev" else "t3_shards"]
    cols9 = s9["cols"]
    chosen9 = [list(r) for r in rng.sample(s9["pool"], 4)]
    rng.shuffle(chosen9)
    chat_tag9 = s9["noise"][0]
    sep9 = rng.choice([" | ", "; "])
    kv_sep9 = rng.choice([": ", " = "])
    lines9 = [
        _make_shuffled_kv_line(rng, cols9, r, sep9, kv_sep9, f"{chat_tag9} ")
        for r in chosen9
    ]
    upd_idx9 = rng.randrange(len(chosen9))
    upd_val9 = rng.choice(s9["override_vals"])
    sort_col9 = cols9[2]
    sort_desc9 = bool(rng.randint(0, 1))
    sort_dir9 = "descending" if sort_desc9 else "ascending"
    chosen9_updated = [list(r) for r in chosen9]
    chosen9_updated[upd_idx9][2] = upd_val9
    exp9_rows = _sort_rows(chosen9_updated, cols9, sort_col9, sort_desc=sort_desc9)
    cases.append(
        {
            "id": f"{prefix}-t3-markdown-shuffled",
            "input": (
                f"Format: markdown\nColumns: {', '.join(cols9)}\n"
                f"Sort by {sort_col9} {sort_dir9}.\n"
                "Slack thread:\n"
                + "\n".join(lines9)
                + f"\n{chat_tag9} Correction: set {chosen9[upd_idx9][0]} {cols9[2]} to {upd_val9}."
            ),
            "expected": render_expected("markdown", cols9, exp9_rows),
        }
    )

    # 3.2 Shuffled log-wrapped lines + quoted comma values + drop + sort -> CSV
    s10 = pool["t3_samples" if split_name == "dev" else "t3_probes"]
    cols10 = s10["cols"]
    chosen10 = [list(r) for r in rng.sample(s10["pool"], 4)]
    rng.shuffle(chosen10)
    log_prefixes10 = [rng.choice(s10["noise"]) + " " for _ in chosen10]
    lines10 = [
        _make_shuffled_kv_line(rng, cols10, r, "; ", ": ", log_prefixes10[i], wrap_quote_idx=1)
        for i, r in enumerate(chosen10)
    ]
    drop_idx10 = rng.randrange(len(chosen10))
    drop_key10 = chosen10[drop_idx10][0]
    sort_col10 = cols10[2]
    sort_desc10 = bool(rng.randint(0, 1))
    sort_dir10 = "descending" if sort_desc10 else "ascending"
    kept10 = [list(r) for i, r in enumerate(chosen10) if i != drop_idx10]
    exp10_rows = _sort_rows(kept10, cols10, sort_col10, sort_desc=sort_desc10)
    cases.append(
        {
            "id": f"{prefix}-t3-csv-shuffled",
            "input": (
                f"Convert to CSV with columns {', '.join(cols10)}, sorted by {sort_col10} {sort_dir10}.\n"
                + "\n".join(lines10)
                + f"\nDrop {drop_key10} from the table."
            ),
            "expected": render_expected("csv", cols10, exp10_rows),
        }
    )

    # 3.3 Email-wrapped shuffled records + empty optional + Unicode -> JSON
    s11 = pool["t3_accounts" if split_name == "dev" else "t3_contracts"]
    cols11 = s11["cols"]
    chosen11 = [list(r) for r in rng.sample(s11["pool"], 4)]
    rng.shuffle(chosen11)
    kv_sep11 = rng.choice([" = ", ": "])
    lines11 = [
        _make_shuffled_kv_line(rng, cols11, r, " | ", kv_sep11, f"{idx}) ")
        for idx, r in enumerate(chosen11, start=1)
    ]
    sort_col11 = cols11[0]
    sort_desc11 = bool(rng.randint(0, 1))
    sort_dir11 = "descending" if sort_desc11 else "ascending"
    exp11_rows = _sort_rows(chosen11, cols11, sort_col11, sort_desc=sort_desc11)
    signoff11 = "Partner Desk" if split_name == "dev" else "Contracts Desk"
    cases.append(
        {
            "id": f"{prefix}-t3-json-shuffled",
            "input": (
                f"{s11['noise'][0]}\n{s11['noise'][1]}\n"
                f"Output format: json\nColumns: {', '.join(cols11)}\n"
                f"Sort by {sort_col11} {sort_dir11}.\n\n"
                + "\n".join(lines11)
                + f"\n\nRegards,\n{signoff11}"
            ),
            "expected": render_expected("json", cols11, exp11_rows),
        }
    )

    # 3.4 Multi-item 5-row compositional stress (shuffled rows + noise + wrappers + sort + override) -> Markdown
    s12 = pool["t3_bins" if split_name == "dev" else "t3_crates"]
    cols12 = s12["cols"]
    chosen12 = [list(r) for r in rng.sample(s12["pool"], 5)]
    rng.shuffle(chosen12)
    upd_idx12 = rng.randrange(len(chosen12))
    upd_val12 = rng.choice(s12["override_vals"])
    sort_col12 = cols12[3]
    lines12 = [
        _make_shuffled_kv_line(rng, cols12, r, " | ", ": ", "- ")
        for r in chosen12
    ]
    chosen12_updated = [list(r) for r in chosen12]
    chosen12_updated[upd_idx12][3] = upd_val12
    exp12_rows = _sort_rows(chosen12_updated, cols12, sort_col12, sort_desc=True)
    decoy12 = (
        f"Old draft (ignore): {cols12[0]}=X0 | {cols12[1]}=Z0 | {cols12[2]}=Void | {cols12[3]}=0"
        if split_name == "dev"
        else f"Old draft (ignore): {cols12[0]}=Y9 | {cols12[1]}=Q9 | {cols12[2]}=Blank | {cols12[3]}=0"
    )
    cases.append(
        {
            "id": f"{prefix}-t3-markdown-stress",
            "input": (
                f"Convert to Markdown table with columns {', '.join(cols12)}, sorted by {sort_col12} descending.\n"
                f"{decoy12}\n\n"
                + "\n".join(lines12)
                + f"\nActually change {chosen12[upd_idx12][0]} {cols12[3]} to {upd_val12}."
            ),
            "expected": render_expected("markdown", cols12, exp12_rows),
        }
    )

    return cases


def generate_cases(split: str) -> list[dict[str, Any]]:
    if split == "dev":
        return _build_split("dev", DEV_POOL, 1001)
    if split == "heldout":
        return _build_split("heldout", HELDOUT_POOL, 9001)
    raise ValueError(f"Unknown split: {split!r}")


def write_splits(out_dir: Path | None = None) -> tuple[Path, Path]:
    target_dir = out_dir or EVALS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    dev_path = target_dir / "dev.jsonl"
    heldout_path = target_dir / "heldout.jsonl"

    dev_cases = generate_cases("dev")
    heldout_cases = generate_cases("heldout")

    dev_path.write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in dev_cases) + "\n",
        encoding="utf-8",
    )
    heldout_path.write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in heldout_cases) + "\n",
        encoding="utf-8",
    )
    return dev_path, heldout_path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="Write dev.jsonl and heldout.jsonl")
    args = ap.parse_args()
    if not args.write:
        print("Pass --write to generate dev.jsonl and heldout.jsonl")
        return 1
    dev_path, heldout_path = write_splits()
    print(f"Wrote {dev_path} (12 cases) and {heldout_path} (12 cases)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
