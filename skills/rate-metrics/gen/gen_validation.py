import argparse
import datetime
import hashlib
import json

TASKS = [
    (159, "15902", ["on_time_rate", "fill_rate", "inventory_turns"]),
    (1435, "20303", ["defect_percent", "average_defects_per_lot"]),
]

CUES = {
    "on_time_rate": ["on-time delivery rate", "delivered on time", "on-time performance"],
    "fill_rate": ["order fulfillment rate", "fill rate", "orders fulfilled"],
    "inventory_turns": ["inventory turns", "inventory turnover", "stock turns"],
    "defect_percent": ["defect percentage", "percent defective", "defect rate"],
    "average_defects_per_lot": [
        "average defects per lot",
        "mean defects per lot",
        "average number of defects",
    ],
}

FIRST = [
    "Bramble", "Cinder", "Dunlin", "Farrow", "Hearth", "Ivy", "Juniper", "Kestrel",
    "Linden", "Marrow", "Nimbus", "Orchid", "Plover", "Quarry", "Russet", "Tinder",
]
SECOND = [
    "Kiln", "Binder", "Spool", "Gasket", "Loom", "Cask", "Rivet", "Hinge", "Pulp",
    "Grain", "Latch", "Wicket",
]
TAIL = ["Co", "Ltd", "Inc", ""]
TRAILERS = ["Elm Linehaul", "Birch Cartage", "Moss Relay", "Nadir Haul", "Yarrow Transit", "Cinder Cartage"]
FINISHES = ["cedar", "linen", "oak", "ash", "reed", "wool"]
BAYS = ["north", "south", "east", "west"]
MARKS = [
    "marigold", "cedar", "linen", "cobalt", "amber", "spruce", "pewter", "ivory",
    "jasper", "flint", "honey", "sable",
]


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        seed = self.seed
        n = self.n
        self.n += 1
        return hashlib.sha256(f"{seed}-{n}".encode()).digest()

    def uint(self):
        return int.from_bytes(self.take(), "big")

    def irand(self, lo, hi):
        return lo + self.uint() % (hi - lo + 1)

    def pick(self, seq):
        return seq[self.uint() % len(seq)]

    def shuffle(self, seq):
        items = list(seq)
        for i in range(len(items) - 1, 0, -1):
            j = self.uint() % (i + 1)
            items[i], items[j] = items[j], items[i]
        return items


def show(value, style):
    neg = value < 0
    mag = -value if neg else value
    if isinstance(value, float):
        body = f"{mag:.1f}"
        if style in (1, 4):
            whole, frac = body.split(".")
            body = f"{int(whole):,}.{frac}"
    else:
        iv = int(mag)
        body = f"{iv:,}" if style in (1, 4) and iv >= 1000 else str(iv)
    if neg:
        return "-" + body
    if style == 2:
        return "$" + body
    return body


def shift(iso, days):
    base = datetime.date.fromisoformat(iso)
    return (base + datetime.timedelta(days=days)).isoformat()


def rand_date(bag):
    return datetime.date(2026, bag.irand(1, 12), bag.irand(1, 28)).isoformat()


def mint(bag, prefix, used, lo, hi):
    while True:
        ref = f"{prefix}{bag.irand(lo, hi)}"
        if ref not in used:
            used.add(ref)
            return ref


def mint_line(bag, prefix, used):
    while True:
        ref = f"{prefix}{bag.irand(100, 999)}-{bag.irand(1, 9)}"
        if ref not in used:
            used.add(ref)
            return ref


def company_names(bag, count):
    combos = []
    for a in FIRST:
        for b in SECOND:
            for c in TAIL:
                combos.append(f"{a} {b}" + (f" {c}" if c else ""))
    shuffled = bag.shuffle(combos)
    if count <= len(shuffled):
        return shuffled[:count]
    out = list(shuffled)
    extra = 0
    while len(out) < count:
        out.append(shuffled[extra % len(shuffled)] + " " + MARKS[extra % len(MARKS)])
        extra += 1
    return out


def spread(bag, values, count):
    if count >= len(values):
        out = list(values)
        while len(out) < count:
            out.append(bag.pick(values))
        return bag.shuffle(out)
    return bag.shuffle(values)[:count]


def cue_for(metric, ordinal):
    cues = CUES[metric]
    if ordinal == 0 or len(cues) == 1:
        return cues[0]
    return cues[(ordinal - 1) % (len(cues) - 1) + 1]


