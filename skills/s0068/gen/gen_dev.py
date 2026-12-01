import argparse
import hashlib
import json
import sys

STORES = ["Store 14 Riverside", "Harbor Point Outlet", "Maple Street Shop", "Cedar Plaza 7", "North Gate Market", "Lakeview Depot"]
PERIODS = ["March 2024", "Q2 2023", "July 2024", "October 2023", "Q4 2024", "January 2025"]
STATUS_PHRASES = {
    "resolved": ["resolved", "closed"],
    "open": ["open", "pending"],
}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, sample_no, idx):
    k = h(seed, sample_no * 1000 + idx, "row")
    store = STORES[k % len(STORES)]
    period = PERIODS[(k // 7) % len(PERIODS)]
    n_exc = (k // 13) % 4 + 1
    exceptions = []
    for j in range(n_exc):
        kk = h(seed, sample_no * 1000 + idx, f"e{j}")
        amount = round(((kk % 40000) / 100.0) + 5.0, 2)
        status = "resolved" if (kk // 3) % 2 == 0 else "open"
        exceptions.append({"amount": amount, "status": status})
    threshold = float((h(seed, sample_no * 1000 + idx, "thr") % 300) + 100)

    phrase_pick = h(seed, sample_no * 1000 + idx, "phr")
    parts = []
    for j, e in enumerate(exceptions):
        cues = STATUS_PHRASES[e["status"]]
        cue = cues[(phrase_pick + j) % len(cues)]
        parts.append(f"item {j + 1} of ${e['amount']:.2f} is {cue}")
    style = phrase_pick % 3
    exc_text = "; ".join(parts)
    if style == 0:
        text = (f"Loss prevention review for {store}, period {period}. Exceptions: {exc_text}. "
                f"Guideline maximum total discrepancy is ${threshold:.2f}.")
    elif style == 1:
        text = (f"Store: {store} | Period: {period} | Threshold ${threshold:.2f} | "
                f"Exception entries: {exc_text}.")
    else:
        text = (f"{store} audit ({period}). Guideline cap: ${threshold:.2f}. "
                f"Findings: {exc_text}")

    facts = {
        "store": store,
        "period": period,
        "exceptions": exceptions,
        "threshold": threshold,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_nos = [68]
    out = []
    for sn in sample_nos:
        for i in range(args.per_task):
            text, facts = make_row(args.seed, sn, i)
            row = {
                "id": f"d-s{args.seed}-t{sn}-{i:02d}",
                "sample_no": sn,
                "input": text,
                "facts": facts,
            }
            out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
