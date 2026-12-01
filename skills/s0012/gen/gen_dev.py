import argparse
import hashlib
import json

SAMPLE_NOS = [12]
CATEGORIES = ["payroll", "supplies", "equipment", "utilities", "other"]
CAT_CUES = {
    "payroll": ["payroll", "wages"],
    "supplies": ["supplies", "food stock"],
    "equipment": ["equipment"],
    "utilities": ["utilities"],
    "other": ["miscellaneous", "other"],
}
AUTH_CUES = {"yes": ["authorized"], "no": ["not authorized", "unauthorized"]}
TASK_ID = "1081"


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, sample_no, idx):
    base = h(seed, idx, sample_no)
    budget = 2000 + (base % 40) * 250
    ntx = 2 + (base // 7) % 3
    txs = []
    for j in range(ntx):
        k = h(seed, idx, f"tx{j}")
        cat = CATEGORIES[k % len(CATEGORIES)]
        if j == 0:
            cat = CATEGORIES[(idx + seed) % len(CATEGORIES)]
        auth = "yes" if (k // 5) % 3 != 0 else "no"
        amount = 150 + (k % 900) * 13
        cue = CAT_CUES[cat][(k // 11) % len(CAT_CUES[cat])]
        acue = AUTH_CUES[auth][(k // 17) % len(AUTH_CUES[auth])]
        txs.append({"id": f"TX{idx}{j}", "category": cat, "amount": amount,
                    "authorized": auth, "cue": cue, "acue": acue})
    lines = [f"Food service budget limit {budget} for the period."]
    for t in txs:
        lines.append(
            f"Transaction {t['id']}: {t['cue']} expense of {t['amount']}, {t['acue']}."
        )
    text = " ".join(lines)
    facts = {
        "budget_limit": budget,
        "transactions": [
            {"id": t["id"], "category": t["category"], "amount": t["amount"],
             "authorized": t["authorized"]}
            for t in txs
        ],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for sn in SAMPLE_NOS:
        for i in range(args.per_task):
            text, facts = make_row(args.seed, sn, i)
            row = {
                "id": f"d-s{args.seed}-t{sn}-{i:02d}",
                "sample_no": sn,
                "input": text,
                "facts": facts,
            }
            print(json.dumps(row))


if __name__ == "__main__":
    main()
