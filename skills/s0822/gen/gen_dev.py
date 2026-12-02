import argparse
import hashlib
import json
import sys

FAMILY = "s0822"
TASK_SN = 822

NAMES = ["Alder Kim", "Brynn Okafor", "Casimir Ruiz", "Delphine Ahn", "Emeric Lund",
         "Fenna Duarte", "Gideon Park", "Hollis Ng", "Ines Varga", "Jasper Obi"]
ROOMS = ["MRI-1", "MRI-2", "MRI-3", "Suite B", "Scanner 4"]
DURATIONS = [30, 45, 60, 75, 90]
SCAN_CUES = {
    "research": ["research subject", "study"],
    "clinical": ["clinical patient", "referral"],
}


def pick(seed, n, tag, options):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return options[int(h, 16) % len(options)]


def num(seed, n, tag, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return lo + int(h, 16) % (hi - lo + 1)


def make_row(seed, n):
    scan = "research" if (num(seed, n, "scan", 0, 1) == 0) else "clinical"
    name = pick(seed, n, "name", NAMES)
    room = pick(seed, n, "room", ROOMS)
    month = num(seed, n, "month", 1, 12)
    day = num(seed, n, "day", 1, 28)
    date = f"2026-{month:02d}-{day:02d}"
    hour = num(seed, n, "hour", 7, 17)
    duration = pick(seed, n, "dur", DURATIONS)
    cue = pick(seed, n, "cue", SCAN_CUES[scan])
    style = num(seed, n, "style", 0, 2)
    if style == 0:
        text = (f"{name} is booked as a {cue}. Requested date {date}, earliest start "
                f"{hour:02d}:00, slot length {duration} minutes, room {room}.")
    elif style == 1:
        text = (f"Scheduling sheet: {cue} appointment for {name}. Calendar day {date}, "
                f"no earlier than hour {hour}, block of {duration} min in {room}.")
    else:
        text = (f"Request from the front desk. Room {room} is free on {date}. Please book "
                f"{name} ({cue}) for {duration} minutes starting at or after {hour}:00.")
    facts = {
        "patient_name": name,
        "scan_type": scan,
        "requested_date": date,
        "earliest_hour": hour,
        "duration_minutes": duration,
        "room": room,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = make_row(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{TASK_SN}-{n:02d}",
            "sample_no": TASK_SN,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
