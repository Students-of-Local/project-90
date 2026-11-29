#!/usr/bin/env python3
"""Deterministic renderer for the meeting-actions Project 90 skill.

Converts bounded JSON from a <=3B student model into canonical sorted JSON:
- Parses Meeting Date (YYYY-MM-DD) and Attendees/Participants from case["input"] ONLY.
- Resolves relative/named due dates ("today", "EOD", "tomorrow", "EOW", "end of month",
  "<weekday>", "next <weekday>", "May 14") into strict ISO YYYY-MM-DD dates.
- Canonicalizes owner casing/full name, priority aliases, and null/empty blockers.
- Deduplicates repeated identical actions and sorts by priority then due_date.
"""
from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

REQUIRED_ITEM_KEYS = {"owner", "action", "due_date", "priority", "blocker"}

MEETING_DATE_RE = re.compile(r"Meeting\s+Date\s*:\s*(\d{4}-\d{2}-\d{2})", re.I)
ATTENDEE_LINE_RE = re.compile(r"^(?:Attendees|Participants|Present)\s*:\s*(.+)$", re.I | re.M)
SPEAKER_LINE_RE = re.compile(
    r"^(?:\[\d{1,2}:\d{2}(?:\s*[AP]M)?\]\s*)?@?([A-Z][A-Za-z'.-]+(?:\s+[A-Z][A-Za-z'.-]+){0,2})\s*:",
    re.M,
)
NON_SPEAKER_LABELS = {
    "meeting date", "date", "attendees", "participants", "present", "topic",
    "subject", "channel", "agenda", "notes", "summary", "context", "location",
}

WEEKDAYS = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}

MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

PRIORITY_ALIASES = {
    "high": "high", "h": "high", "p0": "high", "p1": "high",
    "sev0": "high", "sev1": "high", "sev-0": "high", "sev-1": "high",
    "urgent": "high", "asap": "high", "critical": "high", "blocker": "high",
    "highest": "high", "immediate": "high",
    "medium": "medium", "med": "medium", "m": "medium", "p2": "medium",
    "normal": "medium", "standard": "medium", "moderate": "medium", "default": "medium",
    "low": "low", "l": "low", "p3": "low", "p4": "low",
    "minor": "low", "lowest": "low", "nice-to-have": "low", "nice to have": "low",
    "backlog": "low", "later": "low",
}

PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}

NULL_STRINGS = {
    "", "none", "null", "nil", "n/a", "na", "tbd", "no deadline",
    "unspecified", "none stated", "no blocker", "no blockers", "no", "-",
}
NULL_DUE_PHRASES = NULL_STRINGS | {
    "when free", "when time allows", "whenever free", "no rush",
    "low priority", "backlog", "no firm date", "no date", "no date stated",
    "no due date", "no due date stated", "next quarter", "someday",
}
NON_BLOCKER_RE = re.compile(
    r"^(?:no\s+(?:due\s+)?date(?:\s+stated)?|no\s+rush|when\s+free|when\s+time\s+allows|"
    r"low\s+priority(?:,\s*no\s+deadline)?|no\s+deadline|once\s+things\s+settle(?:\s+down)?)$",
    re.I,
)
IMPACT_NOT_BLOCKER_RE = re.compile(
    r"\b(?:can't\s+ship|cannot\s+ship|outage|is\s+broken|cost\s+spike|urgent|critical|i['’]?ll\s+)\b",
    re.I,
)

TODAY_PHRASES = {
    "today", "eod", "end of day", "end of the day", "end of today",
    "cob", "close of business", "tonight", "this afternoon", "this evening",
    "end of shift",
}

WORD_NUMBERS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}


def parse_meeting_date(input_text: str) -> date | None:
    m = MEETING_DATE_RE.search(input_text)
    if not m:
        return None
    try:
        y, mo, d = (int(p) for p in m.group(1).split("-"))
        return date(y, mo, d)
    except ValueError:
        return None


def extract_people(input_text: str) -> tuple[list[str], list[str]]:
    attendees: list[str] = []
    for m in ATTENDEE_LINE_RE.finditer(input_text):
        raw_line = m.group(1).strip()
        raw_line = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", raw_line)
        parts = re.split(r"[,;&]+|\band\b", raw_line)
        for part in parts:
            name = " ".join(part.strip().lstrip("@").rstrip(".").split())
            if name and any(ch.isalpha() for ch in name) and name not in attendees:
                attendees.append(name)

    speakers: list[str] = []
    for m in SPEAKER_LINE_RE.finditer(input_text):
        name = " ".join(m.group(1).strip().split())
        if name.lower() in NON_SPEAKER_LABELS:
            continue
        if name and name not in speakers:
            speakers.append(name)
    return attendees, speakers


