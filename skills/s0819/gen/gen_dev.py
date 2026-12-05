import argparse
import hashlib
import json
import datetime

D = datetime.date
TD = datetime.timedelta

FIRST = ["Dana", "Tom", "Priya", "Lee", "Harbor", "Maria", "Jonas", "Aisha", "Mateo", "Helga", "Sunil", "Carmen",
         "Owen", "Nadia", "Felix", "Imani", "Gregor", "Yuki", "Bram", "Leila", "Ravi", "Tessa", "Hugo", "Odette",
         "Kwame", "Ingrid", "Pablo", "Mei", "Dmitri", "Sana", "Colm", "Rosa", "Idris", "Wren", "Anselm", "Noor"]
LAST = ["Whitfield", "Reyes", "Nandakumar", "Park", "Vance", "Okafor-Lind", "Brandt", "Hassan", "Moreau", "Lindqvist",
        "Patel", "Ibarra", "Kowalski", "Adeyemi", "Fontaine", "Nakamura", "Oyelaran", "Thackeray", "Varga", "Quinlan",
        "Santos-Hale", "Eriksen", "Mbeki", "Castellano", "Yilmaz", "Draper", "Ng", "Abernathy", "Rossi-Clark", "Tran",
        "Holloway", "Zielinski", "Duarte", "Fairchild", "Osei", "Marchetti"]
OFFICES = ["Cedar Hollow Family Dental", "Bayview Smiles", "Northgate Dental Care", "Willow Creek Dentistry",
           "Summit Ridge Dental Group", "Maple Court Dental", "Lakeside Dental Associates", "Harbor Point Dentistry"]
NOTES = ["Prefers text messages.", "Insurance verified, no changes.", "Travels often for work.",
         "Parent is the contact on file.", "Requested early morning slots.", "Likes the Tuesday hygienist.",
         "Phone number updated last spring.", "Uses email for everything.", "Needs a longer slot for scaling."]
