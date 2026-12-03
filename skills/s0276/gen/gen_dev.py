#!/usr/bin/env python3
"""Development case generator for family s0276.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
No expected key is emitted; the answer key computes it from the facts.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 276
TASK_ID = "14639"

MODIFICATIONS = [
    "Billing Cache Refactor",
    "Login Retry Patch",
    "Invoice Export Module",
    "Session Timeout Adjustment",
    "Search Index Migration",
    "Payment Gateway Upgrade",
    "Report Scheduler Rewrite",
    "Profile Image Resize",
    "Notification Queue Fix",
    "Inventory Sync Update",
    "Audit Log Compression",
    "Checkout Validation Change",
]

SUITES = ["unit", "integration", "regression", "smoke", "performance", "security"]


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def make_facts(seed, n):
    mod = MODIFICATIONS[h(seed, n, "m") % len(MODIFICATIONS)]
    total = 5 + h(seed, n, "t") % 196
    # mix of all-pass, some-fail, and boundary-ish cases
    mode = h(seed, n, "k") % 4
    if mode == 0:
        failed = 0
    elif mode == 1:
        failed = 1 + h(seed, n, "f") % max(1, total // 4)
    else:
        failed = h(seed, n, "f") % max(1, total // 3)
    passed = total - failed
    return {
        "modification": mod,
        "total_tests": total,
        "passed": passed,
        "failed": failed,
    }


def fmt_int(v, n):
    # thousands commas on some rows for larger numbers
    if v >= 1000 and n % 2 == 0:
        return f"{v:,}"
    return str(v)


def render(facts, seed, n):
    mod = facts["modification"]
    total = facts["total_tests"]
    passed = facts["passed"]
    failed = facts["failed"]
    suite = SUITES[h(seed, n, "s") % len(SUITES)]
    layout = n % 3
    ab = n % 2 == 0
    tot_s = fmt_int(total, n)
    pas_s = fmt_int(passed, n)
    fai_s = fmt_int(failed, n)
    if layout == 0:
        # register / table style
        lines = [
            f"QA Test Register - {suite} suite",
            f"Modification: {mod}",
            "Case | Status",
            f"Executed test cases (total): {tot_s}",
            f"Cases passed: {pas_s}",
            f"Cases failed: {fai_s}" + (" (qty)" if ab else ""),
        ]
        return "\n".join(lines)
    if layout == 1:
        # running prose
        return (
            f"Pre-release review for the change named {mod}. "
            f"The {suite} run executed {tot_s} test cases in total. "
            f"Of these, {pas_s} passed" + (" (PO sign-off pending)" if ab else "") +
            f" and {fai_s} failed."
        )
    # packet of short documents
    return (
        f"Doc 1 - Change summary: {mod}.\n"
        f"Doc 2 - Test execution ({suite}): total {tot_s} run; passed {pas_s}; failed {fai_s}."
        + (" YTD figures." if ab else "")
    )


def build(seed, per_task):
    rows = []
    for n in range(per_task):
        facts = make_facts(seed, n)
        text = render(facts, seed, n)
        rid = f"d-s{seed}-t{TASK_ID}-{n:02d}"
        rows.append({
            "id": rid,
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
