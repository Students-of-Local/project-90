import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

PROJ_A = ["Harbor Supply Co", "Northwind Clinic", "Alder Freight", "Cedar Ridge Bank", "Maple Grove Schools",
          "Lumen Retail", "Quarry Lane Insurance", "Tidewater Utilities", "Falcon Air Parts", "Juniper Health",
          "Brightway Logistics", "Stonebridge Credit Union", "Copperfield Foods", "Redwood County", "Summit Dental Group"]
PROJ_B = ["Portal Upgrade", "Scheduling Rollout", "Data Warehouse Migration", "Billing Platform Refresh",
          "Mobile App Release", "ERP Cutover", "Identity Management Rollout", "Claims Intake Redesign",
          "Inventory System Replacement", "Customer Portal Phase 2"]
DELIV = ["Data Migration Plan", "User Guide", "Interface Specification", "Load Test Report", "Training Deck",
         "Security Assessment Report", "Release Notes", "Deployment Runbook", "Test Summary Report",
         "Architecture Design Document", "Disaster Recovery Plan", "Requirements Traceability Matrix",
         "API Reference", "Operations Handbook", "Cutover Checklist", "Configuration Baseline",
         "Performance Tuning Report", "Accessibility Audit", "Data Dictionary", "Integration Test Plan",
         "Change Management Plan", "Help Desk Script", "Interface Spec v2", "Backup Verification Log"]
PVALS = [80, 85, 87.5, 90, 92.5, 95, 96, 97.5, 98, 99]


class R:
    def __init__(self, seed, tag):
        self.seed = seed
        self.tag = tag
        self.n = 0

    def u(self, k):
        h = hashlib.sha256(f"{self.seed}-{self.tag}-{self.n}".encode()).hexdigest()
        self.n += 1
        return int(h[:12], 16) % k


def fmt(n, comma):
    return f"{n:,}" if (comma and n >= 1000) else str(n)


def plural(n, w):
    return f"{n} {w}" + ("" if n == 1 else "s")


def cue(so, cap):
    base = {"signed": "signed off", "pending": "sign-off pending", "rejected": "sign-off rejected"}[so]
    return base[0].upper() + base[1:] if cap else base


