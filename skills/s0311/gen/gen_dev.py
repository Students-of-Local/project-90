#!/usr/bin/env python3
"""Development case generator for family s0311.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
Facts describe a data-model excerpt plus a business process step log; the
input presents them as realistic documents (schema listings, FK notes,
process logs) with varied layouts, abbreviations and thousands separators.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 311
TASK_ID = "16129"

PROCESS_NAMES = [
    "Harbor Supply Co Order Intake",
    "Quillon Depot Returns Handling",
    "Northgate Parts Replenishment",
    "Cedar Lane Invoice Settlement",
    "Birchwood Claims Review",
    "Tamarack Shipment Dispatch",
    "Lakeside Vendor Onboarding",
    "Ember Field Service Booking",
]
TABLES = [
    "customer_account", "sales_order", "return_case", "refund_note",
    "shipment_line", "vendor_master", "invoice_header", "claim_file",
]
COLUMNS = [
    "account_id", "order_total", "logged_at", "units_back", "memo",
    "opened_on", "is_rush", "case_id", "qty_shipped", "vendor_code",
    "invoice_amt", "claim_status",
]
SQL_TYPES = ["text", "integer", "decimal", "date", "timestamp", "boolean"]
SQL_CUES = {
    "text": "VARCHAR", "integer": "INT", "decimal": "DECIMAL",
    "date": "DATE", "timestamp": "TIMESTAMP", "boolean": "BOOLEAN",
}
KEY_ROLES = ["primary_key", "foreign_key", "plain"]
KEY_CUES = {"primary_key": "PK", "foreign_key": "FK", "plain": "no key"}
NULL_CUES = {"required": "NOT NULL", "optional": "nullable"}
FK_UNIQ_CUES = {"unique": "UNIQUE", "not_unique": "many rows per parent"}
STEP_NAMES = [
    "Receive Order", "Check Stock", "Pack Order", "Log Return",
    "Inspect Goods", "Issue Refund", "Close Case", "Ship Parcel",
]
LANES = ["Sales Desk", "Warehouse Team", "Depot Desk", "Finance Team"]


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def make_facts(seed, n):
    process_name = pick(PROCESS_NAMES, seed, n, "pn")
    # tables: 2 tables, parent and child
    parent = pick(TABLES[:4], seed, n, "pt")
    child_candidates = [t for t in TABLES if t != parent]
    child = pick(child_candidates, seed, n, "ct")

    columns = []
    pk_col = pick(COLUMNS, seed, n, "pk")
    columns.append({
        "table_name": parent,
        "column_name": pk_col,
        "sql_type": pick(["integer", "text"], seed, n, "pkt"),
        "key_role": "primary_key",
        "nullability": "required",
    })
    extra_parent = pick(COLUMNS, seed, n, "ep")
    if extra_parent != pk_col:
        columns.append({
            "table_name": parent,
            "column_name": extra_parent,
            "sql_type": pick(SQL_TYPES, seed, n, "ept"),
            "key_role": "plain",
            "nullability": pick(["required", "optional"], seed, n, "epn"),
        })
    fk_col = pick([c for c in COLUMNS if c != pk_col], seed, n, "fk")
    columns.append({
        "table_name": child,
        "column_name": fk_col,
        "sql_type": pick(["integer", "text"], seed, n, "fkt"),
        "key_role": "foreign_key",
        "nullability": pick(["required", "optional"], seed, n, "fkn"),
    })
    child_extra = pick([c for c in COLUMNS if c not in (pk_col, fk_col)], seed, n, "ce")
    columns.append({
        "table_name": child,
        "column_name": child_extra,
        "sql_type": pick(SQL_TYPES, seed, n, "cet"),
        "key_role": "plain",
        "nullability": pick(["required", "optional"], seed, n, "cen"),
    })

    relationships = [{
        "parent_table": parent,
        "child_table": child,
        "fk_uniqueness": pick(["unique", "not_unique"], seed, n, "fu"),
        "fk_nullability": columns[2]["nullability"],
    }]

    nsteps = 2 + h(seed, n, "ns") % 3
    used = []
    steps = []
    seqs = [5, 10, 15, 20, 25, 30, 35]
    for i in range(nsteps):
        name = pick([s for s in STEP_NAMES if s not in used], seed, n, f"st{i}")
        used.append(name)
        lane = pick(LANES, seed, n, f"ln{i}")
        seq = seqs[(h(seed, n, f"sq{i}") % len(seqs))]
        steps.append({"step_name": name, "lane": lane, "sequence_no": seq})
    # enforce distinct sequence numbers
    seen = set()
    for i, s in enumerate(steps):
        while s["sequence_no"] in seen:
            s["sequence_no"] += 5
        seen.add(s["sequence_no"])

    return {
        "process_name": process_name,
        "columns": columns,
        "relationships": relationships,
        "process_steps": steps,
    }


def render_columns(facts, seed, n):
    style = h(seed, n, "cstyle") % 3
    lines = []
    for c in facts["columns"]:
        sqlc = SQL_CUES[c["sql_type"]]
        keyc = KEY_CUES[c["key_role"]]
        nullc = NULL_CUES[c["nullability"]]
        if style == 0:
            lines.append(f"  {c['table_name']}.{c['column_name']}  {sqlc}  {keyc}  {nullc}")
        elif style == 1:
            lines.append(f"- column {c['column_name']} on table {c['table_name']} is {sqlc}, role: {keyc}, {nullc}")
        else:
            lines.append(f"{c['table_name']} / {c['column_name']} | type {sqlc} | key {keyc} | {nullc}")
    return "\n".join(lines)


def render_relationships(facts, seed, n):
    lines = []
    for r in facts["relationships"]:
        lines.append(
            f"FK: {r['child_table']} references {r['parent_table']}; "
            f"{FK_UNIQ_CUES[r['fk_uniqueness']]}; {NULL_CUES[r['fk_nullability']]}"
        )
    return "\n".join(lines)


def render_steps(facts, seed, n):
    lines = []
    for s in facts["process_steps"]:
        lines.append(f"step {s['sequence_no']}: {s['step_name']} (lane: {s['lane']})")
    return "\n".join(lines)


def render_input(facts, seed, n):
    layout = h(seed, n, "layout") % 3
    pn = facts["process_name"]
    cols = render_columns(facts, seed, n)
    rels = render_relationships(facts, seed, n)
    steps = render_steps(facts, seed, n)
    if layout == 0:
        return (
            f"Process: {pn}\n"
            f"Schema excerpt:\n{cols}\n"
            f"Relationships:\n{rels}\n"
            f"Process step log:\n{steps}"
        )
    if layout == 1:
        return (
            f"Packet for the {pn} documentation review. The data model columns are listed "
            f"below, followed by the foreign key notes and the process steps as logged.\n\n"
            f"{cols}\n\n{rels}\n\n{steps}"
        )
    return (
        f"[doc 1] schema listing\n{cols}\n"
        f"[doc 2] fk notes for {pn}\n{rels}\n"
        f"[doc 3] step log\n{steps}"
    )


def build_row(seed, n):
    facts = make_facts(seed, n)
    text = render_input(facts, seed, n)
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = build_row(args.seed, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
