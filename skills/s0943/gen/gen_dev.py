import argparse
import hashlib
import json
import sys

FAMILY = "s0943"

FACILITIES = [
    ("tennis_court", ["Tennis Courts", "tennis court"], 2),
    ("bowling_lane", ["Bowling Alley", "bowling lanes"], 2),
    ("softball_diamond", ["Softball Diamonds", "softball diamond"], 3),
    ("golf_course", ["Golf Course", "golf courses"], 5),
]

GROUPS = [
    "Tuesday League", "Kim Family", "Rec Staff Party", "Late Crew",
    "Westside Wolves", "Parks Dept", "Oak Hill Elementary", "Dana Ortiz",
    "Harbor Supply Co", "Riverside Club", "Morales Team", "Night Owls",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_facts(seed, n):
    k = h(seed, n, "k")
    kind, cues, maxh = FACILITIES[k % len(FACILITIES)]
    unit_count = 2 + (h(seed, n, "u") % 4)
    open_hour = 7 + (h(seed, n, "o") % 4)
    close_hour = open_hour + 10 + (h(seed, n, "c") % 4)
    bookings = []
    nb = h(seed, n, "nb") % 4
    for i in range(nb):
        unit = 1 + (h(seed, n, f"bu{i}") % unit_count)
        st = open_hour + (h(seed, n, f"bs{i}") % (close_hour - open_hour - 1))
        ln = 1 + (h(seed, n, f"bl{i}") % maxh)
        en = min(st + ln, close_hour)
        bookings.append({"unit": unit, "start_hour": st, "end_hour": en})
    reqs = []
    nr = 3 + (h(seed, n, "nr") % 3)
    for i in range(nr):
        g = GROUPS[h(seed, n, f"g{i}") % len(GROUPS)]
        st = open_hour - 1 + (h(seed, n, f"rs{i}") % (close_hour - open_hour + 3))
        hrs = 1 + (h(seed, n, f"rh{i}") % (maxh + 1))
        reqs.append({"group": g, "start_hour": st, "hours": hrs})
    return {
        "facility_kind": kind,
        "unit_count": unit_count,
        "open_hour": open_hour,
        "close_hour": close_hour,
        "existing_bookings": bookings,
        "requests": reqs,
    }, cues


def render(facts, cues, seed, n):
    layout = h(seed, n, "layout") % 3
    cue = cues[h(seed, n, "cue") % len(cues)]
    lines = []
    if layout == 0:
        lines.append(f"Booking sheet - {cue}")
        lines.append(f"Units: {facts['unit_count']} (numbered 1 to {facts['unit_count']})")
        lines.append(f"Hours open: {facts['open_hour']}:00 to {facts['close_hour']}:00 (24-hour clock)")
        lines.append("Existing reservations:")
        if not facts["existing_bookings"]:
            lines.append("  (none)")
        for b in facts["existing_bookings"]:
            lines.append(f"  unit {b['unit']} | {b['start_hour']} - {b['end_hour']}")
        lines.append("New requests, in order received:")
        for r in facts["requests"]:
            lines.append(f"  {r['group']} | start {r['start_hour']} | {r['hours']} hours")
    elif layout == 1:
        lines.append(f"Notes for the {cue} schedule. We open at {facts['open_hour']} and close at {facts['close_hour']} on the 24-hour clock, with {facts['unit_count']} units in use.")
        if facts["existing_bookings"]:
            parts = [f"unit {b['unit']} is held from {b['start_hour']} until {b['end_hour']}" for b in facts["existing_bookings"]]
            lines.append("Already on the sheet: " + "; ".join(parts) + ".")
        else:
            lines.append("Nothing is booked yet.")
        reqs = [f"{r['group']} asks for {r['hours']} hours starting at {r['start_hour']}" for r in facts["requests"]]
        lines.append("Requests arrived in this order: " + ", then ".join(reqs) + ".")
    else:
        lines.append("Packet item 1: facility sheet")
        lines.append(f"Type: {cue}; units {facts['unit_count']}; hours {facts['open_hour']} to {facts['close_hour']}.")
        lines.append("Packet item 2: holds on file")
        for b in facts["existing_bookings"]:
            lines.append(f"  U{b['unit']} {b['start_hour']}-{b['end_hour']}")
        if not facts["existing_bookings"]:
            lines.append("  none")
        lines.append("Packet item 3: new requests (in order)")
        for r in facts["requests"]:
            lines.append(f"  {r['group']} - from {r['start_hour']}, length {r['hours']}h")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        facts, cues = make_facts(a.seed, n)
        text = render(facts, cues, a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t943-{n:02d}",
            "sample_no": 943,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