CUES = {
    "adult_prophy": ["adult prophy", "6-month prophy", "prophylaxis q6"],
    "perio_maintenance": ["perio maintenance", "periodontal maintenance", "PM 3 mo"],
    "high_caries_risk": ["high caries risk", "4-month recall", "fluoride recall q4"],
    "annual_exam": ["annual exam only", "12-month recall", "annual recall"],
}
INTERVAL = {"adult_prophy": 6, "perio_maintenance": 3, "high_caries_risk": 4, "annual_exam": 12}
TYPES = list(CUES.keys())
POOL = [-120, -45, -31, -30, -14, -1, 0, 1, 15, 29, 30, 31, 45, 60, 61, 89, 90, 91, 120, 180, 181, 270, 365,
        366, 540, 730]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def int(self, k):
        self.c += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        return int.from_bytes(d[:8], "big") % k

    def pick(self, lst):
        return lst[self.int(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.int(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def dim(y, m):
    if m == 12:
        return 31
    return (D(y, m + 1, 1) - D(y, m, 1)).days


def add_months(d, m):
    y, mo = divmod(d.year * 12 + d.month - 1 + m, 12)
    mo += 1
    return D(y, mo, min(d.day, dim(y, mo)))


def lv_for(due, interval, report, r):
    lv = add_months(due, -interval)
    for dlt in (0, 1, -1, 2, -2, 3, -3):
        c = lv + TD(dlt)
        if add_months(c, interval) == due:
            lv = c
            break
    if lv >= report:
        lv = report - TD(1 + r.int(30))
    return lv


def make_patients(r, report, np_):
    names = []
    while len(names) < np_:
        nm = r.pick(FIRST) + " " + r.pick(LAST)
        if nm not in names:
            names.append(nm)
    pats = []
    for nm in names:
        rtype = r.pick(TYPES)
        interval = INTERVAL[rtype]
        off = r.pick(POOL)
        if r.int(3) == 0:
            off += r.int(7) - 3
        if r.int(6) == 0:
            base = report - TD(30 + r.int(500))
            lv = D(base.year, base.month, dim(base.year, base.month))
            if lv >= report:
                lv = report - TD(40)
        else:
            lv = lv_for(report + TD(off), interval, report, r)
        booked = r.int(100) < 35
        appt_date = report + TD(2 + r.int(80))
        if booked:
            kind = r.pick(["booked", "sched"])
            short = "booked" if kind == "booked" else f"scheduled for {appt_date.isoformat()}"
        else:
            kind = r.pick(["none", "no appointment", "not scheduled"])
            short = kind
        if off < 0:
            rem = r.int(2)
        elif off < 30:
            rem = r.int(3)
        else:
            rem = r.int(5)
        pats.append({
            "name": nm, "rtype": rtype, "lv": lv.isoformat(), "booked": booked, "kind": kind, "short": short,
            "appt_date": appt_date.isoformat(), "rem": rem, "phrase": r.pick(CUES[rtype]),
            "chart": str(10000 + r.int(80000)), "prov": r.pick("ABCDEFGHJKLMNPRST") + r.pick("ABCDEFGHJKLMNPRST"),
            "fee": 90 + r.int(1500),
        })
    return pats


def fmt_fee(v, commas):
    return "$" + (f"{v:,}" if commas else str(v))


def render_table(r, report, pats, office):
    H = {"name": ["Patient", "Patient name", "Name"], "chart": ["Chart #", "MRN", "Chart no."],
         "lv": ["Last hygiene visit", "Last visit", "LV date", "Last hyg"],
         "type": ["Recall type", "Recall", "Category"],
         "appt": ["Appointment", "Next appt", "Appt status"],
         "rem": ["Reminders sent", "Rem sent", "# reminders", "Contacts made"],
         "fee": ["Last charge", "Prod $"], "prov": ["Hyg", "Provider"]}
    use_fee = r.int(2) == 0
    commas = r.int(2) == 0
    cols = r.shuffle(["lv", "type", "appt", "rem", "chart", "prov"] + (["fee"] if use_fee else []))
    cols.insert(0 if r.int(3) else 1, "name")
    hdr = {c: r.pick(H[c]) for c in cols}
    head = r.pick([f"{office} - Hygiene Recall Report", f"{office}: recall list", f"RECALL REPORT / {office}"])
    datel = r.pick([f"Run date: {report}", f"Report generated {report}", f"Printed {report} for the hygiene recall queue"])
    lines = [head, datel, "", " | ".join(hdr[c] for c in cols)]
    for p in pats:
        vals = {"name": p["name"], "chart": p["chart"], "lv": p["lv"], "type": p["phrase"], "appt": p["short"],
                "rem": str(p["rem"]), "fee": fmt_fee(p["fee"], commas), "prov": p["prov"]}
        lines.append(" | ".join(vals[c] for c in cols))
    lines.append("")
    lines.append(f"Rows: {len(pats)}. Page 1 of 1.")
    return "\n".join(lines)


def appt_prose(p):
    k = p["kind"]
    if k == "booked":
        return "the next hygiene visit is booked"
    if k == "sched":
        return f"the patient is scheduled for {p['appt_date']}"
    if k == "none":
        return "next appointment: none"
    if k == "no appointment":
        return "there is no appointment on the books"
    return "the patient is not scheduled"


def render_prose(r, report, pats, office):
    first_name = r.int(2) == 0
    sents = []
    for i, p in enumerate(pats):
        t = 0 if (i == 0 and first_name) else r.int(3)
        if t == 0:
            s = (f"{p['name']} (chart {p['chart']}) last had a hygiene visit on {p['lv']}, is on {p['phrase']}, "
                 f"and {appt_prose(p)}. Reminders sent so far: {p['rem']}.")
        elif t == 1:
            s = (f"For {p['name']}, the last completed cleaning was {p['lv']}; recall category {p['phrase']}; "
                 f"appointment: {p['short']}; {p['rem']} reminders already sent.")
        else:
            s = (f"Chart {p['chart']}, {p['name']}: {p['phrase']} patient. Last hygiene {p['lv']}. "
                 f"Appt status {p['short']}. Reminders/contacts sent {p['rem']}.")
        sents.append(s)
    sep = " " if r.int(2) == 0 else "\n"
    body = sep.join(sents)
    if first_name:
        return body + f"\nThis recall list for {office} was run on {report}."
    return r.pick([f"Recall report run {report} for {office}. ", f"{office} hygiene recall, report date {report}. "]) + body


def render_packet(r, report, pats, office):
    docs = [f"MEMO - front desk to hygiene team\nDate run: {report}. Recall cards flagged this cycle at {office} are below; please update each record."]
    for k, p in enumerate(pats, 1):
        note = r.pick(NOTES)
        if r.int(2) == 0:
            fl = r.shuffle([
                f"Last hygiene visit {p['lv']} | Recall: {p['phrase']}",
                f"Appointment: {p['short']}",
                f"Reminders sent: {p['rem']} (postcard, text or call)",
            ])
            d = f"RECALL CARD #{k}\nPatient: {p['name']}   Chart: {p['chart']}\n" + "\n".join(fl) + f"\nNote: {note}"
        else:
            fl = r.shuffle([
                f"Last seen (hygiene) {p['lv']}.",
                f"Category {p['phrase']}.",
                f"Next appt: {p['short']}.",
                f"Reminders out: {p['rem']}.",
            ])
            d = f"Re: {p['name']} - chart {p['chart']}\n" + " ".join(fl) + f"\n{note}"
        docs.append(d)
    return "\n\n".join(docs)


def build(seed, i, attempt):
    r = R(seed, i * 10 + attempt)
    report_d = D(2024, 1, 1) + TD(r.int(900))
    report = report_d.isoformat()
    np_ = 3 + r.int(6)
    pats = make_patients(r, report_d, np_)
    office = r.pick(OFFICES)
    layout = (i + seed) % 3
    if layout == 0:
        text = render_table(r, report, pats, office)
    elif layout == 1:
        text = render_prose(r, report, pats, office)
    else:
        text = render_packet(r, report, pats, office)
    facts = {
        "report_date": report,
        "patients": [{"patient_name": p["name"], "last_visit_date": p["lv"], "recall_type": p["rtype"],
                      "appointment": "booked" if p["booked"] else "not_booked",
                      "reminders_sent": p["rem"]} for p in pats],
    }
    return text, facts


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        for attempt in range(20):
            text, facts = build(a.seed, i, attempt)
            if norm(text) not in seen:
                seen.add(norm(text))
                break
        row = {"id": f"d-s{a.seed}-t819-{i:02d}", "sample_no": 819, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
