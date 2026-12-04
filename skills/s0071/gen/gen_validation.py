import argparse
import hashlib
import json


SITES = (
    "Cedar Bluff Wind Farm",
    "Iron Lantern Wind Farm",
    "Pale Dune Wind Farm",
    "North Siding Wind Farm",
    "Red Kiln Wind Farm",
    "Glass Prairie Wind Farm",
    "Low Bridge Wind Farm",
    "Twin Culvert Wind Farm",
    "Ash Hollow Wind Farm",
    "Marble Switch Wind Farm",
)
CREWS = ("Birch", "Flint", "Maple", "Rowan", "Slate", "Amber", "Indigo", "Pewter", "Umber", "Lark")
TURBS = ("Lantern", "Kiln", "Culvert", "Prairie", "Hollow", "Switch", "Dune", "Siding", "Orchard", "Quarry")
CATS = ("preventive", "repair", "operations")
CUES = {
    "preventive": ("Preventive maintenance", "Scheduled service", "PM"),
    "repair": ("Corrective repair", "Repair", "Breakdown fix"),
    "operations": ("Site operations", "Operations", "Remote monitoring"),
}
FRAC = (0.5, 1.5, 2.5, 3.5, 4.5, 6.5, 7.5, 8.5, 12.5, 15.5, 18.5, 22.5)
WHOLE = (1, 2, 3, 4, 6, 8, 10, 12, 16, 20, 24, 30)
# Parts style, equipment style, rate style.
# Odd styles write a thousands comma on figures of 1000 or more. Styles 2 and 3 add a dollar sign.
STYLES = (
    (1, 3, 0),
    (0, 2, 0),
    (3, 0, 2),
    (2, 1, 0),
    (0, 0, 2),
    (3, 3, 0),
    (1, 2, 2),
    (2, 3, 0),
    (1, 0, 2),
    (0, 1, 0),
)
CARDS = ("card", "agreement", "board", "jacket", "postscript", "margin", "clause", "footer", "head", "note")
HEADERS = (
    "Yard memo, craft prices, then tickets.",
    "Notebook pages, tickets first, craft prices last.",
    "Night radio log with the board tucked into the middle of the calls.",
    "Three slips to join before anyone can price the week.",
    "Email to the asset desk, tickets quoted, craft prices in a postscript.",
    "Planner diary, craft prices in the margin, then the day lines.",
    "Vendor papers: machines, then the contract clause, then clock dockets and cage invoices.",
    "Shift handover sheets, craft prices in the footer.",
    "Appendix head, craft prices first.",
    "Weekly register lines, craft prices after the certification.",
)
INTROS = (
    "Yard memo. Estimate the costs for running the plant, the fault fixes, and the planned servicing at {site}.",
    "Yard file from the clerk. The asset desk asked the plant to estimate the costs for running the plant, the fault fixes, and the planned servicing. The file is for {site}.",
    "Night log. Build the figure from the calls and estimate the costs for running the plant, the fault fixes, and the planned servicing. The log closes for {site}.",
    "Slip jacket. Join every slip and estimate the costs for running the plant, the fault fixes, and the planned servicing. The slips belong to {site}.",
    "To the asset desk. Please estimate the costs for running the plant, the fault fixes, and the planned servicing. I am writing from {site}.",
    "Planner diary. These pages still have to estimate the costs for running the plant, the fault fixes, and the planned servicing. The day covered is at {site}.",
    "Vendor transmittal. Read each paper and estimate the costs for running the plant, the fault fixes, and the planned servicing. Ship-to block names {site}.",
    "Shift handover. The oncoming lead must estimate the costs for running the plant, the fault fixes, and the planned servicing. Relief is at {site}.",
    "Asset appendix. Use this appendix to estimate the costs for running the plant, the fault fixes, and the planned servicing. The plant is {site}.",
    "Weekly register. Close it with an estimate of the costs for running the plant, the fault fixes, and the planned servicing. The register is certified for {site}.",
)
PERMITS = (
    "A climbing permit sat on the desk and stays outside this spend figure.",
    "The hot-work chit is filed apart and stays outside this spend figure.",
    "A visitor log was left in the tray and stays outside this spend figure.",
    "The toolbox count sheet stays outside this spend figure.",
    "A blade photo request stays outside this spend figure.",
    "The gate key list stays outside this spend figure.",
    "A met-tower note stays outside this spend figure.",
    "The oil-sample label sheet stays outside this spend figure.",
    "A road-grit memo stays outside this spend figure.",
    "The spare-radio chit stays outside this spend figure.",
)


def pick(seed, n, slot, size):
    base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    mixed = hashlib.sha256(base + bytes((slot,))).digest()
    return int.from_bytes(mixed[:4], "big") % size


def shown_hours(value):
    if isinstance(value, float):
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return str(value)


def shown_money(value, style):
    if value >= 1000 and style % 2 == 1:
        body = f"{value:,}"
    else:
        body = str(value)
    if style >= 2:
        return "$" + body
    return body + " dollars"


