import argparse
import hashlib
import json

CUES = {
    "china": ["made in china", "origin: china", "cn origin"],
    "vietnam": ["made in vietnam", "origin: vietnam", "vn origin"],
    "mexico": ["made in mexico", "origin: mexico", "mx origin"],
    "canada": ["made in canada", "origin: canada", "ca origin"],
    "other": ["origin: other", "made in other"],
}

PRODUCTS = [
    ("Cotton knit sweaters", "6110200079", 16.5),
    ("Cotton t-shirts", "6109100012", 16.5),
    ("Steel hex bolts", "7318150000", 0.0),
    ("Stainless steel cookware", "7323930090", 2.0),
    ("Ceramic dinner plates", "6911100025", 26.0),
    ("LED desk lamps", "9405420060", 3.9),
    ("Plastic storage bins", "3924100040", 3.4),
    ("Leather work gloves", "4203291800", 12.6),
    ("Rubber door mats", "4016911050", 2.5),
    ("Wooden picture frames", "4414009000", 3.2),
    ("Bicycle helmets", "6506100030", 0.0),
    ("Lithium battery packs", "8507600020", 3.4),
    ("Aluminum ladders", "7616994000", 2.5),
    ("Cordless power drills", "8467210040", 0.0),
    ("Women's cotton blouses", "6206400010", 14.9),
    ("Leather handbags", "4202221500", 16.0),
    ("Rubber footwear", "6402991805", 6.0),
    ("Glass food jars", "7010902000", 3.0),
    ("Ceramic floor tiles", "6907210010", 8.5),
    ("Wool blankets", "6301200000", 8.0),
    ("Office chairs", "9401390000", 0.0),
    ("Toy building blocks", "9503007000", 0.0),
    ("Copper pipe fittings", "7412200030", 3.0),
    ("Frozen shrimp", "0306173000", 1.5),
    ("Olive oil in tins", "1509200000", 5.25),
    ("Bamboo cutting boards", "4421999700", 3.3),
    ("Electric kettles", "8516710040", 2.7),
    ("Cotton bed sheets", "6302210010", 6.9),
    ("Plywood panels", "4412339100", 8.0),
    ("Vinyl flooring planks", "3918101000", 5.3),
    ("Wire rope", "7312100000", 5.8),
    ("Garden hand tools", "8201400000", 4.0),
]
VARS = ["", "", "", " (bulk)", " - assorted", " retail packed", " size run"]
IMP1 = ["Harbor", "Summit", "Cedar", "Northwind", "Blue Ridge", "Lakeside", "Ironwood",
        "Pioneer", "Maple", "Coastal", "Granite", "Redwood", "Falcon", "Juniper"]
IMP2 = ["Supply Co", "Imports LLC", "Trading Inc", "Distribution", "Home Goods Ltd",
        "Outfitters", "Wholesale Corp", "Merchants Group"]
SELLERS = ["Pearl River Export Co, Guangzhou", "Delta Garment Works, Ho Chi Minh City",
           "Sierra Industrial SA, Monterrey", "Northern Timber Ltd, Vancouver",
           "Bayview Trading GmbH, Hamburg", "Lotus Manufacturing Co, Hanoi",
           "Eastgate Components, Istanbul", "Kestrel Foods SpA, Genoa"]
PORTS = ["Long Beach", "Savannah", "Newark", "Laredo", "Seattle", "Houston"]
CURS = ["USD", "USD", "USD", "USD", "EUR", "CAD", "GBP", "AUD"]
TERMS = {"FOB": "free on board", "CIF": "cost insurance freight", "FCA": "free carrier",
         "DAP": "delivered at place"}
ORIGS = ["china"] * 3 + ["vietnam"] * 2 + ["mexico"] * 2 + ["canada"] + ["other"] * 2
KEYS = ["line_no", "description", "hts_code", "value", "base_duty_rate",
        "additional_tariff_rate", "origin"]


class R:
    def __init__(self, seed, tag):
        self.seed = seed
        self.tag = tag
        self.k = 0

    def u(self, n):
        self.k += 1
        d = hashlib.sha256(f"{self.seed}-{self.tag}-{self.k}".encode()).digest()
        return int.from_bytes(d[:8], "big") % n

    def c(self, seq):
        return seq[self.u(len(seq))]

    def b(self):
        return self.u(2) == 0


