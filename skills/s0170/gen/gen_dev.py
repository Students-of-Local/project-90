import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0170"
TASK_SAMPLE = 170

TITLES = [
    "Q1 Continuity Readiness Report",
    "Quarterly Resilience Summary",
    "Operations Continuity Review",
    "Business Recovery Status Report",
    "Continuity Program Results",
]
PERIODS = ["2025-Q1", "2025-Q2", "2025-Q3", "2025-Q4", "2024-H2", "2026-Q1"]
OBJ_NAMES = [
    "Recovery drills completed",
    "Backup restore success rate",
    "Incident response time",
    "Vendor audits completed",
    "Staff training completions",
    "Failover test pass rate",
]
ACCOMPLISHMENTS = [
    "Completed site failover test",
    "Updated crisis communication plan",
    "Closed three audit findings",
    "Migrated runbooks to new wiki",
    "Trained regional leads on escalation",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}{salt}".encode()).hexdigest(), 16)


def pick(seq, k):
    return seq[k % len(seq)]


def make_row(seed, n):
    k = h(seed, n)
    title = pick(TITLES, k)
    period = pick(PERIODS, k // 7)
    n_obj = 1 + (k // 11) % 3
    objectives = []
    for i in range(n_obj):
        name = pick(OBJ_NAMES, k // (13 + i))
        target = 1 + (h(seed, n, f"t{i}") % 200)
        actual = (h(seed, n, f"a{i}") % (target + 40))
        objectives.append({"name": name, "target": target, "actual": actual})
    budget = 10000 + (h(seed, n, "b") % 990000)
    spend = budget - (h(seed, n, "s") % (budget // 2))
    n_acc = (k // 17) % 3
    accs = [pick(ACCOMPLISHMENTS, k // (19 + j)) for j in range(n_acc)]

    obj_txt = "; ".join(
        f"{o['name']} target {o['target']} actual {o['actual']}" for o in objectives
    )
    acc_txt = (
        " Accomplishments: " + "; ".join(accs) + "." if accs else " No accomplishments were recorded."
    )
    text = (
        f"Report title: {title}. Reporting period: {period}. "
        f"Objectives: {obj_txt}. Budget {budget:,} dollars, spend {spend:,} dollars."
        f"{acc_txt}"
    )
    facts = {
        "report_title": title,
        "period": period,
        "objectives": objectives,
        "budget": budget,
        "spend": spend,
        "accomplishments": accs,
    }
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": TASK_SAMPLE,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = make_row(a.seed, n)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
