#!/usr/bin/env python3
"""Development case generator for family s1074 (inventory transfer forms)."""
import argparse
import hashlib
import json

FAMILY_ID = "s1074"
SAMPLE_NO = 1074

LOCATIONS = ["Harbor Store", "Cedar Room", "North Store", "Elm Room", "West Store", "Pine Room", "Birch Store", "Maple Room"]
ITEMS = [
    ("Copy Paper Ream", "SKU-0421", "each"),
    ("Toner Cartridge", "SKU-0877", "each"),
    ("Binder Clip Box", "SKU-0132", "box"),
    ("Hand Sanitizer", "SKU-0590", "case"),
    ("Whiteboard Marker", "SKU-0268", "pack"),
    ("Stapler Heavy", "SKU-0714", "each"),
    ("Trash Liner", "SKU-0345", "case"),
    ("Notepad A5", "SKU-0956", "each"),
]
STATUS_CUES = {
    "completed": ["completed", "moved", "posted"],
    "pending": ["pending", "awaiting", "queued"],
    "cancelled": ["cancelled", "voided", "reversed"],
}
STATUSES = ["completed", "pending", "cancelled"]


def draw(seed, n, mod):
    h = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()
    return int(h, 16) % mod


def fmt_money(v, comma):
    if comma and v >= 1000:
        whole = int(v)
        cents = round((v - whole) * 100)
        return f"${whole:,}.{cents:02d}"
    return f"{v:.2f}"


def build_row(seed, n):
    k = lambda tag, m: draw(seed, f"{n}-{tag}", m)
    src = LOCATIONS[k("src", len(LOCATIONS))]
    dst_choices = [x for x in LOCATIONS if x != src]
    dst = dst_choices[k("dst", len(dst_choices))]
    status = STATUSES[k("status", 3)]
    cue = STATUS_CUES[status][k("cue", len(STATUS_CUES[status]))]
    ref = f"TR-{40000 + draw(seed, f'{n}-ref', 9000)}"
    month = 1 + k("month", 12)
    day = 1 + k("day", 28)
    date = f"2026-{month:02d}-{day:02d}"
    num_lines = 1 + k("nlines", 3)
    lines = []
    for i in range(num_lines):
        name, code, unit = ITEMS[draw(seed, f"{n}-item{i}", len(ITEMS))]
        qty = 1 + draw(seed, f"{n}-qty{i}", 60)
        value = round(1.0 + draw(seed, f"{n}-val{i}", 99000) / 100.0, 2)
        lines.append({"item_name": name, "item_code": code, "quantity": qty, "unit": unit, "unit_value": value})
    comma = k("comma", 2) == 0
    style = k("style", 3)
    string_first = k("sfirst", 2) == 0
    abbrev = k("abbr", 2) == 0

    parts = []
    if style == 0:
        parts.append(f"Inventory transfer log. {ref} dated {date}" + (" (YTD record)" if abbrev else "") + ".")
        parts.append(f"Movement from {src} to {dst}, status {cue}.")
        for ln in lines:
            parts.append(f"Line: {ln['item_name']} ({ln['item_code']}), qty {ln['quantity']} {ln['unit']}, unit value {fmt_money(ln['unit_value'], comma)}.")
    elif style == 1:
        parts.append("Transfer register:")
        parts.append(f"ref={ref} | date={date} | from={src} | to={dst} | state={cue}")
        parts.append("item | code | qty | unit | unit value")
        for ln in lines:
            parts.append(f"{ln['item_name']} | {ln['item_code']} | {ln['quantity']} | {ln['unit']} | {fmt_money(ln['unit_value'], comma)}")
    else:
        parts.append(f"Document 1: transfer slip {ref}, issued {date}, source {src}, destination {dst}.")
        parts.append(f"Document 2: status note, movement {cue}.")
        parts.append("Document 3: items moved:")
        for ln in lines:
            parts.append(f"- {ln['quantity']} {ln['unit']} of {ln['item_name']} code {ln['item_code']} at {fmt_money(ln['unit_value'], comma)} each")
    text = "\n".join(parts)
    if string_first:
        text = f"Transfer {ref}\n" + text

    facts = {
        "transfer_reference": ref,
        "transfer_date": date,
        "source_location": src,
        "destination_location": dst,
        "movement_status": status,
        "lines": lines,
    }
    return {
        "id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}",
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
        print(json.dumps(build_row(args.seed, n)))


if __name__ == "__main__":
    main()
