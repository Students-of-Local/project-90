import argparse
import hashlib
import json
from datetime import date, timedelta

FIRST = ["Ilse", "Tomas", "Marguerite", "Dov", "Nadia", "Branko", "Oluwaseun", "Priya", "Henrik", "Calla",
         "Ravi", "Soledad", "Anders", "Mei", "Lucan", "Ottoline", "Farid", "Greta", "Jovan", "Keiko",
         "Ludo", "Mirela", "Naveen", "Odalys", "Pavel", "Quinn", "Rosalind", "Stellan", "Tamsin", "Ulrich",
         "Vesna", "Wendell", "Xiomara", "Yusuf", "Zora", "Bram", "Cecilia", "Dagny", "Emeka", "Fenna"]
LAST = ["Varga", "Reyne", "Okonkwo", "Halvorsen", "Delacroix", "Pemberton", "Kowalczyk", "Abernathy", "Lindqvist",
        "Marchetti", "Nakamura", "Oyelaran", "Petrescu", "Quillfeather", "Rasmussen", "Sandoval", "Thackeray",
        "Umarov", "Vandermeer", "Whitlock", "Yamashiro", "Zielinski", "Barroso", "Castellan", "Dunmore",
        "Eskridge", "Fairbairn", "Galloway", "Hargrove", "Iwasaki"]
DUTIES = ["Quarterly invoice filing", "Mail sorting", "Front desk coverage", "Visitor log reconciliation",
          "Vendor contact list update", "Travel request processing", "Calendar booking audit",
          "Archive box labeling", "Supply closet inventory", "Expense report batching", "Meeting minutes typing",
          "Badge renewal processing", "Phone queue monitoring", "Records scanning", "Purchase order entry",
          "Conference room setup", "Outgoing courier prep", "Policy binder refresh", "Timesheet collection",
          "Client intake form review", "Data entry backlog", "Fax archive cleanup", "Customer letter mailing",
          "Petty cash count", "Onboarding packet assembly", "Voicemail triage", "Contract renewal tracking",
          "Printer toner restock", "Filing cabinet purge", "Holiday coverage chart"]
OFFICES = ["Claims Intake", "Records Office", "Accounts Payable support desk", "Registrar front office",
           "Member Services admin team", "Permits counter"]
