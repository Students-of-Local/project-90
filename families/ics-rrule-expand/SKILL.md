---
name: ics-rrule-expand
description: "Expand RFC 5545 iCalendar RRULE recurrences to first N dates"
---

# ics-rrule-expand

- **Standard:** RFC 5545 Internet Calendaring and Scheduling Core Object Specification (iCalendar) (September 2009; python-dateutil==4.0.0) — https://www.rfc-editor.org/info/rfc5545
- **Certification variant:** `structured`
- **Checker:** `families/ics-rrule-expand/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `dtstart`
- `rrule`
- `count`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/datetime/calc.py`](../../toolkits/datetime/calc.py) (operation `ics_rrule_expand`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "ics_rrule_expand", "args": {...}}`).

## Scope

Expand DTSTART + RFC 5545 §3.3.10 RRULE (DAILY/WEEKLY/MONTHLY/YEARLY, INTERVAL, BYDAY including positive/negative ordinals like -1FR, BYMONTHDAY, BYMONTH) into the first N ISO occurrence dates.
