import argparse
import datetime
import hashlib
import json
import sys

SAMPLE_NO = 1372

FIN = {"zinc": ["zinc", "Zn"], "nickel": ["nickel", "Ni"], "chrome": ["chrome", "Cr"], "tin": ["tin", "Sn"]}
MAT = {"steel": ["steel", "low-carbon steel"], "brass": ["brass"], "aluminum": ["aluminum", "Al"],
       "plastic_abs": ["ABS plastic", "ABS"]}
FIN_KEYS = ["zinc", "nickel", "chrome", "tin"]
MAT_KEYS = ["steel", "brass", "aluminum", "plastic_abs"]

PARTS = ["Hinge bracket", "Door handle", "Knob cap", "Terminal lug", "Clip", "Cabinet pull", "Washer", "Bus bar",
         "Fuse cap", "Hose clamp", "Latch plate", "Bezel", "Spacer", "Cable lug", "Drawer slide", "Gear housing",
         "Lamp base", "Faucet collar", "Shelf pin", "Battery contact", "Wheel cap", "Trim ring", "Switch plate",
         "Mount stud", "Bracket arm", "Grommet ring", "Valve cap", "Pivot pin", "Rail end", "Name plate"]
CUSTOMERS = ["Harbor Supply Co", "Larkin Hardware", "Delmar Fixtures", "Orrin Electric", "Pellham Tool",
             "Kestrel Marine", "Bryn Appliance", "Corvane Auto", "Tamsin Lighting", "Redfield Cabinets",
             "Voss Industrial", "Alder Bike Works", "Norwick Controls", "Sable Plumbing", "Quillon Furniture",
             "Marlow Instruments", "Fenwick Motors", "Hollis Cycle", "Ivers Power", "Juniper Housewares"]
PLANNERS = ["M. Delacroix", "T. Iwasaki", "P. Nwosu", "S. Brandt", "L. Vasquez", "K. Aldous", "D.Orsini"]
SHIFTS = ["first", "second", "third", "day", "evening"]
WDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
NOTES = ["mask threads", "rush", "hold for inspection", "first article", "sample to lab", "none", "bag and tag",
         "customer witness", "-"]
QTYS = [1, 5, 12, 24, 40, 50, 60, 90, 100, 120, 200, 250, 300, 400, 499, 500, 501, 600, 750, 800, 1000, 1200,
        1500, 2000, 2500, 3000, 5000, 8000, 10000, 12000]
LENS = [8, 12, 15, 20, 22, 25, 30, 35, 40, 50, 60, 80, 100, 120, 150, 200, 250, 300, 400]
THKS = [1, 2, 3, 5, 6, 8, 10, 12, 15, 20, 25]


class R:
    def __init__(self, key):
        self.key = key
        self.c = 0

    def n(self, k):
        h = hashlib.sha256(("%s-%d" % (self.key, self.c)).encode()).digest()
        self.c += 1
        return int.from_bytes(h[:8], "big") % k

    def pick(self, seq):
        return seq[self.n(len(seq))]

    def shuffle(self, seq):
        l = list(seq)
        for j in range(len(l) - 1, 0, -1):
            k = self.n(j + 1)
            l[j], l[k] = l[k], l[j]
        return l


def fmt_q(q, comma):
    return "{:,}".format(q) if (comma and q >= 1000) else str(q)


def due_text(d, style):
    if style == 0:
        return "%s %d %s" % (WDAYS[d.weekday()], d.day, MONTHS[d.month - 1])
    if style == 1:
        return "%d %s" % (d.day, MONTHS[d.month - 1])
    return "%s %d" % (MONTHS[d.month - 1], d.day)


def gen_jobs(r, sched_date):
    n = r.pick([2, 3, 3, 4, 4, 5, 6, 7, 8, 12])
    style = r.n(3)
    abbr = r.n(3) == 0
    comma = r.n(2) == 0
    base = 1000 + r.n(8500)
    off = 0
    jobs = []
    prev = None
    for _ in range(n):
        base += 1 + r.n(3)
        if prev and r.n(5) < 2:
            fin = prev["finish"]
        else:
            fin = r.pick(FIN_KEYS)
        mat = r.pick(MAT_KEYS)
        if prev and r.n(3) == 0:
            cust = prev["customer"]
        else:
            cust = r.pick(CUSTOMERS)
        off += r.n(2)
        due = due_text(sched_date + datetime.timedelta(days=off), style)
        qty = r.pick(QTYS) if r.n(2) == 0 else 10 + r.n(4000)
        ln = r.pick(LENS) if r.n(2) == 0 else 5 + r.n(346)
        thk = r.pick(THKS) if r.n(2) == 0 else 1 + r.n(30)
        j = {"job_no": "J-%d" % base, "part_name": r.pick(PARTS), "customer": cust, "due_date": due,
             "finish": fin, "material": mat, "qty": qty, "length_mm": ln, "thickness_um": thk}
        fi = 1 if (abbr or r.n(5) == 0) else 0
        mi = 1 if (abbr or r.n(5) == 0) else 0
        j["_f"] = FIN[fin][fi]
        j["_m"] = MAT[mat][min(mi, len(MAT[mat]) - 1)]
        j["_q"] = fmt_q(qty, comma)
        jobs.append(j)
        prev = j
    return jobs


