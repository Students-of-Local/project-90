import argparse
import hashlib
import json
import sys

TITLES = [
    "Commute Time and Well-Being Pilot",
    "Remote Work Productivity Survey",
    "Urban Green Space Access Study",
    "School Meal Program Evaluation",
    "Sleep Hygiene Intervention Trial",
    "Public Transit Satisfaction Panel",
    "Community Garden Participation Review",
    "Youth Mentoring Outcomes Study",
]
GROUPS = [
    "Rail Commuters", "Bus Commuters", "Cyclists", "Drivers", "Walkers",
    "Urban Residents", "Suburban Residents", "Rural Residents",
    "Control Arm", "Treatment Arm", "Pilot Site A", "Pilot Site B",
]
CONNECTIVE = ["Group means were compared on the outcome measure."]


def h(seed, n, salt):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def make_row(seed, sample_no, idx):
    k = h(seed, idx, "k")
    title = TITLES[k % len(TITLES)]
    ngroups = 2 + (k % 3)
    start = (k >> 4) % len(GROUPS)
    chosen = [GROUPS[(start + i) % len(GROUPS)] for i in range(ngroups)]
    results = []
    for i, g in enumerate(chosen):
        n = 20 + (h(seed, idx, f"n{i}") % 400)
        mean = round(1.0 + (h(seed, idx, f"m{i}") % 900) / 100.0, 1)
        results.append({"group": g, "n": n, "mean": mean})
    best = max(results, key=lambda r: (r["mean"], -results.index(r)))
    # ensure unique highest
    means = [r["mean"] for r in results]
    if means.count(best["mean"]) > 1:
        best["mean"] = round(best["mean"] + 0.5, 1)
    highest = best["group"]
    total_n = sum(r["n"] for r in results)
    finding_cues = {
        "difference_found": ["significant gap", "clear difference"],
        "no_difference": ["no meaningful gap", "groups look alike"],
    }
    finding = "difference_found" if (k >> 9) % 2 == 0 else "no_difference"
    cue = finding_cues[finding][(k >> 13) % 2]
    lines = []
    for r in results:
        n_txt = f"{r['n']}"
        if (k + r['n']) % 3 == 0 and r['n'] >= 1000:
            n_txt = f"{r['n']:,}"
        lines.append(f"{r['group']}: n={n_txt}, mean outcome {r['mean']}")
    layout = (k >> 17) % 3
    if layout == 0:
        body = "Results register:\n" + "\n".join("  " + l for l in lines)
    elif layout == 1:
        body = "Summary notes. " + "; ".join(lines) + "."
    else:
        body = "Packet item A.\n" + lines[0] + "\nPacket item B.\n" + "\n".join(lines[1:])
    if (k >> 21) % 2 == 0:
        text = f"Study: {title}\n{body}\nReviewer note: {cue}, total respondents {total_n}."
    else:
        text = f"Packet for {title}. {body} Reviewer note: {cue}; respondents total {total_n}."
    facts = {
        "study": {"title": title, "highest_group": highest},
        "results": results,
    }
    return {
        "id": f"d-s{seed}-t773-{sample_no}-{idx:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
        "_finding": finding,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = []
    for i in range(args.per_task):
        row = make_row(args.seed, 528, i)
        finding = row.pop("_finding")
        row["facts"]["finding_cue"] = finding
        out.append(row)
    for row in out:
        row["facts"].pop("finding_cue", None)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