def ask_for(metric, cue):
    if metric == "on_time_rate":
        lead = "Compute reporting metrics for this file. These rows are the source for on-time delivery rates."
    elif metric == "fill_rate":
        lead = "Compute reporting metrics for this file. These rows are the source for order fulfillment rates."
    elif metric == "inventory_turns":
        lead = "Compute reporting metrics for this file. These rows are the source for inventory turns."
    elif metric == "defect_percent":
        lead = "Compute defect percentages from this lot file, using formulas and calculators."
    else:
        lead = "Compute averages from this lot file, using formulas and calculators."
    sentence = {
        "on-time delivery rate": "The figure to compute is the on-time delivery rate.",
        "delivered on time": "Score each load that was delivered on time.",
        "on-time performance": "Publish on-time performance for the lane.",
        "order fulfillment rate": "The figure to compute is the order fulfillment rate.",
        "fill rate": "The buyer calls this figure the fill rate.",
        "orders fulfilled": "Report orders fulfilled from the book.",
        "inventory turns": "The figure to compute is inventory turns.",
        "inventory turnover": "Finance calls the figure inventory turnover.",
        "stock turns": "The warehouse name for the figure is stock turns.",
        "defect percentage": "The figure to compute is the defect percentage.",
        "percent defective": "The bench name for the figure is percent defective.",
        "defect rate": "Record the defect rate from the lots.",
        "average defects per lot": "The figure to compute is the average defects per lot.",
        "mean defects per lot": "The bench name for the figure is mean defects per lot.",
        "average number of defects": "Record the average number of defects.",
    }[cue]
    return lead + " " + sentence


def hint_for(metric):
    if metric == "on_time_rate":
        return "A load is on time when the actual delivery date is the same as the promised date or earlier. Only a later actual delivery date is late."
    if metric == "fill_rate":
        return "When a line ships more than the units ordered, count only the units ordered toward the shipped total, then compare that total with all units ordered."
    if metric == "inventory_turns":
        return "Add every cost of goods sold line and compare it with the average of every inventory balance reading. Use all of the readings, including the ones in the middle."
    if metric == "defect_percent":
        return "Pool the lots: add the defective units and compare them with all units inspected. Do not average the lot percentages."
    return "Add the defective units and compare that total with how many lots are listed. The units inspected column stays on the sheet and is not the divisor."


def wrap_ops(style, company, ask, hint, body, mark):
    if style == 0:
        parts = [
            company,
            "Lane desk blotter",
            ask,
            hint,
            "Trailer names are not part of the figure.",
            body,
            f"Clerk sign-off on the {mark} folio.",
            f"Prepared for {company}.",
        ]
    elif style == 1:
        parts = [
            company,
            "Night yard handoff",
            ask,
            hint,
            "Seal notes stay off the score.",
            body,
            f"Filed under the {mark} folio by the night clerk.",
            f"Copy for {company}.",
        ]
    elif style == 2:
        parts = [
            company,
            "Buyer packet from the mill dock",
            ask,
            hint,
            "The planning cube export uses semicolons.",
            body,
            f"The {mark} folio is retained by the buyer desk.",
            f"Issued to {company}.",
        ]
    elif style == 3:
        parts = [
            company,
            "Standup slate from the floor lead",
            ask,
            hint,
            "Chalk notes from the bay are transcribed below.",
            body,
            f"The {mark} folio was closed by the floor lead.",
            f"Held for {company}.",
        ]
    else:
        parts = [
            company,
            "Morning gate bundle",
            ask,
            hint,
            "Read the bundle from the bottom stamp upward.",
            body,
            f"The {mark} folio was left at the gate.",
            f"Addressed to {company}.",
        ]
    return "\n".join(parts)


