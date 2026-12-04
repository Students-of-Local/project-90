#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1351

FIRST = [
    "Helen", "Marcus", "Priya", "Owen", "Sandra", "Luis", "Naomi",
    "Caleb", "Ruth", "Jonah", "Elena", "Todd", "Camille", "Andre",
    "Fiona", "Samir", "Grace", "Victor", "Pauline", "Wesley",
    "Ingrid", "Harvey", "Celia", "Ruben", "Denise", "Karl",
]
LAST = [
    "Ortiz", "Cho", "Webb", "Nandakumar", "Blake", "Keene", "Ferrer",
    "Brooks", "Nguyen", "Adelman", "Peck", "Vasquez", "Lang", "Berger",
    "Holtz", "McKay", "Qureshi", "Dalton", "Herrera", "Sokolov",
    "Penner", "Iqbal", "Moreau", "Yates", "Drummond", "Falk",
]
UNITS = [
    "rooftop condenser, gas heat",
    "split system in the server closet",
    "walk-in cooler at the kitchen",
    "package unit behind the shop",
    "boiler-room air handler",
    "west-wall heat pump",
    "basement furnace",
    "dock makeup-air handler",
    "chiller-plant pump skid",
    "front-office ductless head",
    "lobby fan-coil",
    "loading-dock unit heater",
]
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]
SERVICES = ["repair", "maintenance", "installation"]
URGENCIES = ["emergency", "standard"]
SERVICE_CUES = {
    "repair": ["not working", "broken", "repair"],
    "maintenance": ["tune-up", "inspection", "maintenance"],
    "installation": ["install", "new unit", "replacement"],
}
URGENCY_CUES = {
    "emergency": ["no heat", "no cooling"],
    "standard": ["whenever", "next available", "routine"],
}
SERVICE_SENTENCE = {
    "not working": "The caller says the equipment is not working.",
    "broken": "The caller says the equipment is broken.",
    "repair": "The caller is asking for a repair.",
    "tune-up": "The caller is asking for a tune-up.",
    "inspection": "The caller is asking for an inspection.",
    "maintenance": "The caller is asking for maintenance.",
    "install": "The caller wants the shop to install the equipment.",
    "new unit": "The caller says the job is a new unit.",
    "replacement": "The caller is asking for a replacement.",
}
URGENCY_SENTENCE = {
    "no heat": "The caller added that there is no heat today.",
    "no cooling": "The caller added that there is no cooling today.",
    "whenever": "The caller said the visit can be whenever.",
    "next available": "The caller asked for the next available visit.",
    "routine": "The caller described the visit as routine.",
}
POLICY = (
    "Schedule work with customers and initiate work orders, "
    "house requisitions, and orders from stock."
)

TEMPLATES = [
    """
Harbor Mechanical phone slip

The dispatcher wrote this while the caller was still on the line. It is the packet for putting the visit on the board. The pink slip stays with dispatch until a technician is assigned, and the crib refuses to release parts on a verbal ask.

The customer named on the slip is {name}.
The equipment written on the slip is the {unit}.
{service_sentence}
{urgency_sentence}
The first day the technician is free is {day}.
Dispatch can put a technician on the job starting at hour {hour}.
The crib sheet shows {house} part lines already in the house.
The lines that still need an order from stock come to {order} part lines.

{policy}
""",
    """
Lakeside Comfort desk email

{policy}

The coordinator typed this before the morning meeting and left it on the shared desk thread the shop already uses for morning calls.

The earliest free technician day on the calendar is {day}.
The opening begins at hour {hour} on the shop clock.
The stockroom is holding {house} part lines in the house.
An order from stock is still short {order} part lines.
The account name on the email is {name}.
The equipment they called about is the {unit}.
{service_sentence}
{urgency_sentence}
""",
    """
Redbird Refrigeration counter ticket

Counter staff refuse to stage parts until this ticket is clipped to a jacket. The pink copy stays in the crib and the white copy rides with the paperwork.

The pull list for the house has {house} part lines.
The buy list for an order from stock has {order} part lines.
The wall board shows the technician free on {day}.
Someone penciled hour {hour} into the open square.
The ticket is for {name}.
The unit named on the tag is the {unit}.
{service_sentence}
{urgency_sentence}

{policy}
""",
    """
Pierlight night-call transcript

The recording was typed at the opening of the shift. This transcript stands in for the scratch pad once the lead has read it.

The operator recorded the name {name}.
The operator recorded the equipment as the {unit}.
{service_sentence}
{urgency_sentence}
{policy}
The book left the technician free on {day}.
The night book lists hour {hour} as the start.
The night count left {house} part lines in the house.
Morning purchasing owes {order} part lines on an order from stock.
""",
    """
Orchard Service property folder

The property manager keeps this folder in the cabinet by the loading door. It stays in the cabinet until dispatch marks it.

The day card names {day} as the first free technician day.
The planner left hour {hour} open for a technician.
The folder tab reads {name}.
The equipment page lists the {unit}.
{service_sentence}
{urgency_sentence}
The van crib can send {house} part lines from the house.
A separate sheet needs {order} part lines on an order from stock.

{policy}
""",
    """
Fieldstone tablet draft

{policy}

The tablet was sitting in the hall charger when this draft was saved. Saving the draft leaves the technician unassigned.

The materials tab shows {house} part lines for the house.
The materials tab shows {order} part lines for an order from stock.
The open technician day copied from the board is {day}.
The tablet shows hour {hour} as the start of the free slot.
The account field reads {name}.
The equipment field reads the {unit}.
{service_sentence}
{urgency_sentence}
""",
    """
Copperline jacket sheet

The manila jacket stays on the rack until the lead writes the assignment. This sheet is the face of that jacket.

The schedule card says the technician is first free on {day}.
The card has hour {hour} in the start box.
The house requisition stencil lists {house} part lines.
The stencil for the order from stock lists {order} part lines.
The jacket name line reads {name}.
The jacket equipment line reads the {unit}.
{service_sentence}
{urgency_sentence}

{policy}
""",
    """
Millwork Air radio log

The base-station copy is the one the lead reads when the shift opens. It was taken off the scratch pad beside the radio.

The caller name that came over the radio is {name}.
The gear named on the call is the {unit}.
{service_sentence}
{urgency_sentence}
The scheduler called back with {day} as the first free technician day.
Over the radio, the start came back as hour {hour}.
{policy}
The parts runner counted {house} part lines in the house.
The parts runner counted {order} part lines for an order from stock.
""",
    """
Sandhill requisition cover

The clipboard stays at the parts window until the lines are pulled or ordered. This cover is what the window clerk reads.

The crib can fill {house} part lines for the house.
The clerk still needs {order} part lines on an order from stock.
The assignment clerk wrote {day} for the first free technician day.
The cover lists hour {hour} for the start.
The work-order draft names {name}.
The work-order draft equipment is the {unit}.
{service_sentence}
{urgency_sentence}

{policy}
""",
    """
Westfork board excerpt

{policy}

The excerpt was photographed off the whiteboard before the board was wiped. The photo is the record the office keeps.

Hold the first free technician day, which is {day}.
The board is holding hour {hour} for the start of the visit.
The sticky lists the customer {name}.
The sticky lists the equipment as the {unit}.
{service_sentence}
{urgency_sentence}
The clip shows {house} part lines on hand in the house.
The clip shows {order} part lines that need an order from stock.
""",
]


