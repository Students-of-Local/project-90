#!/usr/bin/env python3
"""Blind validation cases for rate, percentage, and average metrics.

Prints one JSON object per line. Same seed, same rows.
"""

import argparse
import datetime
import hashlib
import json
import sys


COMPANIES = [
    "Merrimack Paper Goods",
    "Red Oak Cabinetry",
    "Lakeshore Fastener Works",
    "Campo Verde Produce",
    "Sable Ridge Mills",
    "Quarry Lane Packaging",
    "Hollis Bench Assembly",
    "Westwind Chemical Supply",
    "Pineholt Warehousing",
    "Dover Street Metals",
    "Calder Foundry Supply",
    "North Elm Provisions",
    "Brightwater Glassworks",
    "Kestrel Tool and Die",
    "Harborlane Foods",
    "Stonebridge Apparel",
]

TAGS = [
    "amber", "birch", "cedar", "drift", "elm", "frost", "grove", "hazel",
    "ivy", "juniper", "kiln", "linen", "maple", "north", "oak", "pine",
    "quarry", "ridge", "south", "timber", "upland", "valley", "west", "yellow",
    "zinc", "arbor", "brook", "clove", "dune", "ember", "flint", "glen",
    "heath", "inlet", "jasper", "kelp", "lark", "moss", "nimbus", "orchid",
]

METRIC_CUES = {
    "on_time_delivery_rate": ("on-time delivery rate", "on time delivery"),
    "order_fulfillment_rate": ("order fulfillment rate", "orders filled complete"),
    "inventory_turns": ("inventory turns", "inventory turnover"),
    "defect_percentage": ("defect percentage", "percent defective"),
    "average_defects_per_batch": ("average defects per batch", "mean defects per batch"),
}

STATUS_CUES = {
    "active": ("closed", "received", "active"),
    "cancelled": ("cancelled", "voided"),
}

TASK_METRICS = {
    159: (
        "on_time_delivery_rate",
        "order_fulfillment_rate",
        "inventory_turns",
    ),
    1435: (
        "defect_percentage",
        "average_defects_per_batch",
    ),
}

FORMULAS = {
    "on_time_delivery_rate": (
        "A kept row is on time when the delivery date is on or before the promise date. Divide the number of on-time kept rows by the number of kept rows. Quantity columns are not part of the arithmetic.",
        "Count kept rows whose delivery date is no later than the promise date, then divide by how many kept rows there are. Quantity columns are not part of the arithmetic.",
    ),
    "order_fulfillment_rate": (
        "Add units shipped on kept rows and divide by units ordered on those same rows. Dates are not part of the arithmetic.",
        "Using kept rows only, divide total units shipped by total units ordered. Dates are not part of the arithmetic.",
    ),
    "inventory_turns": (
        "Add cost of goods sold on kept periods and divide by the average ending inventory of those periods. Dates are not part of the arithmetic.",
        "Using kept periods only, divide total cost of goods sold by the mean ending inventory. Dates are not part of the arithmetic.",
    ),
    "defect_percentage": (
        "Add units defective on kept lots, divide by units inspected on those lots, and express the result as a percent. Dates are not part of the arithmetic.",
        "Using kept lots only, divide units defective by units inspected and write that quotient as a percent. Dates are not part of the arithmetic.",
    ),
    "average_defects_per_batch": (
        "Add defects on kept batches and divide by the number of kept batches. Dates and inspected counts are not part of the arithmetic.",
        "Using kept batches only, divide total defects by the count of batches. Dates and inspected counts are not part of the arithmetic.",
    ),
}