def fmt_i(n, comma):
    return f"{n:,}" if comma else str(n)


def fmt_c(cents, comma):
    w, f = divmod(cents, 100)
    ws = f"{w:,}" if comma else str(w)
    return ws if f == 0 else f"{ws}.{f:02d}"


def unit_t(cents, comma):
    w, f = divmod(cents, 100)
    ws = f"{w:,}" if comma else str(w)
    return f"{ws}.{f:02d}"


def rt(x, word):
    n = int(x) if x == int(x) else x
    return f"{n} percent" if word else f"{n}%"


def build_ctx(seed, i):
    r = R(seed, i)
    c = {"r": r}
    c["cur"] = r.c(CURS)
    ref = r.c(["SHP", "ENT", "BOL", "CI", "IMP", "FWD"]) + "-" + str(10000 + r.u(89999))
    if r.u(5) == 0:
        ref += r.c(["-A", "-B", "-X"])
    c["ref"] = ref
    imp = r.c(IMP1) + " " + r.c(IMP2)
    c["imp"] = imp
    c["imp_p"] = imp + r.c(["", "", "", ", US", " (US)"])
    c["inv"] = "INV-" + str(1000 + r.u(98999))
    c["po"] = "PO-" + str(10000 + r.u(89999))
    c["date"] = f"2024-{1 + r.u(12):02d}-{1 + r.u(28):02d}"
    c["seller"] = r.c(SELLERS)
    c["port"] = r.c(PORTS)
    c["comma"] = r.b()
    c["abbr"] = r.b()
    c["word"] = r.u(4) == 0
    c["first"] = r.u(3) == 0
    tcode = r.c(list(TERMS))
    c["terms"] = tcode if c["abbr"] else TERMS[tcode]
    c["qty_l"] = "Qty" if c["abbr"] else "Quantity"
    c["po_l"] = "PO" if c["abbr"] else "Purchase order"
    c["hts_l"] = "HTS" if c["abbr"] else "Tariff code"
    c["L"] = {
        "ref": r.c(["Shipment ref", "Shp ref", "Entry ref", "File ref"]),
        "imp": r.c(["Importer of record", "IOR", "Consignee (importer)", "Buyer of record"]),
        "val": r.c(["Line value", "Amount", "Dutiable value", "Ext value"]),
        "base": r.c(["General rate", "Base duty", "MFN rate", "Col 1 general"]),
        "add": r.c(["Add'l tariff", "Additional tariff", "Surcharge", "Section tariff"]),
    }
    c["title"] = r.c(["COMMERCIAL INVOICE", "Invoice and entry worksheet", "Customs entry worksheet"])
    c["fr"] = fmt_i(200 + r.u(3800), c["comma"])
    surch = {
        "china": r.c([7.5, 10.0, 15.0, 25.0, 25.0, 25.0]),
        "vietnam": r.c([0.0, 0.0, 10.0, 20.0]),
        "mexico": r.c([0.0, 0.0, 0.0, 25.0]),
        "canada": r.c([0.0, 0.0, 10.0]),
        "other": r.c([0.0, 0.0, 10.0]),
    }
    c["surch"] = surch
    nl = r.c([1, 2, 2, 3, 3, 4, 5])
    step = 10 if r.u(5) == 0 else 1
    lines = []
    used = []
    for k in range(nl):
        if used and r.u(6) == 0:
            prod = r.c(used)
        else:
            prod = PRODUCTS[r.u(len(PRODUCTS))]
        used.append(prod)
        regime = r.u(3)
        if regime == 0:
            qty = 100 + r.u(8900)
            uc = 50 + r.u(3000)
        elif regime == 1:
            qty = 10 + r.u(490)
            uc = 2000 + r.u(40000)
        else:
            qty = 1 + r.u(30)
            uc = 150000 + r.u(4400000)
        vc = qty * uc
        value = vc // 100 if vc % 100 == 0 else round(vc / 100, 2)
        org = r.c(ORIGS)
        lines.append({
            "line_no": (k + 1) * step,
            "description": prod[0] + r.c(VARS),
            "hts_code": prod[1],
            "value": value,
            "base_duty_rate": float(prod[2]),
            "additional_tariff_rate": float(surch[org]),
            "origin": org,
            "qty": qty, "uc": uc, "vc": vc,
            "cue": r.c(CUES[org]),
        })
    c["lines"] = lines
    return c