def build_rates(seed, n):
    return {
        "preventive": 95 + pick(seed, n, 1, 12) * 5,
        "repair": 165 + pick(seed, n, 2, 12) * 5,
        "operations": 70 + pick(seed, n, 3, 5) * 5,
    }


def build_orders(seed, n, cues):
    cats = ["preventive", "repair", "operations"]
    shift = n % 3
    cats = cats[shift:] + cats[:shift]
    for j in range(n % 3):
        cats.append(("preventive", "repair", "operations")[pick(seed, n, 5 + j, 3)])
    used = []
    orders = []
    for i, cat in enumerate(cats):
        number = 9100 + pick(seed, n, 170 + i, 800)
        guard = 0
        while number in used and guard < 800:
            number = 9100 + (number - 9100 + 1) % 800
            guard += 1
        used.append(number)
        if i == 0 or pick(seed, n, 100 + i, 5) == 0:
            hours = FRAC[pick(seed, n, 110 + i, len(FRAC))]
        else:
            hours = WHOLE[pick(seed, n, 110 + i, len(WHOLE))]
        if i == 1:
            parts = 0
        elif i == 0 and n % 2 == 0:
            parts = 10500 + pick(seed, n, 130 + i, 28) * 250
        else:
            parts = 300 + pick(seed, n, 130 + i, 40) * 25
        if i == 2:
            equip = 0
        elif i == 0 and n % 2 == 1:
            equip = 19200 + pick(seed, n, 150 + i, 20) * 200
        else:
            equip = 300 + pick(seed, n, 150 + i, 40) * 25
        orders.append({
            "order_id": f"WO-{number}",
            "category": cat,
            "cue": cues[cat],
            "labor_hours": hours,
            "parts_cost": parts,
            "equipment_cost": equip,
            "crew": CREWS[pick(seed, n, 180 + i, len(CREWS))],
            "turbine": TURBS[pick(seed, n, 190 + i, len(TURBS))],
        })
    return orders


def rate_block(k, rates, cues):
    sequence = (
        ("preventive", "repair", "operations"),
        ("operations", "preventive", "repair"),
        ("repair", "operations", "preventive"),
        ("operations", "repair", "preventive"),
        ("repair", "preventive", "operations"),
        ("preventive", "operations", "repair"),
        ("operations", "repair", "preventive"),
        ("repair", "preventive", "operations"),
        ("preventive", "operations", "repair"),
        ("repair", "operations", "preventive"),
    )[k]
    style = STYLES[k][2]
    card = CARDS[k]
    lines = []
    for cat in sequence:
        phrase = shown_money(rates[cat], style)
        cue = cues[cat]
        if k % 2:
            lines.append(f"{phrase} an hour is posted on this {card} for {cue} work.")
        else:
            lines.append(f"{cue} work on this {card} bills {phrase} an hour for the tower crew.")
    return lines


def ticket_line(k, order, pstyle, estyle):
    oid = order["order_id"]
    cue = order["cue"]
    crew = order["crew"]
    turb = order["turbine"]
    hours = shown_hours(order["labor_hours"])
    parts = shown_money(order["parts_cost"], pstyle)
    equip = shown_money(order["equipment_cost"], estyle)
    if k == 0:
        return (
            f"Ticket {oid} on turbine {turb}, crew {crew}, is marked {cue}. "
            f"The crew logged {hours} hours on that ticket. The stores draw shows {parts}. "
            f"The hire desk shows {equip} for the lift or truck."
        )
    if k == 1:
        return (
            f"Notebook {oid} for turbine {turb} and crew {crew}. "
            f"The hire desk lists {equip} at the start of the note. The stores draw lists {parts} on the next stroke. "
            f"The crew recorded {hours} hours, and the closing mark is {cue}."
        )
    if k == 2:
        return (
            f"CALL {oid} turbine {turb} crew {crew}. The crew kept {hours} hours on the call. "
            f"Dispatch marked the call {cue}. The hire desk lists {equip} against the call. "
            f"The stores draw lists {parts} against the call."
        )
    if k == 4:
        return (
            f"> {oid} turbine {turb} crew {crew} marked {cue} once the climb ended. "
            f"The crew entered {hours} hours after they came down. The stores draw shows {parts}. "
            f"The hire desk shows {equip}."
        )
    if k == 5:
        return (
            f"I was on turbine {turb} with crew {crew} under {oid}. We spent {hours} hours before lunch. "
            f"I marked the page {cue}. The stores draw shows {parts} from the cage. "
            f"The hire desk shows {equip} for the machine we used."
        )
    if k == 7:
        return (
            f"Handover {oid} turbine {turb} crew {crew}. The hire desk records {equip} on the sheet. "
            f"The sheet is marked {cue}. The stores draw records {parts} under that mark. "
            f"The crew noted {hours} hours before relief."
        )
    if k == 8:
        return (
            f"Appendix {oid} crew {crew} turbine {turb}. The stores draw notes {parts} on the line. "
            f"The crew posted {hours} hours on the line. The line is marked {cue}. "
            f"The hire desk notes {equip} on the line."
        )
    return (
        f"Register {oid} puts crew {crew} on turbine {turb}, with the hire desk entering {equip}, "
        f"then the stores draw entering {parts}, then the crew wrote {hours} hours, and the closing mark is {cue}."
    )