def wrap_qa(style, company, ask, hint, body, mark):
    if style == 0:
        parts = [
            company,
            "Bench card",
            ask,
            hint,
            "The pocket calculator sits on the formula plate.",
            body,
            f"The {mark} ticket stays with the lot.",
            f"Queued for {company}.",
        ]
    elif style == 1:
        parts = [
            company,
            "Lab workbook page",
            ask,
            hint,
            "Use the desktop calculator after the posted formula.",
            body,
            f"The {mark} ticket is clipped to the workbook.",
            f"Logged for {company}.",
        ]
    elif style == 2:
        parts = [
            company,
            "Hold-lot slip",
            ask,
            hint,
            "The hand calculator is chained beside the cited formula.",
            body,
            f"The {mark} ticket marks the hold.",
            f"Written for {company}.",
        ]
    elif style == 3:
        parts = [
            company,
            "Sampler roll",
            ask,
            hint,
            "Run the dial calculator from the formula strip.",
            body,
            f"The {mark} ticket is pinned to the roll.",
            f"Kept for {company}.",
        ]
    else:
        parts = [
            company,
            "Final audit folio",
            ask,
            hint,
            "The station calculator is the one named on the printed formula.",
            body,
            f"The {mark} ticket ends the audit.",
            f"Released for {company}.",
        ]
    return "\n".join(parts)


def body_ontime(rows, style):
    if style == 0:
        lines = ["ticket | actual delivery date | promised date | trailer"]
        for row in rows:
            lines.append(f"{row['ref']} | {row['delivered']} | {row['promised']} | {row['trailer']}")
        return "\n".join(lines)
    if style == 1:
        lines = ["Yard sheet, one card per load"]
        for row in rows:
            lines.append(
                f"Ticket {row['ref']} has promised date {row['promised']} and actual delivery date {row['delivered']} on trailer {row['trailer']}."
            )
        return "\n".join(lines)
    if style == 2:
        lines = ["promise_date;delivery_date;trailer;ticket"]
        for row in rows:
            lines.append(f"{row['promised']};{row['delivered']};{row['trailer']};{row['ref']}")
        return "\n".join(lines)
    if style == 3:
        lines = ["Transcribed bay cards"]
        for row in rows:
            lines.append(f"Actual delivery date {row['delivered']}")
            lines.append(f"Promised date {row['promised']}")
            lines.append(f"Ticket {row['ref']}")
            lines.append(f"Trailer {row['trailer']}")
            lines.append("")
        return "\n".join(lines).rstrip()
    lines = ["actual delivery date | promised date | trailer | ticket"]
    for row in rows:
        lines.append(f"{row['delivered']} | {row['promised']} | {row['trailer']} | {row['ref']}")
    return "\n".join(lines)


def body_fill(rows, style):
    if style == 0:
        lines = ["line | units ordered | units shipped | finish"]
        for row in rows:
            lines.append(f"{row['ref']} | {row['ordered_s']} | {row['shipped_s']} | {row['finish']}")
        return "\n".join(lines)
    if style == 1:
        lines = ["Shipping blotter"]
        for row in rows:
            lines.append(
                f"Line {row['ref']} for the {row['finish']} finish shows {row['ordered_s']} units ordered and {row['shipped_s']} units shipped."
            )
        return "\n".join(lines)
    if style == 2:
        lines = ["units_shipped;units_ordered;finish;line"]
        for row in rows:
            lines.append(f"{row['shipped_s']};{row['ordered_s']};{row['finish']};{row['ref']}")
        return "\n".join(lines)
    if style == 3:
        lines = ["Book lines from the outbound desk"]
        for row in rows:
            lines.append(
                f"Work order {row['ref']}, finish {row['finish']}, shipped count {row['shipped_s']}, ordered count {row['ordered_s']}."
            )
        return "\n".join(lines)
    lines = ["units shipped | units ordered | finish | line"]
    for row in rows:
        lines.append(f"{row['shipped_s']} | {row['ordered_s']} | {row['finish']} | {row['ref']}")
    return "\n".join(lines)


def body_turns(cogs, inv, style):
    titles = [
        ("Cost of goods sold register", "Inventory balance readings"),
        ("Income-side cost lines", "Stockroom balance lines"),
        ("Ledger cost column", "Count sheet balances"),
        ("Period cost folio", "On-hand folio"),
        ("Sales-cost journal", "Bin balance journal"),
    ]
    cost_title, bal_title = titles[style]
    cost = [cost_title, "label | dollars"]
    for row in cogs:
        cost.append(f"{row['ref']} | {row['shown']}")
    bal = [bal_title, "label | dollars"]
    for row in inv:
        bal.append(f"{row['ref']} | {row['shown']}")
    parts = bal + [""] + cost if style % 2 else cost + [""] + bal
    return "\n".join(parts)