def uniq_hts(c):
    seen = []
    for l in c["lines"]:
        if (l["hts_code"], l["base_duty_rate"]) not in seen:
            seen.append((l["hts_code"], l["base_duty_rate"]))
    return seen


def lay_a(c):
    r = c["r"]
    L = c["L"]
    cm = c["comma"]
    word = c["word"]
    head = f"{c['title']}   No. {c['inv']}   Date {c['date']}"
    imp_line = f"{L['imp']}: {c['imp_p']}"
    ref_line = f"{L['ref']}: {c['ref']}   {c['po_l']}: {c['po']}"
    sel = f"Seller: {c['seller']}   Terms: {c['terms']}   Currency: {c['cur']}   Port: {c['port']}"
    if c["first"]:
        out = [f"{c['imp_p']}  -  {head}", ref_line, sel]
    elif r.b():
        out = [head, ref_line, imp_line, sel]
    else:
        out = [head, imp_line, ref_line, sel]
    cols = {
        "ln": ("Ln", lambda l: str(l["line_no"])),
        "desc": ("Description", lambda l: l["description"]),
        "hts": (c["hts_l"], lambda l: l["hts_code"]),
        "qty": (c["qty_l"], lambda l: fmt_i(l["qty"], cm)),
        "unit": ("Unit price", lambda l: unit_t(l["uc"], cm)),
        "val": (f"{L['val']} ({c['cur']})", lambda l: fmt_c(l["vc"], cm)),
        "org": ("Origin", lambda l: l["cue"]),
        "add": (L["add"], lambda l: rt(l["additional_tariff_rate"], word)),
    }
    order = r.c([
        ["ln", "desc", "hts", "qty", "unit", "val", "org", "add"],
        ["ln", "hts", "desc", "org", "qty", "val", "add"],
        ["ln", "desc", "org", "hts", "val", "add", "qty"],
    ])
    out.append("")
    out.append(" | ".join(cols[k][0] for k in order))
    for l in c["lines"]:
        out.append(" | ".join(cols[k][1](l) for k in order))
    out.append("")
    out.append(f"Freight and insurance billed separately: {c['fr']} {c['cur']} (not dutiable)")
    out.append("")
    out.append(f"TARIFF SCHEDULE EXCERPT - general duty column")
    out.append(f"{c['hts_l']} | Unit | {L['base']}")
    for h, b in uniq_hts(c):
        out.append(f"{h} | {r.c(['no.', 'kg', 'doz.', 'pcs'])} | {rt(b, word)}")
    out.append("Fees (MPF, harbor maintenance) are handled on a separate worksheet.")
    return "\n".join(out)


def lay_b(c):
    r = c["r"]
    L = c["L"]
    cm = c["comma"]
    word = c["word"]
    n = len(c["lines"])
    if c["first"]:
        intro = (f"{c['imp_p']} asked us to work out the duties on shipment {c['ref']}, invoiced in "
                 f"{c['cur']} on {c['date']} against {c['po_l']} {c['po']}. ")
    else:
        intro = (f"Broker file note, {c['date']}: shipment {c['ref']} is invoiced in {c['cur']} under "
                 f"{c['po_l']} {c['po']}. The importer of record is {c['imp_p']}. ")
    intro += (f"The seller is {c['seller']}, terms are {c['terms']}, and the goods enter at "
              f"{c['port']}. The invoice has {n} line{'s' if n != 1 else ''}.")
    parts = [intro]
    for l in c["lines"]:
        d = {
            "n": l["line_no"], "desc": l["description"], "hts": l["hts_code"],
            "q": fmt_i(l["qty"], cm), "u": unit_t(l["uc"], cm), "v": fmt_c(l["vc"], cm),
            "cue": l["cue"], "b": rt(l["base_duty_rate"], word),
            "a": rt(l["additional_tariff_rate"], word), "cur": c["cur"],
        }
        t = r.u(3)
        if t == 0:
            s = ("Line {n} is {desc} under {hts_l} {hts}: {q} units at {u} each, a line value of {v} "
                 "({cue}). The tariff schedule lists a general rate of {b} for it, and the additional "
                 "tariff for that origin is {a}.")
        elif t == 1:
            s = ("On line {n} we have {q} units of {desc} ({cue}), classified {hts}, with a dutiable "
                 "value of {cur} {v}. General duty is {b}; the extra tariff is {a}.")
        else:
            s = ("{desc} (line {n}, {hts_l} {hts}) carries a value of {v} {cur} ({cue}); its base duty "
                 "rate in the excerpt is {b} and the additional tariff on that origin is {a}.")
        d["hts_l"] = c["hts_l"]
        parts.append(s.format(**d))
    parts.append(f"Freight and insurance of {c['fr']} {c['cur']} are billed separately and are not part "
                 "of the dutiable value. Merchandise processing and harbor fees are out of scope for this worksheet.")
    return " ".join(parts)


