import argparse
import hashlib
import json
import sys

SAMPLE_NO = 958

STORES = (
    "Cedar Bend Supply",
    "Red Lantern Market",
    "Northline Dry Goods",
    "Millhouse Outfitters",
    "Pine Street Variety",
    "Westbend Home Store",
    "Oak Barrel Retail",
    "Little Fork Mercantile",
    "Brightwell Floor Shop",
    "Silver Maple Market",
    "Brookside General",
    "Fairweather Outfitters",
)

ITEMS = (
    "Enamel Mug",
    "Wool Blanket",
    "Canvas Tote",
    "Cotton Sheet",
    "Garden Hose",
    "Paint Roller",
    "Storage Bin",
    "Kitchen Scale",
    "Throw Pillow",
    "Bath Towel",
    "Steel Bucket",
    "Clay Pot",
    "Glass Pitcher",
    "Winter Scarf",
    "Shelf Bracket",
    "Linen Napkin",
    "Wood Spoon",
    "Soap Brick",
    "Brass Hook",
    "Denim Apron",
    "Copper Pan",
    "Vinyl Rug",
    "Cork Board",
    "Mesh Basket",
    "Rubber Mallet",
    "Beeswax Candle",
    "Leather Belt",
)

QTYS = (1, 3, 4, 6, 7, 8, 9)

DOLLARS = (
    200, 202, 205, 220, 222, 225, 250, 252, 255,
    500, 502, 505, 520, 522, 525, 550, 552, 555,
)

FRACS = (0, 25, 50)

EXTRAS = (0, 1, 2, 1, 3, 2, 4, 0, 2, 3)

CUES = (
    {"purchase": "purchase", "sale": "sale", "requisition": "requisition"},
    {"purchase": "bought", "sale": "sold", "requisition": "req"},
    {"purchase": "PO", "sale": "SALE", "requisition": "REQ"},
    {"purchase": "bought", "sale": "sold", "requisition": "requisition"},
    {"purchase": "purchase", "sale": "SALE", "requisition": "req"},
    {"purchase": "PO", "sale": "sold", "requisition": "requisition"},
    {"purchase": "purchase", "sale": "sold", "requisition": "REQ"},
    {"purchase": "bought", "sale": "sale", "requisition": "REQ"},
    {"purchase": "PO", "sale": "sale", "requisition": "req"},
    {"purchase": "bought", "sale": "SALE", "requisition": "requisition"},
)

ALL_CUES = (
    "purchase", "bought", "PO",
    "sale", "sold", "SALE",
    "requisition", "req", "REQ",
)

CURRENCY = (True, True, True, False, False, True, True, False, True, False)

BATCHES = (
    "amber", "cobalt", "drift", "ember", "flint", "grove",
    "hazel", "ivory", "jasper", "kelp", "quartz", "topaz",
    "umber", "willow", "yarrow", "zinc",
)

TITLES = (
    "STAPLED CLOSING PACKET",
    "NIGHT DICTATION PAGE",
    "BOOKKEEPER MAIL COPY",
    "LEDGER PAGE FROM THE FLOOR DESK",
    "SHIFT WORKSHEET",
    "TYPED CARD FILE",
    "JOURNAL TAPE IN THE BINDER",
    "FILING STAMP PAGE",
    "DOOR CLIPBOARD",
    "WEEKLY BINDER INDEX",
)

MARKS = (
    "Binder mark",
    "Tape mark",
    "Mail mark",
    "Ledger mark",
    "Worksheet mark",
    "Card mark",
    "Journal mark",
    "Stamp mark",
    "Clipboard mark",
    "Index mark",
)

DATES = (
    "When: three April",
    "When: eighteen June",
    "When: nine January",
    "When: twenty one August",
    "When: two February",
    "When: fourteen May",
    "When: thirty November",
    "When: six July",
    "When: eleven October",
    "When: twenty seven September",
)

