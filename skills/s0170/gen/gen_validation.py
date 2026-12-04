import argparse
import hashlib
import json


NL = chr(10)

PROGRAMS = (
    "Northline Continuity Program",
    "Cedar Mill Continuity",
    "Westford Continuity Office",
    "Larkspur Continuity Plan",
    "Red Oak Continuity Program",
    "Brightwater Continuity",
    "Fieldstone Continuity Office",
    "Maple Yard Continuity",
    "Southbend Continuity Program",
    "Ironbridge Continuity",
    "Clearwater Continuity Office",
    "Stonegate Continuity",
    "Pinehurst Continuity Program",
    "Ashland Continuity Office",
    "Harrow Continuity File",
    "Quarry Continuity Program",
)
PERIODS = (
    "FY2022 Q1",
    "FY2023 Q2",
    "FY2024 Q3",
    "FY2025 Q4",
    "FY2026 Q1",
    "CY2024 H1",
    "CY2024 H2",
    "CY2025 H1",
    "CY2025 H2",
    "FY2023 Q4",
    "FY2026 Q2",
    "FY2022 Q4",
)
SIGNERS = (
    "Ada Pell",
    "Nils Holm",
    "Ruth Okonkwo",
    "Evan Cho",
    "Mara Singh",
    "Paul Ibarra",
    "Helen Brooks",
    "Omar Farid",
    "Greta Lind",
    "Yves Martin",
)
SPOTS = (
    "east bay",
    "north loft",
    "south cage",
    "west shed",
    "river dock",
    "hill annex",
    "mill floor",
    "oak room",
    "pine loft",
    "clay yard",
)
OPS = (
    ("Night shift uptime hours", "operational", "count"),
    ("Warehouse recovery completions", "operational", "count"),
    ("Call tree drill rounds", "operational", "count"),
    ("After hours incident closures", "operational", "count"),
    ("Spare dock availability slots", "operational", "count"),
)
FINS = (
    ("Generator fuel cost", "financial", "money"),
    ("Overtime spend total", "financial", "money"),
    ("Reserve budget draw", "financial", "money"),
    ("Kept contract revenue", "financial", "money"),
    ("Lease savings booked", "financial", "money"),
)
MODES = ("met", "exceeded", "missed")
PHRASES = {
    "met": ("met target", "on target"),
    "exceeded": ("exceeded", "above target"),
    "missed": ("missed", "below target"),
}
SIZES = (2, 3, 4, 2, 5, 3, 4, 3, 2, 5)
LAYOUTS = (
    {
        "title": "WORK ORDER PACKET",
        "blurb": "Prepare the quarterly report from this shop packet. Summarize operational results, financial performance, and accomplishments of the objectives. The quantity ordered is the figure written on the plan. The quantity finished is the figure the period produced. The stamp is the accomplishment.",
        "program_label": "Charter title",
        "period_label": "Window label",
        "plan_head": "PLAN GOALS",
        "log_head": "RECORDED STUBS",
        "plan_fmt": "Job {name} at {spot} | quantity ordered {plan}",
        "log_fmt": "Job {name} at {spot} | quantity finished {log} | stamp {phrase}",
        "style": "plain",
        "distractor": "The old stub was thrown away before this packet was clipped.",
    },
    {
        "title": "APPROPRIATION AND REGISTER",
        "blurb": "Write the quarterly report from this appropriation and the purchasing register. Summarize operational results, financial performance, and accomplishments of the objectives. Authorized is the figure written on the plan. Drawn is the figure the period produced. The mark is the accomplishment.",
        "program_label": "Sheet title",
        "period_label": "Fiscal stamp",
        "plan_head": "GOALS AUTHORIZED",
        "log_head": "RECORDED DRAWS",
        "plan_fmt": "Authorized {plan} for {name} kept at {spot}",
        "log_fmt": "Drawn {log} | mark {phrase} | item {name} | desk {spot}",
        "style": "comma",
        "distractor": "The calculator on the desk is for the clerks and not part of the sheet.",
    },
    {
        "title": "DELIVERY PACKET",
        "blurb": "Draft the quarterly report from this delivery packet. Summarize operational results, financial performance, and accomplishments of the objectives. The quota is the figure written on the plan. The figure after Delivered is the one the period produced. The accomplishment phrase follows the word then.",
        "program_label": "Card heading",
        "period_label": "Delivery window",
        "plan_head": "GOAL CARDS",
        "log_head": "RECORDED DELIVERIES",
        "plan_fmt": "Card {name} / quota {plan} / bay {spot}",
        "log_fmt": "Delivered {log} then {phrase} for {name} at {spot}",
        "style": "dollar",
        "distractor": "The driver left the packet on the bench by the door.",
    },
    {
        "title": "STEERING MINUTES",
        "blurb": "Assemble the quarterly report from these minutes. Summarize operational results, financial performance, and accomplishments of the objectives. The written figure is the one on the plan. The figure the clerk gave from the log is the one the period produced. The words the clerk wrote are the accomplishment.",
        "program_label": "Minutes heading",
        "period_label": "Sitting label",
        "plan_head": "GOALS READ FROM THE PLAN",
        "log_head": "RECORDED LOG",
        "plan_fmt": "The chair read {name} from the plan while sitting at {spot}, and the written figure was {plan}.",
        "log_fmt": "The clerk then read {name} from the log at {spot}, giving {log}, and wrote {phrase}.",
        "style": "plain",
        "distractor": "The urn was refilled before the sitting began.",
    },
    {
        "title": "INVOICE PACKET",
        "blurb": "Compile the quarterly report from the charter and the invoices. Summarize operational results, financial performance, and accomplishments of the objectives. The charter bench is the figure written on the plan. The accomplishment phrase opens the invoice line, and the figure beside it is the one the period produced.",
        "program_label": "Invoice caption",
        "period_label": "Billing window",
        "plan_head": "CHARTER GOALS",
        "log_head": "RECORDED INVOICES",
        "plan_fmt": "{name} | charter bench {plan} | held at {spot}",
        "log_fmt": "{phrase} recorded beside {log} on the invoice for {name} ({spot})",
        "style": "comma",
        "distractor": "Staple the charter in front of the invoices.",
    },
    {
        "title": "DATA FILE WITH CODEBOOK",
        "blurb": "Build the quarterly report from this data file and codebook. Summarize operational results, financial performance, and accomplishments of the objectives. A PLAN row is the objective, then the figure written on the plan. A LOG row opens with the accomplishment phrase, then the objective, then the figure the period produced.",
        "program_label": "File heading",
        "period_label": "File window",
        "plan_head": "GOAL ROWS",
        "log_head": "RECORDED LOG ROWS",
        "plan_fmt": "PLAN {name} {plan} {spot}",
        "log_fmt": "LOG {phrase} {name} {log} {spot}",
        "style": "plain",
        "distractor": "Keep the codebook with the file.",
    },
    {
        "title": "TWO ATTACHMENT MEMO",
        "blurb": "Produce the quarterly report from the two attachments. Summarize operational results, financial performance, and accomplishments of each objective. Attachment A holds the figure written on the plan. Attachment B holds the figure the period produced, then the accomplishment phrase.",
        "program_label": "Memo heading",
        "period_label": "Memo window",
        "plan_head": "GOAL ATTACHMENT",
        "log_head": "RECORDED ATTACHMENT",
        "plan_fmt": "Attachment A lists {plan} as the figure written for {name} ({spot}).",
        "log_fmt": "Attachment B lists {log} as the figure produced for {name}, marked {phrase} ({spot}).",
        "style": "dollar",
        "distractor": "Route both attachments to the chair after the read.",
    },
    {
        "title": "FIXED SCORECARD",
        "blurb": "Draw up the quarterly report from this scorecard. Summarize operational results, financial performance, and accomplishments of the listed objectives. The plan side starts with the figure written on the plan. The recorded side starts with the accomplishment phrase, then the figure the period produced.",
        "program_label": "Board heading",
        "period_label": "Board window",
        "plan_head": "GOAL SIDE",
        "log_head": "RECORDED SIDE",
        "plan_fmt": "{plan} :: {spot} :: {name}",
        "log_fmt": "{phrase} :: {log} :: {spot} :: {name}",
        "style": "comma",
        "distractor": "The scorecard is handwritten.",
    },
    {
        "title": "RECONCILIATION CHECKLIST",
        "blurb": "Type the quarterly report by reconciling the rows. Summarize operational results, financial performance, and accomplishments. A result row carries the accomplishment phrase, the objective, and the figure the period produced. A plan row carries the objective and the figure written on the plan.",
        "program_label": "Checklist heading",
        "period_label": "Checklist window",
        "plan_head": "GOAL ROWS TO MATCH",
        "log_head": "RECORDED ROWS",
        "plan_fmt": "Plan row {name} -> {plan} @ {spot}",
        "log_fmt": "Result row {phrase} / {name} / {log} @ {spot}",
        "style": "plain",
        "distractor": "Check the result rows against the plan rows before the report is typed.",
    },
    {
        "title": "BOARD EXHIBIT",
        "blurb": "Issue the quarterly report from this exhibit. Summarize operational results, financial performance, and accomplishments for each objective on the plan. The exhibit plan shows the figure written on the plan. The exhibit results show the figure the period produced and the accomplishment phrase.",
        "program_label": "Exhibit heading",
        "period_label": "Exhibit window",
        "plan_head": "GOAL EXHIBIT",
        "log_head": "RECORDED EXHIBIT",
        "plan_fmt": "Exhibit line for {name}: the plan figure is shown as {plan} ({spot}).",
        "log_fmt": "Exhibit line for {name}: the produced figure is shown as {log} and the accomplishment reads {phrase} ({spot}).",
        "style": "dollar",
        "distractor": "The exhibit was copied for the chair and the file room.",
    },
)


