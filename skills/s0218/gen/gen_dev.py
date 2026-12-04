import argparse
import hashlib
import json
from datetime import date, timedelta


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def u(self):
        self.c += 1
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).hexdigest()
        return int(h[:12], 16)

    def i(self, a, b):
        return a + self.u() % (b - a + 1)

    def pick(self, lst):
        return lst[self.u() % len(lst)]

    def shuffle(self, lst):
        keyed = [(self.u(), k, x) for k, x in enumerate(lst)]
        keyed.sort()
        return [t[2] for t in keyed]


PREFIX = ["Quillon", "Brannock", "Tarvale", "Ostrel", "Meridew", "Calloway", "Fenwick", "Norgate", "Pellam", "Ashcombe", "Harbor", "Lindqvist"]
SUFFIX = ["Depot", "Logistics", "Labs", "Partners", "Co", "Works", "Supply Co", "Group"]
TOPIC = ["Warehouse Migration", "Billing Portal Rollout", "Clinic Fit-Out", "Data Platform Upgrade", "Dock Scheduling", "Fleet Telematics", "Store Refresh", "ERP Cutover", "Call Centre Move", "Pilot Line Install"]
MILE = ["Kickoff meeting held", "Vendor contract execution", "Permit issued", "Pilot go-live", "Design freeze", "Budget baseline set", "Site access granted", "Production cutover", "User acceptance testing start", "Final go-live", "Security review passed", "Data load rehearsal", "Steering committee review", "Hardware order placed", "Training start", "Warranty period begins"]
DELIV = ["Site survey report", "Network design package", "Training manual", "Test plan", "Floor plan drawings", "Risk register", "Migration runbook", "Communications plan", "Requirements specification", "Cutover checklist", "Vendor evaluation report", "Interface specification", "Data mapping sheet", "Release notes", "Operations handbook", "Change request log"]
OWNERS = ["PMO", "Finance", "IT Ops", "Vendor", "Facilities", "QA", "Site team", "Procurement"]
NOTES = ["vendor confirmed slot", "needs sponsor review", "tracked weekly", "linked to budget line", "depends on site team", "no change since last week", "resource shared with other project", ""]
PMS = ["Tamsin Verlo", "Idris Kuhn", "Marta Quennell", "Jorun Baptiste", "Selwyn Drake", "Priya Anand"]

KIND_CUES = {"milestone": ["Milestone", "Gate", "Checkpoint"], "deliverable": ["Deliverable", "Work product", "Document"]}
DONE_CUES = {"milestone": ["Complete", "Signed off", "Completed"], "deliverable": ["Delivered", "Accepted", "Completed", "Complete"]}


def build(r, st, report, end):
    la = (end - report).days
    if st == "done_on_time":
        if r.i(0, 99) < 15:
            due = report + timedelta(r.i(1, 10))
            fin = report - timedelta(r.i(0, 5))
        else:
            due = report - timedelta(r.i(0, 50))
            fin = due - timedelta(r.pick([0, 0, 1, 2, 3, 5]))
        return due, "complete", fin, 100
    if st == "done_late":
        d = r.i(2, 60)
        due = report - timedelta(d)
        fin = due + timedelta(r.i(1, min(d, 14)))
        return due, "complete", fin, 100
    if st == "overdue":
        due = report - timedelta(r.i(1, 35))
        fin = report + timedelta(r.i(0, 25))
        return due, "open", fin, r.i(5, 95)
    if st == "slipping":
        off = 0 if r.i(0, 4) == 0 else r.i(0, 50)
        due = report + timedelta(off)
        fin = due + timedelta(r.i(1, 20))
        return due, "open", fin, r.i(0, 95)
    if st == "at_risk":
        off = la if r.i(0, 3) == 0 else r.i(0, la)
        due = report + timedelta(off)
        fin = max(report, due - timedelta(r.i(0, 4)))
        return due, "open", fin, r.pick([49, r.i(0, 48), r.i(0, 48)])
    # on_track
    if r.i(0, 1) == 0:
        due = end + timedelta(r.i(1, 70))
        pct = r.i(0, 99)
    else:
        due = report + timedelta(r.i(0, la))
        pct = r.pick([50, r.i(50, 99)])
    fin = max(report, due - timedelta(r.i(0, 6)))
    return due, "open", fin, pct