def canonicalize_owner(raw_owner: str, attendees: list[str], speakers: list[str]) -> str:
    cleaned = " ".join(raw_owner.strip().lstrip("@").rstrip(":").split())
    if not cleaned:
        return ""
    cleaned_low = cleaned.lower()

    for pool in (attendees, speakers):
        for person in pool:
            if person.lower() == cleaned_low:
                if " " not in cleaned and pool is speakers:
                    continue
                return person
        if " " not in cleaned:
            first_matches = [p for p in pool if p.split()[0].lower() == cleaned_low]
            if len(first_matches) == 1:
                return first_matches[0]
            full_matches = [p for p in first_matches if " " in p]
            if len(full_matches) == 1:
                return full_matches[0]
        for person in pool:
            if person.lower() == cleaned_low:
                return person
    return cleaned


def _strip_leading_date_preps(phrase: str) -> str:
    prev = None
    cur = phrase
    while cur != prev:
        prev = cur
        cur = re.sub(
            r"^(?:by|due|before|on|until|no later than|no later then|around|approx\.?)\s+",
            "",
            cur,
        ).strip()
    return cur


def _strip_time_modifiers(phrase: str) -> str:
    cur = phrase
    cur = re.sub(r"^(?:eod|cob|end of day|end of the day|morning of|afternoon of|evening of)\s+", "", cur).strip()
    cur = _strip_leading_date_preps(cur)
    cur = re.sub(
        r"(?:,?\s+|\s+)(?:eod|cob|end of day|end of the day|morning|afternoon|evening|noon|midnight|"
        r"(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:am|pm))$",
        "",
        cur,
    ).strip()
    cur = _strip_leading_date_preps(cur)
    m_wd_prefix = re.match(
        r"^(?:monday|mon|tuesday|tue|tues|wednesday|wed|thursday|thu|thur|thurs|friday|fri|saturday|sat|sunday|sun),?\s+(.+)$",
        cur,
    )
    if m_wd_prefix:
        rest = m_wd_prefix.group(1).strip()
        first_tok = rest.split()[0].rstrip(".")
        if first_tok[0].isdigit() or first_tok in MONTHS:
            cur = rest
    return re.sub(r"(?<=[a-z])\.", "", cur)


