#!/usr/bin/env python3
import argparse
import datetime
import hashlib
import json

NAMES = ["Juniper", "Blue Moon", "Nina", "Clover", "Marlow", "Pip", "Sable",
         "Tansy", "Ollie", "Wren", "Bramble", "Kestrel", "Dune", "Fennel",
         "Hazel", "Moss", "Pepper", "Quill", "Rye", "Sorrel"]

HANDLERS = ["R. Alvarez", "T. Okafor", "J. Lindqvist", "M. Ferreira",
            "S. Whitlock", "A. Nakamura", "D. Okonkwo", "L. Barros"]


def dg(seed, n, i):
    return hashlib.sha256(f"{seed}-{n}-{i}".encode()).digest()


def pick(d, off, seq):
    return seq[d[off % len(d)] % len(seq)]


def fs(x):
    if isinstance(x, float):
        s = f"{x:.2f}".rstrip("0").rstrip(".")
        return s if s else "0"
    return str(x)


def build_entries(d):
    count = 3 + d[0] % 3
    order = ["health", "diet", "behavior"]
    s = d[1] % 3
    cats = [order[(s + k) % 3] for k in range(count)]
    if d[2] % 2:
        cats = cats[1:] + cats[:1]
    start = datetime.date(2026, 1, 1) + datetime.timedelta(
        days=int.from_bytes(d[3:5], "big") % 280)
    entries = []
    off = 5
    for k, cat in enumerate(cats):
        date = (start + datetime.timedelta(days=k)).isoformat()
        if cat == "health":
            if d[off] % 4 == 0:
                value = round(0.30 + (d[off + 1] % 90) / 100.0, 2)
                baseline = round(value + 0.01 + (d[off + 2] % 5) / 100.0, 2)
            else:
                value = 300 + int.from_bytes(d[off:off + 2], "big") % 400
                baseline = value + 4 + d[off + 1] % 20
        elif cat == "diet":
            baseline = 20 + int.from_bytes(d[off:off + 2], "big") % 30
            value = max(1, baseline - (1 + d[off + 1] % 6))
        else:
            baseline = pick(d, off, [10, 12, 15, 20])
            value = 1 + d[off + 1] % baseline
        entries.append({"date": date, "category": cat,
                        "value": value, "baseline": baseline})
        off += 3
    return entries


def phrase(e, d, k):
    v = fs(e["value"])
    b = fs(e["baseline"])
    c = e["category"]
    if c == "health":
        opts = [f"weigh-in {v}, previous {b}",
                f"body weight {v} on the scale, was {b} at the last check",
                f"weight check {v} against {b} from the prior weigh-in",
                f"scale reading {v}, previous {b}"]
    elif c == "diet":
        opts = [f"fed {v} of {b} offered",
                f"meal {v} eaten out of {b} offered",
                f"ration {v} of the {b} offered",
                f"offered {b}, ate {v}",
                f"{v} of {b} at the evening meal"]
    else:
        opts = [f"training session, {v} correct responses out of {b} trials",
                f"recall drill, {v} correct responses in {b} reps",
                f"{v} correct responses of {b} attempts",
                f"training session, {v} of {b} correct responses"]
    return opts[d[(k * 3 + 7) % len(d)] % len(opts)]


def t0(animal, entries, d):
    wk = datetime.date.fromisoformat(entries[0]["date"]).strftime("week of %b %d, %Y")
    rows = [f"{e['date']}   {e['category'].upper():<9} {phrase(e, d, k)}"
            for k, e in enumerate(entries)]
    return ("RIDGEWAY KENNEL - DAILY CARE SHEET\n"
            f"{wk}\nAnimal: {animal}\n"
            f"Handler on duty: {pick(d, 11, HANDLERS)}\n\n"
            + "\n".join(rows) + "\n")


def t1(animal, entries, d):
    first = datetime.date.fromisoformat(entries[0]["date"])
    head = f"{first.strftime('%B %Y')} - working notes for {animal}\n\n"
    body = "\n".join(f"{e['date']}: {phrase(e, d, k)}."
                     for k, e in enumerate(entries))
    return head + body + "\n"


def t2(animal, entries, d):
    rows = [f"{e['date']}  {e['category']:<9}  {phrase(e, d, k)}"
            for k, e in enumerate(entries)]
    return (f"LOG SHEET - {animal}\n\n"
            "date        kind        notes\n"
            + "\n".join(rows) + "\n")


def t3(animal, entries, d):
    rows = [f"{e['date']} / {phrase(e, d, k)}" for k, e in enumerate(entries)]
    return ("BAY 3 CLINIC CARD\n"
            f"patient name: {animal}\n"
            f"attending: {pick(d, 13, HANDLERS)}\n\n"
            + "\n".join(rows) + "\n")


def t4(animal, entries, d):
    rows = [f"{k + 1}) {e['date']} - {phrase(e, d, k)}"
            for k, e in enumerate(entries)]
    return ("MEADOWBROOK RANCH - DAILY REPORT\n"
            f"animal: {animal}\n"
            f"prepared by: {pick(d, 17, HANDLERS)}\n\n"
            + "\n".join(rows) + "\n")


def t5(animal, entries, d):
    rows = [f'{e["date"]},{e["category"]},"{phrase(e, d, k)}"'
            for k, e in enumerate(entries)]
    return (f"# feeding and health export - {animal}\n"
            "date,kind,note\n" + "\n".join(rows) + "\n")


def t6(animal, entries, d):
    rows = [f"- {e['date']}: {phrase(e, d, k)}" for k, e in enumerate(entries)]
    return f"notes - {animal}\n\n" + "\n".join(rows) + "\n"


def t7(animal, entries, d):
    rows = [f"{k + 1}. {e['date']} {phrase(e, d, k)}"
            for k, e in enumerate(entries)]
    return ("CEDAR HOLLOW SHELTER - INTAKE/PROGRESS LOG\n"
            f"animal: {animal}\n\n" + "\n".join(rows) + "\n")


def t8(animal, entries, d):
    rows = [f"{e['date']} | {phrase(e, d, k)}" for k, e in enumerate(entries)]
    return f"WHITEBOARD (transcribed) - {animal}\n\n" + "\n".join(rows) + "\n"


def t9(animal, entries, d):
    rows = [f"{e['date']} .. {phrase(e, d, k)}" for k, e in enumerate(entries)]
    return ("FEED & HEALTH REGISTER\n"
            f"animal: {animal}\n"
            f"keeper: {pick(d, 19, HANDLERS)}\n\n"
            + "\n".join(rows) + "\n")


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    n = a.per_task
    off = dg(a.seed, 946, 0)[1] % len(TEMPLATES)
    for i in range(n):
        d = dg(a.seed, 946, i)
        animal = NAMES[(i + d[0]) % len(NAMES)]
        entries = build_entries(d)
        text = TEMPLATES[(i + off) % len(TEMPLATES)](animal, entries, d)
        row = {
            "id": f"v-t946-{i:02d}",
            "sample_no": 946,
            "input": text,
            "facts": {"animal_name": animal, "entries": entries},
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