def lay_c(c):
    r = c["r"]
    L = c["L"]
    cm = c["comma"]
    word = c["word"]
    out = []
    if c["first"]:
        out.append(f"{c['imp_p']} entry packet, {c['date']}")
    else:
        out.append(f"ENTRY PACKET {c['date']}")
    out.append("")
    out.append("=== Doc 1: Invoice header ===")
    out.append(f"Invoice No. {c['inv']} dated {c['date']}")
    out.append(f"{L['ref']}: {c['ref']}")
    if not c["first"]:
        out.append(f"{L['imp']}: {c['imp_p']}")
    out.append(f"{c['po_l']} {c['po']}; terms {c['terms']}; port of entry {c['port']}")
    out.append(f"Invoice currency: {c['cur']}; seller {c['seller']}")
    out.append("")
    out.append("=== Doc 2: Invoice lines ===")
    v = r.u(2)
    for l in c["lines"]:
        val = fmt_c(l["vc"], cm)
        q = fmt_i(l["qty"], cm)
        if v == 0:
            out.append(f"Line {l['line_no']}: {l['description']}; {c['hts_l']} {l['hts_code']}; "
                       f"{c['qty_l']} {q} @ {unit_t(l['uc'], cm)}; {L['val']} {val}; {l['cue']}")
        else:
            out.append(f"{l['line_no']}) {l['description']} [{l['cue']}] - {l['hts_code']} - "
                       f"{L['val'].lower()} {val} {c['cur']} ({q} units)")
    out.append("")
    out.append("=== Doc 3: Tariff schedule excerpt (general rates) ===")
    sv = r.u(2)
    for h, b in uniq_hts(c):
        if sv == 0:
            out.append(f"{h}  {L['base'].lower()} {rt(b, word)}")
        else:
            out.append(f"{c['hts_l']} {h}: {rt(b, word)} ad valorem")
    out.append("")
    out.append("=== Doc 4: Notice - additional tariffs by origin (added on top of the general rate) ===")
    s = c["surch"]
    out.append(f"China: {rt(s['china'], word)}")
    out.append(f"Vietnam: {rt(s['vietnam'], word)}")
    out.append(f"Mexico: {rt(s['mexico'], word)}")
    out.append(f"Canada: {rt(s['canada'], word)}")
    out.append(f"All other origins: {rt(s['other'], word)}")
    out.append("")
    out.append("=== Doc 5: Broker note ===")
    out.append(f"Freight and insurance {c['fr']} {c['cur']} billed separately, not dutiable. "
               "Fees are on another worksheet.")
    return "\n".join(out)


def make_row(seed, i):
    c = build_ctx(seed, i)
    lay = (i + seed) % 3
    text = [lay_a, lay_b, lay_c][lay](c)
    facts = {
        "shipment_ref": c["ref"],
        "importer": c["imp"],
        "currency": c["cur"],
        "lines": [{k: l[k] for k in KEYS} for l in c["lines"]],
    }
    return {"id": f"d-s{seed}-t167-{i:02d}", "sample_no": 167, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(make_row(a.seed, i)))


if __name__ == "__main__":
    main()