LABELS = {
    "on_time_delivery_rate": (
        {
            "ref": "Receipt",
            "mark": "Lane mark",
            "due": "Promise date",
            "done": "Delivery date",
            "a1": "Cartons listed",
            "a2": "Cartons tallied",
        },
        {
            "ref": "Load",
            "mark": "Dock mark",
            "due": "Date promised",
            "done": "Date delivered",
            "a1": "Pallet count",
            "a2": "Weight pounds",
        },
    ),
    "order_fulfillment_rate": (
        {
            "ref": "Order",
            "mark": "Register mark",
            "due": "Promise date",
            "done": "Ship date",
            "a1": "Units ordered",
            "a2": "Units shipped",
        },
        {
            "ref": "Release",
            "mark": "Book mark",
            "due": "Due date",
            "done": "Sent date",
            "a1": "Ordered units",
            "a2": "Shipped units",
        },
    ),
    "inventory_turns": (
        {
            "ref": "Period",
            "mark": "Books",
            "due": "Period start",
            "done": "Period end",
            "a1": "Cost of goods sold",
            "a2": "Ending inventory",
        },
        {
            "ref": "Period",
            "mark": "Stock mark",
            "due": "Start date",
            "done": "End date",
            "a1": "COGS",
            "a2": "Ending inventory value",
        },
    ),
    "defect_percentage": (
        {
            "ref": "Lot",
            "mark": "Disposition",
            "due": "Scheduled",
            "done": "Inspected on",
            "a1": "Units inspected",
            "a2": "Units defective",
        },
        {
            "ref": "Traveler",
            "mark": "Shop mark",
            "due": "Plan date",
            "done": "Check date",
            "a1": "Pieces inspected",
            "a2": "Defective pieces",
        },
    ),
    "average_defects_per_batch": (
        {
            "ref": "Batch",
            "mark": "Disposition",
            "due": "Scheduled",
            "done": "Inspected on",
            "a1": "Units inspected",
            "a2": "Defects",
        },
        {
            "ref": "Heat",
            "mark": "Shop mark",
            "due": "Plan date",
            "done": "Check date",
            "a1": "Inspected units",
            "a2": "Defects found",
        },
    ),
}

# Column order differs on every slot. Slot 3 is a crosstab: ref is the column header.
ORDERS = (
    ("due", "done", "mark", "ref", "a1", "a2"),
    ("a2", "a1", "done", "due", "ref", "mark"),
    ("ref", "a1", "a2", "mark", "due", "done"),
    ("mark", "due", "done", "a1", "a2"),
    ("a1", "mark", "a2", "due", "ref", "done"),
)

STYLES = ("pipe", "semi", "fixed", "cross", "pipe_foot")

LOG_METRIC = (
    "on_time_delivery_rate",
    "order_fulfillment_rate",
    "inventory_turns",
    "on_time_delivery_rate",
    "order_fulfillment_rate",
)
LOG_CUE = (
    "on-time delivery rate",
    "order fulfillment rate",
    "inventory turns",
    "on time delivery",
    "orders filled complete",
)
LOG_PREFIX = ("RCV", "SO", "PER", "DL", "REL")
LOG_CONTEXT = (
    "This delivery packet is the weekly reporting pack for on-time delivery rates.",
    "This extract is how the desk reports order fulfillment rates.",
    "This valuation sheet is where the desk reports inventory turns.",
    "The dock diary was copied into the schedule below.",
    "The order grid was copied from the sales book.",
)
LOG_ASK = (
    "Compute the {cue} for this packet.",
    "Compute the {cue} from the extract below.",
    "Compute the {cue} before the review meeting.",
    "Compute the {cue} from the schedule.",
    "Compute the {cue} after you read the grid.",
)

QUAL_METRIC = (
    "defect_percentage",
    "average_defects_per_batch",
    "defect_percentage",
    "average_defects_per_batch",
    "defect_percentage",
)
QUAL_CUE = (
    "defect percentage",
    "average defects per batch",
    "percent defective",
    "mean defects per batch",
    "defect percentage",
)
QUAL_PREFIX = ("LOT", "BQ", "HL", "HT", "TR")
QUAL_CONTEXT = (
    "The inspector signs the card after each lot is checked, then computes defect percentages.",
    "The lab computes averages from this batch extract and files it with the compounding record.",
    "Hold stock stays in the cage until the summary is scored.",
    "Each heat is written in its own column on this sheet.",
    "The traveler follows the job through the shop.",
)
QUAL_ASK = (
    "Compute the {cue} for this card.",
    "Compute the {cue} from the extract below.",
    "Compute the {cue} before the lot is released.",
    "Compute the {cue} from the schedule.",
    "Compute the {cue} after you read the grid.",
)
QUAL_CALC = (
    "Use the bench calculator.",
    "Run the arithmetic on a calculator.",
    "A calculator is required; do not estimate.",
    "The inspector calculates this with a calculator.",
    "Compute it on a calculator. The bench formula is above the grid.",
)