LABELS = {
    "job": ["Job", "Job no", "Job #", "WO"],
    "part": ["Part", "Description", "Item"],
    "customer": ["Customer", "Cust", "Ship to"],
    "due": ["Due", "Due date", "Ship by"],
    "finish": ["Finish", "Plate", "Coating"],
    "material": ["Base", "Material", "Substrate"],
    "qty": ["Qty", "Pieces", "Quantity", "Pcs"],
    "length": ["Len mm", "Length (mm)", "Longest mm"],
    "thk": ["Thk um", "Thickness (um)", "Plate um"],
}


def cell(j, f):
    return {"job": j["job_no"], "part": j["part_name"], "customer": j["customer"], "due": j["due_date"],
            "finish": j["_f"], "material": j["_m"], "qty": j["_q"], "length": str(j["length_mm"]),
            "thk": str(j["thickness_um"])}[f]


def build_table(r, jobs, fields, extras_n):
    fields = list(fields)
    if r.n(10) < 7:
        fields = ["job"] + r.shuffle([f for f in fields if f != "job"])
    else:
        fields = r.shuffle(fields)
    labels = [r.pick(LABELS[f]) for f in fields]
    ext_names = r.shuffle(["Seq", "PO", "Notes", "Rack tag", "Priority"])[:extras_n]
    cols = []
    for f, lab in zip(fields, labels):
        cols.append(("f", f, lab))
    for e in ext_names:
        pos = r.n(len(cols) + 1)
        cols.insert(pos, ("e", e, e))
    delim = r.pick([" | ", "\t", " ; "])
    lines = [delim.join(c[2] for c in cols)]
    for idx, j in enumerate(jobs):
        vals = []
        for kind, name, _ in cols:
            if kind == "f":
                vals.append(cell(j, name))
            elif name == "Seq":
                vals.append(str(idx + 1))
            elif name == "PO":
                vals.append("PO-%d" % (10000 + r.n(80000)))
            elif name == "Notes":
                vals.append(r.pick(NOTES))
            elif name == "Rack tag":
                vals.append("R%02d" % r.n(60))
            else:
                vals.append(r.pick(["A", "B", "C", "normal", "high"]))
        lines.append(delim.join(vals))
    return lines


def layout_table(r, sched, jobs, ctx):
    title = r.pick(["PLATING DEPT - DAILY PRODUCTION SCHEDULE", "Plating Department run schedule",
                    "Plating floor loading sheet", "Plating cell schedule"])
    lab = r.pick(["Schedule no", "Sched #", "Schedule", "Run sheet no"])
    if r.n(2) == 0:
        head = ["%s %s" % (sched, title), "Date: %s   Shift: %s   Planner: %s" % (ctx["date"], ctx["shift"], ctx["planner"])]
    else:
        head = [title, "%s: %s   Date: %s   Shift: %s" % (lab, sched, ctx["date"], ctx["shift"]),
                "Issued by %s" % ctx["planner"]]
    fields = ["job", "part", "customer", "due", "finish", "material", "qty", "length", "thk"]
    table = build_table(r, jobs, fields, 1 + r.n(3))
    foot = r.pick(["Racks and barrels are returned to the stripping area after each run.",
                   "Call the lab before any bath chemistry change.",
                   "Operators initial each row when the load is unloaded and inspected.",
                   "Total lines booked today: %d. Rinse tanks checked at start of shift." % (len(jobs) + r.n(3))])
    return "\n".join(head + [""] + table + ["", foot])


