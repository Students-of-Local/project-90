#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s0408"
SAMPLE_NO = 408

WORKER_FIRST = ["Dana", "Priya", "Marcus", "Lena", "Tomas", "Ines", "Owen", "Keiko", "Ravi", "Ada"]
WORKER_LAST = ["Whitlock", "Raman", "Ode", "Brandt", "Villareal", "Chen", "Mbeki", "Sato", "Halvorsen", "Quinn"]
MACHINE_PREFIX = ["CNC", "PRS", "LTH", "WLD", "GRD"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_case(seed, n):
    # Build a small, self-consistent shift packet.
    nw = 2 + h(seed, n, "nw") % 2
    nm = 2
    nj = 2 + h(seed, n, "nj") % 2
    workers = []
    used = set()
    for i in range(nw):
        name = f"{pick(WORKER_FIRST, seed, n, f'wf{i}')} {pick(WORKER_LAST, seed, n, f'wl{i}')}"
        while name in used:
            name += "x"
        used.add(name)
        perf = 80 + (h(seed, n, f"wp{i}") % 45)
        workers.append({"worker_name": name, "performance_pct": float(perf)})
    machines = []
    for i in range(nm):
        mid = f"{pick(MACHINE_PREFIX, seed, n, f'mp{i}')}-{10 + (h(seed, n, f'mn{i}') % 80)}"
        cap = 40 + (h(seed, n, f"cap{i}") % 90) * 10
        delay = (h(seed, n, f"dl{i}") % 6) * 15
        machines.append({"machine_id": mid, "capacity_per_hour": cap, "delay_minutes": delay})
    jobs = []
    for i in range(nj):
        jid = f"J-{2400 + (h(seed, n, f'jn{i}') % 600)}"
        m = machines[i % nm]
        w = workers[h(seed, n, f'jw{i}') % nw]
        qty = 100 + (h(seed, n, f"jq{i}") % 40) * 25
        due = 2 + h(seed, n, f"jd{i}") % 8
        jobs.append({"job_id": jid, "machine_id": m["machine_id"],
                     "worker_name": w["worker_name"], "quantity": qty, "due_hours": due})
    return {"workers": workers, "machines": machines, "jobs": jobs}


def fmt_pct(p):
    return f"{p:g}%"


def render(facts, seed, n):
    style = h(seed, n, "style") % 3
    lines = []
    if style == 0:
        lines.append("SHIFT PLANNING PACKET")
        lines.append("Operator performance roster:")
        for w in facts["workers"]:
            lines.append(f"  {w['worker_name']} - recent average performance {fmt_pct(w['performance_pct'])} of standard rate")
        lines.append("Machine sheet (rated capacity units/hour; anticipated delay minutes):")
        for m in facts["machines"]:
            lines.append(f"  {m['machine_id']}: capacity {m['capacity_per_hour']} per hour, expected delay {m['delay_minutes']} minutes")
        lines.append("Production schedule:")
        for j in facts["jobs"]:
            lines.append(f"  {j['job_id']} | machine {j['machine_id']} | operator {j['worker_name']} | quantity {j['quantity']} | due at hour {j['due_hours']}")
    elif style == 1:
        lines.append("Shift packet for tomorrow. Roster first.")
        ws = "; ".join(f"{w['worker_name']} runs at {fmt_pct(w['performance_pct'])} of standard" for w in facts["workers"])
        lines.append(f"Workers: {ws}.")
        ms = "; ".join(f"{m['machine_id']} rated {m['capacity_per_hour']} units an hour with {m['delay_minutes']} min expected delay" for m in facts["machines"])
        lines.append(f"Machines: {ms}.")
        for j in facts["jobs"]:
            lines.append(f"Job {j['job_id']} runs on {j['machine_id']} with {j['worker_name']}, qty {j['quantity']}, due in {j['due_hours']} hours.")
    else:
        lines.append("Packet A - operator roster")
        for w in facts["workers"]:
            lines.append(f"{w['worker_name']} | perf {fmt_pct(w['performance_pct'])}")
        lines.append("Packet B - machines")
        for m in facts["machines"]:
            lines.append(f"{m['machine_id']} | cap/hr {m['capacity_per_hour']} | delay {m['delay_minutes']} min")
        lines.append("Packet C - schedule")
        for j in facts["jobs"]:
            lines.append(f"{j['job_id']} / {j['machine_id']} / {j['worker_name']} / {j['quantity']} units / due {j['due_hours']} h")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        facts = make_case(args.seed, n)
        text = render(facts, args.seed, n)
        if text in seen:
            continue
        seen.add(text)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + ("\n" if out else ""))


if __name__ == "__main__":
    main()
