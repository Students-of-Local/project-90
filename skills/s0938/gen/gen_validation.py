import argparse
import hashlib
import json
import datetime

SAMPLE_NO = 938

VENDOR_A = ["Harbor", "Maple", "Cedar", "Stone", "Ridge", "Meadow", "Elm", "Birch", "Aspen", "Willow", "Summit", "Valley", "Brook", "Pine", "Oak", "Granite", "Silver", "Amber"]
VENDOR_B = ["Supply Co", "Casket Works", "Memorial Products", "Funeral Supply", "Restoration Inc", "Vault & Urn Co", "Floral Depot", "Monument Works", "Linen House", "Transport Co", "Marble & Stone", "Paper Goods Ltd"]
FAMILIES = ["Reyes", "Whitfield", "Okonkwo", "Delgado", "Fairbanks", "Sorensen", "Marchetti", "Aldridge", "Novak", "Castellano", "Bergstrom", "Osei", "Halloran", "Pemberton", "Vasquez", "Underhill", "Carrow", "Fenwick"]
ITEMS = ["casket, mahogany", "burial vault, concrete", "urn, bronze", "embalming kit", "floral arrangement", "memorial cards", "linen set", "transport levy", "headstone, granite", "cremation container", "viewing supplies", "register book"]


def digest(seed, key):
    return hashlib.sha256((seed + "-" + key).encode()).digest()


def rint(seed, key, mod):
    return int.from_bytes(digest(seed, key)[:4], "big") % mod


def rchoice(seed, key, seq):
    return seq[rint(seed, key, len(seq))]


def money(seed, key, lo, hi, step=25):
    span = (hi - lo) // step + 1
    return lo + rint(seed, key, span) * step


def fmt(v):
    if v < 0:
        return "-{:,.2f}".format(abs(v))
    return "${:,.2f}".format(v)


def gen_date(seed, key):
    base = datetime.date(2023, 6, 1)
    d = base + datetime.timedelta(days=rint(seed, key, 700))
    return d.strftime("%B %d, %Y")


def make_facts(seed):
    nv = 1 + rint(seed, "nv", 3)
    used = set()
    vendors = []
    for i in range(nv):
        attempt = 0
        while True:
            nm = rchoice(seed, "vn%d_%d" % (i, attempt), VENDOR_A) + " " + rchoice(seed, "vb%d_%d" % (i, attempt), VENDOR_B)
            if nm not in used:
                used.add(nm)
                break
            attempt += 1
        order = money(seed, "vo%d" % i, 300, 6000)
        scen = rint(seed, "vs%d" % i, 4)
        if scen == 0:
            inv = order
        elif scen == 1:
            inv = order - money(seed, "vd%d" % i, 25, 400)
        elif scen == 2:
            inv = order + money(seed, "vu%d" % i, 25, 400)
        else:
            inv = -money(seed, "vc%d" % i, 25, 300)
        vendors.append({"name": nm, "order_total": order, "invoiced_total": inv})
    fam = rchoice(seed, "fam", FAMILIES) + " Family"
    charges = money(seed, "ch", 800, 12000)
    cscen = rint(seed, "cs", 3)
    if cscen == 0:
        payments = charges - money(seed, "pd", 25, 800)
    elif cscen == 1:
        payments = charges + money(seed, "pu", 25, 800)
    else:
        payments = charges
    if payments < 0:
        payments = 0
    client = {"name": fam, "charges": charges, "payments": payments}
    return {"vendors": vendors, "client": client}


def tpl_packet(f, seed):
    out = ["MEMORIAL HOME PURCHASING PACKET", "Prepared " + gen_date(seed, "d0"), ""]
    for i, v in enumerate(f["vendors"]):
        po = 4000 + rint(seed, "po%d" % i, 5000)
        out.append("PURCHASE ORDER %d - %s" % (po, v["name"]))
        out.append("  ordered: %s  qty %d" % (rchoice(seed, "ia%d" % i, ITEMS), 1 + rint(seed, "qa%d" % i, 4)))
        out.append("  ordered: %s  qty %d" % (rchoice(seed, "ib%d" % i, ITEMS), 1 + rint(seed, "qb%d" % i, 4)))
        out.append("  PO total: " + fmt(v["order_total"]))
        inv = 7000 + rint(seed, "iv%d" % i, 5000)
        out.append("VENDOR INVOICE %d from %s" % (inv, v["name"]))
        out.append("  shipped: " + rchoice(seed, "ic%d" % i, ITEMS))
        out.append("  invoice amount: " + fmt(v["invoiced_total"]))
        out.append("")
    c = f["client"]
    out.append("FAMILY ACCOUNT CARD - " + c["name"])
    out.append("  service charges billed: " + fmt(c["charges"]))
    out.append("  payments received: " + fmt(c["payments"]))
    return "\n".join(out)


