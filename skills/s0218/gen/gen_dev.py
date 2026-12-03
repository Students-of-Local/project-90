import argparse
import hashlib
import json
import datetime

SAMPLE_NO = 218

PREFIX = ["Harbor Supply Co", "Northgate Clinic", "Willow Creek", "Bluebird Logistics", "Summit Ridge",
          "Cedar Point Utilities", "Maple Hollow School", "Orchid Retail", "Granite Bay Bank",
          "Lakeshore Transit", "Pinewood Foods", "Redwood Analytics", "Falcon Air Services",
          "Copperfield Mills", "Tidewater Insurance", "Aspen Dental Group"]
SUFFIX = ["Migration", "Portal Rebuild", "ERP Rollout", "Warehouse Upgrade", "Data Platform",
          "Office Relocation", "Billing Overhaul", "Mobile App Launch", "Network Refresh",
          "Compliance Program"]
PAIRS = [("Requirements signoff", "Requirements document"),
         ("Vendor integration", "Integration report"),
         ("Design review", "Design specification"),
         ("Data migration dry run", "Migration test log"),
         ("User acceptance testing", "UAT summary"),
         ("Security assessment", "Penetration test report"),
         ("Training rollout", "Training materials"),
         ("Go-live readiness check", "Cutover checklist"),
         ("Pilot launch", "Pilot feedback report"),
         ("Budget approval", "Approved budget memo"),
         ("Site survey", "Survey findings"),
         ("Procurement of hardware", "Purchase order package"),
         ("Infrastructure build", "Environment build sheet"),
         ("Contract award", "Signed contract"),
         ("Post-launch review", "Lessons learned report")]
OWNERS = ["A. Rivera", "M. Chen", "T. Okafor", "S. Lindqvist", "P. Novak", "J. Haddad"]
CUES = {
    "complete": ["complete", "completed", "delivered", "accepted"],
    "in_progress": ["in progress", "underway", "ongoing"],
    "not_started": ["not started", "pending", "queued"],
}


