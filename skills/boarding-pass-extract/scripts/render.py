#!/usr/bin/env python3
"""Deterministic solver for the multimodal extraction Project 90 skill.

The input is one extraction card: task_id plus a short lines array of KEY value
rows. The renderer parses the rows tolerantly, identifies the task from the row
keys, and dispatches to one of twenty dedicated solvers. Every result is a
canonical compact JSON object with exactly two keys: task_id and lines.

Money, area, percent and rate math uses Decimal with ROUND_HALF_UP. Every task
carries its own required key signature, so copied rows that belong to another
task exit 1 with a rule-only FIX that names the task they match.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 60

TASK_IDS = (
    "boarding-pass-extract",
    "book-page-quote-card",
    "business-card-vcard",
    "check-deposit-extract",
    "error-dialog-ocr-json",
    "floorplan-area-table",
    "hardware-nameplate-ocr",
    "lab-report-photo-json",
    "meeting-clip-decisions",
    "menu-price-extract",
    "nutrition-label-macros",
    "parking-sign-rules-json",
    "podcast-clip-chapters",
    "printed-table-to-csv",
    "rx-bottle-schedule",
    "statement-scan-reconcile",
    "sticky-notes-to-tasks",
    "timetable-image-ics",
    "ui-bug-screenshot-audit",
    "utility-meter-reading",
)

# Required input row keys per task, so copied rows can name their own task.
SIGNATURES = {
    "boarding-pass-extract": ("pass", "board"),
    "book-page-quote-card": ("page",),
    "business-card-vcard": ("card",),
    "check-deposit-extract": ("check",),
    "error-dialog-ocr-json": ("dialog",),
    "floorplan-area-table": ("rooms",),
    "hardware-nameplate-ocr": ("plate",),
    "lab-report-photo-json": ("panel",),
    "meeting-clip-decisions": ("clip",),
    "menu-price-extract": ("menu",),
    "nutrition-label-macros": ("facts",),
    "parking-sign-rules-json": ("sign",),
    "podcast-clip-chapters": ("episode",),
    "printed-table-to-csv": ("table",),
    "rx-bottle-schedule": ("rx",),
    "statement-scan-reconcile": ("stmt",),
    "sticky-notes-to-tasks": ("notes",),
    "timetable-image-ics": ("slots",),
    "ui-bug-screenshot-audit": ("shot",),
    "utility-meter-reading": ("meter",),
}

LINE_RE = re.compile(r"^(.*?)[:][ ]?(.*)$")
BULLET_RE = re.compile(r"^[-*][ ]+")
PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
DAY_CODES = {"Mon": "MO", "Tue": "TU", "Wed": "WE", "Thu": "TH", "Fri": "FR", "Sat": "SA", "Sun": "SU"}
UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
FREQUENCY = {"once": (1, "once daily"), "twice": (2, "twice daily"), "thrice": (3, "thrice daily")}
PLACEHOLDER_FIX = "copy real data lines from the brief, never angle-bracket placeholders"
SKIP_LABELS = frozenset({"task", "task_id"})


class CardError(Exception):
    """A task card that cannot be solved as printed."""


def _dec(text: str, label: str) -> Decimal:
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a number") from exc
    if not value.is_finite():
        raise CardError(f"{label} must be a finite number")
    return value


def _int(text: str, label: str) -> int:
    try:
        return int(text)
    except ValueError as exc:
        raise CardError(f"{label} must be an integer") from exc


def _money(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _plain(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("", "-0", "-"):
        text = "0"
    return text


def _pct(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _day(text: str, label: str) -> date:
    raw = text.strip()
    if ISO_RE.fullmatch(raw) is None:
        raise CardError(f"{label} must be written YYYY-MM-DD")
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise CardError(f"{label} must be a real calendar date") from exc


def _key_value(text: str) -> tuple[str, str] | None:
    match = LINE_RE.match(text)
    if match is None:
        return None
    return match.group(1).strip(), match.group(2).strip()


def _parse_lines(lines: object) -> list[tuple[str, str]]:
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        raise CardError("lines must be an array of 2 to 16 strings")
    pairs: list[tuple[str, str]] = []
    for raw in lines:
        if not isinstance(raw, str) or not raw.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in raw or ">" in raw:
            raise CardError(PLACEHOLDER_FIX)
        entry = raw.strip()
        while entry[:2] in ("- ", "* "):
            entry = entry[2:].strip()
        if not entry:
            continue
        if "=" in entry and ":" not in entry:
            key, _, value = entry.partition("=")
        else:
            parsed = _key_value(entry)
            if parsed is None:
                continue
            key, value = parsed
        key = key.strip()
        value = value.strip()
        if not key or key.casefold() in SKIP_LABELS or not value:
            continue
        pairs.append((key, value))
    if not pairs:
        raise CardError("the lines array has no KEY value row")
    return pairs


def _names(pairs: list[tuple[str, str]]) -> set[str]:
    return {name.casefold() for name, _ in pairs}


def matches_signature(pairs: list[tuple[str, str]], task_id: str) -> bool:
    present = _names(pairs)
    return all(key in present for key in SIGNATURES[task_id])


def matched_tasks(pairs: list[tuple[str, str]]) -> list[str]:
    return [task_id for task_id in TASK_IDS if matches_signature(pairs, task_id)]


def _one(pairs: list[tuple[str, str]], key: str) -> str:
    found = [value for name, value in pairs if name.casefold() == key]
    if len(found) != 1:
        raise CardError(f"the card needs exactly one {key} row")
    return found[0]


def _head(pairs: list[tuple[str, str]]) -> tuple[str, str]:
    entity = _one(pairs, "entity")
    as_of = _one(pairs, "as_of")
    _day(as_of, "as_of")
    return entity, as_of


def _records(text: str, label: str) -> list[str]:
    rows = [chunk.strip() for chunk in text.split(";") if chunk.strip()]
    if not rows:
        raise CardError(f"the {label} row needs at least one entry")
    return rows


def _words_cents(text: str) -> int:
    lowered = text.strip().casefold().replace("-", " ")
    match = re.fullmatch(r"(.+?) dollars and (\d{2})/100", lowered)
    if match is None:
        raise CardError("the written amount must end with dollars and NN/100")
    cents = int(match.group(2))
    total = 0
    current = 0
    for word in match.group(1).split():
        if word in UNITS:
            current += UNITS[word]
        elif word in TENS:
            current += TENS[word]
        elif word == "hundred":
            current *= 100
        elif word == "thousand":
            total += current * 1000
            current = 0
        elif word != "and":
            raise CardError("the written amount uses an unknown number word")
    return (total + current) * 100 + cents


# --------------------------------------------------------- 1. boarding pass


def _solve_boarding(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    passenger = _one(pairs, "pass")
    tokens = _one(pairs, "board").split()
    if len(tokens) != 6:
        raise CardError("the board row needs flight route depart seat gate pnr")
    flight, route, depart, seat, gate, pnr = tokens
    flight_match = re.fullmatch(r"([A-Z]{2})(\d{1,4})", flight)
    route_match = re.fullmatch(r"([A-Z]{3})-([A-Z]{3})", route)
    if flight_match is None or route_match is None:
        raise CardError("the board flight and route must use IATA codes")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T([01]\d|2[0-3]):[0-5]\d", depart) is None:
        raise CardError("the board depart must be an ISO local time")
    _day(depart[:10], "the depart date")
    if re.fullmatch(r"\d{1,2}[A-F]", seat) is None:
        raise CardError("the board seat must be a row number and a letter A to F")
    if re.fullmatch(r"[A-Z]\d{1,2}", gate) is None:
        raise CardError("the board gate must be a letter and a number")
    if re.fullmatch(r"[A-Z0-9]{6}", pnr) is None:
        raise CardError("the board pnr must be six capital letters or digits")
    if re.fullmatch(r"[A-Z]+/[A-Z]+", passenger) is None:
        raise CardError("the pass row must read LAST/FIRST in capitals")
    verdict = "READY" if depart[:10] == as_of else "DATE_MISMATCH"
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("passenger", passenger),
        ("carrier", flight_match.group(1)),
        ("flight", flight),
        ("origin", route_match.group(1)),
        ("destination", route_match.group(2)),
        ("depart", depart),
        ("seat", seat),
        ("gate", gate),
        ("pnr", pnr),
        ("verdict", verdict),
    ]


# ------------------------------------------------------------ 2. book page


def _solve_page(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    raw = _one(pairs, "page")
    match = re.fullmatch(r"(\d{1,4}) ([^\"|]{1,40}) \"([^\"]{2,80})\"", raw)
    if match is None:
        raise CardError("the page row must read NUMBER CHAPTER \"QUOTE\"")
    number = int(match.group(1))
    if number < 1:
        raise CardError("the page number must be at least one")
    chapter = match.group(2).strip()
    quote = match.group(3).strip()
    if "  " in chapter or "  " in quote:
        raise CardError("the page chapter and quote keep single spaces")
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("page", str(number)),
        ("page_ref", f"p.{number}"),
        ("chapter", chapter),
        ("quote", quote),
        ("quote_words", str(len(quote.split()))),
        ("verdict", "CITED"),
    ]


# --------------------------------------------------------- 3. business card


def _solve_business(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    fields = [part.strip() for part in _one(pairs, "card").split(" | ")]
    if len(fields) != 6 or any(not part for part in fields):
        raise CardError("the card row needs name title company phone email url")
    name, title, company, phone, email, url = fields
    e164 = PHONE_RE.fullmatch(phone) is not None
    mail_ok = EMAIL_RE.fullmatch(email) is not None
    https_ok = url.startswith("https://") and " " not in url and "." in url
    verdict = "VALID" if e164 and mail_ok and https_ok else "CHECK"
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("name", name),
        ("title", title),
        ("company", company),
        ("phone", phone),
        ("email", email),
        ("url", url),
        ("e164_ok", "yes" if e164 else "no"),
        ("email_ok", "yes" if mail_ok else "no"),
        ("https_ok", "yes" if https_ok else "no"),
        ("verdict", verdict),
    ]


# --------------------------------------------------------------- 4. check


def _solve_check(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    head, sep, written = _one(pairs, "check").partition(" | ")
    if not sep:
        raise CardError("the check row needs a written amount after a pipe")
    tokens = head.split()
    if len(tokens) < 4:
        raise CardError("the check row needs number date amount payee")
    check_no, check_date, amount_text = tokens[0], tokens[1], tokens[2]
    payee = " ".join(tokens[3:])
    if re.fullmatch(r"\d{1,8}", check_no) is None:
        raise CardError("the check number must be digits")
    _day(check_date, "the check date")
    amount = _dec(amount_text, "the check amount")
    if amount <= 0 or amount.as_tuple().exponent < -2:
        raise CardError("the check amount must be positive with at most two decimals")
    cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
    written_cents = _words_cents(written)
    match = written_cents == cents
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("check_no", check_no),
        ("date", check_date),
        ("payee", payee),
        ("amount", _money(amount)),
        ("words", written.strip()),
        ("amount_cents", str(cents)),
        ("words_cents", str(written_cents)),
        ("match", "yes" if match else "no"),
        ("verdict", "MATCH" if match else "MISMATCH"),
    ]


# -------------------------------------------------------------- 5. dialog


def _solve_dialog(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    tokens = _one(pairs, "dialog").split(None, 3)
    if len(tokens) != 4:
        raise CardError("the dialog row needs code app path message")
    code, app, path, message = tokens
    if re.fullmatch(r"[A-Z]{1,3}-\d{3,5}", code) is None:
        raise CardError("the dialog code must look like E-4471")
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9]{1,20}", app) is None:
        raise CardError("the dialog app must be one short name")
    if not path.startswith("/") or " " in path or len(path) < 4:
        raise CardError("the dialog path must be an absolute path")
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("code", code),
        ("app", app),
        ("path", path),
        ("message", message),
        ("code_ok", "yes"),
        ("path_ok", "yes"),
        ("verdict", "PARSED"),
    ]


# --------------------------------------------------------------- 6. rooms


def _solve_rooms(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    rooms: list[tuple[str, Decimal, Decimal, Decimal]] = []
    seen: set[str] = set()
    for record in _records(_one(pairs, "rooms"), "rooms"):
        tokens = record.split()
        if len(tokens) != 2:
            raise CardError("every rooms entry needs a name and LxW")
        name = tokens[0]
        match = re.fullmatch(r"(\d{1,3}(?:\.\d+)?)x(\d{1,3}(?:\.\d+)?)", tokens[1])
        if match is None:
            raise CardError("every rooms size must read LxW")
        length = _dec(match.group(1), "the room length")
        width = _dec(match.group(2), "the room width")
        if length <= 0 or width <= 0:
            raise CardError("every room size must be positive")
        if name.casefold() in seen:
            raise CardError("every rooms name must appear once")
        seen.add(name.casefold())
        rooms.append((name, length, width, length * width))
    total = sum((room[3] for room in rooms), Decimal(0))
    largest = max(rooms, key=lambda room: room[3])[0]
    lines: list[tuple[str, str]] = [
        ("entity", entity),
        ("as_of", as_of),
        ("rooms", str(len(rooms))),
    ]
    for index, (name, length, width, area) in enumerate(rooms, start=1):
        lines.append((f"room {index}", f"{name} {_plain(length)}x{_plain(width)} {_plain(area)}"))
    lines.append(("total_sqft", _plain(total)))
    lines.append(("largest", largest))
    return lines


# --------------------------------------------------------------- 7. plate


def _solve_plate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    tokens = _one(pairs, "plate").split()
    if len(tokens) != 6:
        raise CardError("the plate row needs maker model volts amps watts serial")
    maker, model, volts_text, amps_text, watts_text, serial = tokens
    volts = re.fullmatch(r"(\d{1,4})V", volts_text)
    amps = re.fullmatch(r"(\d{1,3})A", amps_text)
    watts = re.fullmatch(r"(\d{1,6})W", watts_text)
    if volts is None or amps is None or watts is None:
        raise CardError("the plate must print volts, amps and watts with units")
    if re.fullmatch(r"SN-[A-Z0-9]{4,10}", serial) is None:
        raise CardError("the plate serial must look like SN-8842T")
    v = Decimal(volts.group(1))
    a = Decimal(amps.group(1))
    w = Decimal(watts.group(1))
    if v <= 0 or a <= 0 or w <= 0:
        raise CardError("the plate volt, amp and watt values must be positive")
    calc = v * a
    delta = (calc - w) * 100 / w
    ok = abs(delta) <= Decimal(1)
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("maker", maker),
        ("model", model),
        ("volts", _plain(v)),
        ("amps", _plain(a)),
        ("watts", _plain(w)),
        ("watts_calc", _plain(calc)),
        ("p_delta_pct", _pct(delta)),
        ("p_ok", "yes" if ok else "no"),
        ("serial", serial),
        ("verdict", "OK" if ok else "CHECK"),
    ]


# --------------------------------------------------------------- 8. panel


def _solve_panel(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    lines: list[tuple[str, str]] = [("entity", entity), ("as_of", as_of)]
    counts = {"low": 0, "normal": 0, "high": 0}
    rows: list[tuple[str, str]] = []
    for index, record in enumerate(_records(_one(pairs, "panel"), "panel"), start=1):
        tokens = record.split()
        if len(tokens) != 4:
            raise CardError("every panel entry needs name value unit range")
        name, value_text, unit, span = tokens
        match = re.fullmatch(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", span)
        if match is None:
            raise CardError("every panel reference range must read LOW-HIGH")
        value = _dec(value_text, "the panel value")
        low = _dec(match.group(1), "the panel low bound")
        high = _dec(match.group(2), "the panel high bound")
        if low >= high:
            raise CardError("every panel reference range must rise")
        if value < low:
            flag = "low"
        elif value > high:
            flag = "high"
        else:
            flag = "normal"
        counts[flag] += 1
        rows.append((f"analyte {index}", f"{name} {_plain(value)} {unit} {_plain(low)}-{_plain(high)} {flag}"))
    lines.append(("analytes", str(len(rows))))
    lines.extend(rows)
    lines.append(("high", str(counts["high"])))
    lines.append(("low", str(counts["low"])))
    lines.append(("normal", str(counts["normal"])))
    flags = [f"{counts['high']} HIGH"] * (counts["high"] > 0) + [f"{counts['low']} LOW"] * (counts["low"] > 0)
    lines.append(("verdict", " ".join(flags) or "ALL NORMAL"))
    return lines


# ------------------------------------------------------------- 9. meeting


def _solve_meeting(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    raw = _one(pairs, "clip")
    parts = raw.split(None, 1)
    if len(parts) != 2:
        raise CardError("the clip row needs a duration and decision records")
    duration = _int(parts[0].rstrip("s"), "the clip duration")
    if duration < 1:
        raise CardError("the clip duration must be positive")
    rows: list[tuple[str, str]] = []
    owners: list[str] = []
    due_ok = True
    for index, record in enumerate(_records(parts[1], "clip"), start=1):
        fields = [part.strip() for part in record.split(" | ")]
        if len(fields) != 4 or any(not part for part in fields):
            raise CardError("every clip record needs text owner due quote")
        text, owner, due, quote = fields
        _day(due, "the clip due date")
        if due < as_of:
            due_ok = False
        if owner not in owners:
            owners.append(owner)
        rows.append((f"decision {index}", f"{owner} {due} {text}"))
    lines: list[tuple[str, str]] = [
        ("entity", entity),
        ("as_of", as_of),
        ("duration_s", str(duration)),
        ("decisions", str(len(rows))),
    ]
    lines.extend(rows)
    lines.append(("owners", ", ".join(owners)))
    lines.append(("due_ok", "yes" if due_ok else "no"))
    lines.append(("verdict", "ON TRACK" if due_ok else "LATE"))
    return lines


# ---------------------------------------------------------------- 10. menu


def _solve_menu(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    rows: list[tuple[str, str]] = []
    cents: list[int] = []
    for index, record in enumerate(_records(_one(pairs, "menu"), "menu"), start=1):
        tokens = record.split()
        if len(tokens) != 3:
            raise CardError("every menu entry needs category item price")
        category, item, price_text = tokens
        price = _dec(price_text, "the menu price")
        if price < 0 or price.as_tuple().exponent < -2:
            raise CardError("every menu price must be non-negative with at most two decimals")
        value = int((price * 100).to_integral_value(rounding=ROUND_HALF_UP))
        cents.append(value)
        rows.append((f"item {index}", f"{category} {item} {value}"))
    lines: list[tuple[str, str]] = [("entity", entity), ("as_of", as_of), ("items", str(len(rows)))]
    lines.extend(rows)
    lines.append(("total_cents", str(sum(cents))))
    lines.append(("min_cents", str(min(cents))))
    lines.append(("max_cents", str(max(cents))))
    lines.append(("currency", "USD"))
    return lines


# --------------------------------------------------------------- 11. facts


def _solve_facts(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    tokens = _one(pairs, "facts").split()
    if len(tokens) != 7:
        raise CardError("the facts row needs serving calories protein carbs fat fiber sodium")
    serving = re.fullmatch(r"(\d{1,3})g", tokens[0])
    if serving is None:
        raise CardError("the facts serving must read like 30g")
    numbers = [_int(token, "the facts value") for token in tokens[1:]]
    if any(value < 0 for value in numbers):
        raise CardError("the facts values must be non-negative")
    serving_g = int(serving.group(1))
    calories, protein, carbs, fat, fiber, sodium = numbers
    if calories < 1:
        raise CardError("the facts calories must be positive")
    macro = 4 * protein + 4 * carbs + 9 * fat
    delta = macro - calories
    percent = Decimal(delta) * 100 / Decimal(calories)
    ok = abs(percent) <= Decimal(10)
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("serving_g", str(serving_g)),
        ("calories", str(calories)),
        ("protein_g", str(protein)),
        ("carbs_g", str(carbs)),
        ("fat_g", str(fat)),
        ("fiber_g", str(fiber)),
        ("sodium_mg", str(sodium)),
        ("macro_cal", str(macro)),
        ("delta_cal", str(delta)),
        ("delta_pct", _pct(percent)),
        ("verdict", "CLOSE" if ok else "OFF"),
    ]


# ----------------------------------------------------------------- 12. sign


def _solve_sign(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    rows: list[tuple[str, str]] = []
    windows: dict[str, list[tuple[int, int]]] = {}
    for index, record in enumerate(_records(_one(pairs, "sign"), "sign"), start=1):
        tokens = record.split()
        if len(tokens) != 3:
            raise CardError("every sign entry needs days window limit")
        days_text, window, limit_text = tokens
        if "-" in days_text:
            first, _, last = days_text.partition("-")
            if first not in WEEKDAYS or last not in WEEKDAYS or WEEKDAYS.index(first) > WEEKDAYS.index(last):
                raise CardError("every sign days must name a weekday or a weekday range")
            days = WEEKDAYS[WEEKDAYS.index(first) : WEEKDAYS.index(last) + 1]
        else:
            if days_text not in WEEKDAYS:
                raise CardError("every sign days must name a weekday or a weekday range")
            days = (days_text,)
        match = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)", window)
        if match is None:
            raise CardError("every sign window must read HH:MM-HH:MM")
        start = int(match.group(1)) * 60 + int(match.group(2))
        end = int(match.group(3)) * 60 + int(match.group(4))
        if start >= end:
            raise CardError("every sign window must end after it starts")
        limit = _int(limit_text, "the sign limit")
        if limit < 1:
            raise CardError("every sign limit must be a positive minute count")
        for day_name in days:
            windows.setdefault(day_name, []).append((start, end))
        rows.append((f"rule {index}", f"{days_text} {window} {limit}"))
    overlap = False
    for day_name in windows:
        spans = sorted(windows[day_name])
        for (start, end), (next_start, _) in zip(spans, spans[1:]):
            if next_start < end:
                overlap = True
    lines: list[tuple[str, str]] = [("entity", entity), ("as_of", as_of), ("rules", str(len(rows)))]
    lines.extend(rows)
    lines.append(("overlap", "yes" if overlap else "no"))
    lines.append(("verdict", "OVERLAP" if overlap else "CLEAN"))
    return lines


# -------------------------------------------------------------- 13. episode


def _solve_episode(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    raw = _one(pairs, "episode")
    parts = raw.split(None, 1)
    if len(parts) != 2:
        raise CardError("the episode row needs a duration and chapters")
    duration = _int(parts[0], "the episode duration")
    if duration < 1:
        raise CardError("the episode duration must be positive")
    rows: list[tuple[str, str]] = []
    seconds: list[int] = []
    monotonic = True
    previous = -1
    for index, record in enumerate(_records(parts[1], "episode"), start=1):
        tokens = record.split(None, 1)
        if len(tokens) != 2:
            raise CardError("every episode chapter needs a time and a title")
        clock, title = tokens
        match = re.fullmatch(r"(\d{2}):([0-5]\d)", clock)
        if match is None:
            raise CardError("every episode chapter time must read MM:SS")
        position = int(match.group(1)) * 60 + int(match.group(2))
        if position <= previous:
            monotonic = False
        previous = position
        seconds.append(position)
        rows.append((f"chapter {index}", f"{clock} {title} {position}s"))
    fits = all(position <= duration for position in seconds)
    lines: list[tuple[str, str]] = [
        ("entity", entity),
        ("as_of", as_of),
        ("duration_s", str(duration)),
        ("chapters", str(len(rows))),
    ]
    lines.extend(rows)
    lines.append(("monotonic", "yes" if monotonic else "no"))
    lines.append(("last_s", str(seconds[-1])))
    lines.append(("verdict", "FITS" if fits and monotonic else "OVER"))
    return lines


# ---------------------------------------------------------------- 14. table


def _solve_table(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    records = _records(_one(pairs, "table"), "table")
    header = [cell.strip() for cell in records[0].split("|")]
    if header != ["Item", "Qty", "Price"]:
        raise CardError("the table header must read Item|Qty|Price")
    rows: list[tuple[str, str]] = []
    qty_total = 0
    price_total = Decimal("0.00")
    total_qty: int | None = None
    total_price: Decimal | None = None
    for record in records[1:]:
        cells = [cell.strip() for cell in record.split("|")]
        if len(cells) != 3 or any(not cell for cell in cells):
            raise CardError("every table row must hold three cells")
        item, qty_text, price_text = cells
        qty = _int(qty_text, "the table qty")
        price = _dec(price_text, "the table price")
        if qty < 0 or price < 0:
            raise CardError("every table qty and price must be non-negative")
        if item.casefold() == "total":
            if total_qty is not None:
                raise CardError("the table may hold one total row")
            total_qty, total_price = qty, price
            continue
        rows.append((f"row {len(rows) + 1}", f"{item} {qty} {_money(price)}"))
        qty_total += qty
        price_total += price
    if not rows or total_qty is None or total_price is None:
        raise CardError("the table needs at least one data row and one total row")
    ties = total_qty == qty_total and _money(total_price) == _money(price_total)
    lines: list[tuple[str, str]] = [
        ("entity", entity),
        ("as_of", as_of),
        ("columns", str(len(header))),
        ("rows", str(len(rows))),
    ]
    lines.extend(rows)
    lines.append(("total_qty", str(total_qty)))
    lines.append(("total_price", _money(total_price)))
    lines.append(("calc_price", _money(price_total)))
    lines.append(("total_ok", "yes" if ties else "no"))
    lines.append(("verdict", "TIES" if ties else "OFF"))
    return lines


# ------------------------------------------------------------------- 15. rx


def _solve_rx(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    tokens = _one(pairs, "rx").split()
    if len(tokens) != 6:
        raise CardError("the rx row needs drug strength number qty refills frequency")
    drug, strength_text, number, qty_text, refills_text, frequency_text = tokens
    strength = re.fullmatch(r"(\d{1,4})mg", strength_text)
    if strength is None:
        raise CardError("the rx strength must read like 10mg")
    if re.fullmatch(r"RX\d{6,8}", number) is None:
        raise CardError("the rx number must look like RX4471902")
    quantity = _int(qty_text, "the rx quantity")
    refills = _int(refills_text, "the rx refills")
    if quantity < 1 or refills < 0:
        raise CardError("the rx quantity must be positive and refills non-negative")
    if frequency_text not in FREQUENCY:
        raise CardError("the rx frequency must be once, twice or thrice")
    doses, label = FREQUENCY[frequency_text]
    days = Decimal(quantity) / Decimal(doses)
    if days != days.to_integral_value():
        raise CardError("the rx quantity must divide by the daily dose count")
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("drug", drug),
        ("strength_mg", strength.group(1)),
        ("rx_number", number),
        ("quantity", str(quantity)),
        ("refills", str(refills)),
        ("frequency", label),
        ("doses_per_day", str(doses)),
        ("days_supply", str(int(days))),
        ("verdict", "OK"),
    ]


# --------------------------------------------------------------- 16. stmt


def _solve_stmt(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    tokens = _one(pairs, "stmt").split()
    if len(tokens) != 4:
        raise CardError("the stmt row needs beginning charges payments ending")
    beginning, charges, payments, ending = (_dec(token, "the stmt amount") for token in tokens)
    if any(value < 0 for value in (beginning, charges, payments, ending)):
        raise CardError("every stmt amount must be non-negative")
    calc = beginning + charges - payments
    delta = ending - calc
    reconciled = delta == 0
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("beginning", _money(beginning)),
        ("charges", _money(charges)),
        ("payments", _money(payments)),
        ("ending", _money(ending)),
        ("calc_ending", _money(calc)),
        ("delta", _money(delta)),
        ("reconciled", "yes" if reconciled else "no"),
        ("verdict", "BALANCED" if reconciled else "OFF"),
    ]


# --------------------------------------------------------------- 17. notes


def _solve_notes(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    seen: set[str] = set()
    tasks: list[tuple[str, str]] = []
    done = 0
    opened = 0
    total = 0
    for record in _records(_one(pairs, "notes"), "notes"):
        fields = [part.strip() for part in record.split("|")]
        if len(fields) != 3 or any(not part for part in fields):
            raise CardError("every notes entry needs text lane state")
        text, lane, state = fields
        if lane not in {"todo", "doing", "done"}:
            raise CardError("every notes lane must be todo, doing or done")
        if state not in {"done", "open"}:
            raise CardError("every notes state must be done or open")
        total += 1
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        if state == "done":
            done += 1
        else:
            opened += 1
        tasks.append((f"task {len(tasks) + 1}", f"{text} {lane} {state}"))
    lines: list[tuple[str, str]] = [
        ("entity", entity),
        ("as_of", as_of),
        ("notes", str(total)),
        ("tasks", str(len(tasks))),
        ("duplicates", str(total - len(tasks))),
    ]
    lines.extend(tasks)
    lines.append(("done", str(done)))
    lines.append(("open", str(opened)))
    lines.append(("verdict", "CLEAN"))
    return lines


# --------------------------------------------------------------- 18. slots


def _solve_slots(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    rows: list[tuple[str, str]] = []
    spans: dict[str, list[tuple[int, int]]] = {}
    for index, record in enumerate(_records(_one(pairs, "slots"), "slots"), start=1):
        tokens = record.split()
        if len(tokens) != 4:
            raise CardError("every slots entry needs day window course room")
        day_name, window, course, room = tokens
        if day_name not in WEEKDAYS:
            raise CardError("every slots day must be Mon to Sun")
        match = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)", window)
        if match is None:
            raise CardError("every slots window must read HH:MM-HH:MM")
        start = int(match.group(1)) * 60 + int(match.group(2))
        end = int(match.group(3)) * 60 + int(match.group(4))
        if start >= end:
            raise CardError("every slots window must end after it starts")
        spans.setdefault(day_name, []).append((start, end))
        rows.append(
            (
                f"slot {index}",
                f"{day_name} {window} {end - start} {course} {room} RRULE=FREQ=WEEKLY;BYDAY={DAY_CODES[day_name]}",
            )
        )
    overlap = False
    for day_name in spans:
        ordered = sorted(spans[day_name])
        for (start, end), (next_start, _) in zip(ordered, ordered[1:]):
            if next_start < end:
                overlap = True
    lines: list[tuple[str, str]] = [("entity", entity), ("as_of", as_of), ("slots", str(len(rows)))]
    lines.extend(rows)
    lines.append(("overlap", "yes" if overlap else "no"))
    lines.append(("verdict", "OVERLAP" if overlap else "CLEAN"))
    return lines


# ---------------------------------------------------------------- 19. shot


def _solve_shot(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    tokens = _one(pairs, "shot").split()
    if len(tokens) != 5:
        raise CardError("the shot row needs size and four defect counts")
    size = re.fullmatch(r"(\d{2,4})x(\d{2,4})", tokens[0])
    if size is None:
        raise CardError("the shot size must read WIDTHxHEIGHT")
    counts: dict[str, int] = {}
    for token in tokens[1:]:
        name, sep, value = token.partition("=")
        if not sep or name not in {"truncation", "overlap", "broken", "contrast"} or name in counts:
            raise CardError("the shot defect counts must be truncation overlap broken contrast with equals signs")
        counts[name] = _int(value, "the shot defect count")
        if counts[name] < 0:
            raise CardError("the shot defect counts must be non-negative")
    if set(counts) != {"truncation", "overlap", "broken", "contrast"}:
        raise CardError("the shot defect counts must be truncation overlap broken contrast")
    total = sum(counts.values())
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("width", size.group(1)),
        ("height", size.group(2)),
        ("truncation", str(counts["truncation"])),
        ("overlap", str(counts["overlap"])),
        ("broken", str(counts["broken"])),
        ("contrast", str(counts["contrast"])),
        ("defects", str(total)),
        ("verdict", "FIX" if total > 0 else "PASS"),
    ]


# --------------------------------------------------------------- 20. meter


def _solve_meter(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of = _head(pairs)
    tokens = _one(pairs, "meter").split()
    if len(tokens) != 3:
        raise CardError("the meter row needs unit reading previous")
    unit = tokens[0]
    if unit not in {"kWh", "gal", "ccf", "mi"}:
        raise CardError("the meter unit must be kWh, gal, ccf or mi")
    reading = _dec(tokens[1], "the meter reading")
    previous = _dec(tokens[2], "the meter previous")
    if reading < 0 or previous < 0:
        raise CardError("the meter values must be non-negative")
    rollover = reading < previous
    usage = reading - previous if not rollover else reading
    plausible = not rollover and Decimal(0) < usage <= Decimal(5000)
    return [
        ("entity", entity),
        ("as_of", as_of),
        ("unit", unit),
        ("reading", _plain(reading)),
        ("previous", _plain(previous)),
        ("usage", _plain(usage)),
        ("rollover", "yes" if rollover else "no"),
        ("plausible", "yes" if plausible else "no"),
        ("verdict", "OK" if plausible else "CHECK"),
    ]


SOLVERS = {
    "boarding-pass-extract": _solve_boarding,
    "book-page-quote-card": _solve_page,
    "business-card-vcard": _solve_business,
    "check-deposit-extract": _solve_check,
    "error-dialog-ocr-json": _solve_dialog,
    "floorplan-area-table": _solve_rooms,
    "hardware-nameplate-ocr": _solve_plate,
    "lab-report-photo-json": _solve_panel,
    "meeting-clip-decisions": _solve_meeting,
    "menu-price-extract": _solve_menu,
    "nutrition-label-macros": _solve_facts,
    "parking-sign-rules-json": _solve_sign,
    "podcast-clip-chapters": _solve_episode,
    "printed-table-to-csv": _solve_table,
    "rx-bottle-schedule": _solve_rx,
    "statement-scan-reconcile": _solve_stmt,
    "sticky-notes-to-tasks": _solve_notes,
    "timetable-image-ics": _solve_slots,
    "ui-bug-screenshot-audit": _solve_shot,
    "utility-meter-reading": _solve_meter,
}


def render(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        raise CardError("the card is empty")
    try:
        card = json.loads(text)
    except ValueError as exc:
        raise CardError("the card is not valid JSON") from exc
    if not isinstance(card, dict):
        raise CardError("the card must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        raise CardError("the card must have exactly task_id and lines")
    task_id = card["task_id"]
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        raise CardError("task_id must be one of the twenty supported task ids")
    pairs = _parse_lines(card["lines"])
    matches = matched_tasks(pairs)
    if task_id not in matches:
        if len(matches) == 1:
            raise CardError(f"copied lines match {matches[0]} keys, set task_id to {matches[0]}")
        raise CardError("the lines do not match any supported task signature")
    answer = SOLVERS[task_id](pairs)
    lines = [f"{label}: {value}" for label, value in answer]
    payload = {"task_id": task_id, "lines": lines}
    return json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: Could not read the card file.")
        return 1
    try:
        print(render(raw))
    except CardError as exc:
        print(f"FIX: {exc}")
        return 1
    except Exception:
        print("FIX: The card could not be rendered.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
