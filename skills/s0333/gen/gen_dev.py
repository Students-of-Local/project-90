import argparse
import hashlib
import json
import sys

SEGMENTS = [
    "Harbor Supply Co Floor 3",
    "Westgate Core Link",
    "Northridge Access Ring",
    "Cedar Point Distribution",
    "Lakeside Data Hall B",
    "Summit Edge Uplink",
    "Riverbend Warehouse LAN",
    "Pinecrest Branch Switch",
]


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(d, 16)


def fmt_num(v, n, seed):
    if v >= 1000 and (h(seed, n, "comma") % 2 == 0):
        return f"{v:,}"
    return str(v)


def build(seed, n):
    seg = SEGMENTS[h(seed, n, "seg") % len(SEGMENTS)]
    cap = 40 + h(seed, n, "cap") % 400
    # demand relative to capacity: spread across grow, keep, shrink zones
    mode = h(seed, n, "mode") % 3
    util = [60.0, 70.0, 75.0, 80.0, 85.0][h(seed, n, "util") % 5]
    headroom = [0.0, 5.0, 10.0, 15.0, 20.0][h(seed, n, "head") % 5]
    base_need = cap * util / 100.0
    if mode == 0:
        demand = int(base_need * 1.25) + 5   # forces grow
    elif mode == 1:
        demand = int(base_need * 0.85)       # keep-ish
    else:
        demand = int(base_need * 0.4) + 1    # shrink
    demand = max(demand, 1)
    facts = {
        "segment": seg,
        "current_capacity_units": cap,
        "demand_units": demand,
        "target_utilization_percent": util,
        "growth_headroom_percent": headroom,
    }
    dn = fmt_num(demand, n, seed)
    cn = fmt_num(cap, n, seed)
    style = h(seed, n, "style") % 3
    if style == 0:
        text = (
            f"{seg} capacity review. Current size: {cn} capacity units (ports). "
            f"Measured peak demand: {dn} units. Target maximum utilization: {util}%. "
            f"Growth headroom reserved: {headroom}% of demand. "
            f"Work out whether this segment must grow, can stay, or may shrink."
        )
    elif style == 1:
        text = (
            f"Peak load worksheet. Segment {seg} is provisioned at {cn} units. "
            f"Observed demand peaked at {dn} units. The ceiling we aim to stay under is {util} percent of capacity, "
            f"and we add {headroom} percent headroom on top of demand for growth. "
            f"Determine the required size and the action."
        )
    else:
        text = (
            f"Ticket: capacity check for {seg}. Units installed {cn}; demand {dn} (peak). "
            f"Utilization cap {util}%; growth headroom {headroom}%. "
            f"Size the segment to meet demand and say grow, keep or shrink."
        )
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    out = []
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t333-{n:02d}",
            "sample_no": 333,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
