#!/usr/bin/env python3
import argparse
import hashlib
import json
import datetime
import sys

SAMPLE_NOS = [822]

FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Elena", "Kwame", "Soren", "Mira", "Julian", "Nadia",
         "Reuben", "Aisha", "Colm", "Yara", "Petra", "Ivo", "Lena", "Sami", "Noor", "Dmitri"]
LAST = ["Whitfield", "Oyelaran", "Nakamura", "Vetrov", "Salcedo", "Bergstrom", "Achanta", "Moreau",
        "Kingsley", "Fontana", "Rasmussen", "Delacroix", "Okonkwo", "Halvorsen", "Prieto", "Yildiz",
        "Marchetti", "Sorensen", "Balogun", "Neuhaus"]
PROV = ["Dr. Ellery", "Dr. Nwosu", "Dr. Prewitt", "Dr. Osei", "Dr. Marchetti", "Dr. Halvorsen",
        "Dr. Ramachandran", "Dr. Villanueva"]
COORD = ["R. Tallis", "J. Okere", "M. Halvorsen", "S. Brightwater", "A. Nkemelu", "T. Varga",
         "L. Fontaine", "D. Marsh"]
ROOMS = ["Magnet A", "Magnet B", "Magnet C", "Suite 2", "Suite 4", "Bay 1", "Bay 3", "Scanner 1", "Scanner 2"]
STUDY = ["NEURO-7", "CARDIO-2", "ORTHO-9", "NEURO-11", "RENAL-4", "DERMA-3"]
DURS = [15, 20, 30, 45, 60]
CUES = {"research": ["research subject", "study"], "clinical": ["clinical patient", "referral"]}


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def subject_sentence(scan_type, cue, name, prov, study):
    if cue == "research subject":
        return f"{name} is a research subject enrolled on protocol {study}"
    if cue == "study":
        return f"{name} is enrolled in the {study} study"
    if cue == "clinical patient":
        return f"{name} is a clinical patient referred by {prov}"
    return f"{name} is seen on referral from {prov}"


def make_input(f, cue, prov, coord, study, tmpl):
    name = f["patient_name"]
    date = f["requested_date"]
    hour = f["earliest_hour"]
    dur = f["duration_minutes"]
    room = f["room"]
    s = subject_sentence(f["scan_type"], cue, name, prov, study)
    if tmpl == 0:
        return (f"REGIONAL IMAGING CENTER - MRI REFERRAL PACKET\n{s}.\n"
                f"Requested imaging date: {date}.\n"
                f"Constraints: no start earlier than {hour}:00; protocol length {dur} minutes.\n"
                f"Room assignment: {room}.\nCoordinator: {coord}")
    if tmpl == 1:
        return (f"SCHED-LOG {date} | {s} | req {date} | earliest {hour}:00 | {dur} min | {room}")
    if tmpl == 2:
        return (f"From: {coord}\nTo: MRI Scheduling\nSubject: booking for {name}\n\n"
                f"{s}. They asked for {date}, but nothing before {hour}:00 works. "
                f"Please hold {dur} minutes in {room}.")
    if tmpl == 3:
        return (f"Front desk note ({date}): {s}. Wants the earliest opening after {hour}:00. "
                f"Book {dur} min and put them in {room}. -- {coord}")
    if tmpl == 4:
        return (f"FAX COVER / MRI ORDER\nTo: Scheduling  From: {prov}\nPatient line: {s}.\n"
                f"Requested {date}  Earliest start {hour}:00  Duration {dur} minutes  Magnet {room}")
    if tmpl == 5:
        return (f"Enrollment coordinator worksheet - week of {date}\n"
                f"1) {s}\n   request -> on/after {hour}:00, allow {dur} minutes, room {room}\n"
                f"2) (remaining rows on next sheet)")
    if tmpl == 6:
        return (f"[TICKET] MRI booking\nRequester: {coord}\n{s}\n"
                f"Target date {date}; cannot do before {hour}:00; length {dur} min; assign {room}.")
    return (f"MRI ORDER SHEET\n{s}\nPriority: routine.\n"
            f"Requested date {date}. Do not schedule before {hour}:00. Scan time {dur} minutes. Room {room}.\n"
            f"Ordering: {prov}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    N = a.per_task
    used_names = set()
    seen_inputs = set()
    n = 0
    out = []
    for sn in SAMPLE_NOS:
        for _ in range(N):
            d = digest(a.seed, n)
            name = FIRST[d[0] % len(FIRST)] + " " + LAST[d[1] % len(LAST)]
            salt = 0
            while name.lower() in used_names:
                salt += 1
                dd = hashlib.sha256(f"{a.seed}-{n}-{salt}".encode()).digest()
                name = FIRST[dd[0] % len(FIRST)] + " " + LAST[dd[1] % len(LAST)]
            used_names.add(name.lower())
            scan_type = "research" if n % 2 == 0 else "clinical"
            cue = CUES[scan_type][d[6] % 2]
            prov = PROV[d[2] % len(PROV)]
            coord = COORD[d[3] % len(COORD)]
            room = ROOMS[d[4] % len(ROOMS)]
            study = STUDY[d[5] % len(STUDY)]
            base = datetime.date(2025, 9, 1) + datetime.timedelta(days=d[7] % 150)
            date = base.isoformat()
            hour = 6 + d[8] % 11
            dur = DURS[d[9] % 5]
            facts = {"patient_name": name, "scan_type": scan_type, "requested_date": date,
                     "earliest_hour": hour, "duration_minutes": dur, "room": room}
            tmpl = n % 8
            inp = make_input(facts, cue, prov, coord, study, tmpl)
            key = " ".join(inp.lower().split())
            if key in seen_inputs:
                inp = inp + f"\n(ref {n})"
                key = " ".join(inp.lower().split())
            seen_inputs.add(key)
            rid = f"v-t822-{n:02d}"
            out.append({"id": rid, "sample_no": sn, "input": inp, "facts": facts})
            n += 1
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
