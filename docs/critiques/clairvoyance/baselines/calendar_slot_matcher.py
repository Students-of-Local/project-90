"""Baseline: RFC 5545 / UTC free-slot availability matcher and conflict checker (stdlib only)."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Any

BASELINE_ID = "calendar_slot_matcher"
SEED = 2026112804
N_INSTANCES = 35
CHECKER_DESC = "Exact match on earliest conflict-free UTC slot within working window"
P90_FAMILY_ID = "ics-rrule-expand"


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    """Construct busy intervals around a guaranteed earliest open slot."""
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    base_day = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    for i in range(n):
        day = base_day + timedelta(days=i % 20)
        # Partition 09:00..17:00 into 16 half-hour slots; pick target slot index k
        target_idx = rng.randint(1, 13)
        busy_a: list[list[str]] = []
        busy_b: list[list[str]] = []
        # Block all earlier slots across A or B so target_idx is strictly earliest free 30m slot
        for slot in range(target_idx):
            s = day + timedelta(minutes=30 * slot)
            e = s + timedelta(minutes=30)
            pair = [s.strftime("%Y-%m-%dT%H:%M:%SZ"), e.strftime("%Y-%m-%dT%H:%M:%SZ")]
            if (slot + i) % 2 == 0:
                busy_a.append(pair)
            else:
                busy_b.append(pair)
        # Optionally block some later slots
        for slot in range(target_idx + 1, 16):
            if rng.random() < 0.4:
                s = day + timedelta(minutes=30 * slot)
                e = s + timedelta(minutes=30)
                busy_a.append([s.strftime("%Y-%m-%dT%H:%M:%SZ"), e.strftime("%Y-%m-%dT%H:%M:%SZ")])
        t_start = day + timedelta(minutes=30 * target_idx)
        t_end = t_start + timedelta(minutes=30)
        instances.append(
            {
                "id": f"cal-{i:03d}",
                "input": {
                    "window_start": day.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "window_end": (day + timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "duration_minutes": 30,
                    "calendars": [busy_a, busy_b],
                },
                "expected": {
                    "start": t_start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "end": t_end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
            }
        )
    return instances


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    w_start = _parse(inp["window_start"])
    w_end = _parse(inp["window_end"])
    dur = timedelta(minutes=int(inp["duration_minutes"]))
    intervals = sorted(
        (_parse(s), _parse(e))
        for cal in inp["calendars"]
        for s, e in cal
    )
    merged: list[list[datetime]] = []
    for s, e in intervals:
        if not merged or s > merged[-1][1]:
            merged.append([s, e])
        else:
            merged[-1][1] = max(merged[-1][1], e)
    cur = w_start
    for s, e in merged:
        if cur + dur <= s:
            break
        cur = max(cur, e)
    if cur + dur <= w_end:
        return {
            "start": cur.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": (cur + dur).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    return {"start": None, "end": None}


def check(inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    if out != expected:
        return False, f"got {out!r}, expected {expected!r}"
    # Independently verify no overlap with any calendar busy interval
    s = _parse(out["start"])
    e = _parse(out["end"])
    for cal in inp["calendars"]:
        for bs, be in cal:
            if not (e <= _parse(bs) or s >= _parse(be)):
                return False, f"slot overlaps busy interval {[bs, be]}"
    return True, "ok"