def tpl_register(f, seed):
    out = ["PURCHASING REGISTER " + gen_date(seed, "d1"), "Order No | Supplier | Ordered amount"]
    for i, v in enumerate(f["vendors"]):
        po = 3100 + rint(seed, "rp%d" % i, 4000)
        out.append("%d | %s | %s" % (po, v["name"], fmt(v["order_total"])))
    out.append("")
    out.append("INVOICE RECONCILIATION SHEET")
    out.append("Invoice | Supplier | Invoiced amount")
    for i, v in enumerate(f["vendors"]):
        iv = 6200 + rint(seed, "ri%d" % i, 4000)
        out.append("%d | %s | %s" % (iv, v["name"], fmt(v["invoiced_total"])))
    c = f["client"]
    out.append("")
    out.append("RECEIVABLES LEDGER - " + c["name"])
    out.append("charges posted: " + fmt(c["charges"]))
    out.append("payments applied: " + fmt(c["payments"]))
    return "\n".join(out)


def tpl_statements(f, seed):
    out = []
    for i, v in enumerate(f["vendors"]):
        out.append("STATEMENT OF ACCOUNT")
        out.append("Vendor: " + v["name"])
        out.append("  Merchandise ordered (PO total): " + fmt(v["order_total"]))
        out.append("  Amount invoiced: " + fmt(v["invoiced_total"]))
        out.append("")
    c = f["client"]
    out.append("FAMILY BILLING STATEMENT - " + c["name"])
    out.append("  Total service charges: " + fmt(c["charges"]))
    out.append("  Total payments: " + fmt(c["payments"]))
    return "\n".join(out)


def tpl_narrative(f, seed):
    out = ["On " + gen_date(seed, "d3") + " the home placed orders with its suppliers."]
    for i, v in enumerate(f["vendors"]):
        po = 5100 + rint(seed, "np%d" % i, 4000)
        iv = 8100 + rint(seed, "ni%d" % i, 4000)
        out.append("%s was sent purchase order %d for %s; the order came to %s." % (v["name"], po, rchoice(seed, "ni2%d" % i, ITEMS), fmt(v["order_total"])))
        out.append("Their invoice %d, logged %s, billed %s for the shipment." % (iv, gen_date(seed, "nd%d" % i), fmt(v["invoiced_total"])))
    c = f["client"]
    out.append("The %s account shows service charges of %s for the period, against payments of %s received from the family." % (c["name"], fmt(c["charges"]), fmt(c["payments"])))
    return "\n".join(out)


def tpl_log(f, seed):
    out = ["DELIVERY AND BILLING LOG " + gen_date(seed, "d4")]
    for i, v in enumerate(f["vendors"]):
        out.append("%s | ordered %s | invoiced %s" % (v["name"], fmt(v["order_total"]), fmt(v["invoiced_total"])))
    c = f["client"]
    out.append("")
    out.append("Client account " + c["name"] + ": charges " + fmt(c["charges"]) + ", payments " + fmt(c["payments"]))
    return "\n".join(out)


def tpl_bundle(f, seed):
    out = ["INVOICE BUNDLE WITH REMITTANCE SUMMARY", "Filed " + gen_date(seed, "d5"), ""]
    for i, v in enumerate(f["vendors"]):
        iv = 9100 + rint(seed, "bi%d" % i, 4000)
        po = 2100 + rint(seed, "bp%d" % i, 4000)
        out.append("Invoice %d - %s" % (iv, v["name"]))
        out.append("  against PO %d, merchandise ordered total " % po + fmt(v["order_total"]))
        out.append("  this invoice billed " + fmt(v["invoiced_total"]))
        out.append("")
    c = f["client"]
    out.append("Client summary - " + c["name"])
    out.append("  charges this cycle " + fmt(c["charges"]))
    out.append("  payments received " + fmt(c["payments"]))
    return "\n".join(out)


TEMPLATES = [tpl_packet, tpl_register, tpl_statements, tpl_narrative, tpl_log, tpl_bundle]


def seeded_shuffle(seed, seq):
    seq = list(seq)
    for i in range(len(seq) - 1, 0, -1):
        j = rint(seed, "sh%d" % i, i + 1)
        seq[i], seq[j] = seq[j], seq[i]
    return seq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n = args.per_task
    order = seeded_shuffle(seed, list(range(len(TEMPLATES))))
    for i in range(n):
        rowseed = seed + "-" + str(i)
        facts = make_facts(rowseed)
        tpl = TEMPLATES[order[i % len(order)]]
        inp = tpl(facts, rowseed)
        rid = "v-" + digest(seed, "id%d" % i).hex()[:12]
        row = {"id": rid, "sample_no": SAMPLE_NO, "input": inp, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
