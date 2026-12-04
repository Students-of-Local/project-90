import argparse
import hashlib
import json
import sys

SAMPLE_NO = 167

ORIGINS = ["china", "vietnam", "mexico", "canada", "other"]
CUES = {
    "china": ["made in china", "origin: china", "cn origin"],
    "vietnam": ["made in vietnam", "origin: vietnam", "vn origin"],
    "mexico": ["made in mexico", "origin: mexico", "mx origin"],
    "canada": ["made in canada", "origin: canada", "ca origin"],
    "other": ["origin: other", "made in other"],
}

IMPORTERS = [
    "Northline Mercantile", "Field and Rowan LLC", "Kepler Outfitters",
    "Marrow Textile Group", "Sable Hardware Inc", "Westbridge Components",
    "Lumen Home Goods", "Cedar and Pike Trading", "Oakmont Industrial Supply",
    "Vesper Foods Import", "Bramble Glassworks", "Quill Paper Goods",
    "Harrow Machine Tools", "Plover Outdoor Co", "Dune Ceramics LLC",
]
SELLERS = [
    "Red Lantern Loom Mill", "Blue Heron Bolt Works", "Copper Kiln Tile House",
    "North Wharf Fastener Plant", "Low Street Textile Loft", "Iron Gate Cookware Foundry",
    "Soft Harbor Glove Atelier", "Green Crate Produce Pack", "Small Bell Hinge Shop",
    "Quiet Bend Paper Atelier",
]
PORTS = [
    "Savannah", "Newark", "Houston", "Tacoma",
    "Charleston", "Norfolk", "Oakland", "Baltimore",
]
VESSELS = [
    "Pacific Tern", "Cedar Mariner", "Northlight", "Amber Quay",
    "Silver Heron", "Bright Canal", "Lowland Star", "June Harbor",
]
INCOTERMS = ["FOB", "CIF", "CFR", "EXW", "FCA"]
CLERKS = [
    "Eden Pell", "Noah Okonkwo", "Mina Sato", "Ada Brennan",
    "Luca Duarte", "Soren Ivers", "Cora Navarro", "Priya Holst",
]
GOODS = [
    "Cotton knit sweaters", "Steel machine bolts", "Ceramic floor tiles",
    "Wool area rugs", "Leather work gloves", "Aluminum window frames",
    "Cast iron cookware", "Cotton bed linens", "Porcelain dinner plates",
    "Rubber conveyor belts", "Glass laboratory beakers", "Woven dress shirts",
    "Copper pipe fittings", "Nylon rope coils", "Kraft paper sacks",
    "Stainless mixing bowls", "Oak veneer panels", "Plastic bottle preforms",
    "Bicycle gear cables", "Solar garden lanterns", "Frozen pollock fillets",
    "Dry pet kibble", "Linen table runners", "Brass cabinet hinges",
]
VALUES = [
    "480", "1260", "2450", "3675", "4800", "7320", "9680", "12450",
    "18750", "24300", "36840", "51225", "64000", "87500", "126400",
    "248750", "512000", "1540", "28600", "44780", "73325", "9900",
    "1485.5", "9025.25", "15750.75", "640.5", "22040.25", "67310.5",
]
BASES = [
    "2.5", "3.5", "4.5", "5", "6.5", "7.5", "8.5",
    "10", "12.5", "16.5", "20", "25", "32.5",
]
ADDS = ["2.5", "5", "7.5", "10", "15", "20", "25"]
MARKS = [
    "morning entry board", "wharf clerk correction", "importer review copy",
    "broker desk jacket", "night release packet", "classification query file",
    "pre-file worksheet", "arrival folder", "post-entry check",
    "remote filing bundle",
]
EXTRA = [
    "alpha", "bravo", "cedar", "delta", "ember",
    "flint", "grove", "harbor", "ivory", "juniper",
]
PREFIXES = ["SHP", "CI", "BKG", "ENT", "AWB", "MSC", "KLN", "HBL", "PXL", "REF"]
NOTES = [
    "linen scraps", "spare gaskets", "sample swatches",
    "empty pallets", "loose hangers", "spare labels",
]
# line numbers, index of a zero base rate, index of a zero additional rate (-1 if none)
PLANS = [
    ([1, 2, 3], -1, 1),
    ([2, 3], -1, -1),
    ([10, 20, 30, 40], 0, 3),
    ([1], -1, -1),
    ([100, 200, 300, 400, 500], -1, 2),
    ([4, 5, 6], -1, -1),
    ([7, 8], -1, 0),
    ([11, 12, 13, 16], 1, -1),
    ([21], -1, -1),
    ([30, 31, 32], 2, 0),
]


