import argparse
import hashlib
import json
import sys

FAMILY = "s0936"
SAMPLE_NO = 936
TASK_CODE = "t936"

WORKERS = ["Dana Pellerin", "Marco Quintero", "Priya Anand", "Tomasz Lindqvist", "Felicia Okonkwo", "Ruben Haddad"]
ITEMS = ["Volleyballs", "Pool noodles", "Basketballs", "Jump ropes", "Cones", "Badminton rackets", "First aid kits", "Bench pads"]
PLACES = ["Eastside Rec Center", "Riverbend Park", "Harbor Youth Hall", "Northfield Gym"]
STYLES = ["register", "prose", "packet"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(v, n, seed, salt):
    if v >= 1000 and h(seed, n, salt) % 2 == 0:
        return f"{v:,}"
    return str(v)


def fmt_hours(x):
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def build(seed, n):
    worker = pick(WORKERS, seed, n, "w")
    place = pick(PLACES, seed, n, "p")
    style = STYLES[h(seed, n, "s") % 3]
    k_shifts = 2 + h(seed, n, "k") % 3
    shifts = []
    for i in range(k_shifts):
        hrs = 6 + (h(seed, n, f"sh{i}") % 70) / 10.0
        shifts.append(round(hrs, 1))
    total = round(sum(shifts), 1)
    threshold = [20, 25, 30, 35][h(seed, n, "th") % 4]
    overtime = round(max(0.0, total - threshold), 1)

    k_items = 2 + h(seed, n, "ki") % 3
    used = []
    inv = []
    for i in range(k_items):
        name = pick(ITEMS, seed, n, f"it{i}")
        if name in used:
            name = ITEMS[(ITEMS.index(name) + i + 1) % len(ITEMS)]
        if name in used:
            continue
        used.append(name)
        minimum = 4 + h(seed, n, f"mn{i}") % 8
        count = h(seed, n, f"ct{i}") % (minimum + 6)
        inv.append({"item": name, "count": count, "minimum": minimum})

    facts = {
        "worker": worker,
        "shifts": [{"hours": s} for s in shifts],
        "overtime_threshold": threshold,
        "inventory": inv,
    }

    shift_text = ", ".join(fmt_hours(s) for s in shifts)
    inv_lines = [f"{it['item']} counted {it['count']}, reorder minimum {it['minimum']}" for it in inv]
    inv_text = "; ".join(inv_lines)

    if style == "register":
        body = (f"Time sheet - {place}\nEmployee: {worker}\n"
                f"Shift hours: {shift_text}\n"
                f"Weekly overtime threshold: {threshold} hours\n"
                f"Inventory audit:\n" + "\n".join(f"  - {l}" for l in inv_lines))
    elif style == "prose":
        body = (f"At {place} this week {worker} logged shifts of {shift_text} hours. "
                f"Overtime starts past {threshold} weekly hours. "
                f"Stock check: {inv_text}.")
    else:
        body = (f"Packet {n}-{seed}.\nDoc A (timesheet, {place}): worker {worker}; hours per shift {shift_text}; "
                f"OT limit {threshold}.\nDoc B (inventory count): {inv_text}.")
    return body, facts, style


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        body, facts, style = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-{TASK_CODE}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": body,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