DEPTS = ["Billing", "Payroll", "Records", "Intake", "Procurement", "Legal", "Facilities"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SHIFTS = ["morning", "afternoon", "evening", "full_day"]
PRIOS = ["high", "normal", "low"]
HR = {"morning": (2, 5), "afternoon": (2, 5), "evening": (2, 4), "full_day": (6, 10)}
CUES_S = {"morning": ["morning shift", "AM shift"], "afternoon": ["afternoon shift", "PM shift"],
          "evening": ["evening shift"], "full_day": ["full day", "all day"]}
CUES_P = {"high": ["high priority", "urgent"], "normal": ["normal priority", "standard"], "low": ["low priority"]}
CTX = [
    "Printer room is closed 12:30-13:00 for toner swaps.",
    "Front desk phones stay staffed until 17:00.",
    "Month-end print volume is expected near {n} pages.",
    "Keep the badge sign-in sheets with the desk binder.",
    "Lunch breaks are staggered; nobody leaves the floor without cover.",
    "Questions go to the office manager's inbox.",
    "Overtime needs written approval beforehand.",
    "The shared drive holds about {n} scanned files awaiting indexing.",
    "Elevator maintenance may delay courier pickups.",
]


class Rng:
    def __init__(self, seed, n):
        self.k = f"{seed}-{n}"
        self.c = 0

    def int(self, m):
        d = hashlib.sha256(f"{self.k}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, seq):
        return seq[self.int(len(seq))]

    def sample(self, seq, k):
        pool = list(seq)
        out = []
        for _ in range(k):
            out.append(pool.pop(self.int(len(pool))))
        return out


def fmt(n, r):
    if n >= 1000 and r.int(2):
        return f"{n:,}"
    return str(n)


def ctx_lines(r, k):
    chosen = r.sample(CTX, k)
    out = []
    for c in chosen:
        out.append(c.format(n=fmt(800 + r.int(9000), r)))
    return out


def layout_table(r, asg, office, ref, wk, hw):
    cols = ["name", "duty", "shift", "deadline", "hours", "priority"]
    extras = r.sample(["desk", "dept"], 1 + r.int(2))
    allc = r.sample(cols + extras, len(cols) + len(extras))
    labels = {
        "name": r.pick(["Staff", "Assignee", "Employee", "Team member"]),
        "duty": r.pick(["Duty", "Task", "Assignment", "Work item"]),
        "shift": r.pick(["Shift", "Coverage", "Slot"]),
        "deadline": r.pick(["Deadline", "Due", "Due date", "Complete by"]),
        "hours": r.pick(["Hrs", "Hours", "Est. hrs", "Sched. hours"]),
        "priority": r.pick(["Priority", "Rating", "Urgency"]),
        "desk": "Desk",
        "dept": "Req. dept",
    }
    lines = [f"{office} - schedule request {ref}, week of {wk}", ""]
    lines.append("| " + " | ".join(labels[c] for c in allc) + " |")
    if r.int(2):
        lines.append("|" + "|".join("---" for _ in allc) + "|")
    for a in asg:
        cell = {
            "name": a["staff_member"], "duty": a["duty"], "shift": a["_sc"], "deadline": a["deadline"],
            "hours": str(a["hours"]), "priority": a["_pc"],
            "desk": "D-" + str(10 + r.int(80)), "dept": r.pick(DEPTS),
        }
        lines.append("| " + " | ".join(cell[c] for c in allc) + " |")
    lines.append("")
    lines.extend(ctx_lines(r, 1 + r.int(2)))
    return "\n".join(lines)


def layout_prose(r, asg, office, ref, wk, hw):
    temps = [
        "{name} is assigned {duty} ({shift}) for {hrs} {hw}, due {dl}, {pri}.",
        "For {shift} cover, {name} will handle {duty}; it is {pri}, runs {hrs} {hw}, and is due {dl}.",
        "{duty} goes to {name} ({shift}); budget {hrs} {hw}, deadline {dl}, flagged {pri}.",
        "Give {name} the {duty} work: {hrs} {hw} for {shift}, finished by {dl}, {pri}.",
        "{name}: {duty}, {shift}, {hrs} {hw}, due {dl}, {pri}.",
    ]
    lead = r.int(2) == 0
    sents = []
    for j, a in enumerate(asg):
        if j == 0 and lead:
            t = temps[r.pick([0, 4])]
        else:
            t = r.pick(temps)
        sents.append(t.format(name=a["staff_member"], duty=a["duty"], shift=a["_sc"], hrs=a["hours"], hw=hw,
                              dl=a["deadline"], pri=a["_pc"]))
    intro = r.pick([
        "{o} needs the following issued for the week of {w} (ref {ref}).",
        "Supervisor worksheet for {o}, week of {w}, ref {ref}: here is who gets what.",
    ]).format(o=office, w=wk, ref=ref)
    tail = " ".join(ctx_lines(r, 1 + r.int(2)))
    if lead:
        return " ".join(sents) + " " + intro + " " + tail
    return intro + " " + " ".join(sents) + " " + tail


def layout_packet(r, asg, office, ref, wk, hw):
    d1 = [f"=== Email 1: roster from the front office lead ({ref}) ===",
          f"To: Shift leads, {office}", f"Subject: coverage for week of {wk}"]
    style = r.int(2)
    for a in asg:
        if style == 0:
            d1.append(f"- {a['staff_member']} | {a['duty']} | {a['_sc']} | {a['hours']} {hw}")
        else:
            d1.append(f"- {a['staff_member']} covers {a['duty']} on {a['_sc']} for {a['hours']} {hw}.")
    d1.append("Please confirm your slot with the desk lead.")
    d2 = ["=== Email 2: task tracker export ==="]
    order = r.sample(asg, len(asg))
    t0 = 3000 + r.int(5000)
    for k, a in enumerate(order):
        d2.append(f"TKT-{t0 + k} | {a['duty']} | owner {a['staff_member']} | due {a['deadline']} | "
                  f"{a['_pc']} | for {r.pick(DEPTS)}")
    d3 = ["=== Notice from facilities ==="] + ctx_lines(r, 1 + r.int(2))
    docs = ["\n".join(d1), "\n".join(d2), "\n".join(d3)]
    if r.int(2):
        docs = [docs[1], docs[0], docs[2]]
    return "\n\n".join(docs)


def build(seed, i):
    r = Rng(seed, i)
    layout = (i + seed) % 3
    na = 2 + r.int(5)
    npeople = na - 1 if (na >= 3 and r.int(3) == 0) else na
    firsts = r.sample(FIRST, npeople)
    lasts = r.sample(LAST, npeople)
    people = [f"{a} {b}" for a, b in zip(firsts, lasts)]
    duties = r.sample(DUTIES, na)
    base = date(2026, 1, 1) + timedelta(days=r.int(520))
    so = r.int(4)
    po = r.int(3)
    asg = []
    for j in range(na):
        p = people[j] if j < npeople else people[r.int(npeople)]
        sh = SHIFTS[(so + j + r.int(2)) % 4]
        pr = PRIOS[(po + j + r.int(2)) % 3]
        lo, hi = HR[sh]
        hrs = lo + r.int(hi - lo + 1)
        dl = (base + timedelta(days=r.int(21))).isoformat()
        asg.append({
            "staff_member": p, "duty": duties[j], "shift": sh, "deadline": dl, "hours": hrs, "priority": pr,
            "_sc": r.pick(CUES_S[sh]), "_pc": r.pick(CUES_P[pr]),
        })
    office = r.pick(OFFICES)
    ref = f"REQ-{1000 + r.int(9000)}-{seed}{i:02d}"
    wk = f"{MONTHS[base.month - 1]} {base.day}"
    hw = r.pick(["hours", "hrs", "h"])
    fn = [layout_table, layout_prose, layout_packet][layout]
    text = fn(r, asg, office, ref, wk, hw)
    facts = {"assignments": [
        {k: a[k] for k in ("staff_member", "duty", "shift", "deadline", "hours", "priority")} for a in asg]}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for i in range(args.per_task):
        text, facts = build(args.seed, i)
        key = " ".join(text.lower().split())
        if key in seen:
            text = text + f" Tracking number {args.seed}{i:02d}."
        seen.add(key)
        row = {"id": f"d-s{args.seed}-t1170-{i:02d}", "sample_no": 1170, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