INTROS = (
    "The closing supervisor kept these slips as the day book records so purchases, sales, and requisitions stay together.",
    "The supervisor kept this dictation as the day book records so purchases, sales, and requisitions are together on the page.",
    "The floor desk kept this mail copy as the records so purchases, sales, and requisitions get posted in the morning.",
    "The floor desk kept this ledger as the records for purchases, sales, and requisitions.",
    "The evening shift kept this worksheet as the records for purchases, sales, and requisitions.",
    "The supervisor kept these cards as the records for purchases, sales, and requisitions.",
    "The supervisor kept this tape as the records with the other purchases, sales, and requisitions.",
    "The supervisor kept these stamps as the records for purchases, sales, and requisitions.",
    "The door lead kept this clipboard as the records for purchases, sales, and requisitions.",
    "The supervisor kept this index as the records for purchases, sales, and requisitions.",
)

NOTES = (
    "Each dollar figure is the extended total already printed on the slip, and the piece count sits on that same line.",
    "Figures named below are extended totals from the slips, not unit prices.",
    "Dollar figures are the extended totals copied from the slips.",
    "The figure column is the extended total and the piece column is the count.",
    "The first column is the extended total.",
    "Each card is one movement and the figure is the extended total.",
    "Piece counts and extended totals are the only figures on the tape.",
    "The figure is the extended total taken from the slip.",
    "The line runs extended total, merchandise, movement word, then the piece count.",
    "Use the extended total and the piece count as written on the line.",
)

FOOTERS = (
    "No other movement is attached.",
    "Dictation stopped there.",
    "Nothing else was in the envelope.",
    "No further lines on this page.",
    "The shift added nothing else.",
    "The box holds only these cards.",
    "The tape ends there.",
    "End of the stamp page.",
    "The clipboard ends there.",
    "The index ends there.",
)

CREDIT = "A leading minus marks a credit on that line."


