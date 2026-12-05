import argparse
import hashlib
import json

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
FIRSTS = ["Harbor Street", "Maple Hollow", "Cedar Ridge", "Willow Creek", "North Fork", "Lakeview",
          "Granite Hill", "Pine Meadow", "Riverbend", "Sunset Park", "Oakwood", "Birchwood",
          "Fairmont", "Elm Court", "Stonebridge", "Juniper Lane", "Copper Bay", "Alder Point",
          "Westgate", "Marlow Green"]
SUFFIXES = ["Branch", "Library", "Community Library", "Annex", "Reading Room", "Branch Library"]
CATS = ["Adult fiction", "Adult nonfiction", "Juvenile", "Young adult", "Reference", "DVDs",
        "Audiobooks", "Periodicals", "Large print"]
EQNAMES = ["Laptop", "Self-checkout kiosk", "Photocopier", "Microfilm reader", "Barcode scanner",
           "Public printer", "Study-room projector", "Laminator", "Book scanner", "Tablet",
           "Headphone set", "Receipt printer", "Label printer", "Wi-Fi hotspot", "Document camera"]
LOCS = ["Main floor", "Children's room", "Study room", "Circulation desk", "Computer lab",
        "Staff workroom"]
KINDS = ["some", "all", "some", "none", "some", "all", "some", "none", "some", "some"]
STATUS = {"some": "some_out_of_service", "all": "all_in_service", "none": "none_in_service"}


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def u(self):
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.i}".encode()).digest()
        self.i += 1
        return int.from_bytes(h[:8], "big")

    def r(self, a, b):
        return a + self.u() % (b - a + 1)

    def pick(self, lst):
        return lst[self.u() % len(lst)]