def make_project(r):
    t = r.i(0, 2)
    if t == 0:
        return f"{r.pick(PREFIX)} {r.pick(SUFFIX)} {r.pick(TOPIC)}"
    if t == 1:
        return f"{r.pick(PREFIX)} {r.pick(TOPIC)}"
    return f"{r.pick(PREFIX)} {r.pick(SUFFIX)} {r.pick(TOPIC)}"


def gen_row(seed, n):
    r = R(seed, n)
    project = make_project(r)
    report = date(2024, 1, 1) + timedelta(r.i(0, 900))
    end = report + timedelta(r.pick([7, 10, 14, 14, 21, 28]))
    prof = ["red", "amber", "green", "red", "amber"][(n + seed) % 5]
    k = r.i(4, 9)
    allst = ["done_on_time", "done_late", "overdue", "slipping", "at_risk", "on_track", "on_track"]
    if prof == "red":
        sts = ["overdue"] + [r.pick(allst) for _ in range(k - 1)]
    elif prof == "amber":
        pool = [s for s in allst if s != "overdue"]
        sts = [r.pick(["slipping", "at_risk"])] + [r.pick(pool) for _ in range(k - 1)]
    else:
        pool = ["done_on_time", "done_late", "on_track", "on_track", "done_on_time"]
        sts = ["on_track"] + [r.pick(pool) for _ in range(k - 1)]
    sts = r.shuffle(sts)
    kinds = [r.pick(["milestone", "deliverable"]) for _ in sts]
    if len(set(kinds)) == 1:
        kinds[-1] = "deliverable" if kinds[0] == "milestone" else "milestone"
    mpool = r.shuffle(MILE)
    dpool = r.shuffle(DELIV)
    raw = []
    for st, kd in zip(sts, kinds):
        due, state, fin, pct = build(r, st, report, end)
        name = mpool.pop() if kd == "milestone" else dpool.pop()
        raw.append((due, kd, name, state, fin, pct))
    grouped = r.i(0, 3) == 0
    if grouped:
        raw.sort(key=lambda x: (0 if x[1] == "milestone" else 1, x[0]))
    else:
        raw.sort(key=lambda x: x[0])
    style = r.pick([("M", "D", "", 1), ("M", "D", "-", 2), ("MS", "DL", "-", 2), ("M", "D", "", 1)])
    cnt = {"milestone": 0, "deliverable": 0}
    ci = r.i(0, 2)
    items = []
    extra = []
    for due, kd, name, state, fin, pct in raw:
        cnt[kd] += 1
        pre = style[0] if kd == "milestone" else style[1]
        iid = f"{pre}{style[2]}{cnt[kd]:0{style[3]}d}"
        if state == "complete":
            cue = r.pick(DONE_CUES[kd])
        elif pct == 0:
            cue = r.pick(["Not started", "Open", "Pending"])
        else:
            cue = r.pick(["In progress", "Underway", "Open", "Pending", "Blocked", "In progress"])
        items.append({"item_id": iid, "name": name, "kind": kd, "due_date": due.isoformat(),
                      "state": state, "finish_date": fin.isoformat(), "percent_complete": pct})
        extra.append({"kcue": KIND_CUES[kd][ci], "scue": cue, "owner": r.pick(OWNERS), "note": r.pick(NOTES)})
    facts = {"project": project, "report_date": report.isoformat(), "lookahead_end": end.isoformat(), "items": items}
    layout = n % 3
    pm = r.pick(PMS)
    if layout == 0:
        text = lay_table(r, facts, extra, pm)
    elif layout == 1:
        text = lay_prose(r, facts, extra, pm)
    else:
        text = lay_packet(r, facts, extra, pm)
    return facts, text


