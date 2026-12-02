import argparse
import hashlib
import json
import sys

SITES = [
    "Ridgeline Tower 12",
    "Cedar Hill Relay 4",
    "North Mesa Site 7",
    "Harbor Point Mast 3",
    "Pine Gap Tower 9",
    "Summit Ridge Node 2",
    "Valley Crossing 5",
    "Lakeview Monopole 8",
]
STATES = [
    ("on_track", ["on track", "on schedule"]),
    ("at_risk", ["at risk", "slipping"]),
    ("delayed", ["delayed", "behind schedule"]),
    ("complete", ["complete", "closed out"]),
]
TASK_ROWS = 10


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, sample_no, n):
    k = h(seed, n)
    pid = f"PRJ-{1000 + (h(seed, n, 'p') % 8999)}"
    site = SITES[h(seed, n, 's') % len(SITES)]
    total = 5 + (h(seed, n, 't') % 16)
    done = h(seed, n, 'd') % (total + 1)
    pct = round(100.0 * done / total, 1)
    state_idx = k % len(STATES)
    state, cues = STATES[state_idx]
    if state == "complete":
        done = total
        pct = 100.0
    cue = cues[(k // 7) % len(cues)]
    pct_text = f"{pct:.1f}%" if (k % 2) else f"{pct:g}%"
    form = k % 3
    if form == 0:
        text = (f"Project log {pid} at {site}. Milestones done: {done} of {total}. "
                f"Progress stands at {pct_text}. Status: {cue}.")
    elif form == 1:
        text = (f"Tower install log\nSite: {site}\nProject ID: {pid}\n"
                f"Milestones {done}/{total} completed (qty {done} of {total} in plan).\n"
                f"Percent complete {pct_text}; schedule is {cue}.")
    else:
        text = (f"Weekly update for {site}: project {pid} has closed {done} of {total} "
                f"milestones, {pct_text} done overall. We are {cue} this week.")
    facts = {
        "project_id": pid,
        "site": site,
        "milestones_completed": done,
        "milestones_total": total,
        "percent_complete": pct,
        "schedule_state": state,
    }
    return {
        "id": f"d-s{seed}-t1345-{sample_no}-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for n in range(args.per_task):
        row = make_row(args.seed, 1345, n)
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
