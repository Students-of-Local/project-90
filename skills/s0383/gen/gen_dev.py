import argparse
import hashlib
import json
import sys

FAMILY = "s0383"
TASK_ID = "1363"
SAMPLE_NO = 383

FEEDER_PREFIXES = ["F-", "FDR-", "MCC ", "Panel ", "Bus "]
FEEDER_SUFFIXES = ["101", "102", "205", "310", "North", "South", "B", "C", "7A", "22"]
PROJECT_NAMES = [
    "Larkfield Substation Upgrade",
    "Harbor Supply Co Warehouse Expansion",
    "Crestview Switchgear Replacement",
    "Bayline Data Center Feed",
    "Northgate Campus Load Study",
    "Ironwood Plant Expansion",
    "Millbrook Pump Station Upgrade",
    "Cedar Ridge Substation Retrofit",
]
STUDY_PHRASES = {
    "existing": ["existing system", "as-built", "current system", "existing"],
    "potential": ["potential project", "proposed project", "proposed expansion", "potential"],
}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def make_row(seed, n):
    project = pick(PROJECT_NAMES, seed, n, "proj")
    study = "existing" if h(seed, n, "study") % 2 == 0 else "potential"
    count = 2 + h(seed, n, "cnt") % 4
    feeders = []
    for i in range(count):
        fid = pick(FEEDER_PREFIXES, seed, n, f"pre{i}") + pick(FEEDER_SUFFIXES, seed, n, f"suf{i}")
        rated = 100 + (h(seed, n, f"rat{i}") % 40) * 10
        base = rated * (30 + h(seed, n, f"base{i}") % 80) // 100
        morning = base - (h(seed, n, f"m{i}") % 20)
        afternoon = base + (h(seed, n, f"a{i}") % 30)
        evening = base + (h(seed, n, f"e{i}") % 25) - 5
        added = 0 if study == "existing" else (h(seed, n, f"add{i}") % 60)
        feeders.append({
            "feeder_id": fid, "rated_a": rated,
            "morning_a": max(morning, 0), "afternoon_a": max(afternoon, 0),
            "evening_a": max(evening, 0), "added_load_a": added,
        })
    return project, study, feeders


def render(seed, n, project, study, feeders):
    style = h(seed, n, "style") % 3
    phrase = pick(STUDY_PHRASES[study], seed, n, "phr")
    lines = []
    if style == 0:
        lines.append(f"Project: {project}")
        lines.append(f"Study scope: {phrase} load study of feeder metering")
        lines.append("Feeder | Rating (A) | 06:00 (A) | 13:00 (A) | 19:00 (A) | New load (A)")
        for f in feeders:
            lines.append(f"{f['feeder_id']} | {f['rated_a']} | {f['morning_a']} | {f['afternoon_a']} | {f['evening_a']} | {f['added_load_a']}")
    elif style == 1:
        lines.append(f"This study covers the {phrase} for {project}.")
        lines.append("Metering log follows.")
        for f in feeders:
            lines.append(f"Feeder {f['feeder_id']} is rated {f['rated_a']} amperes; readings were {f['morning_a']} A at 06:00, {f['afternoon_a']} A at 13:00 and {f['evening_a']} A at 19:00, with a proposed new load of {f['added_load_a']} A.")
    else:
        lines.append("Packet contents:")
        lines.append(f"Doc 1 - cover sheet. Project name: {project}. Scope: {phrase}.")
        lines.append("Doc 2 - metering extract (amperes):")
        for f in feeders:
            lines.append(f"  - {f['feeder_id']}: rating {f['rated_a']}, morning {f['morning_a']}, afternoon {f['afternoon_a']}, evening {f['evening_a']}, new load {f['added_load_a']}")
    return "\n".join(lines)


def build(seed, n):
    project, study, feeders = make_row(seed, n)
    text = render(seed, n, project, study, feeders)
    facts = {"project_name": project, "study_type": study, "feeders": feeders}
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, n)) + "\n")


if __name__ == "__main__":
    main()
