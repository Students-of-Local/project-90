import argparse
import hashlib
import json
import sys

PLACES = ["Harbor", "Maple Street", "Birch Lane", "Cedar Point", "Lakeview", "Granite Ridge", "Fairview",
          "Willow Creek", "Northgate", "Oak Hollow", "Summit", "Riverbend", "Pinecrest", "Stonebridge",
          "Juniper", "Copper Hill", "Elm Park", "Bayside"]
SUFFIXES = ["Supply Co", "Hardware", "Market", "Outfitters", "General Store", "Drug Store", "Sporting Goods",
            "Pet Supply Co", "Variety Store", "Home Center", "Farm and Garden"]
VENDORS = ["Delta Wholesale", "North Fastener Ltd", "Crown Distributors", "Pioneer Supply Inc", "Bayline Wholesale",
           "Evergreen Trading Co", "Atlas Merchandise", "Redwood Imports", "Keystone Paper Goods", "Summit Provisions",
           "Lakeshore Brands Ltd", "Orchard Wholesale"]
DEPTS = ["Housewares Dept", "Receiving Dock", "Garden Dept", "Store Use", "Display Team", "Cafe Kitchen",
         "Seasonal Dept", "Maintenance Closet", "Hardware Dept"]
DESCS = ["claw hammer", "garden hose", "LED bulb pack", "paper towels", "work gloves", "wood screws box", "duct tape",
         "AA batteries", "dry pet food", "water bottle", "dish soap", "spray paint black", "extension cord",
         "paint brush", "mouse traps", "candle jar", "spiral notebook", "tape measure", "tire gauge", "sunscreen",
         "trash bags", "light switch", "flashlight", "plant fertilizer", "coffee mugs", "picture hooks",
         "bath towels", "hand soap", "gift wrap", "shoe laces", "cable ties", "garden gloves"]
PEOPLE = ["Priya", "Dan", "Lena", "Marco", "Teresa", "Joel", "Mina", "Rafael", "Gwen", "Hiro", "Sade", "Colm"]
NOTES = ["counted twice", "promo week", "carton damaged", "end cap", "back room", "price checked", "-", "-",
         "manager initialed", "shelf restocked"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]

CUES = {
    "purchase": ["received from", "vendor receipt", "RCV", "against PO"],
    "sale": ["register sale", "POS", "sold at", "sales ticket"],
    "requisition": ["stock requisition", "REQ", "issued to department", "requisition"],
}
SCUES = {"posted": ["posted", "OK"], "void": ["VOID", "voided", "cancelled"]}
PREFIX = {"purchase": "RCV", "sale": "POS", "requisition": "REQ"}

PROSE_KIND = {
    "received from": "{doc} was received from {cp}",
    "vendor receipt": "{doc} is a vendor receipt from {cp}",
    "RCV": "{doc} (RCV) came in from {cp}",
    "against PO": "{doc} was entered against PO for {cp}",
    "register sale": "{doc} was a register sale at {cp}",
    "POS": "{doc} (POS) rang up at {cp}",
    "sold at": "on {doc} goods were sold at {cp}",
    "sales ticket": "{doc} is a sales ticket from {cp}",
    "stock requisition": "{doc} is a stock requisition for {cp}",
    "REQ": "{doc} (REQ) for {cp}",
    "issued to department": "{doc} was issued to department {cp}",
    "requisition": "{doc} was a requisition from {cp}",
}
PROSE_STATUS = {
    "posted": "and it was posted",
    "OK": "status OK",
    "VOID": "status VOID",
    "voided": "but it was voided",
    "cancelled": "but it was cancelled",
}
SLIP_KIND = {
    "received from": "{doc} {time} received from {cp}",
    "vendor receipt": "{doc} - vendor receipt - {cp} - {time}",
    "RCV": "RCV slip {doc} at {time}, from {cp}",
    "against PO": "{doc} at {time}, goods booked against PO, vendor {cp}",
    "register sale": "{doc} {time} register sale, {cp}",
    "POS": "POS ticket {doc} at {time}, {cp}",
    "sold at": "{doc} {time} goods sold at {cp}",
    "sales ticket": "{doc} {time} sales ticket, {cp}",
    "stock requisition": "{doc} {time} stock requisition, to {cp}",
    "REQ": "REQ form {doc} at {time}, for {cp}",
    "issued to department": "{doc} {time} issued to department {cp}",
    "requisition": "{doc} {time} requisition, {cp}",
}


