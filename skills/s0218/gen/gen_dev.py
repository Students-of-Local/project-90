import argparse
import hashlib
import json
import datetime

SAMPLE_NO = 218

ORGS = ["Harbor Supply Co", "Northgate Clinic", "Willow Creek Library", "Alder Freight",
        "Summit Ridge Bank", "Copperfield Schools", "Bluebird Logistics", "Marlow Dental Group",
        "Quarry Hill Energy", "Fenwick Insurance", "Lakeshore Transit", "Orchard Valley Foods",
        "Tamarack Credit Union", "Redstone Municipal", "Pinecrest Hospital", "Ashford Textiles"]
PROJS = ["Portal Upgrade", "Intake System", "Billing Migration", "Warehouse Rollout", "Data Platform",
         "Mobile App Launch", "Records Digitization", "Network Refresh", "CRM Replacement",
         "Scheduling Tool", "Payments Integration", "Compliance Dashboard"]
SUFFIX = ["", "", "", " Phase 2", " Pilot", " Wave 3"]

MILESTONES = ["Kickoff complete", "Vendor contract signed", "Design review", "Security audit passed",
              "Go-live readiness", "Budget approval", "Stakeholder sign-off", "Pilot launch",
              "Data migration cutover", "Phase gate review", "Contract award", "Environment ready",
              "User acceptance testing complete", "Steering committee approval", "Site survey finished",
              "Hardware delivered", "Training complete", "Production release", "Project closeout",
              "Beta launch", "Funding secured"]
DELIVERABLES = ["Requirements Document", "Test Plan", "User Training Guide", "Operations Runbook",
                "Beta Release Notes", "Architecture Diagram", "Data Mapping Spreadsheet",
                "Communication Plan", "Risk Register", "Interface Specification", "Training Materials",
                "Cutover Checklist", "Vendor Scorecard", "Project Charter", "Change Management Plan",
                "Status Dashboard", "Migration Plan", "Support Handbook", "Acceptance Report",
                "Lessons Learned Report", "Draft budget workbook", "Wireframes", "Pilot summary report"]

FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Elena", "Kofi", "Mei", "Jonas", "Aisha", "Rowan", "Lucia", "Owen"]
LAST = ["Whitfield", "Okafor", "Brandt", "Castillo", "Nakamura", "Lindqvist", "Rahman", "Doyle", "Petrov", "Mbeki", "Hale", "Ferreira"]
NOTES = ["Vendor confirmed", "Awaiting sign-off", "Scope change logged", "Resources tight", "Sponsor briefed",
         "Dependency on IT", "Reviewed weekly", "-", "-", "Escalated to PMO"]
NOISE = ["The sponsor asked for a revised view before the next steering meeting.",
         "Staffing for the coming weeks is unchanged from the last review.",
         "The vendor has confirmed its availability for the remaining work.",
         "Open questions were routed to the PMO for follow up.",
         "Change requests are logged separately and are not shown here."]

DUE_L = ["Due", "Due date", "Target date", "Planned finish"]
FIN_L = ["Finished", "Actual finish", "Finish date", "Fin. date"]
PCT_L = ["% Complete", "Progress", "Pct complete", "Percent done"]
ITEM_L = ["Item", "Name", "Description", "Task"]
TYPE_L = ["Type", "Kind", "Category"]
OWN_L = ["Owner", "Lead", "Assigned to"]
REP_L = ["Report date", "Status date", "As of", "Reporting date"]

FUT_D = [0, 0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 13, 14, 15, 16, 21, 30, 45, 60, 75]
PCTS = [0, 5, 10, 20, 25, 30, 40, 45, 49, 50, 51, 55, 60, 70, 75, 80, 90, 95]