def resolve_due_date(raw_due: Any, meeting_date: date | None, idx: int) -> tuple[str | None, str | None]:
    if raw_due is None:
        return None, None
    if not isinstance(raw_due, str):
        return None, f"FIX: Item {idx} `due_date` must be a string or null, got {type(raw_due).__name__}."

    s = " ".join(raw_due.strip().split())
    if s.lower() in NULL_DUE_PHRASES:
        return None, None

    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        try:
            y, mo, d = (int(p) for p in s.split("-"))
            return date(y, mo, d).isoformat(), None
        except ValueError:
            return None, f"FIX: Item {idx} `due_date` {s!r} is not a valid calendar date."

    if re.fullmatch(r"\d{4}/\d{2}/\d{2}", s):
        try:
            y, mo, d = (int(p) for p in s.split("/"))
            return date(y, mo, d).isoformat(), None
        except ValueError:
            return None, f"FIX: Item {idx} `due_date` {s!r} is not a valid calendar date."

    m_us = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m_us:
        try:
            return date(int(m_us.group(3)), int(m_us.group(1)), int(m_us.group(2))).isoformat(), None
        except ValueError:
            return None, f"FIX: Item {idx} `due_date` {s!r} is not a valid calendar date."

    if meeting_date is None:
        return None, (
            f"FIX: Item {idx} has relative `due_date` {raw_due!r}, "
            "but input is missing `Meeting Date: YYYY-MM-DD`."
        )

    p = _strip_leading_date_preps(s.lower().rstrip(".,;:"))

    if p in TODAY_PHRASES:
        return meeting_date.isoformat(), None

    if p in {"tomorrow", "tmrw"} or re.fullmatch(
        r"(?:eod|cob|end of day|morning of)?\s*tomorrow(?:\s+(?:eod|cob|end of day|morning|afternoon|evening|night))?",
        p,
    ):
        return (meeting_date + timedelta(days=1)).isoformat(), None

    if p in {"eow", "end of week", "end of the week", "end of this week", "this week", "friday eow"} or re.fullmatch(
        r"(?:eod\s+)?(?:end of (?:the |this )?week|eow)(?:\s+eod)?",
        p,
    ):
        days_to_fri = (4 - meeting_date.weekday()) % 7
        return (meeting_date + timedelta(days=days_to_fri)).isoformat(), None

    if p in {"end of next week", "next week eow", "next eow"}:
        days_to_next_fri = (7 - meeting_date.weekday()) + 4
        return (meeting_date + timedelta(days=days_to_next_fri)).isoformat(), None

    if p in {"eom", "end of month", "end of the month", "end of this month"}:
        last_day = calendar.monthrange(meeting_date.year, meeting_date.month)[1]
        return date(meeting_date.year, meeting_date.month, last_day).isoformat(), None

    m_rel = re.fullmatch(r"in\s+([a-z0-9]+)\s+(day|days|week|weeks)", p)
    if m_rel:
        tok, unit = m_rel.group(1), m_rel.group(2)
        num = int(tok) if tok.isdigit() else WORD_NUMBERS.get(tok)
        if num is not None and num >= 0:
            mult = 7 if unit.startswith("week") else 1
            return (meeting_date + timedelta(days=num * mult)).isoformat(), None

    p_core = _strip_time_modifiers(p)

    # Check ISO/US date revealed after stripping modifiers (e.g. "2026-05-14 EOD")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p_core):
        try:
            y, mo, d = (int(part) for part in p_core.split("-"))
            return date(y, mo, d).isoformat(), None
        except ValueError:
            return None, f"FIX: Item {idx} `due_date` {raw_due!r} is not a valid calendar date."

    # Next calendar week's weekday: "next Monday", "Monday next week", "next week Tuesday"
    m_next_wd = re.fullmatch(
        r"(?:next\s+(?:week'?s?\s+)?([a-z]+)|([a-z]+)\s+next\s+week)",
        p_core,
    )
    if m_next_wd:
        wd_tok = m_next_wd.group(1) or m_next_wd.group(2)
        if wd_tok in WEEKDAYS:
            target_wd = WEEKDAYS[wd_tok]
            days_to_next_monday = 7 - meeting_date.weekday()
            return (meeting_date + timedelta(days=days_to_next_monday + target_wd)).isoformat(), None

    # This/upcoming/bare weekday: strictly > meeting_date (1..7 days ahead)
    m_this_wd = re.fullmatch(r"(?:(?:this\s+)?(?:coming\s+)?|this\s+)?([a-z]+)", p_core)
    if m_this_wd and m_this_wd.group(1) in WEEKDAYS:
        target_wd = WEEKDAYS[m_this_wd.group(1)]
        delta = (target_wd - meeting_date.weekday()) % 7
        if delta == 0:
            delta = 7
        return (meeting_date + timedelta(days=delta)).isoformat(), None

    # Named month + day (+ optional year): "May 4", "July 3rd", "14 May", "May 4, 2026"
    m_md = re.fullmatch(r"([a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(\d{4}))?", p_core)
    if m_md and m_md.group(1) in MONTHS:
        month = MONTHS[m_md.group(1)]
        day = int(m_md.group(2))
        explicit_year = int(m_md.group(3)) if m_md.group(3) else None
        return _resolve_month_day(month, day, explicit_year, meeting_date, raw_due, idx)

    m_dm = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]+)(?:,?\s*(\d{4}))?", p_core)
    if m_dm and m_dm.group(2) in MONTHS:
        month = MONTHS[m_dm.group(2)]
        day = int(m_dm.group(1))
        explicit_year = int(m_dm.group(3)) if m_dm.group(3) else None
        return _resolve_month_day(month, day, explicit_year, meeting_date, raw_due, idx)

    m_short_us = re.fullmatch(r"(\d{1,2})/(\d{1,2})", p_core)
    if m_short_us:
        return _resolve_month_day(int(m_short_us.group(1)), int(m_short_us.group(2)), None, meeting_date, raw_due, idx)

    return None, (
        f"FIX: Item {idx} has unrecognized `due_date` {raw_due!r}. "
        "Use `YYYY-MM-DD`, a concise phrase ('today', 'EOD', 'tomorrow', 'EOW', 'end of month', "
        "'Friday', 'next Monday', 'May 14'), or `null`."
    )


