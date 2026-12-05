import argparse
import datetime
import hashlib
import json

SKILLS = ["data_entry", "records", "customer_desk", "billing"]
CUES = {
    "data_entry": ["data entry", "keying"],
    "records": ["records", "filing"],
    "customer_desk": ["front desk", "customer calls"],
    "billing": ["billing", "invoicing"],
}
DAYS = ["mon", "tue", "wed", "thu", "fri"]
DAY_CUE = {"none": "no day off", "mon": "off Mon", "tue": "off Tue", "wed": "off Wed", "thu": "off Thu", "fri": "off Fri"}
WDN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]

FIRST = ["Marisol", "Dev", "Lina", "Tomas", "Priya", "Greta", "Omar", "Nadia", "Felix", "Ingrid", "Kofi", "Hana",
         "Rafael", "Sunita", "Bruno", "Maeve", "Anselm", "Yuki", "Calla", "Jonas", "Leila", "Teodor", "Wren",
         "Ibrahim", "Odette", "Pavel", "Noor", "Selma", "Gideon", "Thea", "Rohan", "Alma", "Dario", "Imani"]
LAST = ["Vega", "Okafor", "Brandt", "Reyes", "Nair", "Lindqvist", "Haddad", "Kowalski", "Moreau", "Tanaka",
        "Bianchi", "Osei", "Petrov", "Fitzgerald", "Sandoval", "Hakimi", "Larsen", "Mbeki", "Castellano", "Ng",
        "Whitlock", "Ferreira", "Dubois", "Aydin", "Novak", "Ibarra", "Quist", "Rahman", "Soto", "Varga"]
TEAM_A = ["Claims Intake", "Harbor Supply Co Back", "Northgate Permits", "Cedar Valley Admissions", "Riverside Benefits",
          "Lakeview Orders", "Summit Registrar", "Eastfield Accounts", "Maple Court Dispatch", "Pinecrest Member",
          "Granite Falls Licensing", "Westbrook Policy", "Alder Street Procurement", "Kestrel Logistics"]
TEAM_B = ["Desk", "Office", "Team", "Back Office", "Service Unit", "Processing Group", "Admin Pool"]
TASKS = {
    "data_entry": ["Vendor form keying", "Survey card batch {n}", "Intake form uploads", "Address change entries",
                   "Timesheet batch {n}", "Warranty card entry", "Applicant data load", "Mail-in coupon batch {n}"],
    "records": ["Archive box {n} re-file", "Case file purge list", "Intake log cleanup", "Audit folder labels",
                "Retention schedule check", "Cabinet {n} index update", "Closed-file transfer", "Personnel folder sweep"],
    "customer_desk": ["Walk-in queue coverage", "Callback list round {n}", "Complaint line shift",
                      "Appointment confirmations", "Lobby greeter rota", "Voicemail clearing",
                      "Service inquiry inbox", "Permit counter cover"],
    "billing": ["Overdue account letters", "Refund batch reconciliation", "Quarterly statement run",
                "Credit memo review", "Vendor payment matching", "Late fee adjustments",
                "Deposit slip coding", "Subscription renewals batch {n}"],
}
REASONS = ["public holiday", "staff training day", "building closure for maintenance", "all-hands offsite",
           "floor repainting", "power shutdown", "annual fire-safety drill and closure", "floor carpet replacement"]
DEPTS = ["Finance", "HR", "Legal", "Operations", "Sales", "Compliance", "Facilities", "Procurement"]
REQUESTS = [
    "Please prepare the work schedule for the week: give each task to someone with the right skill, and set start dates, internal deadlines and finish dates. I want it issued before the week starts, and tell me who is overloaded.",
    "Can you draw up and issue the duty assignments for the week? Each item needs an owner, a start date, an internal deadline ahead of the due date, and a finish date. Flag anyone who cannot fit their work in the week.",
    "I need this week's schedule out on the Friday before. Assign the queue to the team, work out when each piece starts and finishes, and show which items will miss their due dates.",
    "Build the schedule and duty assignments from the above. Keep each task with a person who has the skill, and let me know how loaded each person is.",
]