class R:
    def __init__(self, seed, n):
        self.s = seed
        self.n = n
        self.c = 0

    def i(self, m):
        h = hashlib.sha256(f"{self.s}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(h[:8], "big") % m

    def pick(self, l):
        return l[self.i(len(l))]

    def shuffle(self, l):
        l = list(l)
        for k in range(len(l) - 1, 0, -1):
            j = self.i(k + 1)
            l[k], l[j] = l[j], l[k]
        return l

    def take(self, pool):
        v = self.pick(pool)
        pool.remove(v)
        return v


def iso(d):
    return d.isoformat()


def person(r):
    return r.pick(FIRST) + " " + r.pick(LAST)


def money(r):
    amt = 15000 + r.i(400) * 500
    return "${:,}".format(amt) if r.i(2) else "$" + str(amt)


def gen_items(r, report):
    k = 4 + r.i(9)
    prof = r.i(3)
    pools = {
        0: ["ontime"] * 4 + ["late"] + ["fut"] * 4 + ["over"],
        1: ["ontime"] * 3 + ["late"] * 2 + ["over"] * 2 + ["fut"] * 4,
        2: ["ontime"] * 2 + ["late"] * 2 + ["over"] * 4 + ["fut"] * 3,
    }[prof]
    types = [r.pick(["milestone", "deliverable"]) for _ in range(k)]
    if "milestone" not in types:
        types[0] = "milestone"
    if "deliverable" not in types:
        types[-1] = "deliverable"
    mp = list(MILESTONES)
    dp = list(DELIVERABLES)
    items = []
    for t in types:
        name = r.take(mp) if t == "milestone" else r.take(dp)
        sc = r.pick(pools)
        if sc == "ontime":
            fin = report - datetime.timedelta(days=r.pick([0, 1, 2, 4, 7, 12, 20, 30, 45]))
            due = fin + datetime.timedelta(days=r.pick([0, 0, 1, 3, 6, 10]))
            pct = 100
            fin_s = iso(fin)
        elif sc == "late":
            fin = report - datetime.timedelta(days=r.pick([0, 1, 2, 4, 7, 12, 20, 30, 45]))
            due = fin - datetime.timedelta(days=r.pick([1, 1, 2, 3, 5, 7, 10, 14, 21]))
            pct = 100
            fin_s = iso(fin)
        elif sc == "over":
            due = report - datetime.timedelta(days=r.pick([1, 2, 3, 5, 7, 8, 10, 14, 20, 30, 45]))
            pct = r.pick(PCTS)
            fin_s = "none"
        else:
            due = report + datetime.timedelta(days=r.pick(FUT_D))
            pct = r.pick(PCTS)
            fin_s = "none"
        items.append({"item_type": t, "name": name, "due_date": iso(due),
                      "finished_date": fin_s, "percent_complete": pct})
    return items


def layout_table(r, name, report, items, owners):
    rl = r.pick(REP_L)
    dl, fl, pl, il, tl, ol = (r.pick(DUE_L), r.pick(FIN_L), r.pick(PCT_L), r.pick(ITEM_L),
                              r.pick(TYPE_L), r.pick(OWN_L))
    pm = person(r)
    style = r.i(3)
    if style == 0:
        title = f"{name} - Milestone and Deliverable Tracker"
    elif style == 1:
        title = f"Project: {name}"
    else:
        title = f"Weekly status tracker for {name}, prepared by {pm}"
    cols = ["Type", "Item", "Due", "Finished", "Pct"]
    if r.i(4):
        cols.append("ID")
    if r.i(4):
        cols.append("Owner")
    if r.i(3) == 0:
        cols.append("Notes")
    cols = r.shuffle(cols)
    heads = {"Type": tl, "Item": il, "Due": dl, "Finished": fl, "Pct": pl, "ID": "ID",
             "Owner": ol, "Notes": "Notes"}
    cap = r.i(2) == 0
    lead = r.i(2) == 0
    abbr_rows = []
    for idx, (it, ow) in enumerate(zip(items, owners), 1):
        tw = it["item_type"].capitalize() if cap else it["item_type"]
        cell = {"Type": tw, "Item": it["name"], "Due": it["due_date"], "Finished": it["finished_date"],
                "Pct": f"{it['percent_complete']}%",
                "ID": f"{'M' if it['item_type'] == 'milestone' else 'D'}-{idx:02d}",
                "Owner": ow, "Notes": r.pick(NOTES)}
        abbr_rows.append([cell[c] for c in cols])
    hdr = [heads[c] for c in cols]

    def row(cells):
        s = " | ".join(cells)
        return "| " + s + " |" if lead else s

    lines = [title]
    if r.i(2):
        lines.append(f"{rl}: {report}")
    else:
        lines.append(f"{rl} {report}    PM: {pm}")
    lines.append("")
    lines.append(row(hdr))
    if lead:
        lines.append("|" + "|".join(["---"] * len(cols)) + "|")
    else:
        lines.append("-" * 40)
    for cells in abbr_rows:
        lines.append(row(cells))
    lines.append("")
    lines.append(f"Budget approved {money(r)}; spent to date {money(r)}.")
    lines.append(r.pick(NOISE))
    return "\n".join(lines)


def pct_str(r, p):
    return f"{p}%" if r.i(2) else f"{p} percent"


def layout_prose(r, name, report, items, owners):
    pm = person(r)
    rep = r.pick([f"This note reflects the tracker as of {report}.",
                  f"The report date is {report}.",
                  f"Status date: {report}.",
                  f"Everything below is reported as of {report}."])
    s = r.i(3)
    if s == 0:
        intro = f"{name} status note. {rep} Prepared by {pm}."
    elif s == 1:
        intro = f"Prepared by {pm} for the steering group on the {name} effort. {rep}"
    else:
        intro = f"Below is the weekly rundown for {name}. {rep}"
    sents = []
    for it, ow in zip(items, owners):
        t = it["item_type"]
        nm = it["name"]
        due = it["due_date"]
        p = pct_str(r, it["percent_complete"])
        if it["finished_date"] != "none":
            fin = r.pick([f"It was finished on {it['finished_date']}.", f"Finished {it['finished_date']}.",
                          f"The team completed it on {it['finished_date']}."])
        else:
            fin = r.pick(["It is not finished yet (finished none).", "Finished: none.",
                          "Its finish date is none so far."])
        k = r.i(3)
        if k == 0:
            sents.append(f"{nm} is a {t} owned by {ow} and is due {due}. {fin} It stands at {p} complete.")
        elif k == 1:
            sents.append(f"For the {t} \"{nm}\" ({ow}), the due date is {due}. {fin} Progress is {p}.")
        else:
            sents.append(f"{ow} owns the {t} {nm}. Target date {due}. {fin} Progress reads {p} complete.")
    paras = [intro]
    i = 0
    while i < len(sents):
        step = 2 + r.i(2)
        paras.append(" ".join(sents[i:i + step]))
        i += step
    paras.append(f"Budget approved {money(r)} with {money(r)} spent so far. {r.pick(NOISE)}")
    return "\n\n".join(paras)


def layout_packet(r, name, report, items, owners):
    # items already grouped by type in document order
    rl = r.pick(REP_L)
    dl = r.pick(["due", "target date", "planned finish", "due date"])
    fl = r.pick(["finished", "actual finish", "finish date"])
    pm = person(r)
    sub = r.i(2)
    out = ["--- Cover note ---", f"From: {pm}"]
    if sub:
        out.append(f"Subject: {name} weekly status")
    else:
        out.append(f"Subject: weekly status for the {name} program")
    out.append(f"{rl}: {report}")
    out.append(r.pick(NOISE))
    out.append("")
    groups = []
    for t, title in (("milestone", "Milestone log"), ("deliverable", "Deliverable register")):
        g = [(i, it) for i, it in enumerate(items) if it["item_type"] == t]
        if g:
            groups.append((title, g))
    # document order is items order; groups appear in the order of first appearance
    groups.sort(key=lambda x: x[1][0][0])
    for title, g in groups:
        out.append(f"--- {title} ---")
        for i, it in g:
            tw = it["item_type"].capitalize()
            ident = f"{'M' if it['item_type'] == 'milestone' else 'D'}-{i + 1:02d}"
            due_f = f"{dl} {it['due_date']}"
            fin_f = f"{fl} {it['finished_date']}"
            p = it["percent_complete"]
            pct_f = r.pick([f"{p}% complete", f"progress {p}%", f"{p} percent done", f"{p}% done"])
            fields = r.shuffle([due_f, fin_f, pct_f])
            out.append(f"{tw} {ident} | {it['name']} | " + " | ".join(fields) + f" | owner {owners[i]}")
        out.append("")
    out.append("--- Finance note ---")
    out.append(f"Budget approved {money(r)}; spent to date {money(r)}.")
    return "\n".join(out)


def make_row(seed, n):
    r = R(seed, n)
    name = r.pick(ORGS) + " " + r.pick(PROJS) + r.pick(SUFFIX)
    report = datetime.date(2026, 4, 1) + datetime.timedelta(days=r.i(516))
    items = gen_items(r, report)
    layout = (n + seed) % 3
    if r.i(2):
        items.sort(key=lambda x: x["due_date"])
    else:
        items = r.shuffle(items)
    if layout == 2:
        first = r.pick(["milestone", "deliverable"])
        items.sort(key=lambda x: 0 if x["item_type"] == first else 1)
    owners = [person(r) for _ in items]
    rs = iso(report)
    if layout == 0:
        text = layout_table(r, name, rs, items, owners)
    elif layout == 1:
        text = layout_prose(r, name, rs, items, owners)
    else:
        text = layout_packet(r, name, rs, items, owners)
    facts = {"project_name": name, "report_date": rs, "items": items}
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO,
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = make_row(a.seed, n)
        key = " ".join(row["input"].lower().split())
        bump = 0
        while key in seen:
            bump += 1
            row = make_row(a.seed, n + 1000 * bump)
            row["id"] = f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}"
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
