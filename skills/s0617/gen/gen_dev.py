#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s0617"
SAMPLE_NO = 617

LIBRARIES = [
    "Harbor Street Branch", "Oak Ridge Library", "Maple Grove Branch",
    "Riverside Reading Room", "Cedar Hollow Library", "North Pine Branch",
    "Willow Park Library", "East Lake Branch", "Summit Ridge Library",
    "Brookfield Branch",
]

EQUIP_CUES = {
    "all_in_service": ["all in service", "every item in service"],
    "some_out_of_service": ["out of service", "under repair"],
    "none_in_service": ["none in service", "all out of service"],
}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_num(x, commas):
    return f"{x:,}" if commas else str(x)


def build(seed, n):
    k = h(seed, n, "all")
    lib = LIBRARIES[h(seed, n, "lib") % len(LIBRARIES)]
    commas = (h(seed, n, "comma") % 2) == 0
    name_first = (h(seed, n, "namepos") % 2) == 0
    abbrev = (h(seed, n, "abbr") % 2) == 0

    checkouts = 50 + h(seed, n, "co") % 2400
    returns = 30 + h(seed, n, "re") % 2400
    mat_total = 300 + h(seed, n, "mt") % 9000
    on_shelf = mat_total - (h(seed, n, "off") % max(1, mat_total // 5))
    eq_total = 1 + h(seed, n, "et") % 40
    mode = h(seed, n, "status") % 3
    if mode == 0:
        eq_in = eq_total
        status = "all_in_service"
    elif mode == 1:
        eq_in = h(seed, n, "ein") % eq_total
        if eq_in == eq_total:
            eq_in = eq_total - 1
        status = "some_out_of_service"
    else:
        eq_in = 0
        status = "none_in_service"
    if eq_total == 1 and status == "some_out_of_service":
        eq_in = 0
    if eq_in == 0 and status != "none_in_service":
        status = "none_in_service" if eq_total > 0 and eq_in == 0 else status
    if status == "some_out_of_service" and eq_in == 0:
        status = "none_in_service"
    if status == "none_in_service":
        eq_in = 0
    if status == "all_in_service":
        eq_in = eq_total

    cue = EQUIP_CUES[status][h(seed, n, "cue") % len(EQUIP_CUES[status])]

    def num(x):
        return fmt_num(x, commas)

    co_word = "checkouts" if not abbrev else "checkouts (co)"
    lines = []
    if name_first:
        lines.append(f"Library log: {lib} | branch header as written.")
    else:
        lines.append("Library circulation, materials, and equipment log excerpt.")
    lines.append("Circulation section:")
    lines.append(f"- {num(checkouts)} {co_word} recorded this period.")
    lines.append(f"- {num(returns)} returns recorded this period.")
    lines.append("Materials section:")
    lines.append(f"- Catalogued materials total: {num(mat_total)}.")
    lines.append(f"- Materials listed on shelf: {num(on_shelf)}.")
    lines.append("Equipment section:")
    lines.append(f"- Equipment items listed: {num(eq_total)}.")
    lines.append(f"- Equipment items in service: {num(eq_in)}.")
    lines.append(f"- Overall equipment status: {cue}.")
    if not name_first:
        lines.insert(0, f"Branch: {lib}")
    text = "\n".join(lines)

    facts = {
        "library_name": lib,
        "circulation_checkouts": checkouts,
        "circulation_returns": returns,
        "materials_total": mat_total,
        "materials_on_shelf": on_shelf,
        "equipment_total": eq_total,
        "equipment_in_service": eq_in,
        "equipment_status": status,
    }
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
    a = ap.parse_args()
    for n in range(a.per_task):
        row = build(a.seed, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
