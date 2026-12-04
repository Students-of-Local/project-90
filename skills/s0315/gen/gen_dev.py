import argparse
import hashlib
import json
from datetime import date, timedelta

CUES = {
    "approved": ["Approved", "Signed off"],
    "conditional": ["Conditionally approved", "Approved with conditions"],
    "pending": ["Pending", "In review", "Awaiting review"],
    "rejected": ["Rejected", "Returned for rework"],
}

PREFIX = ["Inventory", "Warehouse", "Harbor Supply Co", "Customer Portal", "Payroll", "Billing",
          "Northgate", "Cedar Ridge Clinic", "Orion", "Fleet Tracking", "Helpdesk", "Claims",
          "Maple Street Bank", "Summit Logistics", "Vendor Onboarding", "Learning Portal"]
KINDS = ["Sync Module", "Dashboard", "API Test Report", "User Training Guide", "Release Notes",
         "Data Migration Script", "Deployment Runbook", "Security Audit Summary", "Mobile App Build",
         "Integration Test Suite", "Architecture Document", "Interface Specification",
         "Reporting Module", "Cutover Plan", "User training guide", "ETL load scripts",
         "iOS Release Build", "Performance Test Results", "Acceptance Test Plan", "Admin Console",
         "Billing Portal", "Backup and Recovery Plan", "Requirements Traceability Matrix"]
CLIENTS = ["Harbor Supply Co", "Cedar Ridge Clinic", "Maple Street Bank", "Summit Logistics",
           "Northgate Utilities", "Orion Retail Group", "Lakeview County"]