class Bag:
    def __init__(self, seed, n):
        self.h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.buf = bytearray(self.h)
        self.at = 0

    def _more(self):
        self.h = hashlib.sha256(self.h).digest()
        self.buf.extend(self.h)

    def integer(self, mod):
        while self.at + 8 > len(self.buf):
            self._more()
        val = int.from_bytes(self.buf[self.at:self.at + 8], "big")
        self.at += 8
        return val % mod


def comma_int(text):
    sign = ""
    if text.startswith("-"):
        sign = "-"
        text = text[1:]
    parts = []
    rest = text
    while rest:
        parts.append(rest[-3:])
        rest = rest[:-3]
    return sign + ",".join(reversed(parts))


def amount_text(body):
    if "." in body:
        whole, frac = body.split(".", 1)
        return "%s.%s" % (comma_int(whole), frac)
    return comma_int(body)


def rate_text(body, use_word):
    if use_word:
        return body + " percent"
    return body + "%"


def fact_num(body):
    if "." in body:
        return float(body)
    return int(body)


def pick_free(bag, pool, banned):
    tries = 0
    while tries < 16:
        body = pool[bag.integer(len(pool))]
        tries += 1
        if body not in banned:
            return body
    for body in pool:
        if body not in banned:
            return body
    extra = 41 + len(banned)
    while str(extra) in banned:
        extra += 1
    return str(extra)


def make_hts(bag, used):
    while True:
        code = "%010d" % (1000000000 + bag.integer(9000000000))
        if code not in used:
            used.add(code)
            return code


def show_cue(cue, style):
    if style == 1:
        return cue.upper()
    if style == 2:
        return cue[0].upper() + cue[1:]
    return cue


def ban_body(banned, body):
    whole = body.split(".", 1)[0]
    banned.add(int(whole))


def aux_number(bag, low, span, banned):
    n = low + bag.integer(span)
    guard = 0
    while n in banned and guard < 40:
        n += 1
        guard += 1
    return n


def marker_for(i):
    base = "Pile " + MARKS[i % 10]
    cycle = i // 10
    if cycle == 0:
        return base
    return base + " " + EXTRA[cycle % 10] + " folio"


def row_id(i):
    body = "167-%02d" % i if i < 100 else "167-%d" % i
    if len(body) > 40:
        body = "167-" + hashlib.sha256(str(i).encode()).hexdigest()[:20]
    return "v-" + body


