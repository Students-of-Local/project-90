import argparse
import hashlib
import json
import sys

FAMILY = "s0533"
TASK_SAMPLE_NO = 533

TYPES = [
    ("microarray", "microarray"),
    ("genomic_sequence", "genomic sequence"),
    ("proteomics", "proteomics"),
]
GROUP_WORDS = [("case", "case"), ("control", "control"), ("other", "other")]


def h(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def fmt_int(v, use_comma):
    return f"{v:,}" if use_comma else str(v)


def build(seed, n):
    dtype, dword = TYPES[h(seed, n, 0) % 3]
    sample_count = 4 + h(seed, n, 1) % 40
    feature_count = 1000 + (h(seed, n, 2) % 60000)
    # split samples into groups
    n_case = 1 + h(seed, n, 3) % (sample_count - 1)
    n_ctrl = sample_count - n_case
    groups = [{"group": "case", "n": n_case}, {"group": "control", "n": n_ctrl}]
    if h(seed, n, 4) % 4 == 0 and sample_count >= 6:
        other = 1 + h(seed, n, 5) % 2
        groups[1]["n"] = n_ctrl - other
        groups.append({"group": "other", "n": other})
    scores = []
    for i in range(sample_count):
        s = 0.70 + (h(seed, n, 10 + i) % 300) / 1000.0
        scores.append(round(s, 2))
    threshold = [0.75, 0.8, 0.85][h(seed, n, 6) % 3]
    comma = h(seed, n, 7) % 2 == 0
    lead_name = h(seed, n, 8) % 2 == 0
    abbrev = h(seed, n, 9) % 2 == 0
    facts = {
        "dataset_type": dtype,
        "sample_count": sample_count,
        "feature_count": feature_count,
        "groups": groups,
        "quality_scores": scores,
        "quality_threshold": threshold,
    }
    gtxt = ", ".join(f"{g['group']} group {g['n']} samples" for g in groups)
    sc_txt = ", ".join(f"{s:.2f}" for s in scores)
    fc = fmt_int(feature_count, comma)
    head = f"Dataset summary: {dword} study, dataset {dword} run {n}."
    body = (
        f" The dataset holds {sample_count} samples and {fc} features measured in total."
        f" Group breakdown: {gtxt}."
        f" Per-sample quality scores: {sc_txt}."
        f" The minimum acceptable mean quality score is {threshold:.2f}."
    )
    if abbrev:
        body += f" (n = {sample_count}, feat = {fc})."
    text = head + body
    if lead_name:
        text = f"Run {n} {dword} summary. " + text
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = build(a.seed, n)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        out = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE_NO}-{n:02d}",
            "sample_no": TASK_SAMPLE_NO,
            "input": row["input"],
            "facts": row["facts"],
        }
        sys.stdout.write(json.dumps(out) + "\n")


if __name__ == "__main__":
    main()
