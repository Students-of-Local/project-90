import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

FAMILY = "s1472"
SAMPLE_NO = 1472
TASK_ID = "10703"

YARDS = ["Harbor Yard", "Cedar Junction", "North Ridge Yard", "Millbrook Yard", "Eastgate Terminal", "Riverside Yard"]
SYMBOLS = ["K-412", "M-207", "T-95", "F-330", "B-18", "Q-604", "L-77", "D-251"]
KINDS = ["accident", "unscheduled_stop", "delay"]
CUES = {
    "accident": ["accident", "derailment", "collision"],
    "unscheduled_stop": ["unscheduled stop", "stopped", "stop"],
    "delay": ["delay", "delayed", "late"],
}
SUMMARY = {
    "accident": "Accident report prepared.",
    "unscheduled_stop": "Unscheduled stop report prepared.",
    "delay": "Delay report prepared.",
}


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def hm(minutes_from_midnight):
    return "%02d:%02d" % (minutes_from_midnight // 60, minutes_from_midnight % 60)


def make_case(seed, n):
    key = f"{seed}-{n}"
    kind = KINDS[h(key + "k") % 3]
    yard = pick(YARDS, key + "y")
    sym = pick(SYMBOLS, key + "s")
    d = date(2026, 1, 1) + timedelta(days=h(key + "d") % 300)
    sched = 6 * 60 + (h(key + "sc") % (16 * 60))
    if kind == "delay":
        late = 5 + h(key + "l") % 120
        start = sched + 5
        dur = late
        actual = sched + late
    elif kind == "unscheduled_stop":
        start = sched + 10
        dur = 8 + h(key + "l") % 90
        actual = sched + dur
    else:
        start = sched + 2
        dur = 30 + h(key + "l") % 240
        actual = start + dur
    end = start + dur
    facts = {"incident": {
        "kind": kind, "yard": yard, "train_symbol": sym, "date": d.isoformat(),
        "start_time": hm(start), "end_time": hm(end), "duration_minutes": dur,
        "scheduled_departure": hm(sched), "actual_departure": hm(actual),
    }}
    cue = CUES[kind][h(key + "c") % len(CUES[kind])]
    dstr = d.isoformat()
    dur_s = str(dur) if h(key + "f") % 2 else f"{dur} minutes"
    style = h(key + "st") % 3
    if style == 0:
        text = (f"Dispatch log {dstr}. Yard: {yard}. Train {sym}. Event: {cue}. "
                f"Started {hm(start)}, ended {hm(end)}, lasted {dur_s}. "
                f"Scheduled departure {hm(sched)}; actual departure {hm(actual)}.")
    elif style == 1:
        text = (f"| Date | Yard | Train | Type | Start | End | Dur(min) | Sched dep | Actual dep |\n"
                f"| {dstr} | {yard} | {sym} | {cue} | {hm(start)} | {hm(end)} | {dur} | {hm(sched)} | {hm(actual)} |")
    else:
        text = (f"Packet: log entry for {sym} at {yard} on {dstr}. Logged as {cue}, "
                f"time {hm(start)} to {hm(end)} ({dur} min total). "
                f"Timetable departure {hm(sched)}, departed {hm(actual)}.")
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO,
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(make_case(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