def templates():
    labels = [
        {"item": "item", "goods": "goods", "heading": "heading", "entered": "entered",
         "cartons": "cartons", "kilograms": "kilograms", "mark": "mark",
         "general": "general column", "surcharge": "surcharge column"},
        {"item": "piece", "goods": "article", "heading": "schedule", "entered": "tendered",
         "cartons": "boxes", "kilograms": "kilos", "mark": "origin-mark",
         "general": "mfn column", "surcharge": "additional column"},
        {"item": "seq", "goods": "article", "heading": "sched", "entered": "amt",
         "cartons": "cartons", "kilograms": "kilograms", "mark": "mark",
         "general": "gen column", "surcharge": "sur column"},
        {"item": "entry", "goods": "merchandise", "heading": "classification", "entered": "billed",
         "cartons": "cases", "kilograms": "net-kilos", "mark": "source-mark",
         "general": "duty column", "surcharge": "added column"},
        {"item": "serial", "goods": "cargo", "heading": "code", "entered": "payable",
         "cartons": "crates", "kilograms": "mass-kilos", "mark": "origin-stamp",
         "general": "ordinary column", "surcharge": "tariff column"},
        {"item": "row", "goods": "product", "heading": "statistical", "entered": "invoiced",
         "cartons": "packs", "kilograms": "scale-kilos", "mark": "place-mark",
         "general": "ordinary column", "surcharge": "chapter column"},
        {"item": "slot", "goods": "commodity", "heading": "harmonized", "entered": "commercial",
         "cartons": "bundles", "kilograms": "weight-kilos", "mark": "locale-mark",
         "general": "column-general", "surcharge": "column-extra"},
        {"item": "position", "goods": "wares", "heading": "file-code", "entered": "extended",
         "cartons": "parcels", "kilograms": "kilo-weight", "mark": "region-mark",
         "general": "general-rate column", "surcharge": "extra-rate column"},
        {"item": "unit", "goods": "material", "heading": "bond-code", "entered": "paper",
         "cartons": "coils", "kilograms": "sack-kilos", "mark": "supply-mark",
         "general": "ordinary column", "surcharge": "bulletin column"},
        {"item": "lot", "goods": "stock", "heading": "customs-code", "entered": "figure",
         "cartons": "bundles", "kilograms": "drum-kilos", "mark": "source-stamp",
         "general": "ordinary-rate column", "surcharge": "added-rate column"},
    ]
    orders = [
        ["item", "goods", "heading", "entered", "cartons", "kilograms", "mark"],
        ["mark", "item", "goods", "entered", "heading", "cartons", "kilograms"],
        ["heading", "goods", "item", "mark", "entered", "kilograms", "cartons"],
        ["goods", "mark", "entered", "item", "heading", "cartons", "kilograms"],
        ["entered", "mark", "goods", "heading", "item", "kilograms", "cartons"],
        ["cartons", "item", "mark", "goods", "heading", "entered", "kilograms"],
        ["kilograms", "mark", "heading", "goods", "item", "entered", "cartons"],
        ["mark", "heading", "item", "entered", "goods", "cartons", "kilograms"],
        ["goods", "item", "mark", "entered", "heading", "kilograms", "cartons"],
        ["heading", "mark", "cartons", "goods", "item", "kilograms", "entered"],
    ]
    asks = [
        "Assess the duty payment from the general column and the tariff payment from the surcharge column. This shipment owes both. A neighbor heading is not invoiced and stays off the entry.",
        "Figure the duty payment and the tariff payment owed on this shipment. Duty follows the mfn column and the tariff follows the additional column. Skip a neighbor that is not invoiced.",
        "Read the duty payment from the gen column and the tariff payment from the sur column. The shipment owes both. Rows tagged not invoiced are left out.",
        "Calculate what this shipment owes for the duty payment and for the tariff payment. Use the duty column for duty and the added column for the tariff. Headings marked not invoiced are not part of the shipment.",
        "The duty payment and the tariff payment are both owed on this shipment. Match each heading to the ordinary column for duty and to the tariff column for the tariff. A neighbor row is not invoiced.",
        "Warehouse copy for the broker. Compute the duty payment and the tariff payment this shipment owes. Ordinary column supplies duty. Chapter column supplies the tariff. Not invoiced neighbors stay out.",
        "Arrival set. The duty payment comes from the column-general and the tariff payment comes from the column-extra. Together they are what the shipment owes. Ignore a heading that is not invoiced.",
        "Spreadsheet for the entry. Duty payment from the general-rate column, tariff payment from the extra-rate column, both owed on the shipment. Drop rows that say not invoiced.",
        "Urgent release. Calculate the duty payment and the tariff payment owed on this shipment from the columns below. Ordinary column is duty. Bulletin column is the tariff. Neighbor headings are not invoiced.",
        "Correction copy. Recompute the duty payment and the tariff payment the shipment owes. Duty is the ordinary-rate column. The tariff is the added-rate column. Anything not invoiced is a neighbor and is excluded.",
    ]
    titles = [
        "BROKER JACKET", "ENTRY DESK MAIL", "FILING REGISTER", "CONSIGNEE LETTER",
        "CARGO RELEASE WORKSHEET", "WAREHOUSE RECEIPT", "ARRIVAL NOTICE",
        "SPREADSHEET DUMP", "URGENT RELEASE", "POST ENTRY CORRECTION",
    ]
    shapes = [
        "stack", "email", "book", "letter", "interleave",
        "blocks", "stack", "stack", "narrative", "stack",
    ]
    sections = [
        ["invoice", "general", "surcharge"],
        ["surcharge", "invoice", "general"],
        ["general", "surcharge", "invoice"],
        ["invoice", "surcharge", "general"],
        [],
        [],
        ["general", "invoice", "surcharge"],
        ["invoice", "general", "surcharge"],
        [],
        ["surcharge", "general", "invoice"],
    ]
    seps = [" ", " ", " ", " ", " ", " ", " | ", " ; ", " ", " / "]
    invoice_heads = [
        "COMMERCIAL INVOICE ROWS", "QUOTED INVOICE", "INVOICE REGISTER", "LETTER INVOICE",
        "RELEASE LINES", "RECEIPT LINES", "ARRIVAL LINES", "SHEET LINES",
        "URGENT LINES", "CORRECTION LINES",
    ]
    general_heads = [
        "HTS GENERAL EXCERPT", "QUOTED MFN", "GENERAL REGISTER", "LETTER DUTY",
        "RELEASE GENERAL", "RECEIPT GENERAL", "ARRIVAL GENERAL", "SHEET GENERAL",
        "URGENT GENERAL", "CORRECTION GENERAL",
    ]
    surcharge_heads = [
        "SURCHARGE BULLETIN", "QUOTED EXTRA", "SURCHARGE REGISTER", "LETTER TARIFF",
        "RELEASE TARIFF", "RECEIPT TARIFF", "ARRIVAL EXTRA", "SHEET EXTRA",
        "URGENT TARIFF", "CORRECTION TARIFF",
    ]
    found = []
    for t in range(10):
        found.append({
            "t": t,
            "title": titles[t],
            "shape": shapes[t],
            "ask": asks[t],
            "labels": labels[t],
            "order": orders[t],
            "sections": sections[t],
            "sep": seps[t],
            "invoice_head": invoice_heads[t],
            "general_head": general_heads[t],
            "surcharge_head": surcharge_heads[t],
            "use_word": t % 2 == 1,
        })
    return found


