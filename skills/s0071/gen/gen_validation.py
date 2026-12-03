"""Blind validation cases for wind-operations cost estimates."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 71

SITES = [
    "Red Cedar Ridge",
    "Harrow Flats",
    "Millstone Reach",
    "Larkspur Mesa",
    "Cottonwood Gap",
    "Ironweed Plain",
    "Sable Point",
    "Briar Hollow",
    "Cinder Wash",
    "Yellowbank Hills",
    "Northline Prairie",
    "Osprey Bench",
]

LEADS = [
    "Lena Cho",
    "Marcus Hale",
    "Priya Nand",
    "Owen Briggs",
    "Sara Quill",
    "Edith Marsh",
    "Noah Pell",
    "Ruth Okonkwo",
    "Caleb Voss",
    "Mina Hart",
    "Elena Voss",
    "Jonah Pike",
]

TURBINES = [
    "Alder",
    "Birch",
    "Cedar",
    "Dogwood",
    "Elm",
    "Fir",
    "Gum",
    "Hazel",
    "Ivy",
    "Juniper",
    "Kelp",
    "Larch",
]

CREWS = [
    "plant crew",
    "night crew",
    "contract crew",
    "roving crew",
]

PM_TASKS = [
    "gearbox oil sample",
    "blade bolt torque",
    "yaw grease route",
    "pitch battery service",
    "tower bolt survey",
    "converter filter change",
    "anemometer inspection",
    "slip ring cleaning",
]

REPAIR_TASKS = [
    "hydraulic leak",
    "generator bearing noise",
    "pitch valve failure",
    "collector cable fault",
    "cooling fan replacement",
    "yaw brake drag",
    "blade crack closeout",
    "transformer overheat",
]

MARKS = [
    "Aspen", "Birchleaf", "Cinder", "Drift", "Elmwood", "Fallow", "Gorse",
    "Hawthorn", "Iris", "Junco", "Kestrel", "Linden", "Mallow", "Nettle",
    "Osprey", "Pebble", "Quill", "Rowan", "Sumac", "Thistle", "Umber",
    "Vetch", "Willow", "Yarrow", "Zephyr", "Bramble", "Clover", "Dunlin",
    "Fennel", "Gannet", "Heath", "Indigo", "Laurel", "Mesa", "Nimbus",
    "Orchard", "Prairie", "Quarry", "Reed", "Sage",
]

PERIODS = [
    "January 2026",
    "February 2026",
    "March 2026",
    "April 2026",
    "May 2026",
    "June 2026",
    "July 2026",
    "August 2026",
    "September 2026",
    "October 2026",
    "November 2026",
    "December 2026",
    "Spring 2026",
    "Summer 2026",
    "Fall 2026",
    "Winter 2026",
    "Q1 2026",
    "Q2 2026",
    "Q3 2026",
    "Q4 2026",
]

JOBS = ["Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf", "Hotel"]

PM_COUNTS = [1, 2, 1, 2, 1, 2, 3, 1, 3, 2]
REPAIR_COUNTS = [1, 1, 2, 2, 1, 2, 1, 2, 2, 3]

COVERS = [
    "These source bookings support an estimate of operations costs, covering repair work and preventive maintenance.",
    "Operations will estimate costs from the repair tickets and the preventive maintenance tickets in this packet.",
    "Reconcile the sheets below before estimating operations costs for repairs and preventive maintenance.",
    "The register is the backup for operations cost estimates and lists both repairs and preventive maintenance.",
    "Look up each crew rate, then estimate operations costs for the repair and the preventive maintenance job.",
    "The invoice and the in-house sheet are the source for estimating operations costs on repairs and preventive maintenance.",
    "Shift notes below are the field source for an operations cost estimate that includes repairs and preventive maintenance.",
    "Match payroll to purchasing, then the operations cost estimate can cover repairs and preventive maintenance.",
    "This binder is the raw source for estimating operations costs, repairs and preventive maintenance included.",
    "The site sent these work orders so operations can estimate costs for repairs and preventive maintenance.",
]

NOTES = [
    "Roads were open and no crane was on site.",
    "The nacelle hoist stayed parked through the shift.",
    "Storeroom counts were taken at dusk.",
    "The register was pulled from the site clipboard.",
    "Crew rates come from the standing labor agreement.",
    "The contractor left the invoice with the shift lead.",
    "The handover covers the closed shift only.",
    "Payroll and purchasing were exported the same morning.",
    "The appendices were scanned into the cost binder.",
    "The clerk sent the attachments before leaving site.",
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def take(self):
        raw = digest(self.seed, self.n)
        self.n += 1
        return int.from_bytes(raw[:8], "big")

    def pick(self, seq):
        return seq[self.take() % len(seq)]

    def span(self, lo, hi):
        return lo + self.take() % (hi - lo + 1)


def norm_num(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def token_of(value):
    value = norm_num(value)
    if isinstance(value, int):
        return str(value)
    return f"{value:.1f}"


def abs_key(value):
    token = token_of(value)
    if token.startswith("-"):
        return token[1:]
    return token


def bump(value, kind):
    value = norm_num(value)
    if kind == "hours":
        if value == 0:
            return 6
        if isinstance(value, float):
            return norm_num(value + 1.0)
        return value + 1
    if kind == "rate":
        if isinstance(value, float):
            return norm_num(value + 1.0)
        return value + 1
    if value == 0:
        return 225
    if value < 0:
        return value - 25
    return value + 25


def digit_tokens(text):
    found = []
    index = 0
    length = len(text)
    while index < length:
        if (
            text[index] == "-"
            and index + 1 < length
            and text[index + 1].isdigit()
            and (index == 0 or not text[index - 1].isdigit())
        ):
            start = index + 1
            sign = "-"
        elif text[index].isdigit():
            start = index
            sign = ""
        else:
            index += 1
            continue
        end = start
        while end < length and text[end].isdigit():
            end += 1
        if end < length and text[end] == "." and end + 1 < length and text[end + 1].isdigit():
            end += 1
            while end < length and text[end].isdigit():
                end += 1
        found.append(sign + text[start:end])
        index = end
    return found


def claim(value, kind, used):
    value = norm_num(value)
    for _ in range(400):
        if abs_key(value) not in used:
            used.add(abs_key(value))
            return value
        value = norm_num(bump(value, kind))
    raise RuntimeError("number space exhausted")


def uniquify(period, pm_lines, repair_lines):
    used = set(digit_tokens(period))
    items = []
    for group in (pm_lines, repair_lines):
        for line in group:
            items.append((line, "hours", "hours"))
            items.append((line, "hourly_rate", "rate"))
            items.append((line, "parts_cost", "parts"))

    def rank(item):
        value = norm_num(item[0][item[1]])
        if value == 0:
            return 0
        if value < 0:
            return 1
        return 2

    for line, key, kind in sorted(items, key=rank):
        line[key] = claim(norm_num(line[key]), kind, used)


def apply_edges(slot, pm_lines, repair_lines):
    if slot == 0:
        for line in pm_lines + repair_lines:
            line["hours"] = int(norm_num(line["hours"]))
            line["hourly_rate"] = int(norm_num(line["hourly_rate"]))
            line["parts_cost"] = int(abs(norm_num(line["parts_cost"])))
    elif slot == 3:
        pm_lines[0]["parts_cost"] = 0
    elif slot == 4:
        parts = int(abs(norm_num(repair_lines[0]["parts_cost"])))
        repair_lines[0]["parts_cost"] = -parts if parts else -250
    elif slot == 5:
        for line in pm_lines + repair_lines:
            if isinstance(norm_num(line["hours"]), int):
                line["hours"] = norm_num(line["hours"]) + 0.5
            if isinstance(norm_num(line["hourly_rate"]), int):
                line["hourly_rate"] = norm_num(line["hourly_rate"]) + 0.5
    elif slot == 7:
        repair_lines[-1]["hours"] = 0
    elif slot == 8:
        parts = int(abs(norm_num(pm_lines[0]["parts_cost"])))
        pm_lines[0]["parts_cost"] = -parts if parts else -300
        hours = norm_num(repair_lines[0]["hours"])
        if isinstance(hours, int):
            repair_lines[0]["hours"] = hours + 0.5
    elif slot == 9:
        repair_lines[0]["parts_cost"] = 0
        hours = norm_num(pm_lines[0]["hours"])
        if isinstance(hours, int):
            pm_lines[0]["hours"] = hours + 0.5


def fresh_line(bag, tasks):
    hours = bag.span(8, 16)
    if bag.take() % 2 == 0:
        hours += 0.5
    rate = bag.span(90, 150)
    if bag.take() % 2 == 0:
        rate += 0.5
    parts = bag.span(8, 70) * 25
    return {
        "hours": hours,
        "hourly_rate": rate,
        "parts_cost": parts,
        "task": bag.pick(tasks),
        "turbine": bag.pick(TURBINES),
        "crew": bag.pick(CREWS),
    }


def marker_for(index):
    first = MARKS[index % len(MARKS)]
    second = MARKS[(index * 5 + 3) % len(MARKS)]
    third = MARKS[(index * 11 + 7) % len(MARKS)]
    return first + " " + second + " " + third


def t_of(line, key):
    return token_of(line[key])


def header(ctx, period_line):
    return "\n".join([
        ctx["site"] + " Wind",
        "Clerk routing " + ctx["marker"],
        "Coordinator " + ctx["lead"],
        period_line,
        ctx["cover"],
        ctx["note"],
        "Field bookings follow. The packet leaves the arithmetic undone.",
    ])


def job_bits(line):
    return (
        "work order "
        + line["job"]
        + " on turbine "
        + line["turbine"]
        + " for "
        + line["task"]
        + ", "
        + line["crew"]
    )


def render_0(ctx):
    blocks = [
        header(ctx, "Log header\n" + ctx["period"]),
        "Maintenance register. Preventive maintenance is filed before repairs.",
        "Preventive maintenance section",
    ]
    for line in ctx["pm"]:
        blocks.append(
            job_bits(line)
            + ". Hours booked "
            + t_of(line, "hours")
            + ". Labor rate "
            + t_of(line, "hourly_rate")
            + ". Parts issued "
            + t_of(line, "parts_cost")
            + ". Status returned to service."
        )
    blocks.append("Repair section")
    for line in ctx["repairs"]:
        blocks.append(
            job_bits(line)
            + ". Hours booked "
            + t_of(line, "hours")
            + ". Labor rate "
            + t_of(line, "hourly_rate")
            + ". Parts issued "
            + t_of(line, "parts_cost")
            + ". Status field complete."
        )
    blocks.append("End of register. Signed " + ctx["lead"] + ".")
    return "\n".join(blocks)


def render_1(ctx):
    blocks = [
        header(ctx, "The log header on this packet is " + ctx["period"] + "."),
        "Job cards list repairs before preventive maintenance. Materials sit above the labor lines.",
        "Repair cards",
    ]
    for line in ctx["repairs"]:
        blocks.append("Repair card " + line["job"])
        blocks.append("Asset turbine " + line["turbine"])
        blocks.append("Complaint " + line["task"])
        blocks.append("Assigned " + line["crew"])
        blocks.append("Materials ticket " + t_of(line, "parts_cost"))
        blocks.append("Clocked hours " + t_of(line, "hours"))
        blocks.append("Charge rate " + t_of(line, "hourly_rate"))
        blocks.append("Card closed for the cost file.")
    blocks.append("Preventive maintenance cards")
    for line in ctx["pm"]:
        blocks.append("Preventive maintenance card " + line["job"])
        blocks.append("Asset turbine " + line["turbine"])
        blocks.append("Routine " + line["task"])
        blocks.append("Assigned " + line["crew"])
        blocks.append("Materials ticket " + t_of(line, "parts_cost"))
        blocks.append("Clocked hours " + t_of(line, "hours"))
        blocks.append("Charge rate " + t_of(line, "hourly_rate"))
        blocks.append("Card closed for the cost file.")
    blocks.append("Packet assembled by " + ctx["lead"] + ".")
    return "\n".join(blocks)


def render_2(ctx):
    blocks = [
        header(ctx, "Header copied from the log: " + ctx["period"]),
        "Storeroom issues and the crew time sheet are filed apart so they can be reconciled by work order.",
        "Storeroom issues",
    ]
    for line in ctx["pm"]:
        blocks.append(
            "Preventive maintenance "
            + job_bits(line)
            + ". Storeroom issue "
            + t_of(line, "parts_cost")
            + "."
        )
    for line in ctx["repairs"]:
        blocks.append(
            "Repair "
            + job_bits(line)
            + ". Storeroom issue "
            + t_of(line, "parts_cost")
            + "."
        )
    blocks.append("Crew time sheet")
    for line in ctx["pm"]:
        blocks.append(
            "Preventive maintenance "
            + job_bits(line)
            + ". Time on tools "
            + t_of(line, "hours")
            + ". Bill rate "
            + t_of(line, "hourly_rate")
            + "."
        )
    for line in ctx["repairs"]:
        blocks.append(
            "Repair "
            + job_bits(line)
            + ". Time on tools "
            + t_of(line, "hours")
            + ". Bill rate "
            + t_of(line, "hourly_rate")
            + "."
        )
    blocks.append("Reconciliation key is the work order name. Clerk " + ctx["lead"] + ".")
    return "\n".join(blocks)


def render_3(ctx):
    blocks = [
        header(ctx, "Reporting window " + ctx["period"]),
        "Interleaved operations register. Each row names the class, then the rate, the parts, and the hours.",
        "Class | work order | turbine | task | crew | hourly charge | parts dollars | labor hours",
    ]
    mixed = []
    pm_index = 0
    repair_index = 0
    pm_lines = ctx["pm"]
    repair_lines = ctx["repairs"]
    turn_repair = True
    while pm_index < len(pm_lines) or repair_index < len(repair_lines):
        if turn_repair and repair_index < len(repair_lines):
            mixed.append(("Repair", repair_lines[repair_index]))
            repair_index += 1
        elif pm_index < len(pm_lines):
            mixed.append(("Preventive maintenance", pm_lines[pm_index]))
            pm_index += 1
        elif repair_index < len(repair_lines):
            mixed.append(("Repair", repair_lines[repair_index]))
            repair_index += 1
        turn_repair = not turn_repair
    for kind, line in mixed:
        blocks.append(
            kind
            + " | "
            + line["job"]
            + " | turbine "
            + line["turbine"]
            + " | "
            + line["task"]
            + " | "
            + line["crew"]
            + " | hourly charge "
            + t_of(line, "hourly_rate")
            + " | parts dollars "
            + t_of(line, "parts_cost")
            + " | labor hours "
            + t_of(line, "hours")
        )
    blocks.append("Register extracted for " + ctx["lead"] + ".")
    return "\n".join(blocks)


def render_4(ctx):
    blocks = [
        header(ctx, "Log header shows " + ctx["period"]),
        "Labor agreement for this packet. Use the crew name to look up the rate.",
    ]
    seen = []
    for line in ctx["pm"] + ctx["repairs"]:
        if line["crew"] not in seen:
            seen.append(line["crew"])
    for crew in seen:
        match = None
        for line in ctx["pm"] + ctx["repairs"]:
            if line["crew"] == crew:
                match = line
                break
        blocks.append(crew + " agreement rate " + t_of(match, "hourly_rate") + " per hour.")
    blocks.append("Job bookings. The rate stays on the agreement above.")
    for line in ctx["pm"]:
        blocks.append(
            "Preventive maintenance "
            + job_bits(line)
            + ". Hours worked "
            + t_of(line, "hours")
            + ". Material cost "
            + t_of(line, "parts_cost")
            + "."
        )
    for line in ctx["repairs"]:
        blocks.append(
            "Repair "
            + job_bits(line)
            + ". Hours worked "
            + t_of(line, "hours")
            + ". Material cost "
            + t_of(line, "parts_cost")
            + "."
        )
    blocks.append("Agreement filed by " + ctx["lead"] + ".")
    return "\n".join(blocks)


def render_5(ctx):
    blocks = [
        header(ctx, "Period on the log header " + ctx["period"]),
        "Outside invoice covers repair materials and repair labor. The in-house sheet covers preventive maintenance.",
        "Contractor invoice, repairs only",
    ]
    for line in ctx["repairs"]:
        blocks.append("Invoice line " + line["job"])
        blocks.append("Turbine " + line["turbine"])
        blocks.append("Work " + line["task"])
        blocks.append("Crew noted as " + line["crew"])
        blocks.append("Parts charge " + t_of(line, "parts_cost"))
        blocks.append("Hours charged " + t_of(line, "hours"))
        blocks.append("Shop rate " + t_of(line, "hourly_rate"))
    blocks.append("In-house preventive maintenance sheet")
    for line in ctx["pm"]:
        blocks.append("Sheet line " + line["job"])
        blocks.append("Turbine " + line["turbine"])
        blocks.append("Routine " + line["task"])
        blocks.append("Crew noted as " + line["crew"])
        blocks.append("Issue amount " + t_of(line, "parts_cost"))
        blocks.append("Booked time " + t_of(line, "hours"))
        blocks.append("Pay rate " + t_of(line, "hourly_rate"))
    blocks.append("Both parts stapled by " + ctx["lead"] + ".")
    return "\n".join(blocks)


def render_6(ctx):
    blocks = [
        header(ctx, "Source log " + ctx["period"]),
        "Shift handover written by the site lead. Each paragraph is one closed job.",
    ]
    for line in ctx["repairs"]:
        blocks.append(
            "Repair handover for "
            + job_bits(line)
            + ". Hours on the ticket "
            + t_of(line, "hours")
            + ". Pay rate on the ticket "
            + t_of(line, "hourly_rate")
            + ". Storeroom dollars on that ticket "
            + t_of(line, "parts_cost")
            + ". The asset is back in service."
        )
    for line in ctx["pm"]:
        blocks.append(
            "Preventive maintenance handover for "
            + job_bits(line)
            + ". Hours on the ticket "
            + t_of(line, "hours")
            + ". Pay rate on the ticket "
            + t_of(line, "hourly_rate")
            + ". Storeroom dollars on that ticket "
            + t_of(line, "parts_cost")
            + ". The routine is complete."
        )
    blocks.append("Handover left by " + ctx["lead"] + ".")
    return "\n".join(blocks)


def render_7(ctx):
    blocks = [
        header(ctx, "Copied from the log header " + ctx["period"]),
        "Purchasing register and payroll register. Join them on the work order name.",
        "Purchasing register",
    ]
    for line in ctx["repairs"]:
        blocks.append(
            "Repair purchasing "
            + job_bits(line)
            + " materials issued "
            + t_of(line, "parts_cost")
        )
    for line in ctx["pm"]:
        blocks.append(
            "Preventive maintenance purchasing "
            + job_bits(line)
            + " materials issued "
            + t_of(line, "parts_cost")
        )
    blocks.append("Payroll register")
    for line in ctx["repairs"]:
        blocks.append(
            "Repair payroll "
            + job_bits(line)
            + " hours on the ticket "
            + t_of(line, "hours")
            + " hourly labor rate "
            + t_of(line, "hourly_rate")
        )
    for line in ctx["pm"]:
        blocks.append(
            "Preventive maintenance payroll "
            + job_bits(line)
            + " hours on the ticket "
            + t_of(line, "hours")
            + " hourly labor rate "
            + t_of(line, "hourly_rate")
        )
    blocks.append("Registers tied out by " + ctx["lead"] + ".")
    return "\n".join(blocks)


def render_8(ctx):
    blocks = [
        header(ctx, "Log header\n" + ctx["period"]),
        "Binder appendices use semicolons. Appendix A is preventive maintenance. Appendix B is repairs.",
        "Appendix A, preventive maintenance",
    ]
    for line in ctx["pm"]:
        blocks.append(
            "Preventive maintenance ; "
            + line["job"]
            + " ; turbine "
            + line["turbine"]
            + " ; "
            + line["task"]
            + " ; "
            + line["crew"]
            + " ; materials issued "
            + t_of(line, "parts_cost")
            + " ; crew rate "
            + t_of(line, "hourly_rate")
            + " ; time booked "
            + t_of(line, "hours")
        )
    blocks.append("Appendix B, repairs")
    for line in ctx["repairs"]:
        blocks.append(
            "Repair ; "
            + line["job"]
            + " ; turbine "
            + line["turbine"]
            + " ; "
            + line["task"]
            + " ; "
            + line["crew"]
            + " ; materials issued "
            + t_of(line, "parts_cost")
            + " ; crew rate "
            + t_of(line, "hourly_rate")
            + " ; time booked "
            + t_of(line, "hours")
        )
    blocks.append("Binder checked by " + ctx["lead"] + ".")
    return "\n".join(blocks)


def render_9(ctx):
    blocks = [
        header(ctx, "Operations log header " + ctx["period"]),
        "Email from the site clerk to the operations manager. Preventive maintenance attachments come before repairs.",
        "From the desk of " + ctx["lead"],
        "The attachments are the only backup for the cost file.",
    ]
    for line in ctx["pm"]:
        blocks.append("Attachment preventive maintenance " + line["job"])
        blocks.append("Turbine " + line["turbine"] + " task " + line["task"])
        blocks.append("Crew " + line["crew"])
        blocks.append("Parts issued before labor " + t_of(line, "parts_cost"))
        blocks.append("Then hours charged " + t_of(line, "hours"))
        blocks.append("Then rate per hour " + t_of(line, "hourly_rate"))
        blocks.append("Attachment ends.")
    for line in ctx["repairs"]:
        blocks.append("Attachment repair " + line["job"])
        blocks.append("Turbine " + line["turbine"] + " task " + line["task"])
        blocks.append("Crew " + line["crew"])
        blocks.append("Parts issued before labor " + t_of(line, "parts_cost"))
        blocks.append("Then hours charged " + t_of(line, "hours"))
        blocks.append("Then rate per hour " + t_of(line, "hourly_rate"))
        blocks.append("Attachment ends.")
    blocks.append("Sent from the site desk.")
    return "\n".join(blocks)


RENDERS = [
    render_0,
    render_1,
    render_2,
    render_3,
    render_4,
    render_5,
    render_6,
    render_7,
    render_8,
    render_9,
]


def has_phrase(text, phrase):
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else " "
        after_at = found + len(phrase)
        after = text[after_at] if after_at < len(text) else " "
        if not before.isalnum() and not after.isalnum():
            return True
        start = found + 1


def fold_input(text):
    return " ".join(text.lower().split())


def wording_of(text):
    chars = []
    index = 0
    length = len(text)
    while index < length:
        if text[index].isdigit():
            while index < length and text[index].isdigit():
                index += 1
            chars.append("0")
        else:
            chars.append(text[index])
            index += 1
    return " ".join("".join(chars).split())


def digit_comma_digit(text):
    for index in range(len(text) - 2):
        if text[index].isdigit() and text[index + 1] == "," and text[index + 2].isdigit():
            return True
    return False


def fact_lines(raw_lines):
    cleaned = []
    for line in raw_lines:
        cleaned.append({
            "hours": norm_num(line["hours"]),
            "hourly_rate": norm_num(line["hourly_rate"]),
            "parts_cost": norm_num(line["parts_cost"]),
        })
    return cleaned


def build_row(bag, seed, index):
    slot = index % 10
    pm_lines = [fresh_line(bag, PM_TASKS) for _ in range(PM_COUNTS[slot])]
    repair_lines = [fresh_line(bag, REPAIR_TASKS) for _ in range(REPAIR_COUNTS[slot])]
    if slot == 4:
        pm_lines[0]["crew"] = "plant crew"
        repair_lines[0]["crew"] = "contract crew"
    apply_edges(slot, pm_lines, repair_lines)
    period = PERIODS[(bag.take() + index) % len(PERIODS)]
    uniquify(period, pm_lines, repair_lines)
    job_no = 0
    for line in pm_lines + repair_lines:
        line["job"] = JOBS[job_no]
        job_no += 1
    ctx = {
        "site": SITES[bag.take() % len(SITES)],
        "lead": LEADS[bag.take() % len(LEADS)],
        "marker": marker_for(index),
        "period": period,
        "cover": COVERS[slot],
        "note": NOTES[slot],
        "pm": pm_lines,
        "repairs": repair_lines,
    }
    text = RENDERS[slot](ctx).rstrip() + "\n"
    ident = "v-t71-" + f"{index:02d}-" + digest(seed, "id-" + str(index)).hex()[:6]
    facts = {
        "period": period,
        "pm_tasks": fact_lines(pm_lines),
        "repairs": fact_lines(repair_lines),
    }
    return {
        "id": ident,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def check_rows(rows):
    folded = []
    wordings = []
    ids = []
    line_keys = ["hours", "hourly_rate", "parts_cost"]
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise RuntimeError("row keys")
        body = row["id"][2:]
        if (
            not row["id"].startswith("v-")
            or not 1 <= len(body) <= 40
            or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-" for ch in body)
        ):
            raise RuntimeError("id shape")
        facts = row["facts"]
        if set(facts) != {"period", "pm_tasks", "repairs"}:
            raise RuntimeError("facts keys")
        if not isinstance(facts["period"], str) or facts["period"].strip() == "":
            raise RuntimeError("period")
        if not has_phrase(row["input"], facts["period"]):
            raise RuntimeError("period missing")
        if digit_comma_digit(row["input"]):
            raise RuntimeError("digit comma")
        present = set(digit_tokens(row["input"]))
        for group_name in ("pm_tasks", "repairs"):
            group = facts[group_name]
            if not isinstance(group, list) or len(group) < 1:
                raise RuntimeError("empty group")
            for line in group:
                if list(line.keys()) != line_keys:
                    raise RuntimeError("line keys")
                for key in line_keys:
                    value = line[key]
                    if isinstance(value, bool) or not isinstance(value, (int, float)):
                        raise RuntimeError("bad number")
                    if token_of(value) not in present:
                        raise RuntimeError("missing number")
        if "preventive maintenance" not in row["input"].lower():
            raise RuntimeError("pm phrase")
        if "repair" not in row["input"].lower():
            raise RuntimeError("repair phrase")
        folded.append(fold_input(row["input"]))
        wordings.append(wording_of(row["input"]))
        ids.append(row["id"])
    if len(set(ids)) != len(ids):
        raise RuntimeError("duplicate id")
    if len(set(folded)) != len(folded):
        raise RuntimeError("duplicate input")
    if len(rows) > 1:
        counts = {}
        for item in wordings:
            counts[item] = counts.get(item, 0) + 1
        if max(counts.values()) > len(rows) / 2:
            raise RuntimeError("wording variety")


def build(seed, per_task):
    bag = Bag(seed)
    rows = [build_row(bag, str(seed), index) for index in range(per_task)]
    check_rows(rows)
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int, dest="per_task")
    args = parser.parse_args(argv)
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