SURNAMES = ["Okafor", "Lindqvist", "Moreau", "Tanaka", "Batista", "Haddad", "Novak", "Whitfield",
            "Chen", "Rossi", "Adeyemi", "Kowalski"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

ST_L = ["Review status", "Reviewer status", "Sign-off", "Review state", "Reviewer decision"]
PR_L = ["Pass rate", "Test pass rate", "Tests passed", "Pass %", "QA pass rate"]
DF_L = ["Open defects", "Open bugs", "Defects open", "Open issues", "Open defects (qty)"]

MODES = ["partial", "full", "partial", "none", "partial", "partial", "full", "partial", "none", "partial"]


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def _next(self):
        self.c += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        return int.from_bytes(d[:8], "big")

    def below(self, k):
        return self._next() % k

    def pick(self, seq):
        return seq[self.below(len(seq))]

    def chance(self, p):
        return self.below(100) < p

    def shuffle(self, seq):
        a = list(seq)
        for i in range(len(a) - 1, 0, -1):
            j = self.below(i + 1)
            a[i], a[j] = a[j], a[i]
        return a


def fmt(h):
    return f"{h // 100}.{h % 100:02d}".rstrip("0").rstrip(".")


def val(h):
    return h // 100 if h % 100 == 0 else float(fmt(h))


def pct(h, pw):
    return fmt(h) + ("%" if pw == 0 else " percent")


def dw(d):
    return "defect" if d == 1 else "defects"


def person(r):
    return r.pick("ABCDEGHJKLMNPRSTW") + ". " + r.pick(SURNAMES)


def dstr(r, style):
    d = date(2025, 1, 6) + timedelta(days=r.below(300))
    if style == 0:
        return d.isoformat()
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def make_names(r, count):
    out = []
    while len(out) < count:
        k = r.pick(KINDS)
        if r.chance(55):
            p = r.pick(PREFIX)
            if p.split()[-1].lower() == k.split()[0].lower():
                continue
            nm = p + " " + k
        else:
            nm = k
        low = nm.lower()
        if any(low in o.lower() or o.lower() in low for o in out):
            continue
        out.append(nm)
    return out


def standards(r, minh, maxd, pw):
    P = pct(minh, pw)
    s_min = r.pick([
        "Every deliverable needs a test pass rate of at least {P}.",
        "The minimum acceptable pass rate is {P}.",
        "Test pass rate must not fall below {P}.",
        "The pass-rate floor for this milestone is {P}.",
    ]).format(P=P)
    s_def = r.pick([
        "No more than {d} open {w} allowed per deliverable.",
        "A deliverable may carry at most {d} open {w}.",
        "The open defect ceiling is {d}.",
        "Open defects are capped at {d} per deliverable.",
        "At most {d} {w} may remain open on any deliverable.",
    ]).format(d=maxd, w=dw(maxd))
    parts = r.shuffle([s_min, s_def])
    if r.chance(60):
        parts.insert(r.below(3), r.pick([
            "Reviewer sign-off is also required before anything is released.",
            "The reviewer's decision on each item is recorded in the tracker."]))
    if r.chance(50):
        parts.append(r.pick([
            "Documents must follow the client template.",
            "Files go to the client portal as a single upload.",
            "Anything that misses the standard stays with the delivery team."]))
    return " ".join(parts)


def contract_text(r):
    amt = 12000 + r.below(470000)
    s = f"{amt:,}" if r.chance(50) else str(amt)
    return r.pick([f"Contract value is ${s}.", f"The fixed fee for this phase is ${s}."])


def sent_deliv(r, it, pw, lead_first):
    T = [
        "{name}: review status {s}, tests passed at {rt}, {d} open {w}.",
        "{name} is at {rt} test pass rate with {d} open {w}; the reviewer status is {s}.",
        "On the {name}, the reviewer recorded {s}; QA measured a pass rate of {rt}, with {d} open {w} on the tracker.",
        "The {name} shows {d} open {w} and a {rt} pass rate, and its review state is {s}.",
        "For the {name} the tracker lists {rt} of tests passing, {d} open {w}, and reviewer status {s}.",
    ]
    t = T[r.below(2)] if lead_first else r.pick(T)
    return t.format(name=it["name"], s=it["cue"], rt=pct(it["h"], pw), d=it["d"], w=dw(it["d"]))


def layout_prose(r, c, items, minh, maxd):
    pw = r.below(2)
    lead = r.chance(40)
    std = "The quality standard for this handoff: " + standards(r, minh, maxd, pw)
    sents = [sent_deliv(r, it, pw, lead and i == 0) for i, it in enumerate(items)]
    if lead:
        body = " ".join(sents)
        tail = f"Reference {c['proj']}, prepared by {c['person']} for {c['client']}."
        if c["contract"]:
            tail += " " + c["contract"]
        return body + "\n\n" + std + "\n\n" + tail
    intro = f"This note covers the {c['proj']} handoff to {c['client']}, prepared by {c['person']} on {c['date']}."
    if c["contract"]:
        intro += " " + c["contract"]
    body = " ".join(sents)
    close = f"The client upload window closes on {c['date2']}."
    if r.chance(50):
        return intro + "\n\n" + std + "\n\n" + body + "\n\n" + close
    return intro + "\n\n" + body + "\n\n" + std + "\n\n" + close


def layout_table(r, c, items, minh, maxd):
    pw = r.below(2)
    st_h, pr_h, df_h = r.pick(ST_L), r.pick(PR_L), r.pick(DF_L)
    base = c["idbase"]
    others = [
        (st_h, lambda i, it: it["cue"]),
        (pr_h, lambda i, it: fmt(it["h"]) + "%"),
        (df_h, lambda i, it: str(it["d"])),
    ]
    owners = [person(r) for _ in items]
    dues = [dstr(r, 0) for _ in items]
    if r.chance(70):
        others.append(("ID", lambda i, it: f"DL-{base + i}"))
    if r.chance(50):
        others.append((r.pick(["Owner", "Lead", "Responsible"]), lambda i, it: owners[i]))
    if r.chance(50):
        others.append((r.pick(["Due", "Due date", "Target date"]), lambda i, it: dues[i]))
    others = r.shuffle(others)
    pos = 0 if r.chance(60) else min(1, len(others))
    cols = others[:pos] + [(r.pick(["Deliverable", "Item", "Deliverable name"]), lambda i, it: it["name"])] + others[pos:]
    style = r.below(3)
    heads = [h for h, _ in cols]
    rows = [[f(i, it) for _, f in cols] for i, it in enumerate(items)]
    if style == 2:
        lines = ["\t".join(heads)] + ["\t".join(x) for x in rows]
    else:
        lines = ["| " + " | ".join(heads) + " |"]
        if style == 1:
            lines.append("|" + "|".join(["---"] * len(heads)) + "|")
        lines += ["| " + " | ".join(x) + " |" for x in rows]
    title = r.pick([
        f"{c['proj']} - submission readiness register",
        f"Deliverables register, {c['proj']}",
        f"{c['client']}: deliverable tracker ({c['proj']})",
    ])
    head = [title, f"Prepared by {c['person']} on {c['date']}."]
    if c["contract"]:
        head.append(c["contract"])
    std = "Quality standard: " + standards(r, minh, maxd, pw)
    foot = f"Upload window to the client portal closes {c['date2']}."
    if r.chance(40):
        foot = f"{len(items)} deliverables listed. " + foot
    return "\n".join(head) + "\n\n" + std + "\n\n" + "\n".join(lines) + "\n\n" + foot


def layout_packet(r, c, items, minh, maxd):
    pw = r.below(2)
    lead = r.chance(40)
    base = c["idbase"]
    notes = []
    for i, it in enumerate(items):
        s = "Review board outcome: {s}.", "Reviewer status is {s}.", "Reviewer state: {s}."
        p = "QA reports {rt} of tests passing.", "Latest regression run: pass rate {rt}.", "Test pass rate came in at {rt}."
        dd = "The tracker lists {d} open {w}.", "Open defects: {d}.", "{d} {w} remain open."
        frags = r.shuffle([r.pick(s), r.pick(p), r.pick(dd)])
        body = " ".join(frags).format(s=it["cue"], rt=pct(it["h"], pw), d=it["d"], w=dw(it["d"]))
        v = 1 if (lead and i == 0) else r.below(3)
        if v == 0:
            head = f"Handoff note DL-{base + i}\nDeliverable: {it['name']}"
        elif v == 1:
            head = f"{it['name']} - handoff note DL-{base + i}"
        else:
            head = f"Note on the {it['name']} (DL-{base + i})."
        notes.append(head + "\n" + body)
    memo = f"Quality memo QS-{1 + r.below(9)}\n" + standards(r, minh, maxd, pw)
    if c["contract"]:
        memo += " " + c["contract"]
    email = (f"From: {c['person']}\nSubject: {c['proj']} - deliverables for client submission\n\n"
             f"Hi team, below are the quality memo and {len(items)} handoff notes for {c['client']}. "
             f"Please go through them before the upload on {c['date2']}.")
    if lead:
        docs = notes + [memo]
    elif r.chance(60):
        docs = [email, memo] + notes
    else:
        docs = [memo] + notes
    return "\n\n---\n\n".join(docs)


def build(seed, n):
    r = Rng(seed, n)
    mode = MODES[(n + seed * 3) % 10]
    fine = r.chance(20)
    if fine:
        minh = r.pick([9025, 9150, 9475, 9525, 9650, 9875])
    else:
        minh = r.pick([8000, 8500, 8800, 9000, 9000, 9200, 9250, 9500, 9500, 9600, 9700, 9750, 9800, 9900, 10000])
    maxd = r.pick([0, 0, 1, 1, 2, 2, 3, 4, 5])
    if mode == "partial":
        count = 2 + r.below(6)
    else:
        count = 1 + r.below(5)
    names = make_names(r, count)
    if mode == "full":
        dec = [True] * count
    elif mode == "none":
        dec = [False] * count
    else:
        dec = [r.chance(50) for _ in range(count)]
        if all(dec):
            dec[r.below(count)] = False
        if not any(dec):
            dec[r.below(count)] = True
    pass_d = [0, 0, 10, 30, 50, 100, 200, 400] + ([1, 5] if fine else [])
    fail_d = [10, 10, 20, 50, 100, 250, 600, 1200] + ([1, 5] if fine else [])

    def good_rate():
        return min(10000, minh + r.pick(pass_d))

    def good_def():
        if r.chance(40):
            return maxd
        return r.below(maxd + 1)

    items = []
    for nm, ok in zip(names, dec):
        if ok:
            status, h, d = "approved", good_rate(), good_def()
        else:
            mask = r.pick([1, 2, 4, 1, 2, 4, 3, 5, 6, 7])
            status = r.pick(["conditional", "pending", "rejected"]) if mask & 1 else "approved"
            h = max(5000, minh - r.pick(fail_d)) if mask & 2 else good_rate()
            d = maxd + r.pick([1, 1, 2, 3, 6]) if mask & 4 else good_def()
        items.append({"name": nm, "status": status, "cue": r.pick(CUES[status]), "h": h, "d": d})
    c = {
        "proj": f"PRJ-{seed}{n:02d}{r.below(9)}",
        "client": r.pick(CLIENTS),
        "person": person(r),
        "idbase": 100 + r.below(800),
        "contract": contract_text(r) if r.chance(50) else "",
    }
    ds = r.below(2)
    c["date"] = dstr(r, ds)
    c["date2"] = dstr(r, ds)
    layout = (n + seed) % 3
    if layout == 0:
        text = layout_table(r, c, items, minh, maxd)
    elif layout == 1:
        text = layout_prose(r, c, items, minh, maxd)
    else:
        text = layout_packet(r, c, items, minh, maxd)
    facts = {
        "min_pass_rate": val(minh),
        "max_open_defects": maxd,
        "deliverables": [
            {"name": it["name"], "review_status": it["status"], "pass_rate": val(it["h"]),
             "open_defects": it["d"]} for it in items
        ],
    }
    return {"id": f"d-s{seed}-t315-{n:02d}", "sample_no": 315, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
