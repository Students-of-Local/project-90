import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0052"
SAMPLE_NOS = [52]
CATS = ["personnel", "supplies", "travel", "overhead"]
CUES = {
    "personnel": ["personnel", "salary", "staff"],
    "supplies": ["supplies", "materials"],
    "travel": ["travel", "mileage"],
    "overhead": ["overhead", "indirect"],
}
STUDIES = ["Study Alpha-12", "Trial Beta-7", "Protocol Gamma-3", "Cohort Delta-9", "Study Epsilon-21"]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def make_row(seed, sample_no, idx):
    key = f"{seed}-{sample_no}-{idx}"
    study = STUDIES[h(seed, idx, 1) % len(STUDIES)]
    # choose a subset of categories for lines
    lines = []
    disb = []
    for i, cat in enumerate(CATS):
        if h(seed, idx, 10 + i) % 4 == 0:
            continue
        budget = 1000 * (5 + h(seed, idx, 20 + i) % 200)
        lines.append({"category": cat, "budgeted": budget})
        spent = (budget * (h(seed, idx, 30 + i) % 101)) // 100
        if h(seed, idx, 40 + i) % 3 != 0:
            disb.append({"category": cat, "amount": spent})
    if not lines:
        lines.append({"category": "travel", "budgeted": 4500})
        disb.append({"category": "travel", "amount": 1200})
    if not disb:
        disb.append({"category": lines[0]["category"], "amount": 0})

    # build input text, using the cue words as they appear in the enum cue list
    lines_txt = []
    for ln in lines:
        cue = CUES[ln["category"]][h(seed, idx, 50) % len(CUES[ln["category"]])]
        lines_txt.append(f"{cue} budget ${ln['budgeted']:,}")
    disb_txt = []
    for d in disb:
        cue = CUES[d["category"]][h(seed, idx, 51) % len(CUES[d["category"]])]
        disb_txt.append(f"{cue} disbursed ${d['amount']:,}")
    style = h(seed, idx, 60) % 3
    if style == 0:
        text = f"Study: {study}. Budget lines: " + "; ".join(lines_txt) + ". Disbursements: " + "; ".join(disb_txt) + "."
    elif style == 1:
        text = f"{study} budget summary. " + " | ".join(lines_txt) + " || " + " | ".join(disb_txt)
    else:
        text = f"Reconcile {study}. Lines - " + ", ".join(lines_txt) + ". Spent - " + ", ".join(disb_txt) + "."

    facts = {"study": study, "lines": lines, "disbursements": disb}
    return {"id": f"d-s{seed}-t{sample_no}-{idx:02d}", "sample_no": sample_no, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for sn in SAMPLE_NOS:
        for i in range(a.per_task):
            row = make_row(a.seed, sn, i)
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
