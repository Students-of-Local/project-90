import argparse
import hashlib
import json

SORTS = ["name", "amount_high_to_low"]
CUES = {
    "name": ["alphabetical by name", "sort by name A to Z"],
    "amount_high_to_low": ["largest amount first", "sort by amount, highest first"],
}
GROUPS = ["Billing", "Payroll", "Accounts Payable", "Shipping", "Procurement", "Legal Files",
          "Intake", "Facilities", "Records Retention", "Customer Care", "Grants", "Travel"]
FIRST = ["Harbor", "Amber", "Cobalt", "Birch Hollow", "Linden", "Maple", "Quarry Lane", "Juniper",
         "Slate", "Ridgeway", "Tamarack", "Willow Bend", "Granite", "Saffron", "Meridian", "Pinecrest",
         "Orchard", "Falcon", "Copper Kettle", "Northgate", "Easton", "Lakeview", "Redwood",
         "Silverline", "Bramble", "Cedar", "Drummond", "Elmstead", "Foxglove", "Garnet", "Ironwood",
         "Kestrel", "Larkspur", "Marlow", "Nettle", "Osprey"]
SUFFIX = ["Supply Co", "Print Shop", "Freight", "Ltd", "Office Park", "Depot", "Services", "Partners",
          "Holdings", "Logistics", "Stationers", "Clinic", "Foundry", "Trading"]
PREFIXES = ["D-", "INV-", "REC-", "P-", "DOC-", "FL-", "WO-"]
WHO = ["M. Okafor", "T. Lindqvist", "R. Delgado", "S. Brandt", "A. Nwosu", "K. Moreau", "J. Petrov"]
CLERKS = ["TK", "LM", "RD", "AB", "NS", "GH"]


