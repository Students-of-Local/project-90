import argparse
import hashlib
import json
import sys

BRANCHES = ["Harbor Branch", "Maple Street Library", "North Ridge Branch", "Riverside Annex", "Cedar Hollow Branch", "Eastgate Library"]
STATUSES = ["open", "closed"]


def h(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def fmt_num(v, style):
    if style == 0 or v < 1000:
        return str(v)
    return f"{v:,}"


def build(seed, n):
    branch = BRANCHES[h(seed, n, 0) % len(BRANCHES)]
    checkouts = 20 + h(seed, n, 1) % 480
    returns = max(0, checkouts - (h(seed, n, 2) % 40))
    overdue = h(seed, n, 3) % 25
    repair = h(seed, n, 4) % 9
    equip = h(seed, n, 5) % 30
    status = STATUSES[h(seed, n, 6) % 2]
    style = h(seed, n, 7) % 2
    lead = h(seed, n, 8) % 2
    abbr = h(seed, n, 9) % 2

    co = fmt_num(checkouts, style)
    rt = fmt_num(returns, style)
    ov = str(overdue)
    rp = str(repair)
    eq = str(equip)

    if abbr:
        lines = [
            f"Activity log, {branch}. Status: {status}.",
            f"Checkouts (qty): {co}",
            f"Returns (qty): {rt}",
            f"Overdue items: {ov}",
            f"Items in repair: {rp}",
            f"Equipment loans (YTD): {eq}",
        ]
    else:
        lines = [
            f"Activity log, {branch}. Status: {status}.",
            f"The branch recorded {co} checkouts and {rt} returns this period.",
            f"{ov} items are overdue, {rp} items are in repair, and there were {eq} equipment loans.",
        ]
    if lead:
        text = "\n".join(lines)
        text = f"{branch} log follows.\n" + text
    else:
        text = "\n".join(lines)

    facts = {
        "branch": branch,
        "checkouts": checkouts,
        "returns": returns,
        "overdue_items": overdue,
        "items_in_repair": repair,
        "equipment_loans": equip,
        "status": status,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    sample_nos = [617]
    for sn in sample_nos:
        for n in range(a.per_task):
            text, facts = build(a.seed, n)
            row = {
                "id": f"d-s{a.seed}-t{sn}-{n:02d}",
                "sample_no": sn,
                "input": text,
                "facts": facts,
            }
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
