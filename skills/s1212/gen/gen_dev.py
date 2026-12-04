import argparse
import hashlib
import json

SAMPLE_NO = 1212

WT = ["printing", "copying", "collating", "binding", "laminating", "cutting", "folding", "other"]

UNITS = {
    "printing": ["copies", "sheets", "pages", "sets"],
    "copying": ["copies", "sets", "pages"],
    "collating": ["sets", "sheets"],
    "binding": ["sets", "units", "copies"],
    "laminating": ["sheets", "units"],
    "cutting": ["sheets", "units"],
    "folding": ["sheets", "copies", "units"],
    "other": ["units", "sets"],
}

WORK = {
    "printing": ["a print run", "digital printing", "offset printing"],
    "copying": ["a copy run", "high-speed copying", "copying"],
    "collating": ["collating", "hand collating", "collate and stack"],
    "binding": ["comb binding", "perfect binding", "binding with clear front cover"],
    "laminating": ["gloss laminating", "laminating", "laminate both faces"],
    "cutting": ["guillotine cutting", "cutting to size", "trim to finished size"],
    "folding": ["letter folding", "folding", "fold in half"],
    "other": ["other operation (hole drilling)", "other operation (shrink wrapping)",
              "other operation: numbering"],
}

MATERIALS = [
    "Harbor Bond Paper", "Matte Ink Cartridge", "Ivory Cover Stock", "Black Toner",
    "Gloss Text Paper", "Clear Cover Film", "Blue Index Tabs", "Wire Coil Spines",
    "Manila Folders", "Kraft Envelopes", "Recycled Offset Paper", "Cyan Toner Cartridge",
    "White Cardstock", "Pressure Seal Film", "Linen Cover Cloth", "Yellow Carbonless Paper",
    "Perforated Label Stock", "Heavy Poster Board", "Clear Pouch Film", "Grey Chipboard Backs",
    "Glue Pellets", "Tracing Paper Roll", "Foam Corner Pads", "Pale Green Ledger Paper",
]

DEPTS = ["Finance Office", "Human Resources", "Registrar", "Facilities", "Marketing",
         "Legal Services", "Admissions", "Purchasing", "Training Group", "Records Management"]
REQS = ["R. Delgado", "T. Lindqvist", "M. Okafor", "S. Varga", "A. Brennan", "L. Haddad",
        "K. Osei", "J. Marchetti", "P. Nakamura", "D. Whitlock"]
DOCS = ["board packet", "training handbook", "intake forms", "event posters", "price lists",
        "staff directory", "parent newsletter", "safety manual", "meeting agendas", "name badges"]
STATIONS = ["Production floor", "Back room", "Operator station", "Finishing room"]
NOTES = ["Deliver to the mailroom when done.", "Customer will pick up at the front desk.",
         "Check the proof with the requester before the full run.", "Use the second floor machine.",
         "Return the original to the requester.", "Call the requester if stock is short.",
         "Keep the leftover stock for the next order.", ""]