def time_line(order):
    return (
        f"Time slip {order['order_id']} crew {order['crew']} turbine {order['turbine']} is marked {order['cue']}. "
        f"The crew recorded {shown_hours(order['labor_hours'])} hours on this slip."
    )


def store_line(order, style):
    return (
        f"Stores slip {order['order_id']} lists {shown_money(order['parts_cost'], style)} "
        f"for grease, filters, or a core."
    )


def hire_line(order, style):
    return (
        f"Hire slip {order['order_id']} lists {shown_money(order['equipment_cost'], style)} "
        f"for the crane, the truck, or the yard telehandler."
    )


def clock_line(order):
    return (
        f"Clock docket {order['order_id']} for crew {order['crew']} on turbine {order['turbine']} "
        f"shows the crew kept {shown_hours(order['labor_hours'])} hours, and the docket is marked {order['cue']}."
    )


def cage_line(order, style):
    return (
        f"Cage invoice {order['order_id']} shows {shown_money(order['parts_cost'], style)} "
        f"for the material that left the cage."
    )


def machine_line(order, style):
    return (
        f"Machine ticket {order['order_id']} shows {shown_money(order['equipment_cost'], style)} "
        f"for the crane, truck, or telehandler on that docket."
    )


def document(n, pack):
    k = n % 10
    intro = INTROS[k].format(site=pack["site"])
    permit = PERMITS[k]
    rates = rate_block(k, pack["rates"], pack["cues"])
    pstyle, estyle, _rate_style = STYLES[k]
    orders = pack["orders"]
    if k == 3:
        blocks = [
            HEADERS[k], "", intro, "", "Time slips from the night book, not a payroll export.",
            *[time_line(order) for order in orders], "", permit, "", "Stores slips from the cage window.",
            *[store_line(order, pstyle) for order in orders], "", "Hire slips from the crane desk.",
            *[hire_line(order, estyle) for order in orders], "", "Craft prices copied onto the jacket.", *rates,
        ]
    elif k == 6:
        blocks = [
            HEADERS[k], "", intro, "", "Machine tickets from the crane desk.",
            *[machine_line(order, estyle) for order in orders], "", "Contract clause with the craft prices.", *rates,
            "", "Clock dockets from the yard.", *[clock_line(order) for order in orders],
            "", "Cage invoices from stores.", *[cage_line(order, pstyle) for order in orders], "", permit,
        ]
    elif k == 8:
        blocks = [
            HEADERS[k], "", *rates, "", intro, "",
            *[ticket_line(k, order, pstyle, estyle) for order in orders], "", permit,
        ]
    elif k == 2:
        cut = max(1, len(orders) // 2)
        blocks = [
            HEADERS[k], "", intro, "",
            *[ticket_line(k, order, pstyle, estyle) for order in orders[:cut]],
            "", "Board slipped between calls.", *rates, "",
            *[ticket_line(k, order, pstyle, estyle) for order in orders[cut:]], "", permit,
        ]
    elif k in (1, 7):
        blocks = [
            HEADERS[k], "", intro, "",
            *[ticket_line(k, order, pstyle, estyle) for order in orders], "", permit, "", *rates,
        ]
    elif k == 4:
        blocks = [
            HEADERS[k], "", intro, "",
            *[ticket_line(k, order, pstyle, estyle) for order in orders],
            "", "Postscript, craft prices.", *rates, "", permit,
        ]
    elif k == 5:
        blocks = [
            HEADERS[k], "", intro, "", *rates, "",
            *[ticket_line(k, order, pstyle, estyle) for order in orders], "", permit,
        ]
    elif k == 9:
        blocks = [
            HEADERS[k], "", intro, "", permit, "",
            *[ticket_line(k, order, pstyle, estyle) for order in orders], "", *rates,
        ]
    else:
        blocks = [
            HEADERS[k], "", intro, "", permit, "", *rates, "",
            *[ticket_line(k, order, pstyle, estyle) for order in orders],
        ]
    return "\n".join(blocks)


def build_row(seed, n):
    cues = {cat: CUES[cat][n % 3] for cat in CATS}
    rates = build_rates(seed, n)
    orders = build_orders(seed, n, cues)
    pack = {"site": SITES[n % 10], "rates": rates, "orders": orders, "cues": cues}
    facts = {
        "site_name": pack["site"],
        "rate_preventive": rates["preventive"],
        "rate_repair": rates["repair"],
        "rate_operations": rates["operations"],
        "orders": [
            {
                "order_id": order["order_id"],
                "category": order["category"],
                "labor_hours": order["labor_hours"],
                "parts_cost": order["parts_cost"],
                "equipment_cost": order["equipment_cost"],
            }
            for order in orders
        ],
    }
    return {
        "id": f"v-t15817-{n:02d}",
        "sample_no": 71,
        "input": document(n, pack),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build_row(args.seed, n), ensure_ascii=False))


if __name__ == "__main__":
    main()
