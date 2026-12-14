---
name: ics-calendar-event-build
description: Copy ten labeled facts from one scheduling brief into a flat JSON card; a deterministic renderer converts the timezone to UTC and writes the RFC 5545 .ics, UID, RRULE, and alarm.
---

# Calendar Event Card (Project 90, <= 3B tier)

You copy; you never calculate. Read ONE scheduling brief and output ONE raw JSON
object with these TEN keys and no others:

event_id, summary, start_date, start_time, duration_minutes, tz_offset, location,
recurrence, recurrence_count, reminder_minutes

A deterministic renderer resolves the timezone, converts the start to UTC, computes
DTEND, builds the UID and RRULE, adds the alarm, escapes RFC 5545 text, folds lines,
and prints the .ics. Never write an .ics line yourself.

## Output rules

- One JSON object only: opening brace, ten keys, closing brace.
- No code fence, no backticks, no comments, no words before or after.
- Keep all ten keys every time, even when a brief line is absent.
- Numbers are JSON integers: no quotes, no units, no thousands commas.

## Copy each key

- event_id: the token after Event ID, exactly. Letters, digits, dots, hyphens, or
  the underline character only.
- summary: the text after Title, word for word, including its commas and punctuation.
- start_date: the Date value as YYYY-MM-DD.
- start_time: the Start time value as HH:MM on a 24 hour clock. 14:30 stays 14:30;
  never rewrite it as 2:30 PM.
- duration_minutes: the whole number after Duration minutes.
- tz_offset: the Time zone value exactly as printed: UTC, GMT, EST, EDT, CST, CDT,
  PST, PDT, CET, or an offset such as -05:00 or +01:00.
- location: the text after Location, exactly, including commas and semicolons.
  Write "" when the brief has no Location line or the value is blank.
- recurrence: one of none, daily, weekly, monthly, weekdays. Copy the Recurrence
  line lowercased. Write none when the line is absent.
- recurrence_count: the whole number after Repeat count. Write 0 when the line is
  absent or recurrence is none.
- reminder_minutes: the whole number after Reminder minutes. Write 0 when the line
  is absent.

## Never

- Never shift the date or time. Never subtract an offset. The renderer owns UTC.
- Never emit DTSTART, DTEND, RRULE, UID, VALARM, or any ICS text.
- Never split a value across keys or move words between summary and location.
- Never invent a location, a count, a reminder, or an event id.
- Never answer with prose, a markdown list, or a second object.

## Example (placeholder values only)

Brief:
Scheduling brief
Event ID: EVT-0000
Title: Placeholder planning meeting
Date: 2030-01-07
Start time: 09:00
Duration minutes: 30
Time zone: UTC
Location: Room 0
Recurrence: none
Repeat count: 0
Reminder minutes: 0

Card:
{"event_id": "EVT-0000", "summary": "Placeholder planning meeting", "start_date": "2030-01-07", "start_time": "09:00", "duration_minutes": 30, "tz_offset": "UTC", "location": "Room 0", "recurrence": "none", "recurrence_count": 0, "reminder_minutes": 0}

## Resume

If a later message says the checker rejected your output, change only the key named
in its FIX lines, keep every other key, and output the whole card again. No fences,
no explanation.
