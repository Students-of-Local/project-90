---
name: datetime-normalize
description: Parse a natural-language date, time, or deadline into a 6-key JSON card (date, now_date, relative, time, tz, abbr) that a deterministic script converts into an exact RFC 3339 timestamp with weekday and DST math done in Python, on local <=3B models.
---

# Date and Time to RFC 3339 Card

Read the record and output ONE raw JSON object with these EXACT 6 string keys:
date, now_date, relative, time, tz, abbr

A deterministic Python script owns ALL weekday arithmetic (next Friday, tomorrow, this Monday)
and ALL UTC offset / DST rules (gaps, folds, spring/fall switches).
You NEVER add days or compute UTC offsets in your head.

## Input Shape

    TZ: America/New_York                 <- IANA zone for the local time
    NOW: Fri 2026-01-02T09:00:00-05:00   <- optional "today", needed for relative words
    FORMAT: DD/MM/YYYY                   <- optional, only for NN/NN/YYYY dates
    TEXT: next Friday at 3:30pm          <- the phrase to parse

## Hard Output Rules

- Output ONLY one raw JSON object starting with { and ending with }.
- No markdown fences, no backticks, no prose before or after.
- Use EXACTLY 6 string keys: date, now_date, relative, time, tz, abbr.
- NEVER leave BOTH date and relative empty. TEXT always names either a calendar date (set date) or a
  relative word (set now_date and relative).

## Step 1: date vs (now_date + relative)

Case B first - TEXT contains an explicit calendar date: a month name (January..December or Jan..Dec),
an ISO date `YYYY-MM-DD`, or `NN/NN/YYYY`. Then `now_date` and `relative` are BOTH `""`, and `date` is
the ISO date. A month name is ALWAYS a calendar date, never a relative word.
- Set `date` to `YYYY-MM-DD`:
  1. ISO date `2026-03-08` -> `"2026-03-08"`.
  2. Month name + day (`July 15, 2026`, `15 July 2026`, `July 15`): take the month number from this table -
     January 01, February 02, March 03, April 04, May 05, June 06, July 07, August 08, September 09,
     October 10, November 11, December 12 (3-letter forms too). Zero-pad the day. `July 15, 2026` ->
     `"2026-07-15"`, `November 1, 2026` -> `"2026-11-01"`, `15 July 2026` -> `"2026-07-15"`.
     If no year is printed, copy the year from NOW.
  3. Slash date `NN/NN/YYYY`: check `FORMAT:`:
     - `FORMAT: DD/MM/YYYY`: FIRST number is DAY, SECOND number is MONTH (`08/03/2026` -> `"2026-03-08"`).
     - `FORMAT: MM/DD/YYYY` (or no FORMAT line): FIRST number is MONTH, SECOND number is DAY.
  4. Ignore any weekday label attached to a full date (`Friday, March 6, 2026` -> `"2026-03-06"`).

Case A - otherwise TEXT uses a relative word (`today`, `tomorrow`, `yesterday`, `next <weekday>`,
`this <weekday>`, or a bare `<weekday>` with no month/day number):
- Set `date`: `""`
- Set `now_date`: the `YYYY-MM-DD` part copied verbatim from the `NOW:` line.
- Set `relative`: the exact relative phrase from TEXT (for example `"next Friday"`, `"tomorrow"`, `"today"`, `"this Tuesday"`).

## Step 2: time (24-hour HH:MM:SS)

- `12:00am` -> `00:00:00`, `12:15am` -> `00:15:00` (12am is hour 00!).
- `1:00am` .. `11:59am` -> `01:00:00` .. `11:59:00`.
- `12:00pm` -> `12:00:00`, `12:30pm` -> `12:30:00` (12pm is hour 12!).
- `1:00pm` .. `11:59pm` -> add 12 (`3:30pm` -> `15:30:00`, `5:00pm` -> `17:00:00`).
- `noon` -> `12:00:00`; `midnight` -> `00:00:00`.
- 24-hour times stay unchanged (`14:30` -> `14:30:00`, `02:30` -> `02:30:00`). Always zero-pad.

## Step 3: tz

Copy the exact IANA zone string after `TZ:` verbatim (`"America/New_York"`, `"Europe/London"`, `"UTC"`).

## Step 4: abbr (CRITICAL: check the end of TEXT!)

Look carefully at the end of TEXT for any timezone abbreviation token (`EST`, `EDT`, `CST`, `CDT`,
`MST`, `MDT`, `PST`, `PDT`, `GMT`, `UTC`, `Z`, `CET`, `CEST`, `JST`).
- If TEXT prints one (for example `2025-07-04 02:30 EST` or `2029-08-15 09:00 PDT`), copy that
  exact uppercase token into `abbr` (`"EST"`, `"PDT"`).
- ONLY leave `abbr` as `""` when TEXT contains NO timezone abbreviation. Never invent one from `TZ:`.

## Examples

- `TZ: America/New_York` / `TEXT: 2025-07-04 09:15`
  -> {"date": "2025-07-04", "now_date": "", "relative": "", "time": "09:15:00", "tz": "America/New_York", "abbr": ""}
- `TZ: America/New_York` / `NOW: Mon 2025-06-02T10:00:00-04:00` / `TEXT: next Friday at 2:00pm`
  -> {"date": "", "now_date": "2025-06-02", "relative": "next Friday", "time": "14:00:00", "tz": "America/New_York", "abbr": ""}
- `TZ: America/New_York` / `TEXT: October 12, 2027 at 8:00pm`
  -> {"date": "2027-10-12", "now_date": "", "relative": "", "time": "20:00:00", "tz": "America/New_York", "abbr": ""}
- `TZ: Europe/Berlin` / `FORMAT: DD/MM/YYYY` / `TEXT: 05/11/2025 18:00`
  -> {"date": "2025-11-05", "now_date": "", "relative": "", "time": "18:00:00", "tz": "Europe/Berlin", "abbr": ""}
- `TZ: America/New_York` / `TEXT: 2025-03-09 02:30 EST`
  -> {"date": "2025-03-09", "now_date": "", "relative": "", "time": "02:30:00", "tz": "America/New_York", "abbr": "EST"}
- `TZ: UTC` / `TEXT: 2029-08-15 09:00 PDT`
  -> {"date": "2029-08-15", "now_date": "", "relative": "", "time": "09:00:00", "tz": "UTC", "abbr": "PDT"}

## Resume

If a reply is rejected, read each FIX line, fix ONLY what it names, and output the same 6-key JSON object.
If a FIX line names `date`, TEXT names a month: convert it with the month numbers in Step 1 and fill `date`
(never leave `date` and `relative` both empty).
