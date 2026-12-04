import argparse
import hashlib
import json
import sys

FAMILY = "s1149"
SAMPLE_NO = 1149
DRAWER_NAMES = ["Drawer 1", "Drawer 2", "Drawer 3", "Drawer 4", "Drawer 5", "Drawer 6", "Drawer 7", "Drawer 8"]
SUBJECTS = ["Ledger", "Cage", "Vault", "Floor"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def money(v):
    return f"${v:,}" if h_style(v) else f"${v}"


def h_style(v):
    return v % 2 == 0


def build(seed, n):
    k = h(seed, n, "count") % 3 + 2
    names = DRAWER_NAMES[:]
    start = h(seed, n, "start") % len(names)
    names = names[start:] + names[:start]
    drawers = []
    for i in range(k):
        assigned = 1000 * (h(seed, n, f"a{i}") % 8 + 2)
        delta = (h(seed, n, f"d{i}") % 401) - 200
        counted = assigned + delta
        drawers.append({"drawer": names[i], "assigned": assigned, "counted": counted})
    style = h(seed, n, "style") % 3
    lines = []
    for d in drawers:
        a = money(d["assigned"]) if style == 0 else f"{d['assigned']}"
        c = money(d["counted"]) if style == 0 else f"{d['counted']}"
        if style == 2:
            lines.append(f"{d['drawer']} | assigned fund {a} | cash counted {c}")
        else:
            lines.append(f"{d['drawer']}: assigned fund {a}, counted cash {c}.")
    body = "\n".join(lines)
    text = ("Cage fund ledger for the shift.\n" + body +
            "\nPrepare the bank deposit and balance each drawer to its assigned fund.")
    return text, {"drawers": drawers}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
