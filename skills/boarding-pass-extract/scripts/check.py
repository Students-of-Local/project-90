#!/usr/bin/env python3
"""Deterministic two-layer checker for the multimodal extraction skill.

Layer 1 (runtime) reads only the case input card and the candidate card. It
proves the candidate task_id matches the input card, recomputes every answer row
from the input rows, and proves the row count, the labels and every value match.
It also proves each copied identifier, name, amount and date appears in the input
text, case-sensitively. Diagnostics name the rule or the row index, never a value.

Layer 2 (grade) runs runtime, requires the candidate task_id to match the case
expected task_id, and dispatches on task_id to twenty dedicated graders that
compare every expected row exactly and prove the task tie-out.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from pathlib import Path
from typing import Any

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
TOP_KEYS = {"task_id", "lines"}
SKIP_LABELS = frozenset({"task", "task_id"})

GROUND = {
    "boarding-pass-extract": ("passenger", "flight", "origin", "destination", "depart", "seat", "gate", "pnr"),
    "book-page-quote-card": ("chapter", "quote"),
    "business-card-vcard": ("name", "title", "company", "phone", "email", "url"),
    "check-deposit-extract": ("check_no", "date", "payee", "amount", "words"),
    "error-dialog-ocr-json": ("code", "app", "path", "message"),
    "floorplan-area-table": (),
    "hardware-nameplate-ocr": ("maker", "model", "serial"),
    "lab-report-photo-json": (),
    "meeting-clip-decisions": (),
    "menu-price-extract": (),
    "nutrition-label-macros": (),
    "parking-sign-rules-json": (),
    "podcast-clip-chapters": (),
    "printed-table-to-csv": (),
    "rx-bottle-schedule": ("drug", "rx_number"),
    "statement-scan-reconcile": (),
    "sticky-notes-to-tasks": (),
    "timetable-image-ics": (),
    "ui-bug-screenshot-audit": (),
    "utility-meter-reading": ("unit",),
}

GROUND_PREFIX = {
    "floorplan-area-table": "room ",
    "lab-report-photo-json": "analyte ",
    "meeting-clip-decisions": "decision ",
    "menu-price-extract": "item ",
    "parking-sign-rules-json": "rule ",
    "podcast-clip-chapters": "chapter ",
    "printed-table-to-csv": "row ",
    "sticky-notes-to-tasks": "task ",
    "timetable-image-ics": "slot ",
}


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


# ------------------------------------------------------------- want solvers


def _want_boarding(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_page(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_business(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_check(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_dialog(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_rooms(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_plate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_panel(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_meeting(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_menu(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_facts(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_sign(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_episode(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_table(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_rx(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_stmt(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_notes(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_slots(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_shot(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_meter(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


WANTS = {
    "boarding-pass-extract": _want_boarding,
    "book-page-quote-card": _want_page,
    "business-card-vcard": _want_business,
    "check-deposit-extract": _want_check,
    "error-dialog-ocr-json": _want_dialog,
    "floorplan-area-table": _want_rooms,
    "hardware-nameplate-ocr": _want_plate,
    "lab-report-photo-json": _want_panel,
    "meeting-clip-decisions": _want_meeting,
    "menu-price-extract": _want_menu,
    "nutrition-label-macros": _want_facts,
    "parking-sign-rules-json": _want_sign,
    "podcast-clip-chapters": _want_episode,
    "printed-table-to-csv": _want_table,
    "rx-bottle-schedule": _want_rx,
    "statement-scan-reconcile": _want_stmt,
    "sticky-notes-to-tasks": _want_notes,
    "timetable-image-ics": _want_slots,
    "ui-bug-screenshot-audit": _want_shot,
    "utility-meter-reading": _want_meter,
}


# ------------------------------------------------------------ layer one


class _Card:
    __slots__ = ("task_id", "pairs")

    def __init__(self, task_id: str, pairs: list[tuple[str, str]]) -> None:
        self.task_id = task_id
        self.pairs = pairs


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _parse_card(text: str) -> tuple[_Card | None, list[str]]:
    raw = (text or "").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with task_id and lines."]
    try:
        data = json.loads(raw)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Output one raw JSON object with task_id and lines."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: Output must have exactly two keys: task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    try:
        pairs = _parse_lines(data["lines"])
    except CardError as exc:
        return None, [f"FIX: {exc}."]
    return _Card(task_id, pairs), []


def _diff_rows(want: list[tuple[str, str]], got: _Card) -> list[str]:
    if len(got.pairs) != len(want):
        return [f"FIX: lines must hold {len(want)} rows for this task, not {len(got.pairs)}."]
    fixes: list[str] = []
    for index, (label, value) in enumerate(want):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FIX: lines[{index}] must be the {label} row.")
        elif got_value != value:
            fixes.append(f"FIX: lines[{index}] has a value that does not match the input card.")
    return fixes


def _ground(source: _Card, got: _Card, task_id: str, input_text: str) -> list[str]:
    fixes: list[str] = []
    wanted = {"entity", "as_of"} | set(GROUND[task_id])
    for index, (label, value) in enumerate(got.pairs):
        if _label_key(label) in {_label_key(name) for name in wanted} and value not in input_text:
            fixes.append(f"FIX: lines[{index}] must copy the {label} row from the input card verbatim.")
    prefix = GROUND_PREFIX.get(task_id)
    if prefix:
        for index, (label, value) in enumerate(got.pairs):
            if not label.startswith(prefix):
                continue
            anchor = value.split()[0] if value.split() else ""
            if anchor and anchor not in input_text:
                fixes.append(f"FIX: lines[{index}] must copy the {label} row from the input card verbatim.")
    return fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    card, fixes = _parse_card(output)
    if card is None:
        return fixes
    try:
        source = json.loads(input_text)
    except (TypeError, ValueError):
        return ["FIX: The input card is missing or malformed."]
    if not isinstance(source, dict) or set(source) != TOP_KEYS:
        return ["FIX: The input card is missing or malformed."]
    source_id = source.get("task_id")
    if not isinstance(source_id, str) or source_id not in TASK_IDS:
        return ["FIX: The input card task_id is not one of the twenty tasks."]
    try:
        source_pairs = _parse_lines(source.get("lines"))
    except CardError as exc:
        return [f"FIX: {exc}."]
    matches = matched_tasks(source_pairs)
    if source_id not in matches:
        return ["FIX: The input card lines match a different task signature."]
    if card.task_id != source_id:
        return ["FIX: task_id must equal the input card task_id."]
    try:
        want = WANTS[source_id](source_pairs)
    except CardError as exc:
        return [f"FIX: The input card is invalid: {exc}."]
    except Exception:
        return ["FIX: The input card could not be solved."]
    fixes = _ground(_Card(source_id, source_pairs), card, source_id, input_text)
    if fixes:
        return fixes
    fixes = _diff_rows(want, card)
    if fixes:
        return fixes
    try:
        return _tieouts(source_id, card)
    except (ValueError, ArithmeticError, IndexError, KeyError):
        return ["FIX: The card rows do not follow the task arithmetic."]


def _tieouts(task_id: str, card: _Card) -> list[str]:
    values = {_label_key(label): value for label, value in card.pairs}

    def val(name: str) -> str:
        return values.get(_label_key(name), "")

    def whole(name: str) -> int:
        return int(val(name))

    def amount(name: str) -> Decimal:
        return Decimal(val(name))

    if task_id == "boarding-pass-extract":
        if val("verdict") == "READY" and val("depart")[:10] != val("as_of"):
            return ["FIX: a READY verdict needs the depart date to equal as_of."]
        if val("flight")[:2] != val("carrier"):
            return ["FIX: the carrier must be the first two letters of the flight."]
    elif task_id == "book-page-quote-card":
        if val("page_ref") != "p." + val("page"):
            return ["FIX: page_ref must be p. and the page number."]
        if whole("quote_words") != len(val("quote").split()):
            return ["FIX: quote_words must count the quote words."]
    elif task_id == "business-card-vcard":
        if val("verdict") == "VALID" and "no" in (val("e164_ok"), val("email_ok"), val("https_ok")):
            return ["FIX: a VALID verdict needs every format check to be yes."]
    elif task_id == "check-deposit-extract":
        if (val("match") == "yes") != (val("amount_cents") == val("words_cents")):
            return ["FIX: match must be yes exactly when the amounts are equal."]
        if val("verdict") == "MATCH" and val("match") != "yes":
            return ["FIX: a MATCH verdict needs match yes."]
    elif task_id == "error-dialog-ocr-json":
        if not val("path").startswith("/"):
            return ["FIX: the dialog path must start with a slash."]
    elif task_id == "floorplan-area-table":
        rooms = [label for label in values if label.startswith("room ")]
        if len(rooms) != whole("rooms"):
            return ["FIX: the rooms count must equal the room rows."]
        total = sum((Decimal(values[label].split()[-1]) for label in rooms), Decimal(0))
        if total != amount("total_sqft"):
            return ["FIX: total_sqft must equal the room areas."]
    elif task_id == "hardware-nameplate-ocr":
        if amount("volts") * amount("amps") != amount("watts_calc"):
            return ["FIX: watts_calc must equal volts times amps."]
    elif task_id == "lab-report-photo-json":
        rows = [values[label] for label in values if label.startswith("analyte ")]
        if len(rows) != whole("analytes"):
            return ["FIX: analytes must equal the analyte rows."]
        tally = {"high": 0, "low": 0, "normal": 0}
        for row in rows:
            tally[row.split()[-1]] += 1
        if any(tally[name] != whole(name) for name in tally):
            return ["FIX: the high, low and normal counts must match the rows."]
    elif task_id == "meeting-clip-decisions":
        rows = [label for label in values if label.startswith("decision ")]
        if len(rows) != whole("decisions"):
            return ["FIX: decisions must equal the decision rows."]
        if (val("due_ok") == "yes") != (val("verdict") == "ON TRACK"):
            return ["FIX: the verdict must follow due_ok."]
    elif task_id == "menu-price-extract":
        rows = [values[label] for label in values if label.startswith("item ")]
        cents = [int(row.split()[-1]) for row in rows]
        if len(rows) != whole("items") or sum(cents) != whole("total_cents"):
            return ["FIX: items and total_cents must follow the item rows."]
        if min(cents) != whole("min_cents") or max(cents) != whole("max_cents"):
            return ["FIX: min_cents and max_cents must follow the item rows."]
    elif task_id == "nutrition-label-macros":
        macro = 4 * whole("protein_g") + 4 * whole("carbs_g") + 9 * whole("fat_g")
        if macro != whole("macro_cal") or macro - whole("calories") != whole("delta_cal"):
            return ["FIX: macro_cal and delta_cal must follow the macro arithmetic."]
    elif task_id == "parking-sign-rules-json":
        if (val("overlap") == "yes") != (val("verdict") == "OVERLAP"):
            return ["FIX: the verdict must follow overlap."]
    elif task_id == "podcast-clip-chapters":
        rows = [values[label] for label in values if label.startswith("chapter ")]
        if len(rows) != whole("chapters"):
            return ["FIX: chapters must equal the chapter rows."]
        last = int(rows[-1].split()[-1].rstrip("s"))
        if last != whole("last_s"):
            return ["FIX: last_s must equal the last chapter time."]
    elif task_id == "printed-table-to-csv":
        if (val("total_ok") == "yes") != (val("verdict") == "TIES"):
            return ["FIX: the verdict must follow total_ok."]
        if val("total_ok") == "yes" and val("calc_price") != val("total_price"):
            return ["FIX: a tied table needs calc_price equal to total_price."]
    elif task_id == "rx-bottle-schedule":
        if Decimal(whole("quantity")) / Decimal(whole("doses_per_day")) != Decimal(whole("days_supply")):
            return ["FIX: days_supply must follow quantity and doses_per_day."]
    elif task_id == "statement-scan-reconcile":
        calc = amount("beginning") + amount("charges") - amount("payments")
        if calc != amount("calc_ending"):
            return ["FIX: calc_ending must follow the statement arithmetic."]
        if (val("reconciled") == "yes") != (amount("delta") == 0):
            return ["FIX: reconciled must be yes exactly when delta is zero."]
    elif task_id == "sticky-notes-to-tasks":
        rows = [label for label in values if label.startswith("task ")]
        if len(rows) != whole("tasks") or whole("notes") - len(rows) != whole("duplicates"):
            return ["FIX: tasks and duplicates must follow the note rows."]
    elif task_id == "timetable-image-ics":
        rows = [label for label in values if label.startswith("slot ")]
        if len(rows) != whole("slots"):
            return ["FIX: slots must equal the slot rows."]
    elif task_id == "ui-bug-screenshot-audit":
        total = whole("truncation") + whole("overlap") + whole("broken") + whole("contrast")
        if total != whole("defects"):
            return ["FIX: defects must equal the four defect counts."]
    elif task_id == "utility-meter-reading":
        if val("rollover") == "no" and amount("reading") - amount("previous") != amount("usage"):
            return ["FIX: usage must be the reading minus the previous value."]
    return []


# ------------------------------------------------------------ layer two


def _expected_pairs(case: dict[str, Any]) -> tuple[list[tuple[str, str]] | None, list[str]]:
    expected = case.get("expected")
    if not isinstance(expected, dict) or set(expected) != TOP_KEYS:
        return None, ["FAIL: The case expected card is missing or malformed."]
    lines = expected.get("lines")
    if not isinstance(lines, list):
        return None, ["FAIL: The case expected card has no lines array."]
    pairs: list[tuple[str, str]] = []
    for entry in lines:
        if not isinstance(entry, str):
            return None, ["FAIL: The case expected card has a non-string row."]
        match = LINE_RE.match(entry)
        if match is None:
            return None, ["FAIL: The case expected card has a malformed row."]
        pairs.append((match.group(1).strip(), match.group(2).strip()))
    return pairs, []


def _strict_pairs(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    fixes: list[str] = []
    if len(got.pairs) != len(exp):
        return [f"FAIL: lines must hold {len(exp)} rows for this task."]
    for index, (label, value) in enumerate(exp):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif got_value != value:
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _grade_boarding(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_page(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_business(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_check(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_dialog(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_rooms(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_plate(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_panel(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_meeting(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_menu(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_facts(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_sign(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_episode(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_table(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_rx(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_stmt(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_notes(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_slots(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_shot(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


def _grade_meter(got: _Card, exp: list[tuple[str, str]]) -> list[str]:
    return _strict_pairs(got, exp)


GRADERS = {
    "boarding-pass-extract": _grade_boarding,
    "book-page-quote-card": _grade_page,
    "business-card-vcard": _grade_business,
    "check-deposit-extract": _grade_check,
    "error-dialog-ocr-json": _grade_dialog,
    "floorplan-area-table": _grade_rooms,
    "hardware-nameplate-ocr": _grade_plate,
    "lab-report-photo-json": _grade_panel,
    "meeting-clip-decisions": _grade_meeting,
    "menu-price-extract": _grade_menu,
    "nutrition-label-macros": _grade_facts,
    "parking-sign-rules-json": _grade_sign,
    "podcast-clip-chapters": _grade_episode,
    "printed-table-to-csv": _grade_table,
    "rx-bottle-schedule": _grade_rx,
    "statement-scan-reconcile": _grade_stmt,
    "sticky-notes-to-tasks": _grade_notes,
    "timetable-image-ics": _grade_slots,
    "ui-bug-screenshot-audit": _grade_shot,
    "utility-meter-reading": _grade_meter,
}


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    card, fixes = _parse_card(output)
    if card is None:
        return fixes
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != card.task_id:
        return ["FAIL: task_id does not match the expected card."]
    exp, fixes = _expected_pairs(case)
    if exp is None:
        return fixes
    return GRADERS[card.task_id](card, exp)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"], help="Alias for the positional phase")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if phase is None:
        parser.error("give runtime or grade, as the positional phase or with --mode")
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: The checker could not read the case or the output file.")
        return 1
    try:
        issues = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: The checker could not evaluate the card.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
