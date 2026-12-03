import argparse
import hashlib
import json

FAMILY_ID = "s1089"
SAMPLE_NO = 1089

CATEGORIES = [
    ("billing", ["billing", "charge", "invoice"], ["double charge on invoice", "incorrect billing charge", "duplicate invoice amount"]),
    ("delivery", ["delivery", "shipment", "package"], ["package never arrived", "delayed delivery", "shipment damaged in transit"]),
    ("account_access", ["login", "password", "access"], ["cannot access account", "login keeps failing", "password reset not working"]),
    ("product_defect", ["defect", "broken", "faulty"], ["device arrived broken", "faulty battery", "product defect on power switch"]),
]

CHANGE_POOL = [
    "Refund issued for duplicate charge",
    "Update billing address",
    "Reship order to new address",
    "Reset account credentials",
    "Replace defective unit",
    "Correct invoice line item",
    "Reissue access token",
    "Expedite replacement shipment",
]

CHECKERS = [
    "Dana Whitfield",
    "Harbor Supply Co",
    "Priya Raman",
    "Tomas Ilunga",
    "QA Automation Bot",
    "Marcus Lindqvist",
]

RESULTS = [
    ("resolved", ["verified", "resolved", "confirmed"]),
    ("not_resolved", ["still failing", "not resolved", "reproduced"]),
    ("not_checked", ["not checked", "unverified"]),
]

APPLIED_CUES = {"yes": ["applied", "completed", "done"], "no": ["not applied", "pending", "skipped"]}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def make_row(seed, n):
    cat, cat_cues, problems = pick(CATEGORIES, seed, n, "cat")
    cat_name = cat
    problem = pick(problems, seed, n, "prob")
    case_num = 10000 + (h(seed, n, "case") % 89999)
    case_id = f"CS-{case_num}"
    nchanges = 1 + (h(seed, n, "nch") % 3)
    changes = []
    used = set()
    for i in range(nchanges):
        idx = h(seed, n, f"chg{i}") % len(CHANGE_POOL)
        while idx in used:
            idx = (idx + 1) % len(CHANGE_POOL)
        used.add(idx)
        applied = "yes" if (h(seed, n, f"ap{i}") % 2 == 0) else "no"
        changes.append({"description": CHANGE_POOL[idx], "applied": applied})
    checker = pick(CHECKERS, seed, n, "chk")
    res_name, res_cues = pick(RESULTS, seed, n, "res")

    cue_cat = pick(cat_cues, seed, n, "ccat")
    chg_lines = []
    for i, c in enumerate(changes):
        cue = pick(APPLIED_CUES[c["applied"]], seed, n, f"acue{i}")
        if h(seed, n, f"layout{i}") % 2 == 0:
            chg_lines.append(f"- {c['description']}: {cue}")
        else:
            chg_lines.append(f"  {c['description']} ({cue})")
    res_cue = pick(res_cues, seed, n, "rcue")

    layout = h(seed, n, "layout") % 3
    if layout == 0:
        text = (
            f"Case {case_id} | category: {cue_cat} | problem: {problem}\n"
            + "\n".join(chg_lines) + "\n"
            + f"Verification by {checker}: {res_cue}"
        )
    elif layout == 1:
        text = (
            f"Ticket record for {case_id}. The customer reported that {problem}. "
            f"Problem type is {cue_cat}. Changes made: " + "; ".join(
                f"{c['description']} ({pick(APPLIED_CUES[c['applied']], seed, n, f'pc{i}')})"
                for i, c in enumerate(changes)
            ) + f". Verified by {checker}, outcome {res_cue}."
        )
    else:
        text = (
            f"Packet for {case_id}.\nIssue: {problem} ({cue_cat}).\n"
            + "Actions:\n" + "\n".join(chg_lines) + "\n"
            + f"Check record: {checker} {res_cue}."
        )

    facts = {
        "case_id": case_id,
        "problem_category": cat_name,
        "problem_reported": problem,
        "changes": changes,
        "verification": {"checked_by": checker, "result": res_name},
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = make_row(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