class Rng:
    def __init__(self, key):
        self.key = key
        self.c = 0

    def u(self):
        self.c += 1
        return int(hashlib.sha256(f"{self.key}-{self.c}".encode()).hexdigest()[:12], 16)

    def rint(self, a, b):
        return a + self.u() % (b - a + 1)

    def choice(self, lst):
        return lst[self.u() % len(lst)]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.u() % (i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def build(seed, i):
    r = Rng(f"{seed}-{i}")
    layout = (i + seed) % 3
    head_style = r.rint(0, 1)
    comma_style = r.rint(0, 1)
    dollar = r.rint(0, 1)
    prose_style = r.rint(0, 1)
    L = {
        "qty": r.choice(["Qty", "Units", "Quantity", "Pcs"]),
        "unit": r.choice(["Unit $", "Each", "Unit price/cost", "Amt ea"]),
        "oh": r.choice(["On hand", "OH", "Opening qty", "Open count"]),
        "rop": r.choice(["Reorder pt", "ROP", "Reorder level", "Min stock"]),
        "status": r.choice(["Status", "Stat", "State"]),
        "doc": r.choice(["Doc no", "Doc #", "Document", "Ref"]),
        "type": r.choice(["Type", "Kind", "Doc type"]),
        "party": r.choice(["Party", "Vendor/Reg/Dept", "Counterparty", "Source/Dest"]),
        "sku": r.choice(["SKU", "Item code", "Item", "Code"]),
    }

    def fi(n):
        return f"{n:,}" if (n >= 1000 and comma_style) else str(n)

    def fix(c):
        c = max(c, 1)
        if c % 10 == 0:
            c += r.rint(1, 9)
        return c

    def price(c):
        s = f"{c // 100}.{c % 100:02d}"
        return "$" + s if dollar else s

    place = r.choice(PLACES)
    store = f"{place} {r.choice(SUFFIXES)}"
    yr = r.choice([2024, 2025])
    mo = r.rint(1, 12)
    dy = r.rint(1, 28)
    ds = r.rint(0, 2)
    if ds == 0:
        date = f"{yr}-{mo:02d}-{dy:02d}"
    elif ds == 1:
        date = f"{mo:02d}/{dy:02d}/{yr}"
    else:
        date = f"{MONTHS[mo - 1]} {dy}, {yr}"
    mgr = r.choice(PEOPLE)

    n_items = r.rint(4, 7)
    base = ["exact", "short"] + r.shuffle(["ok", "low", "zero", "idle", "ok", "low"])[:n_items - 2]
    classes = r.shuffle(base)
    descs = r.shuffle(DESCS)
    used = set()
    items = []
    for j in range(n_items):
        while True:
            sku = r.choice("ABCDEFGHJKLMNPRSTW") + str(r.rint(100, 990))
            if sku not in used:
                used.add(sku)
                break
        bulk = (j == 0 and r.rint(0, 1) == 1)
        if bulk:
            oh = r.rint(900, 4800)
            rop = r.rint(150, 1400)
            cost = r.rint(3, 95)
            pr = cost * r.rint(130, 220) // 100
        else:
            oh = r.rint(5, 90)
            rop = r.rint(2, 25)
            cost = r.rint(89, 4500)
            pr = cost * r.rint(125, 210) // 100
        items.append({"sku": sku, "desc": descs[j], "oh": oh, "rop": rop, "bulk": bulk, "cls": classes[j],
                      "cost": fix(cost), "price": fix(max(pr, cost + 1)), "bin": f"aisle {r.rint(1, 14)}"})

    moves = []

    def amount(it, kind):
        if kind == "purchase":
            return fix(it["cost"] + it["cost"] * r.rint(-6, 6) // 100)
        if kind == "requisition":
            return it["cost"]
        if r.rint(0, 4) == 0:
            return fix(it["price"] * r.rint(85, 99) // 100)
        return it["price"]

    def add(it, kind, q, status="posted"):
        moves.append({"kind": kind, "status": status, "sku": it["sku"], "qty": q, "cents": amount(it, kind)})

    kinds = ["purchase", "sale", "requisition"]
    for it in items:
        cls = it["cls"]
        rop = it["rop"]
        if cls == "idle":
            continue
        if cls == "ok":
            target = rop + r.rint(1, max(2, rop // 2 + 3))
        elif cls == "exact":
            target = rop
        elif cls == "low":
            target = max(1, rop - r.rint(1, rop - 1))
        elif cls == "zero":
            target = 0
        else:
            target = -r.rint(1, 250 if it["bulk"] else 6)
        net = 0
        for _ in range(r.rint(1, 2)):
            k = r.choice(kinds)
            q = r.rint(30, 1500) if it["bulk"] else r.rint(1, 30)
            net += q if k == "purchase" else -q
            add(it, k, q)
        diff = target - (it["oh"] + net)
        if diff > 0:
            add(it, "purchase", diff)
        elif diff < 0:
            add(it, r.choice(["sale", "requisition"]), -diff)
    present = set(m["kind"] for m in moves)
    for k in kinds:
        if k not in present:
            it = r.choice(items)
            q = r.rint(30, 400) if it["bulk"] else r.rint(1, 12)
            add(it, k, q)
            add(it, "requisition" if k == "purchase" else "purchase", q)
            present = set(m["kind"] for m in moves)
    for _ in range(r.rint(1, 3)):
        it = r.choice(items)
        k = r.choice(kinds)
        q = r.rint(20, 900) if it["bulk"] else r.rint(1, 40)
        add(it, k, q, "void")

    moves = r.shuffle(moves)
    counters = {k: r.rint(1000, 8800) for k in kinds}
    t = 7 * 60 + r.rint(0, 90)
    for m in moves:
        counters[m["kind"]] += r.rint(1, 4)
        m["doc"] = f"{PREFIX[m['kind']]}-{counters[m['kind']]:04d}"
        if m["kind"] == "purchase":
            m["cp"] = r.choice(VENDORS)
        elif m["kind"] == "sale":
            m["cp"] = f"Register {r.rint(1, 6)}" if r.rint(0, 6) else "Customer Service Desk"
        else:
            m["cp"] = r.choice(DEPTS)
        t += r.rint(3, 25)
        m["time"] = f"{t // 60:02d}:{t % 60:02d}"
        m["clerk"] = r.choice(PEOPLE)
        m["note"] = r.choice(NOTES)
        m["kcue"] = r.choice(CUES[m["kind"]])
        m["scue"] = r.choice(SCUES[m["status"]])
    by_sku = {it["sku"]: it for it in items}

    # ---------- render ----------
    if layout == 0:
        lines = []
        if head_style == 0:
            lines.append(f"{store} - DAILY RECORD SHEET - {date}")
            lines.append(f"Store manager on duty: {mgr}")
        else:
            lines.append(f"Daily stock and transaction record, {date}. Location: {store}, prepared by {mgr}.")
        lines.append("")
        lines.append("OPENING STOCK (counted before the doors opened)")
        scols = [("sku", L["sku"]), ("desc", "Description"), ("oh", L["oh"]), ("rop", L["rop"])]
        if r.rint(0, 1):
            scols.append(("bin", "Location"))
        scols = r.shuffle(scols)
        lines.append(" | ".join(n for _, n in scols))
        for it in items:
            cell = {"sku": it["sku"], "desc": it["desc"], "oh": fi(it["oh"]), "rop": fi(it["rop"]), "bin": it["bin"]}
            lines.append(" | ".join(cell[k] for k, _ in scols))
        lines.append("")
        lines.append("DOCUMENTS OF THE DAY (in the order they were filed)")
        dcols = [("doc", L["doc"]), ("type", L["type"]), ("party", L["party"]), ("sku", L["sku"]),
                 ("qty", L["qty"]), ("unit", L["unit"]), ("status", L["status"]), ("time", "Time")]
        if r.rint(0, 1):
            dcols.append(("note", "Note"))
        if r.rint(0, 1):
            dcols.append(("clerk", "Clerk"))
        dcols = r.shuffle(dcols)
        lines.append(" | ".join(n for _, n in dcols))
        for m in moves:
            cell = {"doc": m["doc"], "type": m["kcue"], "party": m["cp"], "sku": m["sku"], "qty": fi(m["qty"]),
                    "unit": price(m["cents"]), "status": m["scue"], "time": m["time"], "note": m["note"],
                    "clerk": m["clerk"]}
            lines.append(" | ".join(cell[k] for k, _ in dcols))
        lines.append("")
        lines.append(f"Sheet reviewed by {mgr} at close.")
        text = "\n".join(lines)
    elif layout == 1:
        paras = []
        if head_style == 0:
            paras.append(f"{store} daily record sheet, {date}. {mgr} opened the store with the following stock counts.")
        else:
            paras.append(f"This is the daily record sheet for {store}, dated {date}, prepared by {mgr}.")
        sents = []
        for it in items:
            t_ = r.rint(0, 2)
            if t_ == 0:
                s = f"{it['sku']} ({it['desc']}) had {fi(it['oh'])} on hand against a reorder point of {fi(it['rop'])}"
            elif t_ == 1:
                s = f"{it['sku']}, {it['desc']}, opened at {fi(it['oh'])} units with reorder level {fi(it['rop'])}"
            else:
                s = f"{it['sku']} ({it['desc']}) - {fi(it['oh'])} units on hand, reorder point {fi(it['rop'])}"
            sents.append(s)
        paras.append("Opening stock: " + "; ".join(sents) + ".")
        paras.append("During the day these documents crossed the desk, in this order.")
        cur = []
        for k, m in enumerate(moves):
            it = by_sku[m["sku"]]
            phrase = PROSE_KIND[m["kcue"]].format(doc=m["doc"], cp=m["cp"])
            if prose_style == 0:
                body = f"{fi(m['qty'])} units of {m['sku']} ({it['desc']}) at {price(m['cents'])} each"
            else:
                body = f"{m['sku']} ({it['desc']}) x {fi(m['qty'])} at {price(m['cents'])} per unit"
            cur.append(f"At {m['time']}, {phrase}: {body}, clerk {m['clerk']}, {PROSE_STATUS[m['scue']]}.")
            if len(cur) == 3 or k == len(moves) - 1:
                paras.append(" ".join(cur))
                cur = []
        paras.append(f"That is everything filed on the sheet; {mgr} signs off at close.")
        text = "\n\n".join(paras)
    else:
        blocks = []
        if head_style == 0:
            b = [f"{store}", f"STOCK COUNT SHEET, {date}, counted by {mgr} before opening"]
        else:
            b = [f"Stock count sheet {date}, counted by {mgr} for {store} before opening"]
        sv = r.rint(0, 1)
        for it in items:
            if sv == 0:
                b.append(f"{it['sku']} | {it['desc']} | {it['bin']} | {L['oh']} {fi(it['oh'])} | {L['rop']} {fi(it['rop'])}")
            else:
                b.append(f"{L['sku']} {it['sku']} ({it['desc']}, {it['bin']}): {L['oh']} {fi(it['oh'])}, {L['rop']} {fi(it['rop'])}")
        blocks.append("\n".join(b))
        for m in moves:
            it = by_sku[m["sku"]]
            l1 = SLIP_KIND[m["kcue"]].format(doc=m["doc"], cp=m["cp"], time=m["time"])
            l2 = f"{L['sku']} {m['sku']} ({it['desc']}); {L['qty']} {fi(m['qty'])}; {L['unit']} {price(m['cents'])}"
            l3 = f"Handled by {m['clerk']}, note: {m['note']}. {L['status']}: {m['scue']}"
            blocks.append("\n".join([l1, l2, l3]))
        blocks.append(f"End of packet. Slips above are in the order received; {mgr} files them in the daily binder.")
        text = "\n\n---\n\n".join(blocks)

    facts = {
        "store_name": store,
        "items": [{"sku": it["sku"], "opening_on_hand": it["oh"], "reorder_point": it["rop"]} for it in items],
        "entries": [{"doc_no": m["doc"], "counterparty": m["cp"], "doc_kind": m["kind"],
                     "status": m["status"], "sku": m["sku"], "qty": m["qty"],
                     "unit_amount": round(m["cents"] / 100, 2)} for m in moves],
    }
    return {"id": f"d-s{seed}-t958-{i:02d}", "sample_no": 958, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, i)) + "\n")


if __name__ == "__main__":
    main()