def lay_table(r, f, ex, pm):
    labels = {
        "id": ["ID", "Ref", "Item #"],
        "name": ["Title", "Item", "Description"],
        "kind": ["Type", "Category"],
        "due": ["Due", "Baseline due", "Due date"],
        "state": ["Status", "State"],
        "fin": ["Actual / forecast finish", "Finish (act/fcst)", "Finish"],
        "pct": ["% done", "Pct complete", "Progress"],
        "owner": ["Owner", "Lead"],
        "note": ["Note", "Comment"],
    }
    keys = ["name", "kind", "due", "state", "fin", "pct", "owner"]
    if r.i(0, 1):
        keys.append("note")
    keys = r.shuffle(keys)
    if r.i(0, 9) < 6:
        keys = ["id"] + keys
    else:
        keys.insert(r.i(0, 2), "id")
    hdr = {k: r.pick(labels[k]) for k in keys}
    t = r.i(0, 2)
    if t == 0:
        title = f"{f['project']} - schedule tracker"
    elif t == 1:
        title = f"Schedule tracker for {f['project']}"
    else:
        title = f"Weekly PM report. Project: {f['project']}"
    la = r.pick(["Look-ahead ends", "Look-ahead through", "Look-ahead window closes"])
    rl = r.pick(["Status date", "As of", "Report date", "Reporting date"])
    lines = [title, f"{rl} {f['report_date']} | {la} {f['lookahead_end']} | PM: {pm}", ""]
    lines.append(" | ".join(hdr[k] for k in keys))
    for it, e in zip(f["items"], ex):
        cells = {
            "id": it["item_id"], "name": it["name"], "kind": e["kcue"], "due": it["due_date"],
            "state": e["scue"], "fin": it["finish_date"], "pct": f"{it['percent_complete']}%",
            "owner": e["owner"], "note": e["note"] or "-",
        }
        lines.append(" | ".join(cells[k] for k in keys))
    lines.append("")
    lines.append("Percent figures are PM estimates; the finish date is the actual date where the row is finished, otherwise the current forecast.")
    return "\n".join(lines)


def lay_prose(r, f, ex, pm):
    t = r.i(0, 2)
    if t == 0:
        intro = f"{f['project']} status review. The report date is {f['report_date']} and the look-ahead window runs to {f['lookahead_end']}. Rows in tracker order:"
    elif t == 1:
        intro = f"For the review on {f['report_date']} (look-ahead to {f['lookahead_end']}), here is where {f['project']} stands, as noted by {pm}."
    else:
        intro = f"Hi team, below is the {f['project']} tracker as of {f['report_date']}; the look-ahead ends {f['lookahead_end']}. {pm} asked for a read on each row."
    word = r.i(0, 1)
    sents = []
    for it, e in zip(f["items"], ex):
        done = it["state"] == "complete"
        fl = r.pick(["actual finish", "finished on"]) if done else r.pick(["forecast finish", "fcst finish"])
        p = it["percent_complete"]
        pct = f"{p} percent" if word else f"{p}%"
        tt = r.i(0, 2)
        if tt == 0:
            s = f"{e['kcue']} {it['item_id']}, {it['name']}, is due {it['due_date']}; it is {e['scue']} at {pct} and the {fl} is {it['finish_date']}."
        elif tt == 1:
            s = f"{it['item_id']} - {it['name']} ({e['kcue']}): baseline due {it['due_date']}, status {e['scue']}, {pct} done, {fl} {it['finish_date']}."
        else:
            s = f"The {e['kcue']} {it['name']} ({it['item_id']}) was baselined for {it['due_date']}. Status: {e['scue']}; progress {pct}; {fl} {it['finish_date']}."
        if e["note"]:
            s += f" Note: {e['note']}."
        sents.append(s)
    sep = "\n" if r.i(0, 1) else " "
    return intro + "\n" + sep.join(sents)


def lay_packet(r, f, ex, pm):
    if r.i(0, 1):
        memo = f"--- Memo ---\nTo: steering group\nFrom: {pm}\nRe: {f['project']} status as of {f['report_date']}; look-ahead window to {f['lookahead_end']}."
    else:
        memo = f"--- Memo ---\n{f['project']}: status memo from {pm}. Report date {f['report_date']}, look-ahead through {f['lookahead_end']}. Details follow in the two attachments."
    base = ["--- Baseline register ---", "Ref | Item | Type | Baseline due | Owner"]
    prog = ["--- Progress update ---", "Ref | Status | % done | Finish (actual if finished, else forecast) | Note"]
    for it, e in zip(f["items"], ex):
        base.append(f"{it['item_id']} | {it['name']} | {e['kcue']} | {it['due_date']} | {e['owner']}")
        prog.append(f"{it['item_id']} | {e['scue']} | {it['percent_complete']}% | {it['finish_date']} | {e['note'] or '-'}")
    docs = ["\n".join(base), "\n".join(prog)]
    if r.i(0, 1):
        docs.reverse()
    return memo + "\n\n" + "\n\n".join(docs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    out = []
    for n in range(a.per_task):
        facts, text = gen_row(a.seed, n)
        key = " ".join(text.lower().split())
        bump = 0
        while key in seen:
            bump += 1
            facts, text = gen_row(a.seed * 1000 + bump, n)
            key = " ".join(text.lower().split())
        seen.add(key)
        out.append({"id": f"d-s{a.seed}-t218-{n:02d}", "sample_no": 218, "input": text, "facts": facts})
    for row in out:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
