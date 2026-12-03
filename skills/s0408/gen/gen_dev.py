#!/usr/bin/env python3
# Dev case generator for family s0408.
import argparse
import hashlib
import json
import sys

FAMILY = "s0408"
SAMPLE_NOS = [408]

WORKER_FIRST = ["Dana", "Priya", "Marcus", "Harbor", "Sam", "Elena", "Tomas", "Iris", "Owen", "Lena"]
WORKER_LAST = ["Whitlock", "Raman", "Ode", "Lindqvist", "Okafor", "Brandt", "Keller", "Mensah", "Varga", "Holt"]
MACHINE_PREFIX = ["CNC", "PRS", "LTH", "WLD", "GRD", "DRL"]


def h(seed, n, tag=""):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag=""):
    return seq[h(seed, n, tag) % len(seq)]


def fmt_int(v, style):
    return f"{v:,}" if style else str(v)


def make_row(seed, n):
    k = h(seed, n, "nw") % 3 + 2
    workers = []
    used = set()
    for i in range(k):
        name = f"{pick(WORKER_FIRST, seed, n, 'f'+str(i))} {pick(WORKER_LAST, seed, n, 'l'+str(i))}"
        if name in used:
            name = name + f" {i}"
        used.add(name)
        pct = 80 + (h(seed, n, 'p' + str(i)) % 41)
        workers.append({"worker_name": name, "performance_pct": pct})
    nm = h(seed, n, "nm") % 2 + 2
    machines = []
    for i in range(nm):
        mid = f"{pick(MACHINE_PREFIX, seed, n, 'm'+str(i))}-{10 + (h(seed,n,'mn'+str(i)) % 80):02d}"
        cap = 40 + (h(seed, n, 'c' + str(i)) % 900)
        delay = (h(seed, n, 'd' + str(i)) % 6) * 15
        machines.append({"machine_id": mid, "capacity_per_hour": cap, "delay_minutes": delay})
    nj = 2 + h(seed, n, "nj") % 2
    jobs = []
    for i in range(nj):
        jid = f"J-{2400 + (h(seed,n,'j'+str(i)) % 900)}"
        mch = machines[i % nm]
        w = workers[h(seed, n, 'w' + str(i)) % k]
        qty = 50 + (h(seed, n, 'q' + str(i)) % 2000)
        due = 2 + h(seed, n, 'du' + str(i)) % 9
        jobs.append({"job_id": jid, "machine_id": mch["machine_id"], "worker_name": w["worker_name"],
                     "quantity": qty, "due_hours": due})
    facts = {"workers": workers, "machines": machines, "jobs": jobs}
    style = h(seed, n, "style") % 2
    lines = ["Shift planning packet.", "", "Operator performance roster:"]
    for w in workers:
        lines.append(f"- {w['worker_name']}: recent average performance {w['performance_pct']}% of standard rate")
    lines.append("")
    lines.append("Machine sheet (rated capacity and expected downtime this shift):")
    for m in machines:
        lines.append(f"- {m['machine_id']}: capacity {fmt_int(m['capacity_per_hour'], style)} units per hour, "
                     f"expected delay {m['delay_minutes']} minutes")
    lines.append("")
    lines.append("Production schedule (job, machine, operator, quantity, due within hours of shift start):")
    for j in jobs:
        lines.append(f"- {j['job_id']} on {j['machine_id']} operated by {j['worker_name']}, "
                     f"qty {fmt_int(j['quantity'], style)}, due in {j['due_hours']} hours")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    for sn in SAMPLE_NOS:
        for n in range(a.per_task):
            text, facts = make_row(a.seed, n)
            key = text.lower()
            if key in seen:
                continue
            seen.add(key)
            row = {"id": f"d-s{a.seed}-t{sn}-{n:02d}", "sample_no": sn, "input": text, "facts": facts}
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