class Rng:
    def __init__(self, seed, i):
        self.seed = seed
        self.base = i * 1000
        self.n = 0

    def int(self, k):
        h = hashlib.sha256(f"{self.seed}-{self.base + self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(h[:8], "big") % k

    def pick(self, seq):
        return seq[self.int(len(seq))]

    def chance(self, a, b):
        return self.int(b) < a

    def shuffle(self, lst):
        lst = list(lst)
        for j in range(len(lst) - 1, 0, -1):
            k = self.int(j + 1)
            lst[j], lst[k] = lst[k], lst[j]
        return lst

    def sample(self, seq, k):
        return self.shuffle(seq)[:k]


def fmt_amt(cents, commas, fixed2, cur):
    d, c = divmod(cents, 100)
    s = f"{d:,}" if commas else str(d)
    if c or fixed2:
        s += f".{c:02d}"
    return ("$" if cur else "") + s


def table(rows, style):
    w = [max(len(row[c]) for row in rows) for c in range(len(rows[0]))]
    out = []
    sep = " | " if style == 0 else "  "
    for k, row in enumerate(rows):
        out.append(sep.join(c.ljust(w[j]) for j, c in enumerate(row)).rstrip())
        if k == 0:
            if style == 0:
                out.append("-+-".join("-" * x for x in w))
            else:
                out.append(sep.join("-" * x for x in w))
    return "\n".join(out)


def build_data(r):
    target = r.pick(GROUPS)
    others = r.sample([g for g in GROUPS if g != target], 2 + r.int(2))
    if r.chance(1, 5):
        others[0] = target + " Archive"
    prefix = r.pick(PREFIXES)
    used_ids = set()
    used_names = set()
    used_cents = set()

    def newid():
        while True:
            s = r.int(3)
            n = [1 + r.int(99), 100 + r.int(900), 1000 + r.int(9000)][s]
            x = prefix + str(n)
            if x not in used_ids:
                used_ids.add(x)
                return x

    def newname():
        while True:
            n = r.pick(FIRST) + " " + r.pick(SUFFIX)
            if r.chance(1, 7):
                n = n[0].lower() + n[1:]
            firstword = n.split()[0].lower()
            if n.lower() in used_names or any(u.split()[0] == firstword for u in used_names):
                continue
            used_names.add(n.lower())
            return n

    def newcents():
        while True:
            cat = r.int(10)
            if cat < 3:
                dollars = 50 + r.int(850)
            elif cat < 6:
                dollars = 1000 + r.int(9000)
            else:
                dollars = 10000 + r.int(240000)
            c = dollars * 100 + (r.int(100) if r.chance(1, 2) else 0)
            if c not in used_cents:
                used_cents.add(c)
                return c

    nm = 4 + r.int(5)
    master = []
    for _ in range(nm):
        g = target if r.chance(11, 20) else r.pick(others)
        master.append({"source": "master", "id": newid(), "name": newname(), "group": g,
                       "cents": newcents()})
    tcount = sum(1 for m in master if m["group"] == target)
    k = 0
    while tcount < 2:
        if master[k]["group"] != target:
            master[k]["group"] = target
            tcount += 1
        k += 1
    ov = r.int(4)
    nw = r.int(3)
    if ov + nw == 0:
        nw = 1
    idxs = r.sample(list(range(nm)), ov)
    tidx = [j for j in range(nm) if master[j]["group"] == target]
    if ov and r.chance(4, 5) and not any(master[j]["group"] == target for j in idxs):
        idxs[0] = r.pick(tidx)
    updates = []
    for j in idxs:
        m = master[j]
        nme = m["name"]
        if r.chance(1, 8):
            nme = newname()
        updates.append({"source": "update", "id": m["id"], "name": nme, "group": m["group"],
                        "cents": newcents()})
    for _ in range(nw):
        g = target if r.chance(3, 5) else r.pick(others)
        updates.append({"source": "update", "id": newid(), "name": newname(), "group": g,
                        "cents": newcents()})
    updates = r.shuffle(updates)
    return target, master, updates


def layout_table(r, ctx):
    g, who, ref, date, cue = ctx["g"], ctx["who"], ctx["ref"], ctx["date"], ctx["cue"]
    master, updates, fa = ctx["master"], ctx["updates"], ctx["fa"]
    k = 1 + r.int(8)
    heads = [
        f"RECORDS OFFICE - WORK REQUEST {ref}\nRequested by {who} on {date}\n\n"
        f"Job: pull the {g} group out of the lists below, apply the updates by ID, and report the "
        f"record count and total amount. Order the final list {cue}.\n",
        f"{g} request {ref}. Keep only {g} lines, let each update replace the master line with the "
        f"same ID, add the IDs that are new, and order the result: {cue}. I need the number of lines "
        f"left and their total amount. ({who}, {date})\n",
        f"Ticket {ref} / {date}\nFrom: {who}, front desk\n\nPlease compile the {g} records only. "
        f"An update overrides the existing line when the ID matches; an ID not yet listed gets added. "
        f"Final order: {cue}. Send back how many records and the sum.\n",
    ]
    foots = [f"Prepared by data entry, desk {k}.", "Please keep the spelling of names exactly as keyed.",
             f"Return to {who} when finished."]
    cols = [("id", r.pick(["ID", "Record ID", "Doc No", "Ref"])),
            ("name", r.pick(["Name", "Account name", "Title", "Customer"])),
            ("group", r.pick(["Group", "Dept group", "Category", "Class"])),
            ("amount", r.pick(["Amount", "Amt", "Amount due"]))]
    extras = r.sample([("keyed", "Keyed"), ("clerk", "Clerk"), ("pg", "Pg")], 1 + r.int(2))
    cols += extras
    mode = r.int(2)
    if mode == 1:
        cols.append(("src", r.pick(["Source", "Origin", "Section"])))
    cols = r.shuffle(cols)
    style = r.int(2)

    def cell(key, x):
        if key == "id":
            return x["id"]
        if key == "name":
            return x["name"]
        if key == "group":
            return x["group"]
        if key == "amount":
            return fmt_amt(x["cents"], *fa)
        if key == "keyed":
            return f"{1 + r.int(12):02d}/{1 + r.int(28):02d}"
        if key == "clerk":
            return r.pick(CLERKS)
        if key == "pg":
            return str(1 + r.int(3))
        if key == "src":
            return "on file" if x["source"] == "master" else "incoming change"
        return ""

    def mk(lst):
        rows = [[lab for _, lab in cols]]
        for x in lst:
            rows.append([cell(key, x) for key, _ in cols])
        return table(rows, style)

    parts = [r.pick(heads)]
    if mode == 0:
        parts.append(f"MASTER LIST (as of {1 + r.int(12):02d}/{1 + r.int(28):02d})\n" + mk(master))
        parts.append(f"UPDATE BATCH (batch {1 + r.int(60)})\n" + mk(updates))
    else:
        parts.append(mk(master + updates))
    parts.append(r.pick(foots))
    return "\n\n".join(parts)


def layout_prose(r, ctx):
    g, who, ref, date, cue = ctx["g"], ctx["who"], ctx["ref"], ctx["date"], ctx["cue"]
    master, updates, fa = ctx["master"], ctx["updates"], ctx["fa"]
    rs = r.int(4)

    def rec(x):
        a = fmt_amt(x["cents"], *fa)
        if rs == 0:
            return f"{x['id']} {x['name']} in {x['group']} for {a}"
        if rs == 1:
            return f"record {x['id']}, {x['name']}, group {x['group']}, amount {a}"
        if rs == 2:
            return f"{x['name']} ({x['id']}, {x['group']}) at {a}"
        return f"{x['id']}: {x['name']}, filed under {x['group']}, {a}"

    m = "; ".join(rec(x) for x in master)
    u = "; ".join(rec(x) for x in updates)
    M = r.pick(["On file we have", "The MASTER LIST reads", "MASTER LIST entries are"])
    U = r.pick(["The incoming change lines are", "The UPDATE BATCH reads", "UPDATE BATCH entries are"])
    t = r.int(3)
    if t == 0:
        return (f"{g} is the only group {who} wants pulled from these records (ticket {ref}, {date}). "
                f"{M} {m}. {U} {u}. Merge by ID so that an update replaces the earlier line with the "
                f"same ID, and an ID that is not listed yet gets added. Drop every other group. "
                f"Ordering instruction: {cue}. Then tell me how many records are left and the total amount.")
    if t == 1:
        return (f"Hi, {who} here from the records office ({date}). For ticket {ref} could you keep just the "
                f"{g} group, let the updates override matching IDs, and order the result: {cue}? "
                f"{M} {m}. {U} {u}. I need the record count and the total amount at the end.")
    return (f"Ticket {ref} ({date}) from {who}: {M} {m}. {U} {u}. Please take the {g} lines, merge the "
            f"updates in by ID (the update wins), arrange them as requested, namely {cue}, and report the "
            f"count of lines kept together with their total.")


def layout_packet(r, ctx):
    g, who, ref, date, cue = ctx["g"], ctx["who"], ctx["ref"], ctx["date"], ctx["cue"]
    master, updates, fa = ctx["master"], ctx["updates"], ctx["fa"]
    labs = {
        "id": r.pick(["ID", "Record ID", "Doc No"]),
        "name": r.pick(["Name", "Account", "Title"]),
        "group": r.pick(["Group", "Dept group", "Category"]),
        "amount": r.pick(["Amount", "Amt", "Amount due"]),
    }

    def cards(lst):
        order = r.shuffle(["id", "name", "group", "amount"])
        sep = r.pick(["; ", " | "])
        lines = []
        for x in lst:
            vals = {"id": x["id"], "name": x["name"], "group": x["group"],
                    "amount": fmt_amt(x["cents"], *fa)}
            lines.append(sep.join(f"{labs[k]}: {vals[k]}" for k in order))
        return "\n".join(lines)

    mh = r.pick(["MASTER LIST extract", "Lines on file"])
    uh = r.pick(["UPDATE BATCH", "Lines from the incoming change"])
    t = r.int(3)
    if t == 0:
        slip = (f"[1] Request slip ({date}, {who})\nGroup wanted: {g}. Apply the updates by ID, keep only "
                f"that group, then arrange the list: {cue}. Return the number of records and the total amount.")
    elif t == 1:
        slip = (f"[1] Email from {who}, {date}\nPlease work only on the {g} group. Where an update has the "
                f"same ID as an older line, the update replaces it; new IDs are added. Order: {cue}. "
                f"Reply with how many records result and what they total.")
    else:
        slip = (f"[1] Desk memo {ref}\n{who} asks for the {g} records only, merged by ID with the update "
                f"winning, in this order: {cue}. Include the record count and the grand total.")
    notes = [f"Note from {who}: please do not renumber any IDs and keep names spelled as keyed. Desk {1 + r.int(8)}.",
             f"Cover note: batch keyed on {date}, desk {1 + r.int(8)}. Nothing was deleted by hand.",
             f"Filing note: copies of these lists go to shelf {1 + r.int(30)} after the job is closed."]
    if r.chance(1, 2):
        head = f"{g} packet {ref} - 4 documents"
    else:
        head = f"PACKET {ref} - 4 documents"
    return (f"{head}\n\n{slip}\n\n[2] {mh}\n{cards(master)}\n\n[3] {uh} (batch {1 + r.int(60)})\n"
            f"{cards(updates)}\n\n[4] {r.pick(notes)}")


def gen_row(seed, i):
    r = Rng(seed, i)
    layout = (i + seed) % 3
    sort_by = SORTS[i % 2]
    cue = r.pick(CUES[sort_by])
    target, master, updates = build_data(r)
    fa = (r.chance(1, 2), r.chance(1, 4), r.chance(1, 4))
    ctx = {
        "g": target, "who": r.pick(WHO), "ref": f"REQ-{1000 + r.int(9000)}",
        "date": f"2025-{1 + r.int(12):02d}-{1 + r.int(28):02d}", "cue": cue,
        "master": master, "updates": updates, "fa": fa,
    }
    if layout == 0:
        text = layout_table(r, ctx)
    elif layout == 1:
        text = layout_prose(r, ctx)
    else:
        text = layout_packet(r, ctx)
    recs = []
    for x in master + updates:
        c = x["cents"]
        amt = c // 100 if c % 100 == 0 else round(c / 100, 2)
        recs.append({"source": x["source"], "record_id": x["id"], "name": x["name"],
                     "group": x["group"], "amount": amt})
    facts = {"target_group": target, "sort_by": sort_by, "records": recs}
    return {"id": f"d-s{seed}-t1037-{i:02d}", "sample_no": 1037, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(gen_row(a.seed, i), ensure_ascii=True))


if __name__ == "__main__":
    main()