TEMPLATES = templates()


def identity_lines(p):
    ref, imp, cur = p["ref"], p["importer"], p["currency"]
    seller, clerk = p["seller"], p["clerk"]
    vessel, port, inco = p["vessel"], p["port"], p["inco"]
    t = p["t"]
    if t == 0:
        return [
            "Clerk %s." % clerk,
            "Reference %s." % ref,
            "Consignee %s." % imp,
            "Seller %s." % seller,
            "Vessel %s bound for %s." % (vessel, port),
            "Term %s." % inco,
            "Settlement code %s." % cur,
        ]
    if t == 1:
        return [
            "From: %s" % clerk,
            "To: entry desk",
            "Subject: %s into %s" % (vessel, port),
            "Seller house %s sent reference %s." % (seller, ref),
            "The consignee printed on the invoice is %s." % imp,
            "Settlement code %s under term %s." % (cur, inco),
        ]
    if t == 2:
        return [
            "CODEBOOK",
            "buyer holds the consignee name.",
            "ccy holds the settlement code.",
            "ref holds the shipment reference.",
            "article holds the commercial description.",
            "sched holds the heading digits.",
            "amt holds the entered amount beside the settlement code.",
            "mark holds the origin phrase copied from the commercial invoice.",
            "gen holds the general duty percent for that heading.",
            "sur holds the additional tariff percent for that heading.",
            "A row marked not invoiced is a neighbor and is not part of the shipment.",
            "Buyer %s." % imp,
            "Ccy %s." % cur,
            "Ref %s." % ref,
            "Seller %s." % seller,
            "Clerk %s." % clerk,
            "Vessel %s." % vessel,
            "Port %s." % port,
            "Term %s." % inco,
        ]
    if t == 3:
        return [
            "Dear file room,",
            "I am %s and I am writing up reference %s." % (clerk, ref),
            "The consignee is %s." % imp,
            "Seller %s loaded %s for %s under %s." % (seller, vessel, port, inco),
            "Settlement code %s." % cur,
        ]
    if t == 4:
        return [
            "Release clerk %s." % clerk,
            "File reference %s." % ref,
            "Consignee %s." % imp,
            "Seller %s." % seller,
            "Carrier %s." % vessel,
            "Discharge %s." % port,
            "Incoterm %s." % inco,
            "Settlement code %s." % cur,
        ]
    if t == 5:
        return [
            "Warehouse clerk %s logged reference %s." % (clerk, ref),
            "Consignee on the receipt is %s." % imp,
            "Shipper %s." % seller,
            "Arriving %s at %s." % (vessel, port),
            "Term %s." % inco,
            "Settlement code %s." % cur,
        ]
    if t == 6:
        return [
            "Notice clerk %s." % clerk,
            "Header reference %s." % ref,
            "Notify consignee %s." % imp,
            "Shipper %s." % seller,
            "Vessel %s." % vessel,
            "Terminal %s." % port,
            "Sale term %s." % inco,
            "Settlement code %s." % cur,
        ]
    if t == 7:
        return [
            "Tab clerk %s." % clerk,
            "Header reference %s." % ref,
            "Buyer %s." % imp,
            "Vendor %s." % seller,
            "Carrier %s." % vessel,
            "Terminal %s." % port,
            "Term %s." % inco,
            "Ccy %s." % cur,
        ]
    if t == 8:
        return [
            "Desk %s rushed reference %s." % (clerk, ref),
            "Consignee %s." % imp,
            "Shipper %s." % seller,
            "Vessel %s into %s." % (vessel, port),
            "Term %s." % inco,
            "Settlement code %s." % cur,
        ]
    return [
        "Correction clerk %s." % clerk,
        "Header reference %s." % ref,
        "Importer of record %s." % imp,
        "Shipper %s." % seller,
        "Vessel %s." % vessel,
        "Port %s." % port,
        "Term %s." % inco,
        "Money code %s." % cur,
    ]


