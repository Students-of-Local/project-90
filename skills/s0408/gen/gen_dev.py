import argparse
import hashlib
import json
import sys

TASK_SAMPLE = 408

WORKERS = ["Dana Whitfield", "Tomas Reyes", "Mei Lin Ortiz", "Harbor Quinn", "Priya Nair",
           "Lukas Brandt", "Amara Okafor", "Jonas Keller", "Sofia Marin", "Ravi Menon"]
MACHINES = ["CNC Mill 2", "Press 7", "Lathe 3", "Packaging Line A", "Grinder 4",
            "Welder 1", "Drill Bay 5", "Assembly Cell B"]


def pick(seed, n, tag, options):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return options[int(h[:12], 16) % len(options)]


def num(seed, n, tag, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return lo + int(h[:12], 16) % (hi - lo + 1)


def make_job(seed, n, j):
    tag = f"j{j}"
    return {
        "job_id": f"WO-{5100 + n * 7 + j}",
        "worker": pick(seed, n, tag + "w", WORKERS),
        "machine": pick(seed, n, tag + "m", MACHINES),
        "units": num(seed, n, tag + "u", 40, 2400),
        "rate_per_hr": num(seed, n, tag + "r", 8, 420),
        "efficiency_pct": num(seed, n, tag + "e", 60, 110),
        "delay_min": num(seed, n, tag + "d", 0, 120),
        "window_min": num(seed, n, tag + "s", 120, 480),
    }


def fmt_units(u, style):
    return f"{u:,}" if style % 2 == 0 and u >= 1000 else str(u)


def render(facts, style):
    jobs = facts["jobs"]
    lim = facts["overtime_limit_min"]
    lines = []
    if style == 0:
        lines.append(f"Shift plan sheet. Overtime allowance per job: {lim} minutes.")
        lines.append("Job | Worker | Machine | Qty | Rated units/hr | Efficiency | Delay | Window")
        for j in jobs:
            lines.append(
                f"{j['job_id']} | {j['worker']} | {j['machine']} | {fmt_units(j['units'], 0)} | "
                f"{j['rate_per_hr']} | {j['efficiency_pct']}% | {j['delay_min']} min | {j['window_min']} min")
    elif style == 1:
        lines.append(f"Planning note: the supervisor allows up to {lim} minutes of overtime on any one job.")
        for j in jobs:
            lines.append(
                f"Work order {j['job_id']} is given to {j['worker']} on {j['machine']}, "
                f"{fmt_units(j['units'], 1)} units to make. The machine is rated at {j['rate_per_hr']} units per hour, "
                f"and {j['worker']} runs at {j['efficiency_pct']} percent. Expected delay is {j['delay_min']} minutes "
                f"and the scheduled window is {j['window_min']} minutes.")
    else:
        lines.append("Packet for shift lead.")
        lines.append(f"Memo: overtime cap per job is {lim} min.")
        for j in jobs:
            lines.append(f"-- Job card {j['job_id']} --")
            lines.append(f"Operator: {j['worker']}")
            lines.append(f"Station: {j['machine']}")
            lines.append(f"Order qty {fmt_units(j['units'], 1)}; capacity {j['rate_per_hr']}/hr; "
                         f"performance {j['efficiency_pct']} percent of standard.")
            lines.append(f"Delay allowance {j['delay_min']} min; slot length {j['window_min']} min.")
    return "\n".join(lines)


def build(seed, n):
    k = num(seed, n, "k", 1, 3)
    jobs = [make_job(seed, n, j) for j in range(k)]
    # edge case: sometimes force an exact-boundary job
    if n % 4 == 0 and jobs:
        j = jobs[0]
        j["delay_min"] = 0
        j["efficiency_pct"] = 100
        j["rate_per_hr"] = 60
        j["units"] = 60
        j["window_min"] = 60 + 45
    facts = {"overtime_limit_min": num(seed, n, "lim", 15, 90), "jobs": jobs}
    style = n % 3
    text = render(facts, style)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t{TASK_SAMPLE}-{n:02d}", "sample_no": TASK_SAMPLE,
               "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