TITLES = ["REPROGRAPHICS JOB ORDER", "OFFICE SERVICES JOB TICKET", "DOCUMENT PRODUCTION REQUEST",
          "MAIL AND PRODUCTION ORDER"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def raw(self):
        self.k += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        return int.from_bytes(d[:8], "big")

    def below(self, m):
        return self.raw() % m

    def pick(self, lst):
        return lst[self.below(len(lst))]

    def coin(self, p=2):
        return self.below(p) == 0

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.below(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def fmt(n, commas):
    return f"{n:,}" if (commas and n >= 1000) else str(n)


def casefix(name, style):
    if style == "l":
        return name.lower()
    if style == "u":
        return name.upper()
    return name


def date(r):
    m = r.below(12)
    d = 1 + r.below(28)
    if r.coin():
        return f"2025-{m + 1:02d}-{d:02d}"
    return f"{d} {MON[m]}"


def make_id(r):
    pre = r.pick(["JO-", "WO-", "JOB-", "PR-", "RQ-", "JO-24-", "OS-"])
    digs = r.pick([3, 4, 4, 5])
    num = r.below(10 ** digs)
    return pre + str(num).zfill(digs)


def make_qty(r):
    mag = r.pick([1, 2, 2, 3, 3, 3, 4, 4, 5])
    lo = 1 if mag == 1 else 10 ** (mag - 1)
    hi = 10 ** mag - 1
    return lo + r.below(hi - lo + 1)


def build(seed, i):
    r = R(seed, i)
    k = seed * 10 + i
    wt = WT[k % 8]
    unit = r.pick(UNITS[wt])
    qty = make_qty(r)
    jid = make_id(r)
    work = r.pick(WORK[wt])
    style = r.pick(["t", "t", "t", "l", "u"])
    nm = r.pick([1, 2, 2, 3, 3, 4])
    names = []
    pool = r.shuffle(MATERIALS)
    for j in range(nm):
        names.append(casefix(pool[j], style))
    mats = []
    for j, nme in enumerate(names):
        if j == 0:
            lo = max(1, qty // 2)
            q = lo + r.below(max(1, qty * 2 - lo + 1))
        else:
            q = 1 + r.below(r.pick([8, 60, 400, 3000]))
        mats.append({"name": nme, "quantity": q})
    qc = r.coin()
    mc = r.coin()
    dept = r.pick(DEPTS)
    req = r.pick(REQS)
    doc = r.pick(DOCS)
    due = date(r)
    recv = date(r)
    ext = 4000 + r.below(900)
    note = r.pick(NOTES)
    first = r.coin(3)
    layout = r.below(3)
    qtxt = f"{fmt(qty, qc)} {unit}"
    mq = r.pick(["Qty", "Quantity", "Qty needed"])
    mfmt = r.below(3)

    def mat_lines():
        out = []
        for m in mats:
            q = fmt(m["quantity"], mc)
            if mfmt == 0:
                out.append(f"{m['name']} | {q}")
            elif mfmt == 1:
                out.append(f"{q} x {m['name']}")
            else:
                out.append(f"{m['name']} - {mq.lower()} {q}")
        return out

    if layout == 0:
        d = r.pick([" | ", " ; "])
        cols = [
            (r.pick(["Job order no.", "JO #", "Ticket", "Order ref"]), jid),
            (r.pick(["Work type", "Operation", "Type of work", "Task"]), work),
            (r.pick(["Qty", "Quantity to run", "Run qty", "Total"]), qtxt),
        ]
        if r.coin():
            cols.append((r.pick(["Dept", "Department", "Requesting office"]), dept))
        if r.coin():
            cols.append((r.pick(["Requested by", "Contact", "Req."]), req))
        if r.coin():
            cols.append((r.pick(["Due", "Needed by", "Deadline"]), due))
        if r.coin(3):
            cols.append(("Ext", str(ext)))
        cols = r.shuffle(cols)
        title = TITLES[r.below(len(TITLES))]
        lines = []
        lines.append(f"{jid} - {title}" if first else title)
        lines.append(d.join(c[0] for c in cols))
        lines.append(d.join(c[1] for c in cols))
        lines.append("")
        lines.append(r.pick(["Stock to pull", "Materials list", "Bill of materials"]) + ":")
        if mfmt == 0:
            lines.append(f"Material | {mq}")
        lines.extend(mat_lines())
        if note:
            lines.append("")
            lines.append("Note: " + note)
        text = "\n".join(lines)
    elif layout == 1:
        sep, mode = r.pick([("; ", 0), (", ", 1)])
        items = []
        for m in mats:
            q = fmt(m["quantity"], mc)
            if mode == 0:
                items.append(f"{m['name']} {mq.lower()} {q}")
            else:
                items.append(f"{m['name']} ({q})")
        if len(items) > 1 and mode == 1:
            mp = ", ".join(items[:-1]) + " and " + items[-1]
        else:
            mp = sep.join(items)
        t = r.below(3)
        if first:
            t = 1
        if t == 0:
            text = (f"{dept} sent over job order {jid} on {recv} for the {doc}. Requested work: {work}, "
                    f"{qtxt} in all, needed by {due}. Pull {mp} from stock. {note}")
        elif t == 1:
            text = (f"{jid} is a rush request from {req} in {dept}. Operation: {work}. "
                    f"Total quantity {qtxt} for the {doc}. Materials to draw: {mp}. Due {due}. {note}")
        else:
            text = (f"Hi, {req} here. Please add {jid} to today's queue. Type of work: {work}. "
                    f"We need {qtxt} total for the {doc}, and the stock list is {mp}. "
                    f"Needed by {due}, ext {ext}. {note}")
        text = text.strip()
    else:
        d1 = [f"From: {req}, {dept}", f"Received: {recv}", f"Subject: {doc}",
              f"{r.pick(['Job order no.', 'JO no.', 'Job ref'])}: {jid}", f"Needed by: {due}"]
        d1 = ["REQUEST FORM"] + r.shuffle(d1)
        if first:
            d1 = [f"{jid} routing packet"] + d1
        d2 = ["ROUTING SLIP", f"Station: {r.pick(STATIONS)}", f"Operation: {work}",
              f"{r.pick(['Run size', 'Quantity to run', 'Qty'])}: {qtxt}"]
        if note:
            d2.append("Note: " + note)
        d3 = ["STOCK PICK LIST"] + mat_lines() + ["Picked by: ______"]
        docs = [d1, d2, d3]
        if r.coin():
            docs = [d1, d3, d2]
        sp = r.pick(["\n\n---\n\n", "\n\n=====\n\n"])
        text = sp.join("\n".join(x) for x in docs)

    facts = {
        "job_id": jid,
        "work_type": wt,
        "quantity": qty,
        "unit": unit,
        "materials": mats,
    }
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{i:02d}", "sample_no": SAMPLE_NO,
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = build(a.seed, i)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row["input"] += " Ref " + str(i)
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