def field_text(p, key, ln):
    lab = p["labels"]
    if key == "item":
        return "%s %s" % (lab["item"], ln["line_no"])
    if key == "goods":
        return "%s %s" % (lab["goods"], ln["description"])
    if key == "heading":
        return "%s %s" % (lab["heading"], ln["hts"])
    if key == "entered":
        return "%s %s %s" % (lab["entered"], p["currency"], ln["amount"])
    if key == "cartons":
        return "%s %s" % (lab["cartons"], ln["qty"])
    if key == "kilograms":
        return "%s %s" % (lab["kilograms"], ln["wt"])
    if key == "mark":
        return "%s %s" % (lab["mark"], ln["cue"])
    raise KeyError(key)


def real_general(p, ln):
    if p["shape"] == "book":
        return "sched %s article %s gen column %s" % (ln["hts"], ln["description"], ln["base"])
    lab = p["labels"]
    return "%s %s %s %s %s %s" % (
        lab["heading"], ln["hts"], lab["goods"], ln["description"], lab["general"], ln["base"])


def real_surcharge(p, ln):
    if p["shape"] == "book":
        return "sched %s mark %s sur column %s" % (ln["hts"], ln["cue"], ln["add"])
    lab = p["labels"]
    return "%s %s %s %s %s %s" % (
        lab["heading"], ln["hts"], lab["mark"], ln["cue"], lab["surcharge"], ln["add"])


def decoy_general(p, d):
    if p["shape"] == "book":
        return "sched %s neighbor %s not invoiced gen column %s" % (d["hts"], d["note"], d["base"])
    lab = p["labels"]
    return "%s %s neighbor %s not invoiced %s %s" % (
        lab["heading"], d["hts"], d["note"], lab["general"], d["base"])


def decoy_surcharge(p, d):
    if p["shape"] == "book":
        return "sched %s neighbor %s not invoiced sur column %s" % (d["hts"], d["note"], d["add"])
    lab = p["labels"]
    return "%s %s neighbor %s not invoiced %s %s" % (
        lab["heading"], d["hts"], d["note"], lab["surcharge"], d["add"])


