#!/usr/bin/env python3
"""Deterministic generator for ics-rrule-expand (RFC 5545 §3.3.10 RRULE via python-dateutil==4.0.0)."""
from __future__ import annotations

import datetime as dt
import importlib.util
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

_spec = importlib.util.spec_from_file_location("_ics_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
expand_rrule_dates = _chk.expand_rrule_dates

FAMILY_ID = "ics-rrule-expand"
SOURCE_URL = "https://www.rfc-editor.org/info/rfc5545"
SOURCE_VERSION = "RFC 5545 §3.3.10 & §3.8.5.3; python-dateutil==4.0.0"
STANDARD_REF = "RFC 5545 §3.3.10 RRULE"
LICENSE_STR = "MIT (synthetic generator + python-dateutil Apache-2.0/BSD)"

DAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
EVENTS = ["Standup", "Board", "Billing", "Audit", "Maintenance", "Sprint", "Payroll"]


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.06))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    if split == "sealed":
        start_ord = dt.date(2028, 1, 1).toordinal()
        end_ord = dt.date(2031, 6, 30).toordinal()
    else:
        start_ord = dt.date(2025, 1, 1).toordinal()
        end_ord = dt.date(2027, 6, 30).toordinal()

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        d = dt.date.fromordinal(rng.randint(start_ord, end_ord))
        dtstart = d.isoformat()
        n_occ = rng.choice([4, 5, 6])
        pat = rng.choice(["daily_int", "weekly_byday", "monthly_nth_wd", "monthly_last_wd", "monthly_bymonthday", "yearly_bymonth"])
        if pat == "daily_int":
            iv = rng.choice([2, 3, 5, 7])
            rrule = f"FREQ=DAILY;INTERVAL={iv}"
            diff = "easy"
        elif pat == "weekly_byday":
            iv = rng.choice([1, 2])
            ds = rng.sample(DAYS, rng.choice([2, 3]))
            rrule = f"FREQ=WEEKLY;INTERVAL={iv};BYDAY={','.join(ds)}"
            diff = "medium"
        elif pat == "monthly_nth_wd":
            nth = rng.choice([1, 2, 3])
            wd = rng.choice(DAYS)
            rrule = f"FREQ=MONTHLY;BYDAY={nth}{wd}"
            diff = "hard"
        elif pat == "monthly_last_wd":
            wd = rng.choice(DAYS)
            rrule = f"FREQ=MONTHLY;BYDAY=-1{wd}"
            diff = "hard"
        elif pat == "monthly_bymonthday":
            dom = rng.choice([1, 15, 28, -1])
            rrule = f"FREQ=MONTHLY;BYMONTHDAY={dom}"
            diff = "medium" if dom > 0 else "hard"
        else:
            mo = rng.choice([1, 3, 6, 9, 12])
            wd = rng.choice(DAYS)
            rrule = f"FREQ=YEARLY;BYMONTH={mo};BYDAY=1{wd}"
            diff = "hard"

        exp = expand_rrule_dates(dtstart, rrule, n_occ)
        if len(exp) != n_occ:
            continue
        ev = f"{rng.choice(EVENTS)}-{rng.randint(10, 999)}"
        inp = {"context": f"VEVENT {ev} DTSTART:{dtstart} RRULE:{rrule} (first {n_occ})", "dtstart": dtstart, "rrule": rrule, "count": n_occ}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=exp,
                incomplete=False,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    inc_added = 0
    attempts = 0
    while inc_added < inc_target and attempts < count * 20:
        attempts += 1
        ev = f"{rng.choice(EVENTS)}-{rng.randint(10, 999)}"
        mode = rng.choice(["missing_dtstart", "missing_rrule", "missing_count"])
        if mode == "missing_dtstart":
            inp = {"context": f"VEVENT {ev}", "rrule": "FREQ=WEEKLY;BYDAY=MO,WE", "count": 5}
            missing = ["dtstart"]
        elif mode == "missing_rrule":
            inp = {"context": f"VEVENT {ev}", "dtstart": f"2026-0{rng.randint(1,9)}-01", "count": 5}
            missing = ["rrule"]
        else:
            inp = {"context": f"VEVENT {ev}", "dtstart": f"2026-0{rng.randint(1,9)}-01", "rrule": "FREQ=DAILY;INTERVAL=2"}
            missing = ["count"]
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        inc_added += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=make_sendback_expected(missing),
                incomplete=True,
                difficulty="hard",
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    rng.shuffle(rows)
    for i, r in enumerate(rows, start=1):
        r["id"] = f"{FAMILY_ID}-{split}-{i:04d}"
    return rows