def body_lots(rows, style):
    if style == 0:
        lines = ["lot | units inspected | units defective | bay"]
        for row in rows:
            lines.append(f"{row['ref']} | {row['inspected_s']} | {row['defective_s']} | {row['bay']}")
        return "\n".join(lines)
    if style == 1:
        lines = ["Bench notes, one lot per line"]
        for row in rows:
            lines.append(
                f"Lot {row['ref']} at the {row['bay']} bay had {row['inspected_s']} units inspected and {row['defective_s']} units defective."
            )
        return "\n".join(lines)
    if style == 2:
        lines = ["units_defective;units_inspected;bay;lot"]
        for row in rows:
            lines.append(f"{row['defective_s']};{row['inspected_s']};{row['bay']};{row['ref']}")
        return "\n".join(lines)
    if style == 3:
        lines = ["Reject tally beside the sample count"]
        for row in rows:
            lines.append(
                f"Lot {row['ref']} at bay {row['bay']} shows {row['defective_s']} units defective after {row['inspected_s']} units inspected."
            )
        return "\n".join(lines)
    lines = ["bay | units defective | units inspected | lot"]
    for row in rows:
        lines.append(f"{row['bay']} | {row['defective_s']} | {row['inspected_s']} | {row['ref']}")
    return "\n".join(lines)


def make_ontime(bag, ordinal, style):
    if ordinal % 3 == 1:
        count, choices = 1, [0]
    elif ordinal % 3 == 2:
        count, choices = 4, [1, 2, 4, 8]
    else:
        count, choices = 5, None
    prefix = ["SHP-", "BOL-", "GATE-", "DOCK-", "HAUL-"][style]
    used = set()
    rows = []
    fixed = [-3, 0, 2]
    for i in range(count):
        promised = rand_date(bag)
        if choices is None:
            delta = fixed[i] if i < 3 else bag.pick([-4, -1, 0, 1, 5])
        elif len(choices) == 1:
            delta = choices[0]
        else:
            delta = bag.pick(choices)
        rows.append({
            "ref": mint(bag, prefix, used, 1000, 9999),
            "promised": promised,
            "delivered": shift(promised, delta),
            "trailer": bag.pick(TRAILERS),
        })
    rows = bag.shuffle(rows)
    facts = [{"ref": row["ref"], "promised": row["promised"], "delivered": row["delivered"]} for row in rows]
    return body_ontime(rows, style), facts


def make_fill(bag, ordinal, style):
    count = [4, 3, 1][ordinal % 3]
    prefix = ["LN-", "WO-", "JOB-", "BK-", "SL-"][style]
    used = set()
    rows = []
    for i in range(count):
        ordered = bag.irand(24, 480)
        if ordinal % 3 == 1:
            shipped = ordered
        elif ordinal % 3 == 2:
            shipped = ordered + bag.irand(3, 40)
        elif i == 0:
            shipped = 0
        elif i == 1:
            shipped = ordered + bag.irand(2, 30)
        elif i == 2:
            shipped = ordered
        else:
            shipped = bag.irand(1, ordered - 1)
        rows.append({
            "ref": mint_line(bag, prefix, used),
            "ordered": ordered,
            "shipped": shipped,
            "ordered_s": show(ordered, style),
            "shipped_s": show(shipped, style),
            "finish": bag.pick(FINISHES),
        })
    rows = bag.shuffle(rows)
    facts = [{"ref": row["ref"], "ordered": row["ordered"], "shipped": row["shipped"]} for row in rows]
    return body_fill(rows, style), facts


def make_turns(bag, ordinal, style):
    if ordinal % 3 == 1:
        cost_n, bal_n, half_on = 2, 5, "bal"
    elif ordinal % 3 == 2:
        cost_n, bal_n, half_on = 1, 3, "cost"
    else:
        cost_n, bal_n, half_on = 4, 2, "cost"
    cogs = []
    inv = []
    for i in range(cost_n):
        amount = bag.irand(8000, 95000)
        if half_on == "cost" and i == 0:
            amount = float(amount) + 0.5
        cogs.append({"ref": f"Slice{chr(65 + i)}", "amount": amount, "shown": show(amount, style)})
    for i in range(bal_n):
        amount = bag.irand(5000, 80000)
        if half_on == "bal" and i == 0:
            amount = float(amount) + 0.5
        inv.append({"ref": f"Read{chr(65 + i)}", "amount": amount, "shown": show(amount, style)})
    cogs = bag.shuffle(cogs)
    inv = bag.shuffle(inv)
    facts_c = [{"ref": row["ref"], "amount": row["amount"]} for row in cogs]
    facts_i = [{"ref": row["ref"], "amount": row["amount"]} for row in inv]
    return body_turns(cogs, inv, style), facts_c, facts_i


