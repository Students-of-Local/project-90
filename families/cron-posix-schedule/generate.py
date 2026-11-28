#!/usr/bin/env python3
"""Deterministic generator for cron-posix-schedule (POSIX Issue 8 crontab)."""
from __future__ import annotations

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

FAMILY_ID = "cron-posix-schedule"
SOURCE_URL = "https://pubs.opengroup.org/onlinepubs/9799919799/utilities/crontab.html"
SOURCE_VERSION = "POSIX.1-2024 (Issue 8)"
STANDARD_REF = "POSIX.1-2024 crontab"
LICENSE_STR = "MIT (synthetic generator)"

DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
JOBS = ["backup", "vacuum", "rotate", "report", "digest", "archive", "purge", "sync"]


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.08))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        hr = rng.randint(0, 23)
        mi = rng.choice([0, 5, 10, 15, 20, 30, 45, 50, 55])
        run_time = f"{hr:02d}:{mi:02d}"
        pat = rng.choice(["daily", "weekdays", "single_dow", "dow_list", "dom", "quarterly", "month_dom", "posix_or", "quarter_hour"])
        if pat == "daily":
            sched = "every day"
            cron = f"{mi} {hr} * * *"
            diff = "easy"
        elif pat == "weekdays":
            sched = "Monday through Friday"
            cron = f"{mi} {hr} * * 1-5"
            diff = "easy"
        elif pat == "single_dow":
            d = rng.randint(0, 6)
            sched = f"every {DAY_NAMES[d]}"
            cron = f"{mi} {hr} * * {d}"
            diff = "easy"
        elif pat == "dow_list":
            ds = sorted(rng.sample(range(0, 7), rng.choice([2, 3])))
            sched = "every " + ", ".join(DAY_NAMES[x] for x in ds)
            cron = f"{mi} {hr} * * {','.join(str(x) for x in ds)}"
            diff = "medium"
        elif pat == "dom":
            dom = rng.randint(1, 28)
            sched = f"day {dom} monthly"
            cron = f"{mi} {hr} {dom} * *"
            diff = "easy"
        elif pat == "quarterly":
            dom = rng.randint(1, 15)
            sched = f"day {dom} in Jan, Apr, Jul, Oct"
            cron = f"{mi} {hr} {dom} 1,4,7,10 *"
            diff = "medium"
        elif pat == "month_dom":
            m1, m2 = sorted(rng.sample(range(1, 13), 2))
            dom = rng.randint(1, 28)
            sched = f"day {dom} in {MONTH_NAMES[m1]} and {MONTH_NAMES[m2]}"
            cron = f"{mi} {hr} {dom} {m1},{m2} *"
            diff = "medium"
        elif pat == "posix_or":
            dom = rng.randint(1, 28)
            d = rng.randint(0, 6)
            sched = f"day {dom} OR every {DAY_NAMES[d]}"
            cron = f"{mi} {hr} {dom} * {d}"
            diff = "hard"
        else:
            # Explicit POSIX list for every 15 minutes at chosen hours (NO */15)
            h1 = rng.randint(6, 12)
            h2 = rng.randint(h1 + 2, 20)
            run_time = f"minutes 0,15,30,45 during {h1:02d}-{h2:02d}"
            sched = "weekdays"
            cron = f"0,15,30,45 {h1}-{h2} * * 1-5"
            diff = "hard"

        job = f"{rng.choice(JOBS)}-{rng.randint(10, 999)}"
        inp = {"context": f"Job {job}: {sched} at {run_time}", "schedule_text": sched, "run_time": run_time}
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
                expected=cron,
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
        job = f"{rng.choice(JOBS)}-{rng.randint(10, 999)}"
        mode = rng.choice(["missing_time", "missing_sched", "missing_both"])
        if mode == "missing_time":
            sched = f"every {rng.choice(DAY_NAMES)}"
            inp = {"context": f"Job {job}: {sched}", "schedule_text": sched}
            missing = ["run_time"]
        elif mode == "missing_sched":
            rt = f"{rng.randint(0, 23):02d}:{rng.choice([0, 15, 30, 45]):02d}"
            inp = {"context": f"Job {job}: run at {rt}", "run_time": rt}
            missing = ["schedule_text"]
        else:
            inp = {"context": f"Job {job}: schedule TBD"}
            missing = ["run_time", "schedule_text"]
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