def fail(msg):
    sys.stderr.write(msg + "\n")
    raise SystemExit(1)


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def _digest(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return digest

    def randint(self, lo, hi):
        span = hi - lo + 1
        val = int.from_bytes(self._digest(), "big")
        return lo + (val % span)

    def choice(self, seq):
        return seq[self.randint(0, len(seq) - 1)]

    def shuffle(self, seq):
        out = list(seq)
        i = len(out) - 1
        while i > 0:
            j = self.randint(0, i)
            out[i], out[j] = out[j], out[i]
            i -= 1
        return out


def batch_for(index):
    if index < len(BATCHES):
        return BATCHES[index]
    return BATCHES[index % len(BATCHES)] + " " + BATCHES[(index // len(BATCHES)) % len(BATCHES)]


def money_text(amount, currency):
    negative = amount < 0
    cents = int(round(abs(amount) * 100))
    body = str(cents // 100) + "." + f"{cents % 100:02d}"
    if negative:
        return "-" + body
    if currency:
        return "$" + body
    return body


def grouped(entries):
    ordered = []
    for kind in ("purchase", "sale", "requisition"):
        for entry in entries:
            if entry["kind"] == kind:
                ordered.append(entry)
    return ordered


def dictation(entry, mon):
    item = entry["item"]
    qty = entry["quantity"]
    cue = entry["cue"]
    if entry["kind"] == "purchase":
        return (
            "At Backstock they " + cue + " style " + item
            + " in a piece count of " + str(qty)
            + " with extended dollars " + mon
            + " for the weekend display."
        )
    if entry["kind"] == "sale":
        return (
            "At the front counter they " + cue + " style " + item
            + " in a piece count of " + str(qty)
            + " with extended dollars " + mon
            + " as a customer carry-out."
        )
    return (
        "At Seasonal the pad shows " + cue + " for style " + item
        + " in a piece count of " + str(qty)
        + " with extended dollars " + mon
        + " to restock the endcap."
    )


def render_line(template, entry):
    item = entry["item"]
    cue = entry["cue"]
    qty = str(entry["quantity"])
    mon = money_text(entry["amount"], CURRENCY[template])
    if template == 0:
        return item + " | " + cue + " | " + qty + " | " + mon
    if template == 1:
        return dictation(entry, mon)
    if template == 2:
        if entry["kind"] == "purchase":
            return cue + " // " + mon + " // " + item + " // pieces " + qty
        if entry["kind"] == "sale":
            return "pieces " + qty + " // " + item + " // " + mon + " // " + cue
        return cue + " // " + item + " // pieces " + qty + " // " + mon
    if template == 3:
        return cue + " | " + mon + " | " + item + " | " + qty
    if template == 4:
        return mon + " | " + qty + " | " + cue + " | " + item
    if template == 6:
        return item + " / pieces " + qty + " / extended " + mon + " / mark " + cue
    if template == 8:
        return mon + " :: " + item + " :: " + cue + " :: pieces " + qty
    if template == 9:
        return item + " ~ pieces " + qty + " ~ " + cue + " ~ " + mon
    fail("line template")


def card_block(entry, letter):
    item = entry["item"]
    cue = entry["cue"]
    qty = str(entry["quantity"])
    mon = money_text(entry["amount"], True)
    if entry["kind"] == "purchase":
        rows = [
            "CARD " + letter,
            "merchandise " + item,
            "how moved " + cue,
            "pieces " + qty,
            "figure " + mon,
        ]
    elif entry["kind"] == "sale":
        rows = [
            "CARD " + letter,
            "figure " + mon,
            "pieces " + qty,
            "merchandise " + item,
            "how moved " + cue,
        ]
    else:
        rows = [
            "CARD " + letter,
            "how moved " + cue,
            "figure " + mon,
            "merchandise " + item,
            "pieces " + qty,
        ]
    return "\n".join(rows)


def stamp_block(entry):
    mon = money_text(entry["amount"], False)
    rows = [
        "STAMP " + entry["cue"],
        "STYLE " + entry["item"],
        "PIECES " + str(entry["quantity"]),
        "FIGURE " + mon,
    ]
    return "\n".join(rows)


def sectioned(entries, spec, template):
    out = []
    for kind, title, header in spec:
        group = [entry for entry in entries if entry["kind"] == kind]
        if not group:
            continue
        out.append(title)
        if header:
            out.append(header)
        for entry in group:
            out.append(render_line(template, entry))
        out.append("")
    return out


def render(template, store, entries, batch):
    lines = [
        store,
        TITLES[template],
        MARKS[template] + " " + batch,
        DATES[template],
        INTROS[template],
        NOTES[template],
    ]
    if template in (4, 8):
        lines.append(CREDIT)
    lines.append("")
    if template == 0:
        lines.extend(sectioned(entries, (
            ("purchase", "Vendor invoice slip", "Merchandise | book | pieces | extension"),
            ("sale", "Register tape slip", "Merchandise | book | pieces | extension"),
            ("requisition", "Stockroom pad slip", "Merchandise | book | pieces | extension"),
        ), template))
    elif template == 2:
        lines.extend(sectioned(entries, (
            ("purchase", "Wholesale slip lines", None),
            ("sale", "Front counter lines", None),
            ("requisition", "Floor pad lines", None),
        ), template))
    elif template == 5:
        blocks = []
        for index, entry in enumerate(entries):
            blocks.append(card_block(entry, "ABCDEFG"[index]))
        lines.append("\n\n".join(blocks))
        lines.append("")
    elif template == 7:
        blocks = [stamp_block(entry) for entry in entries]
        lines.append("\n\n".join(blocks))
        lines.append("")
    else:
        if template == 3:
            lines.append("Movement | figure | merchandise | pieces")
        elif template == 4:
            lines.append("Dollars | pieces | how moved | merchandise")
        elif template == 6:
            lines.append("merchandise / pieces / extended / mark")
        elif template == 8:
            lines.append("extended total :: merchandise :: movement :: pieces")
        elif template == 9:
            lines.append("merchandise ~ pieces ~ movement ~ dollars")
        for entry in entries:
            lines.append(render_line(template, entry))
        lines.append("")
    lines.append(FOOTERS[template])
    return "\n".join(lines)


def make_entries(draw, index):
    template = index % 10
    cues = CUES[template]
    kinds = ["purchase", "sale", "requisition"]
    extra = EXTRAS[template]
    step = 0
    while step < extra:
        kinds.append(draw.choice(("purchase", "sale", "requisition")))
        step += 1
    kinds = draw.shuffle(kinds)
    items = draw.shuffle(ITEMS)
    qtys = draw.shuffle(QTYS)
    if template == 2:
        qtys = [1] + [qty for qty in qtys if qty != 1]
    dollars = draw.shuffle(DOLLARS)
    entries = []
    for slot, kind in enumerate(kinds):
        frac = FRACS[slot % 3]
        amount = dollars[slot] + (frac / 100.0)
        entries.append({
            "kind": kind,
            "item": items[slot],
            "quantity": qtys[slot],
            "amount": amount,
            "cue": cues[kind],
        })
    if template == 3:
        purchase = next(entry for entry in entries if entry["kind"] == "purchase")
        sale = next(entry for entry in entries if entry["kind"] == "sale")
        sale["item"] = purchase["item"]
    if template == 4:
        target = next(entry for entry in entries if entry["kind"] == "purchase")
        target["amount"] = -abs(target["amount"])
    if template == 8:
        target = next(entry for entry in entries if entry["kind"] == "sale")
        target["amount"] = -abs(target["amount"])
    if template in (0, 2):
        return grouped(entries)
    return entries


def facts_for(store, entries):
    cleaned = []
    for entry in entries:
        cleaned.append({
            "kind": entry["kind"],
            "item": entry["item"],
            "quantity": entry["quantity"],
            "amount": entry["amount"],
        })
    return {"store": store, "entries": cleaned}


def take_stores(draw, count):
    picked = []
    while len(picked) < count:
        picked.extend(draw.shuffle(STORES))
    return picked[:count]


def build(seed, count):
    draw = Draw(seed)
    stores = take_stores(draw, count)
    rows = []
    index = 0
    while index < count:
        template = index % 10
        entries = make_entries(draw, index)
        store = stores[index]
        text = render(template, store, entries, batch_for(index))
        rows.append({
            "id": "v-s958-" + f"{index:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts_for(store, entries),
        })
        index += 1
    return rows


def count_phrase(text, phrase):
    count = 0
    start = 0
    plen = len(phrase)
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return count
        end = found + plen
        left_ok = found == 0 or not text[found - 1].isalnum()
        right_ok = end == len(text) or not text[end].isalnum()
        if left_ok and right_ok:
            count += 1
        start = found + 1


def number_tokens(text):
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        start_minus = (
            text[i] == "-"
            and i + 1 < n
            and text[i + 1].isdigit()
            and (i == 0 or not text[i - 1].isdigit())
        )
        if start_minus or text[i].isdigit():
            if start_minus:
                i += 1
            saw_dot = False
            while i < n:
                ch = text[i]
                if ch.isdigit():
                    i += 1
                elif ch == "," and i + 1 < n and text[i + 1].isdigit():
                    i += 1
                elif ch == "." and not saw_dot and i + 1 < n and text[i + 1].isdigit():
                    saw_dot = True
                    i += 1
                else:
                    break
            begin = i
            # rewind to token start computed below
            tokens.append(None)
        else:
            i += 1
    # rescan with explicit slices so the token text is exact
    tokens = []
    i = 0
    while i < n:
        start_minus = (
            text[i] == "-"
            and i + 1 < n
            and text[i + 1].isdigit()
            and (i == 0 or not text[i - 1].isdigit())
        )
        if start_minus or text[i].isdigit():
            start = i
            if start_minus:
                i += 1
            saw_dot = False
            while i < n:
                ch = text[i]
                if ch.isdigit():
                    i += 1
                elif ch == "," and i + 1 < n and text[i + 1].isdigit():
                    i += 1
                elif ch == "." and not saw_dot and i + 1 < n and text[i + 1].isdigit():
                    saw_dot = True
                    i += 1
                else:
                    break
            tokens.append(text[start:i])
        else:
            i += 1
    return tokens


def token_value(tok):
    neg = tok.startswith("-")
    body = tok[1:] if neg else tok
    body = body.replace(",", "")
    if "." in body:
        val = float(body)
    else:
        val = int(body)
    if neg:
        return -val
    return val


def wording_key(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append("0")
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(" ")
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def fold_input(text):
    return " ".join(text.lower().split())


def valid_id(value):
    if not value.startswith("v-"):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == "-"):
            return False
    return True


def check_numbers(text, entries):
    tokens = number_tokens(text)
    got_qty = sorted(token_value(tok) for tok in tokens if "." not in tok)
    got_amt = sorted(token_value(tok) for tok in tokens if "." in tok)
    exp_qty = sorted(entry["quantity"] for entry in entries)
    exp_amt = sorted(float(entry["amount"]) for entry in entries)
    if got_qty != exp_qty:
        fail("quantity tokens")
    if len(got_amt) != len(exp_amt):
        fail("amount count")
    pair = 0
    while pair < len(got_amt):
        if abs(got_amt[pair] - exp_amt[pair]) > 1e-6:
            fail("amount value")
        pair += 1
    for entry in entries:
        if json.dumps(entry["amount"], allow_nan=False) not in text:
            fail("amount digits")
        if str(entry["quantity"]) == "":
            fail("blank quantity")


def check_row(row, index):
    if set(row.keys()) != {"id", "sample_no", "input", "facts"}:
        fail("row keys")
    if not valid_id(row["id"]):
        fail("id")
    if row["sample_no"] != SAMPLE_NO or type(row["sample_no"]) is not int:
        fail("sample_no")
    text = row["input"]
    if type(text) is not str or len(text) < 400:
        fail("input")
    facts = row["facts"]
    if set(facts.keys()) != {"store", "entries"}:
        fail("facts keys")
    store = facts["store"]
    if type(store) is not str or store.strip() == "" or count_phrase(text, store) != 1:
        fail("store")
    entries = facts["entries"]
    if type(entries) is not list or not entries:
        fail("entries")
    kinds = set()
    expected = {cue: 0 for cue in ALL_CUES}
    item_counts = {}
    seen_qty = set()
    for entry in entries:
        if set(entry.keys()) != {"kind", "item", "quantity", "amount"}:
            fail("entry keys")
        kind = entry["kind"]
        if kind not in ("purchase", "sale", "requisition"):
            fail("kind")
        kinds.add(kind)
        item = entry["item"]
        if type(item) is not str or item.strip() == "":
            fail("item")
        item_counts[item] = item_counts.get(item, 0) + 1
        qty = entry["quantity"]
        amount = entry["amount"]
        if type(qty) is not int or qty in seen_qty:
            fail("quantity")
        seen_qty.add(qty)
        if type(amount) is not float:
            fail("amount type")
        expected[CUES[index % 10][kind]] += 1
    if kinds != {"purchase", "sale", "requisition"}:
        fail("coverage")
    for cue in ALL_CUES:
        if count_phrase(text, cue) != expected[cue]:
            fail("cue " + cue)
    for item, need in item_counts.items():
        if count_phrase(text, item) != need:
            fail("item phrase")
    check_numbers(text, entries)


def validate(rows, count):
    if len(rows) != count:
        fail("row count")
    if count == 0:
        return
    seen_ids = set()
    seen_inputs = set()
    wording_counts = {}
    used_cues = set()
    used_kinds = set()
    index = 0
    while index < len(rows):
        row = rows[index]
        check_row(row, index)
        if row["id"] in seen_ids:
            fail("duplicate id")
        seen_ids.add(row["id"])
        folded = fold_input(row["input"])
        if folded in seen_inputs:
            fail("duplicate input")
        seen_inputs.add(folded)
        key = wording_key(row["input"])
        wording_counts[key] = wording_counts.get(key, 0) + 1
        for cue in ALL_CUES:
            if count_phrase(row["input"], cue):
                used_cues.add(cue)
        for entry in row["facts"]["entries"]:
            used_kinds.add(entry["kind"])
        index += 1
    for times in wording_counts.values():
        if times * 2 > len(rows):
            fail("wording")
    if len(used_kinds) < 2:
        fail("enum")
    if count >= 10 and len(used_cues) < len(ALL_CUES):
        fail("cues")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    if args.per_task < 0:
        fail("per-task")
    rows = build(args.seed, args.per_task)
    encoded_rows = []
    decoded_rows = []
    for row in rows:
        encoded = json.dumps(row, ensure_ascii=True, allow_nan=False)
        decoded_rows.append(json.loads(encoded))
        encoded_rows.append(encoded)
    validate(decoded_rows, args.per_task)
    for encoded in encoded_rows:
        sys.stdout.write(encoded + "\n")


if __name__ == "__main__":
    main()