ENDS = (
    "End of lane packet.",
    "End of register extract.",
    "End of valuation sheet.",
    "End of schedule.",
    "End of shop packet.",
)

ACTIVE_WORD = ("received", "closed", "active", "received", "closed")
CANCEL_WORD = ("voided", "cancelled", "voided", "cancelled", "voided")
LABEL_VARIANT = (0, 0, 0, 1, 1)
FORMULA_VARIANT = (0, 1, 0, 1, 1)


class Draw(object):
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def draw_int(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest[:8], "big")

    def randint(self, lo, hi):
        span = hi - lo + 1
        return lo + (self.draw_int() % span)


def fail(msg):
    sys.stderr.write(msg + "\n")
    raise SystemExit(1)


def bounded(text, snippet):
    if snippet == "" or snippet is None:
        return False
    start = 0
    while True:
        i = text.find(snippet, start)
        if i < 0:
            return False
        before_ok = i == 0 or (not text[i - 1].isalnum())
        end = i + len(snippet)
        after_ok = end == len(text) or (not text[end].isalnum())
        if before_ok and after_ok:
            return True
        start = i + 1


def fold_input(text):
    return " ".join(text.lower().split())


def wording_key(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append("0")
                in_digits = True
            in_space = False
        elif ch.isspace():
            in_digits = False
            if not in_space:
                out.append(" ")
                in_space = True
        else:
            in_digits = False
            in_space = False
            out.append(ch)
    return "".join(out).strip()


def is_iso(s):
    if len(s) != 10 or s[4] != "-" or s[7] != "-":
        return False
    y, m, d = s[0:4], s[5:7], s[8:10]
    if not (y.isdigit() and m.isdigit() and d.isdigit()):
        return False
    try:
        datetime.date(int(y), int(m), int(d))
    except ValueError:
        return False
    return True


def make_line(ref, status, due, done, a1, a2):
    return {
        "ref": ref,
        "status": status,
        "date_due": due,
        "date_done": done,
        "amount_1": a1,
        "amount_2": a2,
    }


def due_and_done(draw, timing):
    month = draw.randint(4, 9)
    if timing == "same":
        day = draw.randint(8, 20)
        due = datetime.date(2026, month, day)
        done = due
    elif timing == "early":
        day = draw.randint(10, 20)
        back = draw.randint(1, 6)
        due = datetime.date(2026, month, day)
        done = due - datetime.timedelta(days=back)
    elif timing == "late":
        day = draw.randint(8, 18)
        ahead = draw.randint(1, 6)
        due = datetime.date(2026, month, day)
        done = due + datetime.timedelta(days=ahead)
    elif timing == "early_cross":
        day = draw.randint(1, 3)
        due = datetime.date(2026, month, day)
        done = due - datetime.timedelta(days=day + 2)
    elif timing == "late_cross":
        day = draw.randint(26, 28)
        ahead = draw.randint(6, 10)
        due = datetime.date(2026, month, day)
        done = due + datetime.timedelta(days=ahead)
    else:
        raise RuntimeError("bad timing")
    if timing in ("early", "early_cross") and not (done < due):
        raise RuntimeError("early date")
    if timing in ("late", "late_cross") and not (done > due):
        raise RuntimeError("late date")
    if timing == "same" and done != due:
        raise RuntimeError("same date")
    # Same-month early and late stay inside the month so a month-only compare fails.
    if timing == "early" and done.month != due.month:
        raise RuntimeError("early crossed")
    if timing == "late" and done.month != due.month:
        raise RuntimeError("late crossed")
    if timing == "early_cross" and done.month == due.month:
        raise RuntimeError("early did not cross")
    if timing == "late_cross" and done.month == due.month:
        raise RuntimeError("late did not cross")
    return due.isoformat(), done.isoformat()


def month_bounds(month):
    start = datetime.date(2026, month, 1)
    if month == 12:
        end = datetime.date(2026, 12, 31)
    else:
        end = datetime.date(2026, month + 1, 1) - datetime.timedelta(days=1)
    return start.isoformat(), end.isoformat()


def pick_months(draw, k):
    avail = list(range(1, 13))
    chosen = []
    for _ in range(k):
        j = draw.randint(0, len(avail) - 1)
        chosen.append(avail.pop(j))
    chosen.sort()
    return chosen


def unique_ref(draw, prefix, used):
    for _ in range(30):
        ref = prefix + "-" + str(draw.randint(1000, 9999))
        if ref not in used:
            used.append(ref)
            return ref
    raise RuntimeError("refs")


def build_otd(draw, prefix, specs):
    used = []
    lines = []
    for timing, status in specs:
        due, done = due_and_done(draw, timing)
        a1 = draw.randint(40, 800)
        if status == "cancelled" and timing == "late_cross":
            a2 = 0
        else:
            a2 = draw.randint(40, 800)
        ref = unique_ref(draw, prefix, used)
        lines.append(make_line(ref, status, due, done, a1, a2))
    return lines


def build_fill(draw, prefix, specs):
    used = []
    lines = []
    for timing, status, kind in specs:
        due, done = due_and_done(draw, timing)
        ordered = draw.randint(120, 480)
        if kind == "exact":
            shipped = ordered
        elif kind == "short":
            shipped = ordered - draw.randint(10, 50)
        elif kind == "over":
            shipped = ordered + draw.randint(10, 40)
        elif kind == "zero":
            shipped = 0
        else:
            raise RuntimeError("fill kind")
        if kind == "short" and not (0 < shipped < ordered):
            raise RuntimeError("short fill")
        if kind == "over" and not (shipped > ordered):
            raise RuntimeError("over fill")
        ref = unique_ref(draw, prefix, used)
        lines.append(make_line(ref, status, due, done, ordered, shipped))
    return lines


def build_inv(draw, k, decimal_index, cancel_index):
    months = pick_months(draw, k)
    lines = []
    for idx, month in enumerate(months):
        due, done = month_bounds(month)
        ref = "PER-" + "%02d" % month
        status = "cancelled" if idx == cancel_index else "active"
        if status == "cancelled":
            a1 = draw.randint(100000, 180000)
            a2 = draw.randint(10000, 25000)
        else:
            base = draw.randint(20000, 70000)
            if idx == decimal_index:
                a1 = float(base) + 0.5
            else:
                a1 = base
            a2 = draw.randint(10000, 40000)
        if a2 <= 0:
            raise RuntimeError("inventory denominator")
        lines.append(make_line(ref, status, due, done, a1, a2))
    return lines


def build_counted(draw, prefix, specs):
    used = []
    lines = []
    for timing, status, kind in specs:
        due, done = due_and_done(draw, timing)
        inspected = draw.randint(200, 900)
        if kind == "zero":
            defective = 0
        elif kind == "some":
            defective = draw.randint(40, 80)
        elif kind == "many":
            defective = draw.randint(81, 150)
        else:
            raise RuntimeError("count kind")
        if defective >= inspected:
            raise RuntimeError("defect range")
        ref = unique_ref(draw, prefix, used)
        lines.append(make_line(ref, status, due, done, inspected, defective))
    return lines


def logistics_lines(draw, slot, prefix):
    if slot == 0:
        return build_otd(
            draw,
            prefix,
            (
                ("early", "active"),
                ("same", "active"),
                ("late", "active"),
                ("late_cross", "cancelled"),
            ),
        )
    if slot == 1:
        return build_fill(
            draw,
            prefix,
            (
                ("same", "active", "exact"),
                ("late", "active", "short"),
                ("early", "active", "over"),
                ("late_cross", "cancelled", "zero"),
            ),
        )
    if slot == 2:
        return build_inv(draw, 4, decimal_index=0, cancel_index=3)
    if slot == 3:
        return build_otd(
            draw,
            prefix,
            (
                ("late_cross", "active"),
                ("late", "active"),
                ("early_cross", "active"),
                ("same", "active"),
                ("early", "cancelled"),
            ),
        )
    if slot == 4:
        return build_fill(
            draw,
            prefix,
            (
                ("same", "active", "exact"),
                ("early", "active", "short"),
                ("late", "active", "over"),
                ("same", "active", "zero"),
                ("late_cross", "cancelled", "over"),
            ),
        )
    raise RuntimeError("log slot")


def quality_lines(draw, slot, prefix):
    if slot == 0:
        return build_counted(
            draw,
            prefix,
            (
                ("early", "active", "some"),
                ("same", "active", "zero"),
                ("late", "active", "some"),
                ("late_cross", "cancelled", "many"),
            ),
        )
    if slot == 1:
        return build_counted(
            draw,
            prefix,
            (
                ("early", "active", "some"),
                ("same", "active", "zero"),
                ("late", "active", "some"),
                ("late_cross", "cancelled", "many"),
            ),
        )
    if slot == 2:
        return build_counted(
            draw,
            prefix,
            (
                ("late", "active", "many"),
                ("early", "active", "some"),
                ("early_cross", "cancelled", "many"),
                ("same", "active", "zero"),
            ),
        )
    if slot == 3:
        return build_counted(
            draw,
            prefix,
            (
                ("early", "active", "some"),
                ("late", "active", "some"),
                ("same", "active", "zero"),
                ("late_cross", "cancelled", "many"),
                ("early_cross", "active", "some"),
            ),
        )
    if slot == 4:
        return build_counted(
            draw,
            prefix,
            (
                ("same", "active", "some"),
                ("early", "active", "some"),
                ("late", "active", "zero"),
                ("early_cross", "active", "some"),
                ("late_cross", "cancelled", "many"),
            ),
        )
    raise RuntimeError("qual slot")


def cell_value(row, mark, key):
    if key == "ref":
        return row["ref"]
    if key == "mark":
        return mark
    if key == "due":
        return row["date_due"]
    if key == "done":
        return row["date_done"]
    if key == "a1":
        return json.dumps(row["amount_1"])
    if key == "a2":
        return json.dumps(row["amount_2"])
    raise RuntimeError("cell")


def render_pipe(headers, records):
    out = [" | ".join(headers)]
    for rec in records:
        out.append(" | ".join(rec))
    return out


def render_semi(headers, records):
    out = ["; ".join(headers)]
    for rec in records:
        out.append("; ".join(rec))
    return out


def render_fixed(headers, records):
    rows = [headers] + records
    ncol = len(headers)
    widths = []
    for c in range(ncol):
        widest = 0
        for rec in rows:
            if len(rec[c]) > widest:
                widest = len(rec[c])
        widths.append(widest + 2)
    out = []
    for rec in rows:
        pieces = []
        for c in range(ncol):
            pieces.append(rec[c].ljust(widths[c]))
        out.append("".join(pieces).rstrip())
    return out


def render_cross(lines, marks, labels, field_keys):
    refs = [row["ref"] for row in lines]
    out = ["Item | " + " | ".join(refs)]
    for key in field_keys:
        vals = []
        for row, mark in zip(lines, marks):
            vals.append(cell_value(row, mark, key))
        out.append(labels[key] + " | " + " | ".join(vals))
    return out


def marks_of(lines, active_word, cancel_word):
    marks = []
    for row in lines:
        if row["status"] == "active":
            marks.append(active_word)
        elif row["status"] == "cancelled":
            marks.append(cancel_word)
        else:
            raise RuntimeError("status")
    return marks


def packet_tag(i):
    if i < 5:
        return None
    a = TAGS[i % len(TAGS)]
    b = TAGS[(i // len(TAGS) + 7) % len(TAGS)]
    return "Packet tag " + a + " " + b


def render_packet(style, lines, marks, labels, order, preamble, footer):
    if style == "cross":
        table = render_cross(lines, marks, labels, order)
    else:
        headers = [labels[key] for key in order]
        records = []
        for row, mark in zip(lines, marks):
            records.append([cell_value(row, mark, key) for key in order])
        if style == "pipe" or style == "pipe_foot":
            table = render_pipe(headers, records)
        elif style == "semi":
            table = render_semi(headers, records)
        elif style == "fixed":
            table = render_fixed(headers, records)
        else:
            raise RuntimeError("style")
    parts = []
    parts.extend(preamble)
    parts.append("")
    parts.extend(table)
    parts.append("")
    parts.extend(footer)
    return "\n".join(parts)


def next_company(draw, pool):
    if not pool:
        pool.extend(COMPANIES)
    j = draw.randint(0, len(pool) - 1)
    return pool.pop(j)


def fill_ask(template, cue):
    return template.replace("{cue}", cue)


def build_case(draw, pool, sample_no, i):
    slot = i % 5
    company = next_company(draw, pool)
    active_word = ACTIVE_WORD[slot]
    cancel_word = CANCEL_WORD[slot]
    style = STYLES[slot]
    order = ORDERS[slot]
    variant = LABEL_VARIANT[slot]
    formula_i = FORMULA_VARIANT[slot]
    if sample_no == 159:
        metric = LOG_METRIC[slot]
        cue = LOG_CUE[slot]
        lines = logistics_lines(draw, slot, LOG_PREFIX[slot])
        desk = "Operations desk"
        context = LOG_CONTEXT[slot]
        ask = fill_ask(LOG_ASK[slot], cue)
        rule_label = "Standing rule: "
        calc = None
    elif sample_no == 1435:
        metric = QUAL_METRIC[slot]
        cue = QUAL_CUE[slot]
        lines = quality_lines(draw, slot, QUAL_PREFIX[slot])
        desk = "Quality desk"
        context = QUAL_CONTEXT[slot]
        ask = fill_ask(QUAL_ASK[slot], cue)
        rule_label = "Bench formula: "
        calc = QUAL_CALC[slot]
    else:
        raise RuntimeError("sample")
    if cue not in METRIC_CUES[metric]:
        raise RuntimeError("cue")
    formula = FORMULAS[metric][formula_i]
    rule = (
        rule_label
        + formula
        + " Kept rows are every row except those marked "
        + cancel_word
        + "."
    )
    preamble = [desk, company, context]
    footer = [ENDS[slot]]
    if style == "pipe_foot":
        footer = [ask, ENDS[slot]]
    else:
        preamble.append(ask)
    preamble.append(rule)
    if calc:
        preamble.append(calc)
    tag = packet_tag(i)
    if tag:
        footer.append(tag)
    marks = marks_of(lines, active_word, cancel_word)
    labels = LABELS[metric][variant]
    text = render_packet(style, lines, marks, labels, order, preamble, footer)
    row_id = "v-s" + str(sample_no) + "-" + "%02d" % i
    return {
        "id": row_id,
        "sample_no": sample_no,
        "input": text,
        "facts": {
            "company": company,
            "metric": metric,
            "lines": lines,
        },
        "_marks": marks,
    }


def generate(seed, per_task):
    draw = Draw(seed)
    pool = list(COMPANIES)
    rows = []
    for sample_no in (159, 1435):
        for i in range(per_task):
            rows.append(build_case(draw, pool, sample_no, i))
    return rows


def check_phrase(text, snippet, where):
    if not bounded(text, snippet):
        fail("missing phrase at " + where + ": " + snippet)


def validate(rows, per_task):
    if len(rows) != per_task * 2:
        fail("row count")
    folded = []
    ids = []
    by_sample = {159: [], 1435: []}
    for row in rows:
        if set(row.keys()) != {"id", "sample_no", "input", "facts", "_marks"}:
            fail("row keys")
        if "expected" in row:
            fail("expected")
        sample_no = row["sample_no"]
        if sample_no not in by_sample or type(sample_no) is not int:
            fail("sample_no")
        ident = row["id"]
        if type(ident) is not str or not ident.startswith("v-"):
            fail("id prefix")
        rest = ident[2:]
        if not (1 <= len(rest) <= 40):
            fail("id length")
        for ch in rest:
            if not (ch.isalnum() or ch == "-"):
                fail("id char")
        if ident in ids:
            fail("dup id")
        ids.append(ident)
        text = row["input"]
        if type(text) is not str or text.strip() == "":
            fail("input")
        key = fold_input(text)
        if key in folded:
            fail("dup input")
        folded.append(key)
        facts = row["facts"]
        if set(facts.keys()) != {"company", "metric", "lines"}:
            fail("fact keys")
        company = facts["company"]
        metric = facts["metric"]
        lines = facts["lines"]
        if type(company) is not str or company.strip() == "" or company not in COMPANIES:
            fail("company")
        if metric not in TASK_METRICS[sample_no]:
            fail("metric task")
        if type(lines) is not list or len(lines) < 3:
            fail("lines")
        check_phrase(text, company, ident)
        cue_hit = False
        for cue in METRIC_CUES[metric]:
            if bounded(text, cue):
                cue_hit = True
        if not cue_hit:
            fail("metric cue " + ident)
        for other, cues in METRIC_CUES.items():
            if other == metric:
                continue
            for cue in cues:
                if bounded(text, cue):
                    fail("foreign cue " + cue + " in " + ident)
        marks = row["_marks"]
        if len(marks) != len(lines):
            fail("marks")
        seen_ref = []
        statuses = set()
        for idx, line in enumerate(lines):
            if set(line.keys()) != {
                "ref",
                "status",
                "date_due",
                "date_done",
                "amount_1",
                "amount_2",
            }:
                fail("line keys")
            ref = line["ref"]
            status = line["status"]
            due = line["date_due"]
            done = line["date_done"]
            a1 = line["amount_1"]
            a2 = line["amount_2"]
            if type(ref) is not str or ref.strip() == "" or ref in seen_ref:
                fail("ref")
            seen_ref.append(ref)
            if status not in STATUS_CUES:
                fail("status")
            statuses.add(status)
            mark = marks[idx]
            if mark not in STATUS_CUES[status]:
                fail("mark cue")
            if type(due) is not str or not is_iso(due):
                fail("due")
            if type(done) is not str or not is_iso(done):
                fail("done")
            if type(a1) not in (int, float) or type(a2) not in (int, float):
                fail("amount type")
            check_phrase(text, ref, ident)
            check_phrase(text, mark, ident)
            check_phrase(text, due, ident)
            check_phrase(text, done, ident)
            check_phrase(text, json.dumps(a1), ident)
            check_phrase(text, json.dumps(a2), ident)
        if statuses != {"active", "cancelled"}:
            fail("row statuses " + ident)
        by_sample[sample_no].append(row)
    for sample_no, group in by_sample.items():
        if len(group) != per_task:
            fail("per task")
        metrics = set()
        statuses = set()
        words = {}
        for row in group:
            metrics.add(row["facts"]["metric"])
            for line in row["facts"]["lines"]:
                statuses.add(line["status"])
            wk = wording_key(row["input"])
            words[wk] = words.get(wk, 0) + 1
        if len(metrics) < 2:
            fail("metric variety")
        for metric in metrics:
            if metric not in TASK_METRICS[sample_no]:
                fail("metric set")
        if statuses != {"active", "cancelled"}:
            fail("status variety")
        for wk, count in words.items():
            if count * 2 > len(group):
                fail("wording variety")


def public_row(row):
    return {
        "id": row["id"],
        "sample_no": row["sample_no"],
        "input": row["input"],
        "facts": row["facts"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int, dest="per_task")
    args = parser.parse_args()
    if args.per_task < 1:
        fail("per-task")
    rows = generate(args.seed, args.per_task)
    validate(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(public_row(row), ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
