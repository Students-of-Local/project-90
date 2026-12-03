import argparse
import hashlib
import json
import sys

TITLES = [
    "Commute Time and Well-Being Pilot",
    "Urban Green Space Survey 2023",
    "School Meal Program Evaluation",
    "Remote Work Productivity Study",
    "Library Usage Among Older Adults",
    "Transit Fare Change Panel",
    "Community Garden Participation Review",
    "Neighborhood Safety Perceptions Study",
]

GROUPS = [
    "Rail Commuters", "Bus Commuters", "Cyclists", "Drivers",
    "Urban Residents", "Suburban Residents", "Rural Residents",
    "Program Participants", "Comparison Sites", "Night Shift Staff",
]

LINE_FORMATS = [
    "{g} | n={n} | mean={m}",
    "Group: {g}; respondents {n}; average score {m}",
    "{g} (N = {n}), outcome mean {m}",
    "- {g}: count {n}, mean {m} on the outcome measure",
]

PREFIX_FORMATS = [
    "Results packet for the study \"{t}\".\n",
    "Study: {t}\n",
    "Summary sheet. Title as filed: {t}.\n",
]


def rnd(seed, n, label):
    h = hashlib.sha256(f"{seed}-{n}-{label}".encode()).hexdigest()
    return int(h, 16)


def pick(seq, seed, n, label):
    return seq[rnd(seed, n, label) % len(seq)]


def build(seed, n, sample_no):
    title = pick(TITLES, seed, n, "title")
    k = 2 + rnd(seed, n, "k") % 3
    groups = []
    used = set()
    i = 0
    while len(groups) < k:
        g = pick(GROUPS, seed, n, f"g{i}")
        i += 1
        if g in used:
            continue
        used.add(g)
        cnt = 20 + rnd(seed, n, f"n{len(groups)}") % 480
        mean_tenths = 20 + rnd(seed, n, f"m{len(groups)}") % 80
        groups.append({"group": g, "n": cnt, "mean": round(mean_tenths / 10.0, 1)})
    best = max(groups, key=lambda r: r["mean"])
    # ensure unique highest
    means = [r["mean"] for r in groups]
    if means.count(best["mean"]) > 1:
        best["mean"] = round(best["mean"] + 0.5, 1)
    facts = {
        "study": {"title": title, "highest_group": best["group"]},
        "results": groups,
    }
    lines = []
    for idx, r in enumerate(groups):
        fmt = LINE_FORMATS[(rnd(seed, n, f"lf{idx}") + idx) % len(LINE_FORMATS)]
        n_txt = f"{r['n']:,}" if (rnd(seed, n, f"c{idx}") % 2 == 0 and r["n"] >= 1000) else str(r["n"])
        lines.append(fmt.format(g=r["group"], n=n_txt, m=f"{r['mean']:.1f}"))
    pfx = pick(PREFIX_FORMATS, seed, n, "pfx").format(t=title)
    text = pfx + "\n".join(lines) + "\n"
    if rnd(seed, n, "tail") % 2:
        text += "Please prepare the results table, the fact sheet and a short report summary.\n"
    else:
        text += "Please summarize into a table, fact sheet, and brief written report.\n"
    return {"id": f"d-s{seed}-t773-{n:02d}", "sample_no": sample_no, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = build(a.seed, n, 528)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
