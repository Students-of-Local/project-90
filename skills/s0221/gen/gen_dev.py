#!/usr/bin/env python3
"""Development case generator for family s0221 (audit findings report)."""
import argparse
import hashlib
import json
import sys

CLIENTS = [
    "Harbor Supply Co", "Delta Mills Ltd", "Northwind Traders", "Cedar Ridge LLC",
    "Bluepeak Foods", "Summit Freight Inc", "Oakline Retail", "Ironbark Tools",
]
PERIODS = [
    "year ended 31 December 2025", "FY2024", "year ended 30 June 2025",
    "fiscal year ended 31 March 2025",
]
AREAS = [
    ("accounts_payable", "accounts payable", "AP"),
    ("accounts_receivable", "accounts receivable", "AR"),
    ("inventory", "inventory", "INV"),
    ("payroll", "payroll", "PR"),
    ("fixed_assets", "fixed assets", "FA"),
]
CONDITIONS = {
    "none": ["cleared without exception", "no exception noted"],
    "no_support": ["no supporting document", "support not located"],
    "wrong_period": ["recorded in wrong period", "cutoff error"],
    "amount_mismatch": ["amount differs from source", "does not agree to source"],
    "no_approval": ["approval missing", "no approval signature"],
    "duplicate": ["duplicate entry", "duplicate of an earlier item"],
}
COND_ORDER = ["none", "no_support", "wrong_period", "amount_mismatch", "no_approval", "duplicate"]


def rnd(seed, n, tag):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(h[:12], 16)


def pick(seq, seed, n, tag):
    return seq[rnd(seed, n, tag) % len(seq)]


def fmt_money(v, commas):
    return f"{v:,}" if commas else str(v)


def make_items(seed, n):
    count = 4 + rnd(seed, n, "count") % 7
    items = []
    prefix = pick([a[2] for a in AREAS], seed, n, "prefix")
    for i in range(count):
        cond = COND_ORDER[rnd(seed, n, f"cond{i}") % len(COND_ORDER)]
        recorded = 500 + (rnd(seed, n, f"rec{i}") % 60000)
        if cond == "none":
            audited = recorded
        elif cond == "no_support":
            audited = 0
        elif cond == "duplicate":
            audited = 0
        elif cond == "no_approval":
            audited = recorded
        elif cond == "wrong_period":
            audited = max(0, recorded - 1000 - rnd(seed, n, f"wp{i}") % 9000)
        else:  # amount_mismatch
            delta = 100 + rnd(seed, n, f"dl{i}") % 6000
            audited = recorded + delta if rnd(seed, n, f"sg{i}") % 2 else max(0, recorded - delta)
        items.append({
            "ref": f"{prefix}-{100 + i + rnd(seed, n, f'rf{i}') % 3}",
            "recorded": recorded,
            "audited": audited,
            "condition": cond,
        })
    return items


def render(seed, n, facts):
    commas = rnd(seed, n, "commas") % 2 == 0
    abbrev = rnd(seed, n, "abbr") % 2 == 0
    lead_client = rnd(seed, n, "lead") % 2 == 0
    area_word = next(a[1] for a in AREAS if a[0] == facts["area"])
    lines = []
    if lead_client:
        lines.append(f"{facts['client']} - audit testing schedule")
    else:
        lines.append("Audit testing schedule")
    lines.append(f"Period: {facts['period']}")
    lines.append(f"Audit area: {area_word}")
    lines.append(f"Performance materiality: {fmt_money(facts['materiality'], commas)} dollars")
    if not lead_client:
        lines.append(f"Client: {facts['client']}")
    lines.append("Items tested:")
    for it in facts["items"]:
        cond_phrase = CONDITIONS[it["condition"]][rnd(seed, n, it["ref"]) % 2]
        rec = fmt_money(it["recorded"], commas)
        aud = fmt_money(it["audited"], commas)
        if abbrev:
            lines.append(f"{it['ref']}: recorded {rec}, per source {aud} ({cond_phrase}).")
        else:
            lines.append(f"Item {it['ref']}: amount in the books {rec}; amount supported by source documents {aud}; note: {cond_phrase}.")
    lines.append("Please prepare the detailed report of the audit findings.")
    return "\n".join(lines)


def build_row(seed, n, sample_no):
    client = pick(CLIENTS, seed, n, "client")
    period = pick(PERIODS, seed, n, "period")
    area = pick(AREAS, seed, n, "area")[0]
    materiality = 2000 + rnd(seed, n, "mat") % 30000
    items = make_items(seed, n)
    facts = {
        "client": client,
        "period": period,
        "area": area,
        "materiality": materiality,
        "items": items,
    }
    text = render(seed, n, facts)
    return {
        "id": f"d-s{seed}-s0221-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = build_row(args.seed, n, 221)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
