#!/usr/bin/env python3
"""Development case generator for family s1372 (plating machine setups)."""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1372
TASK_STATEMENT = "Read production schedules to determine setups of equipment and machines."

PROCESSES = [
    ("zinc_plate", "Zinc", "zinc"),
    ("nickel_plate", "Nickel", "nickel"),
    ("chrome_plate", "Chrome", "chromium"),
    ("anodize", "Anodize", "anodise"),
]

BATHS = {
    "zinc_plate": ["ZN-ACID-3", "ZN-ALK-2", "ZN-CHLOR-5"],
    "nickel_plate": ["NI-SULF-1", "NI-WATT-4"],
    "chrome_plate": ["CR-HEX-2", "CR-TRI-7"],
    "anodize": ["AN-SULF-6", "AN-HARD-8"],
}

RACKS = ["Rack H", "Rack M", "Barrel", "Jig T", "Basket B"]
MACHINES = ["Line 1", "Line 2", "Line 3", "Tank Bay A", "Tank Bay C"]
FAMILIES = ["Bracket B7", "Shaft S40", "Hinge H12", "Clip C3", "Plate P9", "Knob K5"]
SCHED_PREFIX = ["SCH", "SCHED", "PS"]

HIGH_CURRENT = 100.0
LONG_CYCLE = 45


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def fmt_amps(v, comma, style):
    if style == 0:
        return f"{v:.1f} A"
    return f"{v:.1f} amps"


def build_run(seed, n, idx):
    tag = f"r{idx}"
    proc_key, proc_word, proc_alt = PROCESSES[h(seed, n, tag + "p") % 4]
    bath = pick(BATHS[proc_key], seed, n, tag + "b")
    rack = pick(RACKS, seed, n, tag + "k")
    machine = pick(MACHINES, seed, n, tag + "m")
    family = pick(FAMILIES, seed, n, tag + "f")
    amps = 20.0 + (h(seed, n, tag + "a") % 1800) / 10.0
    dur = 10 + (h(seed, n, tag + "d") % 90)
    run_id = f"R-{idx + 1:02d}"
    return {
        "run_id": run_id,
        "machine": machine,
        "part_family": family,
        "process": proc_key,
        "proc_word": proc_word,
        "proc_alt": proc_alt,
        "bath_chemistry": bath,
        "rack_type": rack,
        "current_amps": round(amps, 1),
        "duration_min": dur,
    }


def render_run_line(run, style, comma):
    amps = run["current_amps"]
    amp_txt = f"{amps:,.1f}" if (comma and amps >= 1000) else f"{amps:.1f}"
    if style == 0:
        return (f"{run['run_id']} | {run['machine']} | {run['part_family']} | "
                f"{run['proc_word']} plate | bath {run['bath_chemistry']} | "
                f"{run['rack_type']} | {amp_txt} A | {run['duration_min']} min")
    if style == 1:
        return (f"Run {run['run_id']} on {run['machine']} runs {run['part_family']} "
                f"through {run['proc_word']} ({run['proc_alt']}) using bath "
                f"{run['bath_chemistry']} in {run['rack_type']} at {amp_txt} amps "
                f"for {run['duration_min']} minutes.")
    return (f"- {run['run_id']}: {run['machine']}, part {run['part_family']}, "
            f"process {run['proc_alt']}, chemistry {run['bath_chemistry']}, "
            f"fixture {run['rack_type']}, rectifier {amp_txt}A, cycle {run['duration_min']}m")


def build_case(seed, n):
    num_runs = 1 + (h(seed, n, "nruns") % 4)
    sched_pref = pick(SCHED_PREFIX, seed, n, "sp")
    sched_id = f"{sched_pref}-{4000 + (h(seed, n, 'sid') % 900)}"
    runs = [build_run(seed, n, i) for i in range(num_runs)]
    style = h(seed, n, "style") % 3
    comma = (h(seed, n, "comma") % 2) == 0
    lines = [render_run_line(r, style, comma) for r in runs]
    if style == 0:
        header = f"Production schedule {sched_id}\nRun | Machine | Part | Process | Bath | Fixture | Current | Time"
        body = header + "\n" + "\n".join(lines)
    elif style == 1:
        body = f"Schedule {sched_id} for the plating area follows.\n" + "\n".join(lines)
    else:
        body = f"Packet {sched_id}:\n" + "\n".join(lines) + "\nEnd of packet."
    text = body
    facts_runs = []
    for r in runs:
        facts_runs.append({
            "run_id": r["run_id"],
            "machine": r["machine"],
            "part_family": r["part_family"],
            "process": r["process"],
            "bath_chemistry": r["bath_chemistry"],
            "rack_type": r["rack_type"],
            "current_amps": r["current_amps"],
            "duration_min": r["duration_min"],
        })
    facts = {"schedule_id": sched_id, "runs": facts_runs}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for n in range(args.per_task):
        text, facts = build_case(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