def invoice_rows(p):
    rows = [p["invoice_head"]]
    if p["shape"] == "book":
        for ln in p["lines"]:
            rows.append(
                "ref %s buyer %s ccy %s seq %s article %s sched %s amt %s %s mark %s cartons %s kilograms %s"
                % (p["ref"], p["importer"], p["currency"], ln["line_no"], ln["description"],
                   ln["hts"], p["currency"], ln["amount"], ln["cue"], ln["qty"], ln["wt"])
            )
        return rows
    for ln in p["lines"]:
        parts = [field_text(p, key, ln) for key in p["order"]]
        rows.append(p["sep"].join(parts))
    return rows


def rate_rows(p, kind, decoy_first):
    head = p["general_head"] if kind == "general" else p["surcharge_head"]
    if kind == "general":
        reals = [real_general(p, ln) for ln in p["lines"]]
        decoys = [decoy_general(p, d) for d in p["decoys"]]
    else:
        reals = [real_surcharge(p, ln) for ln in p["lines"]]
        decoys = [decoy_surcharge(p, d) for d in p["decoys"]]
    body = decoys + reals if decoy_first else reals + decoys
    return [head] + body


def interleave(p):
    rows = [p["invoice_head"]]
    for ln in p["lines"]:
        parts = [field_text(p, key, ln) for key in p["order"]]
        rows.append(p["sep"].join(parts))
        rows.append(real_general(p, ln))
        rows.append(real_surcharge(p, ln))
        rows.append("")
    rows.append("Neighbor headings not invoiced")
    for d in p["decoys"]:
        rows.append(decoy_general(p, d))
        rows.append(decoy_surcharge(p, d))
    return rows


def blocks(p):
    rows = [p["invoice_head"]]
    for ln in p["lines"]:
        for key in p["order"]:
            rows.append(field_text(p, key, ln))
        rows.append(real_general(p, ln))
        rows.append(real_surcharge(p, ln))
        rows.append("")
    rows.append("Neighbor headings not invoiced")
    for d in p["decoys"]:
        rows.append(decoy_general(p, d))
        rows.append(decoy_surcharge(p, d))
    return rows


def narrative(p):
    lab = p["labels"]
    rows = []
    for ln in p["lines"]:
        rows.append(
            "%s %s names %s under %s %s. The paper tenders %s %s. %s %s and %s %s. Origin stamp reads %s."
            % (lab["item"], ln["line_no"], ln["description"], lab["heading"], ln["hts"],
               p["currency"], ln["amount"], lab["cartons"], ln["qty"], lab["kilograms"], ln["wt"],
               ln["cue"])
        )
        rows.append(
            "%s %s for %s sits in the %s at %s."
            % (lab["heading"], ln["hts"], ln["description"], lab["general"], ln["base"])
        )
        rows.append(
            "%s %s where the mark reads %s sits in the %s at %s."
            % (lab["heading"], ln["hts"], ln["cue"], lab["surcharge"], ln["add"])
        )
        rows.append("")
    rows.append("Neighbor headings follow and are not invoiced.")
    for d in p["decoys"]:
        rows.append(
            "Neighbor %s under %s %s is not invoiced and sits in the %s at %s."
            % (d["note"], lab["heading"], d["hts"], lab["general"], d["base"])
        )
        rows.append(
            "Neighbor %s under %s %s is not invoiced and sits in the %s at %s."
            % (d["note"], lab["heading"], d["hts"], lab["surcharge"], d["add"])
        )
    return rows


def render(p):
    chunks = [p["marker"], p["title"], p["ask"]]
    chunks.extend(identity_lines(p))
    chunks.append("")
    shape = p["shape"]
    if shape == "interleave":
        chunks.extend(interleave(p))
    elif shape == "blocks":
        chunks.extend(blocks(p))
    elif shape == "narrative":
        chunks.extend(narrative(p))
    else:
        for name in p["sections"]:
            if name == "invoice":
                chunks.extend(invoice_rows(p))
            elif name == "general":
                chunks.extend(rate_rows(p, "general", p["t"] % 2 == 0))
            else:
                chunks.extend(rate_rows(p, "surcharge", p["t"] % 2 == 1))
            chunks.append("")
    return "\n".join(chunks).strip() + "\n"


