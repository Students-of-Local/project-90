import argparse
import hashlib
import json
import math

RES = {
    "passed": ["PASS", "passed", "OK"],
    "failed": ["FAIL", "failed", "FAIL"],
    "blocked": ["BLOCKED", "blocked", "BLOCKED"],
    "not_run": ["NOT RUN", "not executed", "skipped"],
}
SEV = {
    "none": ["-", "none", "n/a"],
    "minor": ["Minor", "low", "Minor"],
    "major": ["Major", "high", "Major"],
    "critical": ["Critical", "blocker", "Critical"],
}
DESCS = [
    "Login with valid credentials", "Create new customer record", "Export totals to CSV file",
    "Apply discount code at checkout", "Search by invoice number", "Print month-end summary",
    "Update shipping address", "Cancel open order", "Import vendor price list",
    "Rounding of tax amounts", "Session timeout handling", "Role-based menu display",
    "Nightly batch reconciliation", "Email receipt delivery", "Currency conversion at posting",
    "Audit trail entry on edit",
]
SYS_A = ["Harbor Supply Co", "Quillon", "Brightwell", "Northgate Freight", "Tamsin Health",
         "Orchid Bay", "Kestrel Logistics", "Maple Ridge Credit Union"]
SYS_B = ["Order Portal", "Payroll Export", "Billing Service", "Claims Intake App",
         "Inventory Sync", "Customer Portal", "Scheduling Module", "Ledger API"]
