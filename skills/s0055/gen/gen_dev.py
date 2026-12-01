#!/usr/bin/env python3
"""Development case generator for skill s0055 (clinical research subject scheduling).

Prints N JSON case rows per task (one task: sample_no 55) for a given seed.
Deterministic; uses only stdlib modules listed in the contract.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

SAMPLE_NO = 55
FAMILY = "s0055"

LOCATIONS = [
    "Clinic A - Room 101",
    "Clinic A - Room 204",
    "Infusion Suite B",
    "Imaging Center 3",
    "Lab Unit C",
    "Ward 5 West",
    "Pharmacy Annex",
    "Outpatient Wing D",
]

VISIT_NAMES = [
    "Screening",
    "Baseline",
    "Week 2 Follow-up",
    "Week 4 Infusion",
    "Week 8 Blood Draw",
    "ECG Assessment",
    "PK Sampling",
    "End of Treatment",
    "Safety Follow-up",
    "Imaging Scan",
]

SUBJECT_PREFIXES = ["SUB", "PT", "ENR", "STD"]


def _h(seed: int, n: int) -> int:
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def _pick(seed: int, n: int, options: list):
    return options[_h(seed, n) % len(options)]


def _int(seed: int, n: int, lo: int, hi: int) -> int:
    return lo + (_h(seed, n) % (hi - lo + 1))


def _fmt_time(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _make_case(seed: int, idx: int) -> dict:
    """Build one case. Input has subject, base date, visits (offset days, window, duration),
    and existing bookings. Expected schedules each visit at the earliest free slot
    inside its window, on a half-hour grid, avoiding overlaps at the same location."""
    tag = f"{seed}-{idx}"
    prefix = _pick(seed, idx * 31 + 1, SUBJECT_PREFIXES)
    subject_id = f"{prefix}-{_int(seed, idx * 31 + 2, 1000, 9999)}"
    base = date(2025, 1, 1) + timedelta(days=_int(seed, idx * 31 + 3, 0, 300))
    n_visits = _int(seed, idx * 31 + 4, 2, 4)

    visits = []
    used_names = set()
    for k in range(n_visits):
        name = _pick(seed, idx * 31 + 10 + k, VISIT_NAMES)
        while name in used_names:
            name = VISIT_NAMES[(VISIT_NAMES.index(name) + 1) % len(VISIT_NAMES)]
        used_names.add(name)
        offset = k * _int(seed, idx * 31 + 20 + k, 3, 10)
        window = _int(seed, idx * 31 + 30 + k, 1, 3)
        duration = _int(seed, idx * 31 + 40 + k, 1, 4) * 30
        loc = _pick(seed, idx * 31 + 50 + k, LOCATIONS)
        visits.append({
            "visit": name,
            "target_date": (base + timedelta(days=offset)).isoformat(),
            "window_days": window,
            "duration_minutes": duration,
            "location": loc,
        })

    # Existing bookings that may block slots (same location, same day).
    bookings = []
    n_book = _int(seed, idx * 31 + 60, 0, 2)
    for b in range(n_book):
        v = visits[b % len(visits)]
        start_min = 8 * 60 + 30 * _int(seed, idx * 31 + 70 + b, 0, 12)
        bookings.append({
            "date": v["target_date"],
            "start": _fmt_time(start_min),
            "end": _fmt_time(start_min + 60),
            "location": v["location"],
        })

    inp = {
        "subject_id": subject_id,
        "visits": visits,
        "existing_bookings": bookings,
        "day_start": "08:00",
        "day_end": "17:00",
    }

    scheduled = []
    for v in visits:
        target = date.fromisoformat(v["target_date"])
        dur = v["duration_minutes"]
        placed = None
        for delta in range(0, v["window_days"] + 1):
            day = target + timedelta(days=delta)
            day_s = day.isoformat()
            for slot in range(8 * 60, 17 * 60 - dur + 1, 30):
                s, e = slot, slot + dur
                conflict = False
                for b in bookings:
                    if b["date"] == day_s and b["location"] == v["location"]:
                        bs = int(b["start"][:2]) * 60 + int(b["start"][3:])
                        be = int(b["end"][:2]) * 60 + int(b["end"][3:])
                        if s < be and bs < e:
                            conflict = True
                            break
                for sv in scheduled:
                    if sv["date"] == day_s and sv["location"] == v["location"]:
                        ss = int(sv["start"][:2]) * 60 + int(sv["start"][3:])
                        se = int(sv["end"][:2]) * 60 + int(sv["end"][3:])
                        if s < se and ss < e:
                            conflict = True
                            break
                if not conflict:
                    placed = (day_s, _fmt_time(s), _fmt_time(e))
                    break
            if placed:
                break
        if placed is None:
            # Fallback: place at target date first slot ignoring bookings.
            placed = (v["target_date"], "08:00", _fmt_time(8 * 60 + dur))
        scheduled.append({
            "visit": v["visit"],
            "date": placed[0],
            "start": placed[1],
            "end": placed[2],
            "location": v["location"],
        })

    expected = {"subject_id": subject_id, "scheduled_visits": scheduled}
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{idx:02d}", "sample_no": SAMPLE_NO,
            "input": inp, "expected": expected, "_tag": tag}


def generate(seed: int, per_task: int) -> list[dict]:
    rows = []
    seen = set()
    idx = 0
    while len(rows) < per_task:
        case = _make_case(seed, idx)
        key = json.dumps(case["input"], sort_keys=True).lower()
        idx += 1
        if key in seen:
            continue
        seen.add(key)
        case.pop("_tag", None)
        rows.append(case)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