def _resolve_month_day(
    month: int,
    day: int,
    explicit_year: int | None,
    meeting_date: date,
    raw_due: Any,
    idx: int,
) -> tuple[str | None, str | None]:
    year = explicit_year if explicit_year is not None else meeting_date.year
    try:
        cand = date(year, month, day)
    except ValueError:
        return None, f"FIX: Item {idx} `due_date` {raw_due!r} is not a valid calendar date."

    if explicit_year is None and cand < meeting_date - timedelta(days=30):
        try:
            cand = date(year + 1, month, day)
        except ValueError:
            return None, f"FIX: Item {idx} `due_date` {raw_due!r} is not a valid calendar date."
    return cand.isoformat(), None


def render_actions_json(raw_text: str, input_text: str = "") -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, ['FIX: Output is empty. Output one raw JSON object `{"actions": [...]}`.']
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences (```). Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{\"actions\": [...]}`."]

    if set(data.keys()) != {"actions"}:
        missing = sorted({"actions"} - set(data.keys()))
        extra = sorted(set(data.keys()) - {"actions"})
        parts = []
        if missing:
            parts.append(f"missing={missing}")
        if extra:
            parts.append(f"unexpected={extra}")
        return None, [f"FIX: Top-level JSON object must have exact key `actions` ({', '.join(parts)})."]

    items = data["actions"]
    if not isinstance(items, list):
        return None, ["FIX: `actions` must be a JSON array `[...]`."]

    meeting_date = parse_meeting_date(input_text) if input_text else None
    attendees, speakers = extract_people(input_text) if input_text else ([], [])

    rendered_items: list[dict[str, Any]] = []
    fixes: list[str] = []

    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            fixes.append(f"FIX: actions[{idx}] must be a JSON object.")
            continue
        missing = sorted(REQUIRED_ITEM_KEYS - set(item.keys()))
        extra = sorted(set(item.keys()) - REQUIRED_ITEM_KEYS)
        if missing or extra:
            fixes.append(
                f"FIX: actions[{idx}] must have exact keys owner, action, due_date, priority, blocker "
                f"(missing={missing}, extra={extra})."
            )
            continue

        raw_owner = item["owner"]
        if not isinstance(raw_owner, str) or not raw_owner.strip():
            fixes.append(f"FIX: actions[{idx}].owner must be a non-empty string.")
            continue
        owner = canonicalize_owner(raw_owner, attendees, speakers)

        raw_action = item["action"]
        if not isinstance(raw_action, str) or not raw_action.strip():
            fixes.append(f"FIX: actions[{idx}].action must be a non-empty string.")
            continue
        action = " ".join(raw_action.strip().lstrip("-* ").split())

        due_date, due_fix = resolve_due_date(item["due_date"], meeting_date, idx)
        if due_fix:
            fixes.append(due_fix)
            continue

        raw_prio = item["priority"]
        if not isinstance(raw_prio, str) or not raw_prio.strip():
            fixes.append(f"FIX: actions[{idx}].priority must be \"high\", \"medium\", or \"low\".")
            continue
        prio_clean = " ".join(raw_prio.strip().lower().split())
        priority = PRIORITY_ALIASES.get(prio_clean, prio_clean)

        raw_blocker = item["blocker"]
        if raw_blocker is None:
            blocker = None
        elif isinstance(raw_blocker, str):
            b_clean = " ".join(raw_blocker.strip().split())
            if (
                b_clean.lower() in NULL_DUE_PHRASES
                or NON_BLOCKER_RE.search(b_clean)
                or IMPACT_NOT_BLOCKER_RE.search(b_clean)
            ):
                blocker = None
            else:
                blocker = b_clean
        else:
            fixes.append(f"FIX: actions[{idx}].blocker must be a string or null.")
            continue

        rendered_items.append(
            {
                "owner": owner,
                "action": action,
                "due_date": due_date,
                "priority": priority,
                "blocker": blocker,
            }
        )

    if fixes:
        return None, fixes

    rendered_items.sort(
        key=lambda x: (
            PRIORITY_ORDER.get(x["priority"], 9),
            x["due_date"] or "9999-99-99",
            x["owner"].lower(),
            x["action"].lower(),
        )
    )

    deduped: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in rendered_items:
        norm_act = re.sub(r"[^a-z0-9]+", " ", item["action"].lower()).strip()
        sig = (item["owner"].lower(), norm_act)
        if sig in seen:
            continue
        seen.add(sig)
        deduped.append(item)

    return json.dumps({"actions": deduped}, ensure_ascii=False, indent=2), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    input_text = ""
    if args.case:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        input_text = str(case.get("input", ""))

    rendered, fixes = render_actions_json(raw, input_text=input_text)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