CHG_PRE = ["CR-", "CHG-", "RFC-", "ECN-"]
TID_PRE = ["TC-", "PAY-", "REG-", "UAT-", "ORD-", "INV-"]
LEADS = ["Dana Whitfield", "Marcus Hale", "Priya Nair", "Lena Voss", "Tomas Brandt", "Ines Duarte"]
TESTERS = ["Dana", "Marcus", "Priya", "Lena", "Tomas", "Ines"]
ENVS = ["staging", "UAT", "QA2", "pre-prod"]
AREAS = ["Checkout", "Reports", "Admin", "Batch", "Orders", "Billing"]
SUMMARIES = ["Update tax rounding and export logic", "New field validation on address entry",
             "Move the nightly job to the new scheduler", "Replace the receipt template"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def below(self, m):
        self.k += 1
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        return int(h, 16) % m

    def pick(self, lst):
        return lst[self.below(len(lst))]


def shuffled(r, lst):
    keyed = [(r.below(10 ** 9), i) for i in range(len(lst))]
    keyed.sort()
    return [lst[i] for _, i in keyed]


def num(x, comma):
    return f"{x:,}" if comma and x >= 1000 else str(x)


def cue(kind, val, style, prose=False):
    c = (RES if kind == "res" else SEV)[val][style]
    if prose and c == "-":
        c = "none"
    return c


def make_facts(r):
    e = r.pick([4, 5, 5, 6, 8, 10, 10])
    f = r.pick([0, 1, 1, 2, 3, e // 2])
    f = min(f, e - 1)
    p = e - f
    rate = 100.0 * p / e
    fl = int(math.floor(rate))
    mm = r.below(3)
    if mm == 0:
        minp = fl
    elif mm == 1:
        minp = min(100, fl + 5)
    else:
        minp = max(50, 5 * ((fl - 8) // 5))
    fsev = []
    for _ in range(f):
        w = r.below(20)
        if w < 8:
            fsev.append("minor")
        elif w < 14:
            fsev.append("major")
        elif w < 17:
            fsev.append("critical")
        else:
            fsev.append("none")
    m = fsev.count("major")
    xm = r.below(3)
    if xm == 0:
        mx = m
    elif xm == 1:
        mx = m + 1
    else:
        mx = max(m - 1, 0)
    if r.below(4) == 0:
        mx = 0
    u = r.pick([0, 0, 1, 2, 3])
    nb = r.below(u + 1)
    nn = u - nb
    items = [("passed", "none")] * p + [("failed", s) for s in fsev]
    items += [("blocked", "none")] * nb + [("not_run", "none")] * nn
    items = shuffled(r, items)
    pre = r.pick(TID_PRE)
    width = r.pick([2, 3])
    cur = r.below(400) + 1
    tests = []
    for res, sev in items:
        tests.append({"test_id": f"{pre}{cur:0{width}d}", "result": res, "severity": sev})
        cur += r.pick([1, 1, 1, 2, 3])
    cid = r.pick(CHG_PRE) + str(r.below(9000) + 1000 if r.below(2) else r.below(900) + 100)
    system = r.pick(SYS_A) + " " + r.pick(SYS_B)
    return {"change_id": cid, "system_name": system, "min_pass_percent": minp,
            "max_major_allowed": mx, "tests": tests}


def criteria_parts(r, facts):
    minp = facts["min_pass_percent"]
    P = f"{minp}%" if r.below(2) else f"{minp} percent"
    m = facts["max_major_allowed"]
    mins = [f"the minimum pass rate is {P} of executed tests",
            f"a pass-rate floor of {P} on executed cases",
            f"at least {P} of the executed tests must pass",
            f"a pass threshold of {P}"]
    maxs = [f"no more than {m} open major-severity failures",
            f"a ceiling of {m} open major-severity defects",
            f"a cap of {m} open major failures",
            f"a maximum of {m} major-severity failed tests"]
    return r.pick(mins), r.pick(maxs)


def layout_table(r, facts, ctx):
    cid, system = facts["change_id"], facts["system_name"]
    t = r.below(3)
    if t == 0:
        title = f"{cid} - {system} - test execution log"
    elif t == 1:
        title = f"TEST EXECUTION LOG\nSystem under change: {system}\nChange request: {cid}"
    else:
        title = f"{system} ({cid}) change verification run"
    meta = f"Env: {ctx['env']} | Build {num(ctx['build'], ctx['comma'])} | Run {ctx['d1']} to {ctx['d2']} | Lead: {ctx['lead']}"
    if ctx["rec"]:
        meta += f" | Records loaded: {num(ctx['rec'], ctx['comma'])}"
    v = r.below(3)
    if v == 0:
        cols = [("Test", "tid"), ("Description", "desc"), ("Tester", "tester"), ("Result", "res"), ("Sev", "sev")]
    elif v == 1:
        cols = [("ID", "tid"), ("Result", "res"), ("Defect sev", "sev"), ("Description", "desc"), ("Run date", "date")]
    else:
        cols = [("Case", "tid"), ("Area", "area"), ("Result", "res"), ("Severity", "sev"), ("Tester", "tester")]
    sep = r.pick([" | ", "\t"])
    lines = [sep.join(c[0] for c in cols)]
    for i, t_ in enumerate(facts["tests"]):
        cell = {
            "tid": t_["test_id"], "desc": ctx["descs"][i], "tester": ctx["testers"][i],
            "res": cue("res", t_["result"], ctx["style"]),
            "sev": cue("sev", t_["severity"], ctx["style"]),
            "date": ctx["dates"][i], "area": ctx["areas"][i],
        }
        lines.append(sep.join(cell[c[1]] for c in cols))
    a, b = criteria_parts(r, facts)
    foot = f"Exit criteria per the change plan: {a}; {b}."
    return title + "\n" + meta + "\n\n" + "\n".join(lines) + "\n\n" + foot


def layout_prose(r, facts, ctx):
    cid, system = facts["change_id"], facts["system_name"]
    o = r.below(4)
    opener = [
        f"{system} change {cid} has finished its test cycle.",
        f"{cid} modifies the {system}, and QA has finished the cycle.",
        f"QA notes for the {system} change ({cid}).",
        f"Wrap-up from QA: the {system} update tracked as {cid} is through its test cycle.",
    ][o]
    meta = (f"The cycle ran in {ctx['env']} on build {num(ctx['build'], ctx['comma'])} "
            f"between {ctx['d1']} and {ctx['d2']}, led by {ctx['lead']}.")
    if ctx["rec"]:
        meta += f" The data load handled {num(ctx['rec'], ctx['comma'])} records."
    a, b = criteria_parts(r, facts)
    crit = f"For sign-off the change plan requires: {a}; and {b}."
    sents = []
    for i, t_ in enumerate(facts["tests"]):
        res = cue("res", t_["result"], ctx["style"], True)
        sev = cue("sev", t_["severity"], ctx["style"], True)
        tid, desc, tester = t_["test_id"], ctx["descs"][i], ctx["testers"][i]
        k = r.below(3)
        if k == 0:
            s = f"{tid} ({desc}) came back {res}, defect severity {sev}."
        elif k == 1:
            s = f"{tester} ran {tid} for {desc.lower()}: result {res}, severity {sev}."
        else:
            s = f"On {tid} ({desc}) the log shows {res} and a defect severity of {sev}."
        sents.append(s)
    paras = []
    for i in range(0, len(sents), 3):
        paras.append(" ".join(sents[i:i + 3]))
    head = opener + " " + meta
    ask = "Please go through each case and tell me what happens next and whether it can ship."
    if r.below(2):
        body = [head, crit] + paras + [ask]
    else:
        body = [head] + paras + [crit, ask]
    return "\n\n".join(body)


def layout_packet(r, facts, ctx):
    cid, system = facts["change_id"], facts["system_name"]
    summ = r.pick(SUMMARIES)
    ticket = (f"{cid} was raised by {ctx['lead']} for the {system}: {summ}. "
              f"It goes to the test team on build {num(ctx['build'], ctx['comma'])} in {ctx['env']}.")
    if r.below(2):
        ticket = "--- Change ticket ---\n" + ticket
    lv = r.below(2)
    rows = []
    for i, t_ in enumerate(facts["tests"]):
        res = cue("res", t_["result"], ctx["style"])
        sev = cue("sev", t_["severity"], ctx["style"])
        if lv == 0:
            rows.append(f"{t_['test_id']},{ctx['descs'][i]},{res},{sev}")
        else:
            rows.append(f"{t_['test_id']}  {ctx['descs'][i]}  [{res}]  sev: {sev}")
    hdr = "test,description,result,defect_severity\n" if lv == 0 else ""
    log = (f"--- Test log extract ({ctx['d1']} to {ctx['d2']}) ---\n" + hdr + "\n".join(rows))
    a, b = criteria_parts(r, facts)
    mail = (f"--- Email from the release manager ---\nTeam, for {cid} the plan requires: {a}; and {b}. "
            f"Please walk through the extract and tell me what happens with each case. {ctx['lead']}")
    docs = [ticket, log, mail]
    if r.below(3) == 0:
        docs = [mail, ticket, log]
    return "\n\n".join(docs)


def make_row(seed, n):
    r = R(seed, n)
    facts = make_facts(r)
    cnt = len(facts["tests"])
    mo = r.below(12) + 1
    d0 = r.below(22) + 1
    year = r.pick([2024, 2025])
    ctx = {
        "env": r.pick(ENVS),
        "build": r.below(47000) + 1000,
        "comma": r.below(2) == 1,
        "rec": (r.below(90000) + 1000) if r.below(2) else 0,
        "d1": f"{year}-{mo:02d}-{d0:02d}",
        "d2": f"{year}-{mo:02d}-{d0 + 3:02d}",
        "lead": r.pick(LEADS),
        "style": r.below(3),
        "descs": shuffled(r, DESCS)[:cnt],
        "testers": [r.pick(TESTERS) for _ in range(cnt)],
        "areas": [r.pick(AREAS) for _ in range(cnt)],
        "dates": [f"{year}-{mo:02d}-{d0 + (i % 4):02d}" for i in range(cnt)],
    }
    layout = (n + seed) % 3
    if layout == 0:
        text = layout_table(r, facts, ctx)
    elif layout == 1:
        text = layout_prose(r, facts, ctx)
    else:
        text = layout_packet(r, facts, ctx)
    return facts, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        facts, text = make_row(a.seed, n)
        key = " ".join(text.lower().split())
        bump = 0
        while key in seen:
            bump += 1
            facts, text = make_row(a.seed * 1000 + bump, n)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t276-{n:02d}", "sample_no": 276, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
