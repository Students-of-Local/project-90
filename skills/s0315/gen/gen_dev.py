import argparse
import hashlib
import json

COMPANIES = ["Harbor Supply Co", "Quillon", "Brightwater Logistics", "Northgate Foods", "Alder Creek Insurance",
             "Mesa Verde Clinics", "Tamarack Energy", "Pinecrest Credit Union", "Solano Freight", "Kestrel Airways",
             "Redfern Textiles", "Orchard Lane Retail", "Lumen Bay Utilities", "Granite Peak Bank",
             "Willow Ford Schools", "Copperline Telecom"]
SUFFIXES = ["Portal Upgrade", "Billing Rollout", "CRM Migration", "Data Warehouse Refresh", "Mobile Banking Release",
            "ERP Cutover", "Inventory Platform", "Claims Automation", "Network Refresh", "Self Service Launch",
            "Scheduling Overhaul", "Analytics Rebuild"]
RECIP = ["PMO", "Steering Committee", "Program Office", "Sponsor Office", "Change Advisory Board", "Delivery Board"]
DELIVS = ["Data Migration Scripts", "User Guide", "API Gateway Build", "Reporting Module", "Billing Engine", "Runbook",
          "Training Deck", "Security Test Report", "Admin Console", "Mobile App Build", "Integration Adapter",
          "Deployment Playbook", "Database Schema", "Load Test Report", "Audit Dashboard", "Release Notes",
          "Config Templates", "Notification Service", "Search Index Build", "Disaster Recovery Plan"]
PMS = ["Dana Whitfield", "Omar Reyes", "Priya Nandakumar", "Lars Holm", "Keisha Boone", "Tomas Varga", "Mei Tanaka"]
OWNERS = ["Avery", "Jordan", "Sam", "Riley", "Casey", "Morgan", "Taylor", "Noor", "Ibrahim", "Lena"]
ENVS = ["UAT", "Staging", "QA", "Pre-prod"]
MIN10 = [750, 800, 850, 900, 925, 950, 970, 975, 980, 990]

PASS_V = ["Minimum test pass rate: {p}%", "Pass rate floor of {p}%",
          "Each deliverable must pass at least {p} percent of its tests", "Test pass threshold is {p}%"]
MAJ_V = ["Maximum open major defects per deliverable: {m}", "Open major defect cap: {m}",
         "No more than {m} open major defects allowed", "Major defect ceiling is {m} per deliverable"]
RULE_V = ["Any open critical defect, a missing reviewer approval or unfinished documentation also stops a deliverable.",
          "Open critical defects are never acceptable; reviewer approval and finished documentation are also required.",
          "A deliverable also needs reviewer approval, a finished documentation checklist and no open critical defects."]

LAB = [
    dict(run="Tests run", passed="Passed", crit="Critical", major="Major"),
    dict(run="Run", passed="Pass", crit="Crit", major="Maj"),
    dict(run="Executed", passed="Green", crit="Open critical", major="Open major"),
]


