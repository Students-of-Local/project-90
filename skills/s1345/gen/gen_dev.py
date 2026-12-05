import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1345
TASK_ID = "19412"
N_DEFAULT = 10

PHASES = ["survey", "civil", "erection", "antenna_mount", "commissioning"]
PHASE_CUES = {
    "survey": ["site survey", "survey phase"],
    "civil": ["civil works", "foundation"],
    "erection": ["tower erection", "erection phase"],
    "antenna_mount": ["antenna mount", "antenna install"],
    "commissioning": ["commissioning", "on-air test"],
}
SITE_NAMES = [
    "Ridgeback Site 7", "Harbor Supply Co Yard", "Millbrook Site 3",
    "Cedar Hill Site 12", "North Fork Relay", "Lakeview Site 5",
    "Pine Gap Site 9", "Oakridge Yard 2",
]
PREFIXES = ["PRJ"]
SUFFIXES = ["TW", "CL", "RF", "MW"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def num(seed, n, salt, lo, hi):
    return lo + h(seed, n, salt) % (hi - lo + 1)


def fmt_num(v, style):
    if style == 0 or v < 1000:
        return str(v)
    return f"{v:,}"


def build(seed, n):
    phase = PHASES[(h(seed, n, "phase")) % len(PHASES)]
    project_id = f"PRJ-{num(seed, n, 'pid', 1000, 9999)}-{pick(SUFFIXES, seed, n, 'sfx')}"
    site = pick(SITE_NAMES, seed, n, "site")
    planned = num(seed, n, "plan", 10, 120)
    actual = planned + num(seed, n, "act", -10, 15)
    if actual < 1:
        actual = 1
    total = num(seed, n, "tot", 4, 14)
    completed = num(seed, n, "cmp", 0, total)
    style = h(seed, n, "style") % 3
    cue = PHASE_CUES[phase][h(seed, n, "cue") % 2]
    place = h(seed, n, "place") % 2
    name_first = h(seed, n, "namepos") % 2
    lay = h(seed, n, "layout") % 3

    pl = fmt_num(planned, style)
    ac = fmt_num(actual, style)
    tot_s = str(total)
    cmp_s = str(completed)

    if lay == 0:
        body = (
            f"Project log\n"
            f"Project ID: {project_id}\n"
            f"Site: {site}\n"
            f"Status note: {cue} underway this week.\n"
            f"Schedule: planned {pl} days, elapsed {ac} days to date.\n"
            f"Milestones: {cmp_s} of {tot_s} marked complete."
        )
    elif lay == 1:
        body = (
            f"| Field | Value |\n|---|---|\n"
            f"| Ref | {project_id} |\n"
            f"| Location | {site} |\n"
            f"| Stage | {cue} |\n"
            f"| Plan days | {pl} |\n"
            f"| Days used | {ac} |\n"
            f"| Done / total milestones | {cmp_s} / {tot_s} |"
        )
    else:
        body = (
            f"Weekly update for {site}. Work is in the {cue} stage. "
            f"The job was scheduled for {pl} days and has used {ac} days so far. "
            f"Of {tot_s} milestones in the plan, {cmp_s} are done. "
            f"Reference {project_id}."
        )

    if name_first == 0:
        text = f"{site}: {body}"
    else:
        text = body

    facts = {
        "project": {"project_id": project_id, "site_name": site, "phase": phase},
        "schedule": {"planned_days": planned, "actual_days": actual},
        "milestones": {"total": total, "completed": completed},
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, default=N_DEFAULT)
    args = ap.parse_args()
    seed = args.seed
    out = sys.stdout
    for n in range(args.per_task):
        text, facts = build(seed, n)
        row = {
            "id": f"d-s{seed}-t{TASK_ID}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
