import argparse
import hashlib
import json
import sys

OBSERVERS = ["Dana Whitcomb", "Luis Ortega", "Priya Natarajan", "Marcus Bell", "Elena Vasquez", "Tom Hadley"]
SUBJECTS = ["Table 7 seat 3", "Table 2 seat 1", "Slot bank C machine 14", "Craps table 4 player A", "Poker room table 9 seat 5", "Sportsbook window 3 patron"]
AREAS = ["High Limit Room", "Main Casino Floor", "Poker Room", "Sportsbook", "Slot Bank C"]
LOCATIONS = ["Table 7", "Cashier cage", "Slot bank C", "Entrance door B", "Bar counter", "Restroom corridor", "Craps pit", "Sportsbook window 3"]
ACTIVITIES = [
    "Subject placed chips on the pass line",
    "Subject exchanged chips for cash",
    "Subject left the table and walked toward the cage",
    "Subject made a large wager with cash",
    "Subject spoke with another patron briefly",
    "Subject returned to the same seat",
    "Subject collected winnings and placed a new bet",
]
FORMATS = ["register", "prose", "packet"]


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def make_row(seed, n, sample_no):
    key = f"{seed}-{sample_no}-{n}"
    observer = pick(OBSERVERS, key + "o")
    subject = pick(SUBJECTS, key + "s")
    area = pick(AREAS, key + "a")
    count = 2 + (h(key + "c") % 3)
    base_min = 5 + (h(key + "m") % 40)
    hour = 13 + (h(key + "h") % 6)
    obs = []
    for i in range(count):
        minute = (base_min + i * (3 + h(key + f"g{i}") % 6)) % 60
        hh = hour + (base_min + i * 5) // 60
        time = f"{hh:02d}:{minute:02d}"
        loc = pick(LOCATIONS, key + f"l{i}")
        act = pick(ACTIVITIES, key + f"v{i}")
        obs.append({"time": time, "location": loc, "activity": act})
    fmt = FORMATS[h(key + "f") % len(FORMATS)]
    if fmt == "register":
        lines = [f"Surveillance field register - Area: {area}", f"Observer: {observer}", f"Subject: {subject}", "Time | Location | Activity"]
        for o in obs:
            lines.append(f"{o['time']} | {o['location']} | {o['activity']}")
        text = "\n".join(lines)
    elif fmt == "prose":
        parts = [f"Field notes by {observer} covering {subject} in the {area}."]
        for o in obs:
            parts.append(f"At {o['time']} at {o['location']}: {o['activity']}.")
        text = " ".join(parts)
    else:
        text = (f"Packet, observer {observer}.\n"
                f"Doc 1: subject {subject}, area {area}.\n")
        for i, o in enumerate(obs):
            text += f"Doc {i+2}: note {o['time']}, {o['location']}, {o['activity']}.\n"
        text = text.rstrip()
    facts = {"observer": observer, "subject": subject, "area": area, "observations": obs}
    return {"id": f"d-s{seed}-t900-{n:02d}", "sample_no": sample_no, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = make_row(a.seed, n, 900)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
