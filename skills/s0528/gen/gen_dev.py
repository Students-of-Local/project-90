import argparse
import hashlib
import json
import sys

TASK_SAMPLE = 528
TITLES = [
    "Neighborhood Transit Survey 2025",
    "Household Water Use Study",
    "Urban Canopy Perception Panel",
    "Rural Broadband Access Survey",
    "Youth Employment Follow-up",
    "Community Health Intake Study",
    "School Commute Mode Survey",
    "Municipal Library Usage Audit",
]
CATS = ["responded", "declined", "unreachable"]
CUES = {
    "responded": ["responded", "completed"],
    "declined": ["declined", "refused"],
    "unreachable": ["unreachable", "no contact"],
}


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def make_row(seed, n):
    title = TITLES[h(seed, n, "t") % len(TITLES)]
    title = f"{title} {seed}{n:03d}"
    counts = []
    for i, c in enumerate(CATS):
        counts.append(10 + h(seed, n, f"c{i}") % 180)
    # cue wording varies per row
    cue_idx = [h(seed, n, f"w{i}") % len(CUES[c]) for i, c in enumerate(CATS)]
    lines = [f"Study: {title}"]
    style = h(seed, n, "style") % 2
    for i, c in enumerate(CATS):
        cue = CUES[c][cue_idx[i]]
        if style == 0:
            lines.append(f"Outcome log - {cue}: {counts[i]} cases")
        else:
            lines.append(f"{cue.capitalize()} cases recorded: {counts[i]}")
    text = "\n".join(lines)
    outcomes = [{"category": c, "count": counts[i]} for i, c in enumerate(CATS)]
    facts = {"study": {"title": title}, "outcomes": outcomes}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    out = []
    n = 0
    while len(out) < a.per_task:
        text, facts = make_row(a.seed, n)
        key = " ".join(text.lower().split())
        if key not in seen:
            seen.add(key)
            out.append({
                "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{len(out):02d}",
                "sample_no": TASK_SAMPLE,
                "input": text,
                "facts": facts,
            })
        n += 1
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
