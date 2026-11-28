---
name: cron-posix-schedule
description: "Translate plain-English schedule into strict 5-field POSIX crontab"
---

# cron-posix-schedule

- **Standard:** POSIX.1-2024 (The Open Group Base Specifications Issue 8) (Issue 8 (2024)) — https://pubs.opengroup.org/onlinepubs/9799919799/utilities/crontab.html
- **Certification variant:** `messy`
- **Checker:** `families/cron-posix-schedule/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `schedule_text`
- `run_time`

## Model Role

Interprets multi-day lists, quarterly month rules, POSIX dom-OR-dow phrasing, and compound run-time prose.

## Scope

Translate English recurring schedules and run times into strict POSIX.1-2024 Issue 8 5-field cron lines (no Vixie */n steps, no @daily, dow 0-6), verified by semantic fire-time equivalence.