def sha256_bytes(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def build_row(seed, i):
    name_b = sha256_bytes(seed, 2000 + i)
    unit_b = sha256_bytes(seed, 3000 + i)
    hour_b = sha256_bytes(seed, 5000 + i)
    count_b = sha256_bytes(seed, 6000 + i)
    day_shift = sha256_bytes(seed, 41)[0]
    service_shift = sha256_bytes(seed, 42)[0]
    urgency_shift = sha256_bytes(seed, 43)[0]

    if i == 0:
        name = "Mary Anne Crowe"
    else:
        name = FIRST[name_b[0] % len(FIRST)] + " " + LAST[name_b[1] % len(LAST)]

    if i == 0:
        unit = "rooftop condenser, gas heat"
    elif i == 1:
        unit = "walk-in cooler at the kitchen"
    else:
        unit = UNITS[unit_b[0] % len(UNITS)]

    day = DAYS[(i + day_shift) % len(DAYS)]
    service = SERVICES[(i + service_shift) % len(SERVICES)]
    urgency = URGENCIES[(i + urgency_shift) % len(URGENCIES)]
    service_cue = SERVICE_CUES[service][(i // 3) % len(SERVICE_CUES[service])]
    if urgency == "emergency":
        urgency_cue = URGENCY_CUES["emergency"][(i // 2) % 2]
    else:
        urgency_cue = URGENCY_CUES["standard"][(i // 2) % 3]

    if i % 5 == 0:
        hour = 8
    elif i % 5 == 1:
        hour = 17
    else:
        hour = 8 + (hour_b[0] % 10)

    pattern = i % 5
    if pattern == 0:
        house = 0
        order = 1 + (count_b[1] % 4)
    elif pattern == 1:
        house = 1 + (count_b[0] % 4)
        order = 0
    elif pattern == 4:
        house = 0
        order = 0
    else:
        house = 1 + (count_b[0] % 4)
        order = 1 + (count_b[1] % 4)

    text = TEMPLATES[i % len(TEMPLATES)].format(
        name=name,
        unit=unit,
        day=day,
        hour=hour,
        house=house,
        order=order,
        service_sentence=SERVICE_SENTENCE[service_cue],
        urgency_sentence=URGENCY_SENTENCE[urgency_cue],
        policy=POLICY,
    ).strip()
    return {
        "id": "v-t1351-{0:02d}".format(i),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "customer": {"name": name},
            "request": {
                "service_type": service,
                "urgency": urgency,
                "unit_description": unit,
            },
            "availability": {
                "technician_day": day,
                "technician_slot_hour": hour,
            },
            "parts": {
                "house_stock_count": house,
                "order_needed_count": order,
            },
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for i in range(args.per_task):
        row = build_row(args.seed, i)
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