class Bag:
    def __init__(self, seed, salt):
        self.seed = seed
        self.salt = salt
        self.n = 0

    def below(self, limit):
        digest = hashlib.sha256(f"{self.seed}-{self.salt}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], "big") % limit


def phrase_for(status, i, j):
    return PHRASES[status][(i + j) % 2]


def split_kinds(i):
    k = SIZES[i % 10]
    n_op = (k + (i % 2)) // 2
    if n_op < 1:
        n_op = 1
    if n_op > k - 1:
        n_op = k - 1
    return n_op, k - n_op


def arrange(ops, fins, i):
    if i % 3 == 0:
        return list(ops) + list(fins)
    if i % 3 == 1:
        return list(fins) + list(ops)
    rows = []
    a = 0
    b = 0
    while a < len(ops) or b < len(fins):
        if a < len(ops):
            rows.append(ops[a])
            a += 1
        if b < len(fins):
            rows.append(fins[b])
            b += 1
    return rows


def show(n, unit, style):
    if n < 0:
        mag = abs(n)
        if mag >= 1000 and style in ("comma", "dollar"):
            text = "-" + f"{mag:,}"
        else:
            text = "-" + str(mag)
    elif unit == "money" and style == "dollar":
        text = "$" + f"{n:,}"
    elif n >= 1000 and style in ("comma", "dollar"):
        text = f"{n:,}"
    else:
        text = str(n)
    if unit == "money" and style != "dollar":
        text += " dollars"
    return text


def build(seed, i):
    program = PROGRAMS[(Bag(seed, "prog").below(len(PROGRAMS)) + i) % len(PROGRAMS)]
    period = PERIODS[(Bag(seed, "per").below(len(PERIODS)) + i) % len(PERIODS)]
    signer = SIGNERS[(Bag(seed, "sign").below(len(SIGNERS)) + i) % len(SIGNERS)]
    spot_shift = Bag(seed, "spot").below(len(SPOTS))
    bag = Bag(seed, "n-%d" % i)
    n_op, n_fin = split_kinds(i)
    start = bag.below(5)
    ops = [OPS[(start + t) % 5] for t in range(n_op)]
    fins = [FINS[(start + t) % 5] for t in range(n_fin)]
    seq = arrange(ops, fins, i)
    count_cursor = 30 + bag.below(40)
    if i % 10 in (1, 2, 4, 7, 9):
        money_cursor = 1100000 + bag.below(40) * 500
    else:
        money_cursor = 80000 + bag.below(40) * 500
    objs = []
    for j, item in enumerate(seq):
        name, kind, unit = item
        if unit == "count":
            target = count_cursor
            count_cursor += 8
            delta = 1 + bag.below(3)
        else:
            target = money_cursor
            money_cursor += 20000
            delta = 500 * (1 + bag.below(8))
        if i % 10 == 2:
            mode = "met"
        else:
            mode = MODES[(i + j) % 3]
        if mode == "met":
            actual = target
        elif mode == "exceeded":
            actual = target + delta
        else:
            actual = target - delta
        objs.append({
            "name": name,
            "kind": kind,
            "unit": unit,
            "target": target,
            "actual": actual,
            "status": mode,
            "phrase": phrase_for(mode, i, j),
            "spot": SPOTS[(spot_shift + i + j) % len(SPOTS)],
        })
    if i % 10 == 0:
        for j, obj in enumerate(objs):
            if obj["kind"] == "operational":
                obj["actual"] = 0
                obj["status"] = "missed"
                obj["phrase"] = phrase_for("missed", i, j)
                break
    if i % 10 == 1:
        for j, obj in enumerate(objs):
            if obj["kind"] == "financial":
                obj["actual"] = -1500 * (1 + (start % 3))
                obj["status"] = "missed"
                obj["phrase"] = phrase_for("missed", i, j)
                break
    text = render(i, program, period, signer, objs)
    facts = {
        "program": program,
        "period": period,
        "objectives": [
            {
                "name": obj["name"],
                "kind": obj["kind"],
                "target": obj["target"],
                "actual": obj["actual"],
                "status_cue": obj["status"],
            }
            for obj in objs
        ],
    }
    return {
        "id": "v-t170-%02d" % i,
        "sample_no": 170,
        "input": text,
        "facts": facts,
    }


def render(i, program, period, signer, objs):
    spec = LAYOUTS[i % 10]
    style = spec["style"]
    plan_lines = []
    log_lines = []
    for obj in objs:
        plan_lines.append(spec["plan_fmt"].format(
            name=obj["name"],
            plan=show(obj["target"], obj["unit"], style),
            spot=obj["spot"],
        ))
        log_lines.append(spec["log_fmt"].format(
            name=obj["name"],
            log=show(obj["actual"], obj["unit"], style),
            phrase=obj["phrase"],
            spot=obj["spot"],
        ))
    parts = [
        spec["title"],
        spec["blurb"],
        spec["program_label"],
        program,
        spec["period_label"],
        period,
        "File clerk " + signer,
        spec["distractor"],
        "",
    ]
    chunks = (
        (spec["plan_head"], plan_lines),
        (spec["log_head"], log_lines),
    )
    if i % 2 == 1:
        chunks = (chunks[1], chunks[0])
    for idx, (head, lines) in enumerate(chunks):
        if idx:
            parts.append("")
        parts.append(head)
        parts.extend(lines)
    return NL.join(parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build(args.seed, i), ensure_ascii=False))


if __name__ == "__main__":
    main()