def build_row(seed, i):
    bag = Bag(seed, i)
    t = i % 10
    spec = dict(TEMPLATES[t])
    line_nos, zero_base, zero_add = PLANS[t]
    k = len(line_nos)
    use_word = spec["use_word"]
    importer = IMPORTERS[bag.integer(len(IMPORTERS))]
    currency = ["USD", "EUR", "CAD", "GBP", "MXN", "AUD", "CHF", "JPY"][bag.integer(8)]
    seller = SELLERS[bag.integer(len(SELLERS))]
    port = PORTS[bag.integer(len(PORTS))]
    vessel = VESSELS[bag.integer(len(VESSELS))]
    inco = INCOTERMS[bag.integer(len(INCOTERMS))]
    clerk = CLERKS[bag.integer(len(CLERKS))]
    start = bag.integer(len(GOODS))
    descs = [GOODS[(start + j) % len(GOODS)] for j in range(k)]
    used_values, used_bases, used_adds, used_hts = set(), set(), set(), set()
    fact_lines = []
    show_lines = []
    banned = set(line_nos)
    for j in range(k):
        origin = ORIGINS[(i + j) % 5]
        cue = CUES[origin][bag.integer(len(CUES[origin]))]
        shown = show_cue(cue, bag.integer(3))
        vbody = pick_free(bag, VALUES, used_values)
        used_values.add(vbody)
        ban_body(banned, vbody)
        if j == zero_base:
            bbody = "0"
        else:
            bbody = pick_free(bag, BASES, used_bases)
            used_bases.add(bbody)
            ban_body(banned, bbody)
        if j == zero_add:
            abody = "0"
        else:
            abody = pick_free(bag, ADDS, used_adds)
            used_adds.add(abody)
            ban_body(banned, abody)
        hts = make_hts(bag, used_hts)
        qty = aux_number(bag, 17, 70, banned)
        banned.add(qty)
        wt = aux_number(bag, 180, 800, banned)
        banned.add(wt)
        fact_lines.append({
            "line_no": line_nos[j],
            "description": descs[j],
            "hts_code": hts,
            "value": fact_num(vbody),
            "base_duty_rate": fact_num(bbody),
            "additional_tariff_rate": fact_num(abody),
            "origin": origin,
        })
        show_lines.append({
            "line_no": line_nos[j],
            "description": descs[j],
            "hts": hts,
            "amount": amount_text(vbody),
            "base": rate_text(bbody, use_word),
            "add": rate_text(abody, use_word),
            "cue": shown,
            "qty": qty,
            "wt": wt,
        })
    decoys = []
    for offset in (0, 3):
        note = NOTES[(t + offset) % len(NOTES)]
        hts = make_hts(bag, used_hts)
        bbody = pick_free(bag, BASES, used_bases)
        used_bases.add(bbody)
        abody = pick_free(bag, ADDS, used_adds)
        used_adds.add(abody)
        decoys.append({
            "hts": hts,
            "note": note,
            "base": rate_text(bbody, use_word),
            "add": rate_text(abody, use_word),
        })
    ref = "%s-%d%06d" % (PREFIXES[t], i + 1, bag.integer(900000))
    spec.update({
        "marker": marker_for(i),
        "ref": ref,
        "importer": importer,
        "currency": currency,
        "seller": seller,
        "port": port,
        "vessel": vessel,
        "inco": inco,
        "clerk": clerk,
        "lines": show_lines,
        "decoys": decoys,
    })
    facts = {
        "shipment_ref": ref,
        "importer": importer,
        "currency": currency,
        "lines": fact_lines,
    }
    return {
        "id": row_id(i),
        "sample_no": SAMPLE_NO,
        "input": render(spec),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for i in range(args.per_task):
        sys.stdout.write(json.dumps(build_row(args.seed, i), ensure_ascii=False))
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