def make_lots(bag, metric, ordinal, style):
    prefix = ["BATCH-", "QLOT-", "SAMP-", "HEAT-", "RUN-"][style]
    lo, hi = (100, 999) if prefix != "BATCH-" else (10, 99)
    used = set()
    specs = []
    if metric == "defect_percent" and ordinal % 3 == 0:
        small = bag.irand(30, 80)
        big = bag.irand(400, 900)
        mid_i = bag.irand(80, 240)
        mid_d = bag.irand(1, max(1, mid_i // 10))
        specs = [(small, small), (big, 0), (mid_i, mid_d)]
    elif metric == "defect_percent" and ordinal % 3 == 1:
        specs = [(bag.irand(40, 300), 0) for _ in range(3)]
    elif metric == "average_defects_per_lot" and ordinal % 3 == 1:
        inspected = bag.irand(40, 300)
        specs = [(inspected, bag.irand(1, inspected))]
    else:
        count = 5 if ordinal % 3 == 2 else 4
        for i in range(count):
            inspected = bag.irand(36, 720)
            if i == 0:
                defective = inspected
            elif i == 1:
                defective = 0
            else:
                defective = bag.irand(0, max(1, inspected // 8))
            specs.append((inspected, defective))
    rows = []
    for inspected, defective in specs:
        rows.append({
            "ref": mint(bag, prefix, used, lo, hi),
            "inspected": inspected,
            "defective": defective,
            "inspected_s": show(inspected, style),
            "defective_s": show(defective, style),
            "bay": bag.pick(BAYS),
        })
    rows = bag.shuffle(rows)
    facts = [{"ref": row["ref"], "inspected": row["inspected"], "defective": row["defective"]} for row in rows]
    return body_lots(rows, style), facts


def blank(metric):
    return {
        "company": "",
        "metric": metric,
        "deliveries": [],
        "order_lines": [],
        "cogs_entries": [],
        "inventory_counts": [],
        "inspections": [],
    }


def build_task(bag, sample_no, task_id, metrics, companies):
    rows = []
    seen = {}
    for i, metric in enumerate(metrics):
        ordinal = seen.get(metric, 0)
        seen[metric] = ordinal + 1
        style = i % 5
        company = companies[i]
        if i < len(MARKS):
            mark = MARKS[i]
        else:
            mark = MARKS[i % len(MARKS)] + " " + MARKS[(i // len(MARKS)) % len(MARKS)]
        cue = cue_for(metric, ordinal)
        ask = ask_for(metric, cue)
        hint = hint_for(metric)
        facts = blank(metric)
        facts["company"] = company
        if metric == "on_time_rate":
            body, deliveries = make_ontime(bag, ordinal, style)
            facts["deliveries"] = deliveries
            text = wrap_ops(style, company, ask, hint, body, mark)
        elif metric == "fill_rate":
            body, lines = make_fill(bag, ordinal, style)
            facts["order_lines"] = lines
            text = wrap_ops(style, company, ask, hint, body, mark)
        elif metric == "inventory_turns":
            body, cogs, inv = make_turns(bag, ordinal, style)
            facts["cogs_entries"] = cogs
            facts["inventory_counts"] = inv
            text = wrap_ops(style, company, ask, hint, body, mark)
        else:
            body, lots = make_lots(bag, metric, ordinal, style)
            facts["inspections"] = lots
            text = wrap_qa(style, company, ask, hint, body, mark)
        rows.append({
            "id": f"v-t{task_id}-{i:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        })
    return rows


def generate(seed, per_task):
    if per_task < 1:
        return []
    bag = Bag(seed)
    names = company_names(bag, per_task * len(TASKS))
    rows = []
    cursor = 0
    for sample_no, task_id, metrics in TASKS:
        chosen = spread(bag, metrics, per_task)
        rows.extend(build_task(bag, sample_no, task_id, chosen, names[cursor:cursor + per_task]))
        cursor += per_task
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