PROSE = [
    "{job} is {part} for {cust}, due {due}: {qty} pieces on a {mat} base, {len} mm at the longest, finish {fin} at {thk} um.",
    "{job}: {qty} {part} ({mat}, longest side {len} mm) for {cust}. They want {fin} plating, {thk} um thick, and need it by {due}.",
    "For {cust} we have {job}, the {part}, with a {due} ship date. Quantity {qty}, base {mat}, {len} mm long, plate {fin} to {thk} microns.",
    "{job} ({part}, {cust}) is due {due}. It is {qty} {mat} pieces up to {len} mm; the order calls for {thk} um of {fin}.",
]


def layout_prose(r, sched, jobs, ctx):
    lab = r.pick(["Schedule", "Production schedule", "Run sheet"])
    if r.n(2) == 0:
        intro = "%s is the %s plating schedule for %s, issued by %s. Jobs are listed in running order." % (
            sched, ctx["shift"], ctx["date"], ctx["planner"])
    else:
        intro = "%s %s covers the %s shift on %s (planner %s). Jobs are listed in running order." % (
            lab, sched, ctx["shift"], ctx["date"], ctx["planner"])
    tpl = r.n(len(PROSE))
    mixed = r.n(2) == 0
    out = [intro]
    for j in jobs:
        t = PROSE[r.n(len(PROSE)) if mixed else tpl]
        out.append(t.format(job=j["job_no"], part=j["part_name"], cust=j["customer"], due=j["due_date"],
                            qty=j["_q"], mat=j["_m"], len=j["length_mm"], fin=j["_f"], thk=j["thickness_um"]))
    out.append(r.pick(["Please make sure racks and barrels are staged before the first job.",
                       "The rectifiers were serviced last week, so no downtime is expected.",
                       "Tell me if any lot arrives late from the receiving dock."]))
    return "\n".join(out)


SPEC = [
    "{job}: {fin} {thk} um on {mat}; {qty} pcs, longest {len} mm; lot {lot}",
    "{job} - {qty} x {mat} parts, {len} mm, plate {fin} to {thk} um (cert {lot})",
    "{job} | {mat} | {qty} pieces | {len} mm | {fin}, {thk} um | batch {lot}",
]


def layout_packet(r, sched, jobs, ctx):
    out = ["=== Planner memo ===", "From: %s, production planning" % ctx["planner"],
           "Re: %s, %s shift, %s" % (sched, ctx["shift"], ctx["date"]),
           r.pick(["Below are the order sheet and the finishing specs for today's plating work. Run the jobs in the order listed.",
                   "Order sheet and specs attached. Keep the sequence as shown; the department is booked until the end of shift.",
                   "Attached is the day's work. Sequence is fixed by the customer due dates."]),
           "", "=== Order sheet ==="]
    out += build_table(r, jobs, ["job", "part", "customer", "due"], 1 + r.n(2))
    out += ["", "=== Finishing specs ==="]
    t = r.n(len(SPEC))
    for j in jobs:
        out.append(SPEC[t].format(job=j["job_no"], fin=j["_f"], thk=j["thickness_um"], mat=j["_m"], qty=j["_q"],
                                  len=j["length_mm"], lot="L%d" % (2000 + r.n(7000))))
    out += ["", "=== Floor note ===", r.pick(["Rinse tanks were checked at start of shift.",
                                           "Operators initial each job when unloaded.",
                                           "Lab is on call for bath adjustments."])]
    return "\n".join(out)


def build(seed, i, salt):
    r = R("%d-%d-%d" % (seed, i, salt))
    sd = datetime.date(2025, 10, 6) + datetime.timedelta(days=r.n(300))
    sched = "PS-%04d" % r.n(10000)
    jobs = gen_jobs(r, sd)
    ctx = {"date": due_text(sd, 0), "shift": r.pick(SHIFTS), "planner": r.pick(PLANNERS)}
    layout = (i + seed) % 3
    if layout == 0:
        text = layout_table(r, sched, jobs, ctx)
    elif layout == 1:
        text = layout_prose(r, sched, jobs, ctx)
    else:
        text = layout_packet(r, sched, jobs, ctx)
    keys = ["job_no", "part_name", "customer", "due_date", "finish", "material", "qty", "length_mm", "thickness_um"]
    facts = {"schedule_no": sched, "jobs": [{k: j[k] for k in keys} for j in jobs]}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        salt = 0
        while True:
            text, facts = build(a.seed, i, salt)
            norm = " ".join(text.lower().split())
            if norm not in seen:
                seen.add(norm)
                break
            salt += 1
        row = {"id": "d-s%d-t%d-%02d" % (a.seed, SAMPLE_NO, i), "sample_no": SAMPLE_NO, "input": text,
               "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