def split(r, total, k):
    w = [r.r(1, 10) for _ in range(k)]
    s = sum(w)
    parts = [total * x // s for x in w]
    parts[-1] += total - sum(parts)
    return parts


def pl(x, word):
    return f"{x} {word}" if x == 1 else f"{x} {word}s"


def equip_sentence(r, kind, total, ins):
    k = total - ins
    label = r.pick(["Overall equipment status", "Equipment condition", "Status at close"])
    if kind == "all":
        cue = r.pick(["all in service", "every item in service"])
        return f"{label}: {cue}.", None
    if kind == "some":
        cue = r.pick(["out of service", "under repair"])
        return f"{label}: {k} of {total} items {cue}.", cue
    cue = r.pick(["none in service", "all out of service"])
    word = "offline" if cue == "none in service" else "out of service"
    return f"{label}: {cue}.", word


def table(rows):
    return "\n".join(" | ".join(str(c) for c in row) for row in rows)


def build(seed, n):
    r = R(seed, n)
    kind = KINDS[(n + seed * 4) % 10]
    layout = (n + seed) % 3
    name = r.pick(FIRSTS) + " " + r.pick(SUFFIXES)
    mode = r.r(0, 3)
    if mode == 0:
        co = r.r(15, 120)
    elif mode == 1:
        co = r.r(120, 900)
    else:
        co = r.r(900, 4500)
    ret = max(2, co * r.r(55, 125) // 100)
    total = r.r(250, 12000)
    off = total * r.r(0, 35) // 100
    if r.r(0, 9) == 0:
        off = 0
    on = total - off
    if kind == "some":
        etot = r.r(2, 22)
        ins = r.r(1, etot - 1)
    elif kind == "all":
        etot = r.r(1, 22)
        ins = etot
    else:
        etot = r.r(1, 22)
        ins = 0
    facts = {
        "library_name": name,
        "circulation_checkouts": co,
        "circulation_returns": ret,
        "materials_total": total,
        "materials_on_shelf": on,
        "equipment_total": etot,
        "equipment_in_service": ins,
        "equipment_status": STATUS[kind],
    }
    comma = r.r(0, 1)

    def fm(x):
        return f"{x:,}" if comma else str(x)

    period = f"{r.pick(MONTHS)} {r.r(2022, 2025)}"
    date = f"{r.r(1, 28)} {r.pick(MONTHS)[:3]} {r.r(2022, 2025)}"
    od = r.r(22, 30)
    rn = max(1, co * r.r(5, 25) // 100)
    hd = r.r(3, 90)
    nf = r.r(0, 1)
    sent, out_word = equip_sentence(r, kind, etot, ins)
    # equipment items
    order = sorted(range(etot), key=lambda i: r.u())
    outs = set(order[:etot - ins])
    base = r.r(100, 600)
    off_i = r.r(0, len(EQNAMES) - 1)
    items = []
    for i in range(etot):
        st = out_word if i in outs else "in service"
        items.append((f"EQ{base + 3 * i}", EQNAMES[(off_i + i) % len(EQNAMES)], r.pick(LOCS), st))
    k = r.r(3, 5)
    cats = r.pick([CATS[:5], CATS[2:7], CATS[4:9], CATS[1:5], CATS[0:4]])[:k]
    k = len(cats)
    ctot = split(r, total, k)
    coff = [total and t * off // total for t in ctot]
    rem = off - sum(coff)
    j = 0
    while rem > 0:
        if ctot[j % k] - coff[j % k] > 0:
            coff[j % k] += 1
            rem -= 1
        j += 1
    con = [t - o for t, o in zip(ctot, coff)]

    if layout == 0:
        w = r.r(4, 5)
        wco = split(r, co, w)
        wre = split(r, ret, w)
        wrn = split(r, rn, w)
        lines = []
        if nf:
            lines.append(f"{name} | Records Log, {period}")
        else:
            lines.append(f"Monthly Records Log, {period} | Location: {name}")
        lines.append(f"Run date: {date}; source: {r.pick(['ILS export', 'desk statistics report', 'circulation module'])}; open days: {od}")
        lines.append("")
        lines.append("1. CIRCULATION (desk transactions)")
        hdr = r.pick([["Week", "Checkouts", "Returns", "Renewals"], ["Week", "Chk-outs", "Check-ins", "Renewals"]])
        rows = [hdr]
        for i in range(w):
            rows.append([f"Wk {i + 1}", fm(wco[i]), fm(wre[i]), fm(wrn[i])])
        rows.append([r.pick(["Total", "Section total"]), fm(co), fm(ret), fm(rn)])
        lines.append(table(rows))
        lines.append("")
        lines.append("2. MATERIALS (shelf list)")
        hdr = r.pick([["Category", "Catalogued", "On shelf", "Last shelf-read"],
                      ["Category", "Qty catalogued", "Qty on shelf", "Last shelf-read"]])
        rows = [hdr]
        for i in range(k):
            rows.append([cats[i], fm(ctot[i]), fm(con[i]), f"{r.pick(MONTHS)[:3]} {r.r(2022, 2025)}"])
        rows.append(["Total", fm(total), fm(on), ""])
        lines.append(table(rows))
        lines.append("")
        lines.append("3. EQUIPMENT (inventory)")
        rows = [["Tag", "Item", "Location", "Status"]]
        for it in items:
            rows.append(list(it))
        lines.append(table(rows))
        lab1 = r.pick(["Equipment items listed", "Assets on inventory"])
        lab2 = r.pick(["in service", "currently in service"])
        lines.append(f"{lab1}: {fm(etot)}; {lab2}: {ins}.")
        lines.append(sent)
        text = "\n".join(lines)
    elif layout == 1:
        lab_co = r.pick(["checkouts", "loans"])
        lab_re = r.pick(["returns", "check-ins"])
        if nf:
            p1 = (f"{name} logged {fm(co)} {lab_co} and {fm(ret)} {lab_re} at the circulation desk during {period}, "
                  f"plus {rn} renewals and {hd} holds filled over {od} open days. ")
        else:
            p1 = (f"Month-end notes for {period}: at {name}, the circulation desk logged {fm(co)} {lab_co} and "
                  f"{fm(ret)} {lab_re}, plus {rn} renewals and {hd} holds filled over {od} open days. ")
        if r.r(0, 1):
            p2 = (f"The shelf list carries {fm(total)} catalogued items, and {fm(on)} were on shelf at the {date} count; "
                  f"the rest were checked out, in transit or waiting to be reshelved. ")
        else:
            p2 = (f"Shelf list summary from the {date} count (qty catalogued {fm(total)}, qty on shelf {fm(on)}) "
                  f"covers {k} collections. ")
        if r.r(0, 1):
            p3 = f"The equipment sheet lists {pl(etot, 'item')}, and {ins} are in service. {sent}"
        else:
            p3 = f"Of the {pl(etot, 'equipment item')} on the inventory sheet, {ins} are in service. {sent}"
        text = p1 + p2 + p3 + f" Branch hours last month were {r.r(40, 66)} per week."
    else:
        lines = []
        if nf:
            lines.append(f"{name} - close-out packet, {period} (3 documents)")
            t1 = "Circulation desk tally"
        else:
            lines.append(f"Close-out packet, {period} (3 documents)")
            t1 = f"Circulation desk tally - {name}"
        lines.append("")
        lines.append(f"[1] {t1}")
        lines.append(f"Tally sheet covering {od} open days: {fm(co)} checkouts, {fm(ret)} returns, {rn} renewals and {hd} holds filled.")
        lines.append("")
        lines.append(f"[2] Shelf list report, run {date}")
        big = max(range(k), key=lambda i: ctot[i])
        if r.r(0, 1):
            lines.append(f"Scanned {k} collections. The catalogue lists {fm(total)} items, with {fm(on)} found on shelf. Largest collection: {cats[big]} at {fm(ctot[big])} items.")
        else:
            lines.append(f"Scanned {k} collections; catalogued qty {fm(total)}, on-shelf qty {fm(on)}. Largest collection: {cats[big]} at {fm(ctot[big])} items.")
        lines.append("")
        lines.append("[3] Equipment inventory memo")
        lines.append(f"From the technology desk: {pl(etot, 'piece')} of equipment listed, {ins} in service. {sent}")
        if r.r(0, 1):
            lines.append("Items: " + "; ".join(f"{t} {nm.lower()} ({st})" for t, nm, _, st in items))
        text = "\n".join(lines)
    return {"id": f"d-s{seed}-t617-{n:02d}", "sample_no": 617, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