class R:
    def __init__(self, seed, n):
        self.state = hashlib.sha256(f"{seed}-{n}".encode()).digest()

    def d(self, m):
        self.state = hashlib.sha256(self.state).digest()
        return int.from_bytes(self.state[:8], "big") % m

    def pick(self, lst):
        return lst[self.d(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.d(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def money(v, r):
    s = f"{v:,}" if r.d(2) else str(v)
    return ("$" + s) if r.d(2) else s


def gen_facts(r, n):
    name = r.pick(PREFIX) + " " + r.pick(SUFFIX)
    k = 2 + r.d(5)
    idx = r.shuffle(list(range(len(PAIRS))))[:k]
    base = datetime.date(2025, 1, 1) + datetime.timedelta(days=r.d(500))
    planned = []
    cur = base
    for _ in range(k):
        planned.append(cur)
        cur = cur + datetime.timedelta(days=10 + r.d(25))
    pivot = planned[r.d(k)]
    off = 0 if n % 4 == 0 else (r.d(8) - 3)
    asof = pivot + datetime.timedelta(days=off)
    ms = []
    for i in range(k):
        p = planned[i]
        actual = None
        roll = r.d(10)
        if p < asof:
            if roll < 5:
                actual = p - datetime.timedelta(days=r.d(3))
            elif roll < 8:
                actual = min(p + datetime.timedelta(days=1 + r.d(14)), asof)
        elif p == asof:
            if roll < 4:
                actual = p
        else:
            if roll == 0:
                actual = asof - datetime.timedelta(days=r.d(3))
        if actual is not None:
            status = "complete" if r.d(10) < 9 else "in_progress"
        else:
            status = "in_progress" if r.d(10) < 6 else "not_started"
        m, dl = PAIRS[idx[i]]
        ms.append({
            "milestone_name": m,
            "planned_date": p.isoformat(),
            "actual_date": actual.isoformat() if actual else "none",
            "deliverable_name": dl,
            "deliverable_status": status,
        })
    return name, asof.isoformat(), ms


def note_line(r):
    b = money(50000 + r.d(900000), r)
    opts = ["Budget envelope for this phase is " + b + ".",
            "Steering committee meets monthly; open risks are tracked in the RAID log (" + str(1 + r.d(20)) + " items).",
            "Change request CR-" + str(100 + r.d(900)) + " was logged against the vendor contract.",
            "Sponsor asked for a short written update before the next review."]
    return r.pick(opts)


def layout_table(r, name, asof, ms):
    heads = {
        "wbs": ["WBS", "Ref"],
        "ms": ["Milestone", "Milestone name", "MS"],
        "planned": ["Planned", "Plan finish", "Baseline"],
        "actual": ["Actual", "Actual finish", "Act. date"],
        "dlv": ["Deliverable", "Dlv", "Output"],
        "status": ["Status", "Dlv status", "State"],
        "owner": ["Owner", "PM lead"],
        "effort": ["Effort hrs", "Hrs logged"],
    }
    cols = ["ms", "planned", "actual", "dlv", "status"]
    for opt in ("wbs", "owner", "effort"):
        if r.d(3) > 0:
            cols.append(opt)
    cols = r.shuffle(cols)
    hdr = {c: r.pick(heads[c]) for c in cols}
    lines = [" | ".join(hdr[c] for c in cols)]
    for i, m in enumerate(ms):
        e = 40 + r.d(1900)
        es = f"{e:,}" if r.d(2) else str(e)
        cell = {
            "wbs": f"{1 + i // 3}.{1 + i % 3}",
            "ms": m["milestone_name"],
            "planned": m["planned_date"],
            "actual": m["actual_date"],
            "dlv": m["deliverable_name"],
            "status": r.pick(CUES[m["deliverable_status"]]),
            "owner": r.pick(OWNERS),
            "effort": es,
        }
        lines.append(" | ".join(cell[c] for c in cols))
    ref = 1000 + r.d(9000)
    if r.d(2):
        intro = f"{name} - milestone tracker extract (ref {ref})\nReporting date: {asof}\n\n"
    else:
        intro = f"PM office status extract {ref}. Project: {name}. As-of date {asof}.\n\n"
    return intro + "\n".join(lines) + "\n\n" + note_line(r)


def layout_prose(r, name, asof, ms):
    if r.d(2):
        intro = f"{name} is the project covered by this note, with reporting as of {asof}."
    else:
        intro = f"This note covers {name}, reporting as of {asof}. Owner of record is {r.pick(OWNERS)}."
    parts = [intro]
    for i, m in enumerate(ms):
        st = r.pick(CUES[m["deliverable_status"]])
        w = f"{1 + i // 3}.{1 + i % 3}"
        if m["actual_date"] != "none":
            if r.d(2):
                s = (f"{m['milestone_name']} (WBS {w}) was planned for {m['planned_date']} and finished on "
                     f"{m['actual_date']}; its deliverable, {m['deliverable_name']}, is {st}.")
            else:
                s = (f"For item {w}, the milestone {m['milestone_name']} had a plan date of {m['planned_date']} "
                     f"and an actual finish of {m['actual_date']}. The output {m['deliverable_name']} is {st}.")
        else:
            if r.d(2):
                s = (f"{m['milestone_name']} (WBS {w}) is planned for {m['planned_date']} with actual date none "
                     f"so far; its deliverable, {m['deliverable_name']}, is {st}.")
            else:
                s = (f"Item {w}: {m['milestone_name']} carries a plan date of {m['planned_date']} and an "
                     f"actual finish of none. The output {m['deliverable_name']} is {st}.")
        parts.append(s)
    parts.append(note_line(r))
    return " ".join(parts)


def layout_packet(r, name, asof, ms):
    L = r.d(2)
    lab = {
        "ms": ["Milestone", "Task"][L],
        "p": ["Planned", "Baseline date"][L],
        "a": ["Actual", "Actual finish"][L],
        "d": ["Deliverable", "Output"][L],
        "s": ["Status", "Deliverable status"][L],
    }
    k = len(ms)
    docs = []
    if r.d(2):
        head = f"{name}\nProject status packet, reporting date {asof}\nPM: {r.pick(OWNERS)}"
    else:
        head = f"--- Doc 1 of {k + 2}: cover sheet ---\nProject: {name}\nReporting date: {asof}\nPM: {r.pick(OWNERS)}"
    docs.append(head)
    for i, m in enumerate(ms):
        st = r.pick(CUES[m["deliverable_status"]])
        lines = [f"--- Doc {i + 2} of {k + 2}: milestone record ---",
                 f"{lab['ms']}: {m['milestone_name']}",
                 f"{lab['p']}: {m['planned_date']}",
                 f"{lab['a']}: {m['actual_date']}",
                 f"{lab['d']}: {m['deliverable_name']}",
                 f"{lab['s']}: {st}",
                 f"Owner: {r.pick(OWNERS)}, effort logged {40 + r.d(900)} hrs"]
        docs.append("\n".join(lines))
    docs.append(f"--- Doc {k + 2} of {k + 2}: cover email ---\n" + note_line(r))
    return "\n\n".join(docs)


def make_row(seed, n):
    r = R(seed, n)
    name, asof, ms = gen_facts(r, n)
    layout = (n + seed) % 3
    if layout == 0:
        text = layout_table(r, name, asof, ms)
    elif layout == 1:
        text = layout_prose(r, name, asof, ms)
    else:
        text = layout_packet(r, name, asof, ms)
    return {
        "id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {"project_name": name, "as_of_date": asof, "milestones": ms},
    }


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