def make_deliv(kind, p, mx, sub, r):
    p10 = int(round(p * 10))
    if kind in ("edge", "rate_edge"):
        total = [200, 400, 600, 1000, 1200][r.u(5)]
    elif r.u(4) == 0:
        total = 1000 + r.u(800)
    else:
        total = 8 + r.u(393)
    thr = -(-(p10 * total) // 1000)
    crit = 0
    major = r.u(mx + 1)
    so = "signed"
    passed = thr + r.u(total - thr + 1)

    def rate_fail():
        lo = int(total * 0.4)
        hi = thr - 1
        return lo + r.u(hi - lo + 1)

    if kind == "edge":
        major = mx
        passed = thr
    elif kind == "crit":
        crit = 1 + r.u(3)
    elif kind == "major":
        major = mx + 1 + r.u(4)
    elif kind == "rate":
        passed = rate_fail()
    elif kind == "rate_edge":
        passed = thr - 1
    elif kind == "pending":
        so = "pending"
    elif kind == "rejected":
        so = "rejected"
    elif kind == "multi":
        crit = 1 + r.u(2)
        t = [r.u(2) for _ in range(3)]
        if sum(t) == 0:
            t[r.u(3)] = 1
        if t[0]:
            major = mx + 1 + r.u(3)
        if t[1]:
            passed = rate_fail()
        if t[2]:
            so = ["pending", "rejected"][r.u(2)]
    q = r.u(10)
    if q < 3:
        due = sub + timedelta(days=1 + r.u(21))
    elif q < 5:
        due = sub
    else:
        due = sub - timedelta(days=1 + r.u(30))
    return {"due_date": due.isoformat(), "critical_open": crit, "major_open": major,
            "tests_passed": passed, "tests_total": total, "signoff": so}


def build(seed, i, attempt, used_proj):
    r = R(seed, f"{i}-{attempt}")
    while True:
        project = PROJ_A[r.u(len(PROJ_A))] + " " + PROJ_B[r.u(len(PROJ_B))]
        if project not in used_proj:
            break
    used_proj.add(project)
    p = PVALS[r.u(len(PVALS))]
    mx = [0, 0, 1, 2, 2, 3, 5][r.u(7)]
    sub = date(2024, 1, 1) + timedelta(days=r.u(900))
    k = 2 + r.u(5)
    style = (i + seed) % 4
    first = r.u(2) == 0
    comma = r.u(2) == 0
    abbr = r.u(2) == 0
    pct = ["%", " percent"][r.u(2)]
    stdv = r.u(4)
    idpre = ["D-", "DLV-", "DEL"][r.u(3)]
    if i == 0:
        pool = ["clean", "edge", "clean"]
    elif i == 1:
        pool = ["crit", "major", "rate", "pending", "rejected", "multi", "rate_edge"]
    else:
        pool = ["clean", "clean", "edge", "crit", "major", "rate", "pending", "rejected", "multi", "rate_edge"]
    names = []
    while len(names) < k:
        nm = DELIV[r.u(len(DELIV))]
        if nm not in names:
            names.append(nm)
    dels = []
    for nm in names:
        kind = pool[r.u(len(pool))]
        d = make_deliv(kind, p, mx, sub, r)
        d["name"] = nm
        dels.append(d)
    ids = [f"{idpre}{(j + 1):02d}" if idpre != "DEL" else f"DEL{100 + j * 7 + r.u(7)}" for j in range(k)]
    pstr = str(p)
    ptxt = pstr + pct
    subd = sub.isoformat()
    std = [
        f"Quality standard: minimum pass rate {ptxt}; maximum open major defects {mx}; no open critical defects; sponsor acceptance on file.",
        f"Release gate: test pass rate must be at least {ptxt}, the cap on open major defects is {mx}, and no critical defect may remain open. Sponsor acceptance is required.",
        f"Per the QA plan, a deliverable goes out only if it reaches a {ptxt} pass rate or better, carries no more than {mx} open major defects (the ceiling), has no critical defects open and has sponsor acceptance.",
        f"Standard: pass-rate floor {ptxt}; limit of {mx} major defects; critical defects not tolerated; sponsor acceptance required.",
    ][stdv]
    if first:
        head = [f"{project} - deliverable submission packet", f"{project} - QA gate packet",
                f"{project} - deliverable register and release gate"][r.u(3)]
    else:
        head = [f"Deliverable submission packet for the {project} project.",
                f"Attached is the QA gate packet for project {project}.",
                f"Please review this submission packet covering {project} before it goes to the client.",
                f"Packet prepared by the PMO for {project}."][r.u(4)]
    subline = [f"Planned submission date: {subd}", f"Submission planned for {subd}.", f"Submission date {subd}"][r.u(3)]
    closer = ["", "", "Please confirm which deliverables go to the client and which stay on hold, and flag any late ones.",
              "Let me know what can be submitted."][r.u(4)]
    lines = [head, subline, std, ""]
    if style == 0:
        if abbr:
            lines.append("ID | Deliverable | Due | Crit open | Major open | Passed | Total (qty) | Sign-off")
        else:
            lines.append("ID | Deliverable | Due date | Open critical defects | Open major defects | Test cases passed | Test cases run | Sponsor sign-off")
        for j, d in enumerate(dels):
            lines.append(f"{ids[j]} | {d['name']} | {d['due_date']} | {d['critical_open']} | {d['major_open']} | "
                         f"{fmt(d['tests_passed'], comma)} | {fmt(d['tests_total'], comma)} | {cue(d['signoff'], True)}")
    elif style == 1:
        lines.append("Register:")
        for j, d in enumerate(dels):
            tp, tt = fmt(d['tests_passed'], comma), fmt(d['tests_total'], comma)
            if abbr:
                lines.append(f"- {ids[j]} {d['name']} (due {d['due_date']}): crit {d['critical_open']}, major {d['major_open']}; "
                             f"tests {tp} passed of {tt}; {cue(d['signoff'], False)}.")
            else:
                lines.append(f"- {ids[j]} {d['name']}, due {d['due_date']}: {d['critical_open']} critical and {d['major_open']} major defects open; "
                             f"{tp} of {tt} test cases passed; {cue(d['signoff'], False)}.")
    elif style == 2:
        lines = [head, f"Hi team, we plan to submit on {subd}. {std}", ""]
        for j, d in enumerate(dels):
            tp, tt = fmt(d['tests_passed'], comma), fmt(d['tests_total'], comma)
            lines.append(f"{d['name']} ({ids[j]}) is due {d['due_date']}; QA closed the run with {tp} of {tt} test cases passing, "
                         f"{plural(d['critical_open'], 'critical defect')} and {plural(d['major_open'], 'major defect')} still open, "
                         f"and {cue(d['signoff'], False)}.")
    else:
        for j, d in enumerate(dels):
            tp, tt = fmt(d['tests_passed'], comma), fmt(d['tests_total'], comma)
            lines.append(f"Deliverable {ids[j]}: {d['name']}")
            lines.append(f"  Due date: {d['due_date']}")
            if abbr:
                lines.append(f"  Open defects: crit {d['critical_open']} / major {d['major_open']}")
                lines.append(f"  Test cases (passed/run): {tp}/{tt}")
            else:
                lines.append(f"  Open critical defects: {d['critical_open']}; open major defects: {d['major_open']}")
                lines.append(f"  Test cases passed: {tp} out of {tt} run")
            lines.append(f"  Status: {cue(d['signoff'], True)}")
    if closer:
        lines.append("")
        lines.append(closer)
    text = "\n".join(lines)
    facts = {"project_name": project, "submission_date": subd, "min_pass_rate_percent": p,
             "max_major_defects": mx, "deliverables": dels}
    return text, facts


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    used_proj = set()
    for i in range(a.per_task):
        attempt = 0
        while True:
            text, facts = build(a.seed, i, attempt, used_proj)
            if norm(text) not in seen:
                break
            attempt += 1
        seen.add(norm(text))
        row = {"id": f"d-s{a.seed}-t315-{i:02d}", "sample_no": 315, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


main()
