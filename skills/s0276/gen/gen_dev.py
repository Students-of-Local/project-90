#!/usr/bin/env python3
"""Development case generator for family s0276.

Prints N JSON rows per sample_no. Deterministic per seed. Standard library only.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 276
TASK_ID = "14639"

SYSTEMS = [
    "Harbor Supply Co Order Portal",
    "Lattice Ledger Service",
    "Northgate Claims Engine",
    "Quarry Inventory Hub",
    "Cedar Payroll Gateway",
    "Willow Booking Platform",
    "Summit Route Planner",
    "Birch Document Archive",
]
REQUESTERS = [
    "Billing Team",
    "Field Operations",
    "Regional Sales Desk",
    "Compliance Group",
    "Warehouse Systems",
    "Customer Care Unit",
]
CHANGE_TYPES = {
    "feature": ["new feature", "feature change", "enhancement"],
    "bugfix": ["bug fix", "defect fix", "hotfix"],
    "configuration": ["configuration change", "config update"],
    "security_patch": ["security patch", "vulnerability fix"],
}
SEVERITIES = {
    "critical": ["critical", "blocker"],
    "major": ["major", "high severity"],
    "minor": ["minor", "low severity", "cosmetic"],
}
STATUSES = {
    "open": ["open", "unresolved"],
    "resolved": ["resolved", "closed", "fixed"],
}
ENVS = {
    "staging": ["staging", "stage environment"],
    "integration": ["integration environment", "integration"],
    "production_mirror": ["production mirror", "prod-like"],
}


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def fmt_int(v, seed, n, tag):
    # thousands commas in some rows, plain in others
    if h(seed, n, tag + "c") % 2 == 0 and v >= 1000:
        return f"{v:,}"
    return str(v)


def build(seed, n):
    t = lambda tag: h(seed, n, tag)
    change_id = f"CR-{1000 + t('cid') % 8999}"
    system = pick(SYSTEMS, seed, n, "sys")
    requester = pick(REQUESTERS, seed, n, "req")
    ctype = pick(list(CHANGE_TYPES), seed, n, "ct")
    ctype_cue = pick(CHANGE_TYPES[ctype], seed, n, "ctc")
    env = pick(list(ENVS), seed, n, "env")
    env_cue = pick(ENVS[env], seed, n, "envc")
    month = 1 + t("mo") % 12
    day = 1 + t("dy") % 28
    date = f"2026-{month:02d}-{day:02d}"

    total = 20 + t("tot") % 180
    failed = t("fail") % max(1, total // 4)
    passed = total - failed
    coverage = round(40 + (t("cov") % 5900) / 100, 1)
    cov_str = f"{coverage}%" if h(seed, n, "covf") % 2 == 0 else f"{coverage} percent"

    ndef = t("nd") % 4
    defects = []
    for i in range(ndef):
        sev = pick(list(SEVERITIES), seed, n, f"sev{i}")
        sev_cue = pick(SEVERITIES[sev], seed, n, f"sevc{i}")
        st = pick(list(STATUSES), seed, n, f"st{i}")
        st_cue = pick(STATUSES[st], seed, n, f"stc{i}")
        did = f"DEF-{300 + t(f'did{i}') % 700}"
        defects.append({"defect_id": did, "severity": sev, "status": st,
                        "_sevc": sev_cue, "_stc": st_cue})

    open_defects = sum(1 for d in defects if d["status"] == "open")

    # Input text: a realistic test report
    lines = []
    if h(seed, n, "first") % 2 == 0:
        lines.append(f"{system} is the system under test.")
    lines.append(f"Change request {change_id} is a {ctype_cue} requested by {requester}.")
    if h(seed, n, "first") % 2 == 1:
        lines.insert(0, f"Test report: {system}, {change_id}.")
    lines.append(
        f"Test execution in the {env_cue} environment on {date}: "
        f"{fmt_int(total, seed, n, 'tc')} test cases run, "
        f"{fmt_int(passed, seed, n, 'pc')} passed, "
        f"{fmt_int(failed, seed, n, 'fc')} failed."
    )
    lines.append(f"Code coverage of the modified area: {cov_str}.")
    if defects:
        lines.append("Defects found:")
        for d in defects:
            lines.append(f"- {d['defect_id']}: {d['_sevc']}, {d['_stc']}.")
    else:
        lines.append("No defects were logged against this change.")
    text = "\n".join(lines)

    clean_defects = [{k: v for k, v in d.items() if not k.startswith("_")} for d in defects]
    facts = {
        "modification": {
            "change_id": change_id,
            "system_name": system,
            "change_type": ctype,
            "requested_by": requester,
        },
        "tests": {
            "total_cases": total,
            "passed_cases": passed,
            "failed_cases": failed,
            "coverage_percent": coverage,
        },
        "defects": clean_defects,
        "environment": {
            "test_environment": env,
            "test_date": date,
        },
    }
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for n in range(args.per_task):
        row = build(args.seed, n)
        rid = f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}"
        rec = {"id": rid, "sample_no": SAMPLE_NO, "input": row["input"], "facts": row["facts"]}
        out.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