class R:
    def __init__(self, seed, i, attempt):
        self.p = f"{seed}-{i}-{attempt}"
        self.k = 0

    def n(self, m):
        h = hashlib.sha256(f"{self.p}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(h[:8], "big") % m

    def pick(self, lst):
        return lst[self.n(len(lst))]

    def shuffle(self, lst):
        a = list(lst)
        for i in range(len(a) - 1, 0, -1):
            j = self.n(i + 1)
            a[i], a[j] = a[j], a[i]
        return a


def iso(d):
    return d.isoformat()


def build_facts(r):
    base = datetime.date(2026, 1, 5)
    ws = base + datetime.timedelta(days=7 * r.n(90))
    closed = ws + datetime.timedelta(days=r.n(5))
    ns = 3 + r.n(4)
    names = []
    while len(names) < ns:
        nm = r.pick(FIRST) + " " + r.pick(LAST)
        if nm not in names:
            names.append(nm)
    staff = []
    for nm in names:
        hpd = r.pick([8, 8, 7, 6, 6, 5, 4, 4, 3, 2])
        off = "none" if r.n(10) < 4 else r.pick(DAYS)
        staff.append({"name": nm, "skill": r.pick(SKILLS), "hours_per_day": hpd, "day_off": off})
    present = sorted(set(s["skill"] for s in staff), key=SKILLS.index)
    nt = 4 + r.n(5)
    mode = r.n(3)
    num, den = [(1, 2), (1, 1), (3, 2)][mode]
    tasks = []
    used = set()
    guard = 0
    while len(tasks) < nt and guard < 200:
        guard += 1
        sk = present[len(tasks) % len(present)] if len(tasks) < len(present) else r.pick(present)
        name = r.pick(TASKS[sk]).replace("{n}", str(10 + r.n(90)))
        if name in used:
            continue
        used.add(name)
        if r.n(10) == 0:
            hrs = 20 + r.n(11)
        else:
            hrs = max(1, min(30, (2 + r.n(15)) * num // den))
        if mode == 2:
            off_ = r.pick([0, 1, 2, 3, 4, 4, 7, 8])
        elif mode == 0:
            off_ = r.pick([3, 4, 7, 8, 9, 10, 11])
        else:
            off_ = r.pick([0, 1, 2, 3, 4, 7, 8, 9, 10, 11])
        due = ws + datetime.timedelta(days=off_ + (2 * (off_ // 5)))
        tasks.append({"task_name": name, "skill": sk, "hours": hrs, "due_date": iso(due)})
    return {"team_name": r.pick(TEAM_A) + " " + r.pick(TEAM_B), "week_start": iso(ws), "closed_date": iso(closed),
            "staff": staff, "tasks": tasks}


def fix_due(facts):
    # due offsets 5,6 were mapped by +2*(off//5): 7->9? recompute to guarantee Mon-Fri
    ws = datetime.date.fromisoformat(facts["week_start"])
    for t in facts["tasks"]:
        d = datetime.date.fromisoformat(t["due_date"])
        if d.weekday() > 4:
            d = d + datetime.timedelta(days=7 - d.weekday())
        t["due_date"] = iso(d)
    return facts


def wd_of(s):
    return WDN[datetime.date.fromisoformat(s).weekday()]


def render_table(r, headers, rows):
    style = r.n(3)
    if style == 0:
        out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
        out += ["| " + " | ".join(x) + " |" for x in rows]
    elif style == 1:
        out = ["\t".join(headers)] + ["\t".join(x) for x in rows]
    else:
        w = [max(len(headers[c]), max(len(x[c]) for x in rows)) for c in range(len(headers))]
        out = ["  ".join(headers[c].ljust(w[c]) for c in range(len(headers))).rstrip()]
        out += ["  ".join(x[c].ljust(w[c]) for c in range(len(headers))).rstrip() for x in rows]
    return "\n".join(out)


def layout_table(r, f):
    team, ws, cd = f["team_name"], f["week_start"], f["closed_date"]
    h = r.n(3)
    if h == 0:
        head = f"{team}\nWEEKLY WORK PACKET - week commencing Monday {ws}"
    elif h == 1:
        head = f"WORK PACKET | Desk: {team} | Week of Monday {ws}"
    else:
        head = f"Weekly packet for scheduling\nUnit: {team}\nSchedule week starts Monday {ws}"
    closure = r.pick([
        f"Office closure: {cd} ({wd_of(cd)}) - {r.pick(REASONS)}. Nobody works that day.",
        f"NOTE: the whole office is shut on {wd_of(cd)} {cd} ({r.pick(REASONS)}).",
        f"Closed day this week: {cd}. Reason: {r.pick(REASONS)}. No one is scheduled on it.",
    ])
    hdr = {
        "name": r.pick(["Name", "Staff member", "Employee"]),
        "skill": r.pick(["Skill", "Covers", "Skill area"]),
        "hpd": r.pick(["Hrs/day", "Daily hrs", "Hours per day", "Shift h"]),
        "off": r.pick(["Day off", "Regular day off", "Off day"]),
    }
    order = r.shuffle(["name", "skill", "hpd", "off"])
    if order[0] != "name" and r.n(2) == 0:
        order.remove("name")
        order.insert(0, "name")
    cols = list(order)
    heads = [hdr[c] for c in cols]
    use_no = r.n(2) == 0
    use_id = r.n(2) == 0
    rows = []
    for i, s in enumerate(f["staff"]):
        cell = {"name": s["name"], "skill": r.pick(CUES[s["skill"]]), "hpd": str(s["hours_per_day"]),
                "off": DAY_CUE[s["day_off"]]}
        row = [cell[c] for c in cols]
        if use_id:
            row.append("E" + str(1000 + r.n(9000)))
        if use_no:
            row.insert(0, str(i + 1))
        rows.append(row)
    if use_id:
        heads.append("Emp ID")
    if use_no:
        heads.insert(0, "No.")
    roster = render_table(r, heads, rows)
    qh = {
        "task": r.pick(["Task", "Work item", "Request"]),
        "skill": r.pick(["Skill", "Skill needed", "Type of work"]),
        "hours": r.pick(["Est hrs", "Hours", "Effort (hrs)", "Time needed (h)"]),
        "due": r.pick(["Due", "Needed by", "Due date", "Deadline"]),
    }
    qorder = r.shuffle(["task", "skill", "hours", "due"])
    qheads = [qh[c] for c in qorder]
    use_ref = r.n(2) == 0
    use_from = r.n(2) == 0
    qrows = []
    for i, t in enumerate(f["tasks"]):
        cell = {"task": t["task_name"], "skill": r.pick(CUES[t["skill"]]), "hours": str(t["hours"]),
                "due": t["due_date"]}
        row = [cell[c] for c in qorder]
        if use_ref:
            row.insert(0, "R-" + str(100 + r.n(900)))
        if use_from:
            row.append(r.pick(DEPTS))
        qrows.append(row)
    if use_ref:
        qheads.insert(0, "Ref")
    if use_from:
        qheads.append("From")
    queue = render_table(r, qheads, qrows)
    return (head + "\n\n" + closure + "\n\nSTAFF ROSTER\n" + roster + "\n\nWORK QUEUE\n" + queue +
            "\n\n" + r.pick(REQUESTS))


def layout_prose(r, f):
    team, ws, cd = f["team_name"], f["week_start"], f["closed_date"]
    st = r.n(2)
    if r.n(2) == 0:
        intro = f"{team} - scheduling request. The schedule week starts on Monday {ws}. "
    else:
        intro = f"Hi, this is the weekly scheduling request for the {team}. The schedule week starts on Monday {ws}. "
    intro += r.pick([
        f"The whole office is closed on {wd_of(cd)} {cd} because of a {r.pick(REASONS)}. ",
        f"We are closed on {cd} ({r.pick(REASONS)}), so nobody works that {wd_of(cd)}. ",
    ])
    parts = []
    for s in f["staff"]:
        sk = r.pick(CUES[s["skill"]])
        hp = r.pick(["hours a day", "hrs/day", "hours per working day"])
        if st == 0:
            parts.append(f"{s['name']} ({sk}; {s['hours_per_day']} {hp}; {DAY_CUE[s['day_off']]})")
        else:
            parts.append(f"{s['name']} does {sk}, works {s['hours_per_day']} {hp} and has {DAY_CUE[s['day_off']]}")
    sep = "; " if st == 1 else ", "
    staff_txt = "On the team this week: " + sep.join(parts) + ". "
    ts = []
    for t in f["tasks"]:
        sk = r.pick(CUES[t["skill"]])
        ts.append(r.pick([
            f"{t['task_name']} needs {t['hours']} hours of {sk} and is due {t['due_date']}.",
            f"{t['task_name']} is {sk} work, about {t['hours']} hours, wanted by {t['due_date']}.",
            f"For {t['task_name']} we need {t['hours']} hours of {sk} work finished by {t['due_date']}.",
        ]))
    q = "The queue: " + " ".join(ts) + " "
    return intro + "\n\n" + staff_txt + "\n\n" + q + "\n\n" + r.pick(REQUESTS)


def layout_packet(r, f):
    team, ws, cd = f["team_name"], f["week_start"], f["closed_date"]
    lines = ["--- MEMO ---", "From: office manager",
             f"Re: {team} work for the week of {ws}", r.pick(REQUESTS), ""]
    lines.append("--- BUILDING NOTICE ---")
    lines.append(r.pick([
        f"All offices will be closed on {wd_of(cd)} {cd}: {r.pick(REASONS)}. Normal hours resume the next day.",
        f"Notice to tenants: the floor is closed {cd} ({r.pick(REASONS)}). Please plan work around it.",
    ]))
    lines.append("")
    lines.append("--- STAFF ROSTER (printed Thursday) ---")
    fmt = r.n(3)
    for i, s in enumerate(f["staff"]):
        sk = r.pick(CUES[s["skill"]])
        if fmt == 0:
            lines.append(f"{s['name']}: {sk}, {s['hours_per_day']} hrs/day, {DAY_CUE[s['day_off']]}")
        elif fmt == 1:
            lines.append(f"{i + 1}) {s['name']} - {s['hours_per_day']} hours daily - {DAY_CUE[s['day_off']]} - area: {sk}")
        else:
            lines.append(f"Badge E{1000 + r.n(9000)} {s['name']}, skill {sk}, shift length {s['hours_per_day']} h, {DAY_CUE[s['day_off']]}")
    lines.append("")
    lines.append("--- WORK REQUEST SLIPS ---")
    sf = r.n(3)
    for t in f["tasks"]:
        sk = r.pick(CUES[t["skill"]])
        dept = r.pick(DEPTS)
        ref = 100 + r.n(900)
        if sf == 0:
            lines.append(f"Slip R-{ref} from {dept}: {t['task_name']}; {sk}; est {t['hours']} hrs; needed by {t['due_date']}.")
        elif sf == 1:
            lines.append(f"{dept} (ticket {ref}) asks for {t['task_name']} - {sk} work, {t['hours']} hours, due {t['due_date']}.")
        else:
            lines.append(f"Due {t['due_date']} | {t['task_name']} | {t['hours']} hrs | {sk} | requester {dept}, ref {ref}")
    return "\n".join(lines)


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        attempt = 0
        while True:
            r = R(a.seed, i, attempt)
            f = fix_due(build_facts(r))
            lay = (i + a.seed + attempt // 7) % 3
            if lay == 0:
                text = layout_table(r, f)
            elif lay == 1:
                text = layout_prose(r, f)
            else:
                text = layout_packet(r, f)
            k = norm(text)
            attempt += 1
            if k not in seen:
                seen.add(k)
                break
        row = {"id": f"d-s{a.seed}-t1170-{i:02d}", "sample_no": 1170, "input": text, "facts": f}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