class R:
    def __init__(self, seed, row):
        self.seed = seed
        self.row = row
        self.c = 0

    def n(self, m):
        self.c += 1
        d = hashlib.sha256(f"{self.seed}-{self.row * 1000 + self.c}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def pick(self, lst):
        return lst[self.n(len(lst))]

    def sample(self, lst, k):
        keyed = sorted(((self.n(10 ** 6), i) for i in range(len(lst))))
        return [lst[i] for _, i in keyed[:k]]


def build(r, name, s, min10, maxmaj):
    if s == 7:
        run = r.pick([200, 400, 600, 1000, 1200, 2000])
    else:
        run = r.pick([20, 25, 40, 50, 80, 100, 120, 150, 200, 250, 300, 400, 500, 800, 1000, 1200, 1500, 2400])
    need = -(-run * min10 // 1000)
    if s == 7:
        passed = need
    elif s == 9:
        passed = need - 1
    elif s == 4:
        passed = max(0, need - 1 - r.n(max(1, run // 8)))
    else:
        passed = min(run, need + r.n(7))
    crit = 0
    major = r.n(maxmaj + 1)
    signoff = "approved"
    docs = "complete"
    if s == 8:
        major = maxmaj
    if s == 5:
        major = maxmaj + 1 + r.n(3)
    if s == 1:
        crit = 1 + r.n(3)
    if s == 2:
        signoff = "pending"
    if s == 3:
        signoff = "rejected"
    if s == 6:
        docs = "incomplete"
    if s in (1, 2, 3, 4, 5, 9) and r.n(4) == 0:
        if r.n(2) == 0:
            docs = "incomplete"
        elif signoff == "approved":
            signoff = "pending"
    return dict(name=name, tests_run=run, tests_passed=passed, critical_defects=crit,
                major_defects=major, signoff=signoff, documentation=docs)


def make_row(seed, i):
    r = R(seed, i)
    types = ["mixed", "good", "mixed", "bad", "mixed", "bad", "good", "mixed", "mixed", "mixed"]
    typ = types[(i + seed) % 10]
    comp = r.pick(COMPANIES)
    project = comp + " " + r.pick(SUFFIXES)
    recipient = comp + " " + r.pick(RECIP)
    min10 = r.pick(MIN10)
    maxmaj = r.n(5)
    k = 3 + r.n(5)
    names = r.sample(DELIVS, k)
    good = [0, 0, 7, 8]
    bad = [1, 2, 3, 4, 5, 6, 9]
    scen = []
    for j in range(k):
        if typ == "good":
            scen.append(r.pick(good))
        elif typ == "bad":
            scen.append(r.pick(bad))
        elif j == 0:
            scen.append(r.pick(good))
        elif j == 1:
            scen.append(r.pick(bad))
        else:
            scen.append(r.pick(good + bad))
    if typ == "good" and 7 not in scen and 8 not in scen:
        scen[0] = 7
    if typ == "mixed" and r.n(2) == 0:
        scen = scen[::-1]
    ds = [build(r, names[j], scen[j], min10, maxmaj) for j in range(k)]
    p10 = min10
    pfact = p10 // 10 if p10 % 10 == 0 else p10 / 10
    ptxt = str(p10 // 10) if p10 % 10 == 0 else str(p10 / 10)

    commas = r.n(2) == 0

    def f(n):
        return f"{n:,}" if (commas and n >= 1000) else str(n)

    lab = LAB[r.n(3)]
    pm = r.pick(PMS)
    pv = r.pick(PASS_V).format(p=ptxt)
    mv = r.pick(MAJ_V).format(m=maxmaj)
    rule = r.pick(RULE_V)
    pre_kind = r.n(3)
    if pre_kind == 0:
        prefix = ""
    elif pre_kind == 1:
        prefix = f"{project} - deliverable submission packet\n"
    else:
        prefix = f"Release gate packet, prepared by {pm}.\n"
    head = f"{prefix}Project: {project}\nSubmit to: {recipient}\n"
    layout = (i + seed) % 3
    owners = [r.pick(OWNERS) for _ in ds]
    envs = [r.pick(ENVS) for _ in ds]

    if layout == 0:
        orders = [["name", "owner", "env", "run", "passed", "crit", "major", "so", "doc"],
                  ["name", "so", "doc", "run", "passed", "major", "crit", "owner"],
                  ["name", "env", "crit", "major", "run", "passed", "doc", "so"]]
        order = r.pick(orders)
        hdr = {"name": "Deliverable", "owner": "Owner", "env": "Env", "run": lab["run"], "passed": lab["passed"],
               "crit": lab["crit"], "major": lab["major"], "so": "Sign-off", "doc": "Docs"}
        lines = [head, "QUALITY STANDARD", "- " + pv, "- " + mv, "- " + rule, "", "DELIVERABLE REGISTER",
                 " | ".join(hdr[c] for c in order)]
        for j, d in enumerate(ds):
            cells = {"name": d["name"], "owner": owners[j], "env": envs[j], "run": f(d["tests_run"]),
                     "passed": f(d["tests_passed"]), "crit": str(d["critical_defects"]),
                     "major": str(d["major_defects"]), "so": "Sign-off " + d["signoff"],
                     "doc": "Docs " + d["documentation"]}
            lines.append(" | ".join(cells[c] for c in order))
        text = "\n".join(lines)
    elif layout == 1:
        t = r.n(3)
        paras = []
        for d in ds:
            so = "Sign-off " + d["signoff"]
            dc = "Docs " + d["documentation"]
            run, ps = f(d["tests_run"]), f(d["tests_passed"])
            cr, mj = d["critical_defects"], d["major_defects"]
            if t == 0:
                paras.append(f"{d['name']}: {run} tests run, {ps} passed; {cr} critical and {mj} major defects open. {so}. {dc}.")
            elif t == 1:
                paras.append(f"For {d['name']}, the test log shows {ps} of {run} passed, with {cr} open critical and {mj} open major defects. Status: {so}, {dc}.")
            else:
                paras.append(f"{d['name']} - {so}; {dc}. QA executed {run} tests ({ps} passed). Defect register: critical {cr}, major {mj}.")
        text = (head + "\nOur quality standard: " + pv + "; " + mv + ". " + rule + "\n\nDeliverable status:\n"
                + "\n".join(paras))
    else:
        lines = [head, "== 1. Quality Standard ==", pv, mv, rule, "", "== 2. Test Log (QA) =="]
        for d in ds:
            lines.append(f"{d['name']} - {lab['run']} {f(d['tests_run'])}, {lab['passed']} {f(d['tests_passed'])}")
        lines += ["", "== 3. Defect Register (open items) =="]
        for d in ds:
            lines.append(f"{d['name']} - {lab['crit']} {d['critical_defects']}, {lab['major']} {d['major_defects']}")
        so_block = ["== 4. Reviewer Sign-off Sheet =="] + [f"{d['name']}: Sign-off {d['signoff']}" for d in ds]
        doc_block = ["== 5. Documentation Checklist =="] + [f"{d['name']}: Docs {d['documentation']}" for d in ds]
        if r.n(2) == 0:
            lines += [""] + so_block + [""] + doc_block
        else:
            doc_block[0] = "== 4. Documentation Checklist =="
            so_block[0] = "== 5. Reviewer Sign-off Sheet =="
            lines += [""] + doc_block + [""] + so_block
        text = "\n".join(lines)

    facts = {
        "project_name": project,
        "recipient": recipient,
        "min_pass_rate_percent": pfact,
        "max_major_defects": maxmaj,
        "deliverables": ds,
    }
    return {"id": f"d-s{seed}-t315-{i:02d}", "sample_no": 315, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(make_row(a.seed, i)))


if __name__ == "__main__":
    main()
