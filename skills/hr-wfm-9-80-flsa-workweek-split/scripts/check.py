#!/usr/bin/env python3
"""Input-grounded checker for the hr-wfm-9-80-flsa-workweek-split P90 family.

The runtime phase reads only the brief, identifies its task from the parameter
and record labels, recomputes every solved row and the proof with its own copy
of the twenty solvers, and rejects any mismatch with static rule-only FIX
lines. The grade phase adds twenty dedicated per-task graders that verify the
domain tie-outs and compare the payload with the case expected card. Pure
standard library, read only, no network.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "hr-wfm-9-80-flsa-workweek-split",
    "hr-wfm-attendance-no-call-noshow",
    "hr-wfm-bilingual-shift-coverage",
    "hr-wfm-break-relief-floater-sim",
    "hr-wfm-campus-resident-duty-80h",
    "hr-wfm-clopening-11h-gap-lint",
    "hr-wfm-compressed-4x10-election",
    "hr-wfm-credential-gated-shifts",
    "hr-wfm-cross-train-skill-matrix",
    "hr-wfm-dot-hos-11h-14h-60h-qa",
    "hr-wfm-evv-caregiver-gps-tie",
    "hr-wfm-faa-part117-duty-limits",
    "hr-wfm-fatigue-night-rotation",
    "hr-wfm-field-crew-perdiem-zones",
    "hr-wfm-holiday-sign-up-lottery",
    "hr-wfm-interval-shrinkage-audit",
    "hr-wfm-kiosk-badge-tailgate-qa",
    "hr-wfm-labor-law-meal-waiver-qa",
    "hr-wfm-multi-site-labor-charge",
    "hr-wfm-nurse-skillmix-12h-grid",
)

CUE_OF = {
    "hr-wfm-9-80-flsa-workweek-split": "Noon Friday split",
    "hr-wfm-attendance-no-call-noshow": "No call no show",
    "hr-wfm-bilingual-shift-coverage": "Bilingual clinic cover",
    "hr-wfm-break-relief-floater-sim": "Break relief floater",
    "hr-wfm-campus-resident-duty-80h": "Resident duty cap",
    "hr-wfm-clopening-11h-gap-lint": "Clopening gap lint",
    "hr-wfm-compressed-4x10-election": "Four ten election",
    "hr-wfm-credential-gated-shifts": "Credential gate shift",
    "hr-wfm-cross-train-skill-matrix": "Skill matrix backup",
    "hr-wfm-dot-hos-11h-14h-60h-qa": "Driver hours audit",
    "hr-wfm-evv-caregiver-gps-tie": "EVV unit tie",
    "hr-wfm-faa-part117-duty-limits": "Crew duty limit",
    "hr-wfm-fatigue-night-rotation": "Forward night rotation",
    "hr-wfm-field-crew-perdiem-zones": "Crew per diem",
    "hr-wfm-holiday-sign-up-lottery": "Holiday lottery fair",
    "hr-wfm-interval-shrinkage-audit": "Shrinkage interval audit",
    "hr-wfm-kiosk-badge-tailgate-qa": "Badge tailgate check",
    "hr-wfm-labor-law-meal-waiver-qa": "Meal waiver bounds",
    "hr-wfm-multi-site-labor-charge": "Cross store charge",
    "hr-wfm-nurse-skillmix-12h-grid": "Nurse skill mix",
}
CUES = {cue: task for task, cue in CUE_OF.items()}

SIGNATURES = {
    "hr-wfm-9-80-flsa-workweek-split": ("split", "punches"),
    "hr-wfm-attendance-no-call-noshow": ("grace", "swipes"),
    "hr-wfm-bilingual-shift-coverage": ("clinic", "coverage"),
    "hr-wfm-break-relief-floater-sim": ("line", "breaks"),
    "hr-wfm-campus-resident-duty-80h": ("residency", "duty"),
    "hr-wfm-clopening-11h-gap-lint": ("turn", "shifts"),
    "hr-wfm-compressed-4x10-election": ("plan", "crew"),
    "hr-wfm-credential-gated-shifts": ("gate", "licenses"),
    "hr-wfm-cross-train-skill-matrix": ("station", "matrix"),
    "hr-wfm-dot-hos-11h-14h-60h-qa": ("cycle", "logs"),
    "hr-wfm-evv-caregiver-gps-tie": ("auth", "visits"),
    "hr-wfm-faa-part117-duty-limits": ("roster", "legs"),
    "hr-wfm-fatigue-night-rotation": ("rotation", "pattern"),
    "hr-wfm-field-crew-perdiem-zones": ("zone", "jobs"),
    "hr-wfm-holiday-sign-up-lottery": ("signup", "ballots"),
    "hr-wfm-interval-shrinkage-audit": ("interval", "buckets"),
    "hr-wfm-kiosk-badge-tailgate-qa": ("access", "events"),
    "hr-wfm-labor-law-meal-waiver-qa": ("waiver", "meals"),
    "hr-wfm-multi-site-labor-charge": ("charge", "cards"),
    "hr-wfm-nurse-skillmix-12h-grid": ("unit", "blocks"),
}
SIG_BY_KEY = {}
for _task, (_param, _data) in SIGNATURES.items():
    SIG_BY_KEY[(_param, _data)] = _task
    SIG_BY_KEY[(_data, _param)] = _task

PARAM_NAMES = {
    "hr-wfm-9-80-flsa-workweek-split": ("cap", "split", "rate"),
    "hr-wfm-attendance-no-call-noshow": ("grace", "early"),
    "hr-wfm-bilingual-shift-coverage": ("open", "close", "cap"),
    "hr-wfm-break-relief-floater-sim": ("shift", "floaters", "minbrk"),
    "hr-wfm-campus-resident-duty-80h": ("cap", "call", "rest"),
    "hr-wfm-clopening-11h-gap-lint": ("gap", "close", "open"),
    "hr-wfm-compressed-4x10-election": ("need", "ballot", "cap"),
    "hr-wfm-credential-gated-shifts": ("lead", "cap"),
    "hr-wfm-cross-train-skill-matrix": ("need", "backup"),
    "hr-wfm-dot-hos-11h-14h-60h-qa": ("drive", "duty", "brk", "cycle"),
    "hr-wfm-evv-caregiver-gps-tie": ("unit", "late", "fence"),
    "hr-wfm-faa-part117-duty-limits": ("rest", "aug"),
    "hr-wfm-fatigue-night-rotation": ("maxn", "recov"),
    "hr-wfm-field-crew-perdiem-zones": ("cut", "per", "rig"),
    "hr-wfm-holiday-sign-up-lottery": ("need", "hols"),
    "hr-wfm-interval-shrinkage-audit": ("sched", "maxpct"),
    "hr-wfm-kiosk-badge-tailgate-qa": ("window", "allowance"),
    "hr-wfm-labor-law-meal-waiver-qa": ("first", "second"),
    "hr-wfm-multi-site-labor-charge": ("rate", "ot", "burden"),
    "hr-wfm-nurse-skillmix-12h-grid": ("ratio", "cap"),
}

BULLETS = ("- ", "* ", "+ ")
KNOWN_LABELS = set()
for _pair in SIGNATURES.values():
    KNOWN_LABELS.add(_pair[0])
    KNOWN_LABELS.add(_pair[1])
KNOWN_LABELS.update(("task", "task_id", "entity", "date", "title", "brief", "heading"))

ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
DEC_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
INT_RE = re.compile(r"^-?\d+$")
LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _./-]{0,40}?)\s*[:=]\s*(.*)$")
TASK_RE = re.compile(r"^Task\s*[:=]\s*(.+)$", re.I)
ENTITY_HEAD_RE = re.compile(r"^Entity\s*[:=]\s*(.+?)\s*\|\s*(?:Release\s+)?Date\s*[:=]\s*(\d{4}-\d{2}-\d{2})$", re.I)
PLAIN_HEAD_RE = re.compile(r"^([^:|=]+?)\s*\|\s*(?:Release\s+)?Date\s*[:=]\s*(\d{4}-\d{2}-\d{2})$", re.I)
BARE_HEAD_RE = re.compile(r"^([^:|=]+?)\s*\|\s*(\d{4}-\d{2}-\d{2})$")
ENTITY_ONE_RE = re.compile(r"^Entity\s*[:=]\s*(.+)$", re.I)
DATE_ONE_RE = re.compile(r"^Date\s*[:=]\s*(\d{4}-\d{2}-\d{2})$", re.I)

HOLIDAYS = ("TG", "XM", "NY")
HOLIDAY_ORDER = {code: index for index, code in enumerate(HOLIDAYS)}
FDP_BANDS = (0, 4, 5, 6, 7, 13, 17, 22)
FDP_TABLE = {
    0: (9, 10, 11, 12, 13, 14),
    4: (10, 11, 12, 13, 14, 15),
    5: (11, 12, 13, 14, 15, 16),
    6: (12, 13, 14, 15, 16, 17),
    7: (13, 14, 15, 16, 17, 18),
    13: (12, 13, 14, 15, 16, 17),
    17: (11, 12, 13, 14, 15, 16),
    22: (10, 11, 12, 13, 14, 15),
}


class BriefError(Exception):
    """A brief the renderer will not solve."""


class Brief:
    __slots__ = ("task_id", "entity", "iso", "params", "records", "param_label", "data_label", "param_body", "data_body")

    def __init__(self, task_id, entity, iso, params, records, param_label, data_label, param_body, data_body):
        self.task_id = task_id
        self.entity = entity
        self.iso = iso
        self.params = params
        self.records = records
        self.param_label = param_label
        self.data_label = data_label
        self.param_body = param_body
        self.data_body = data_body


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _clean(raw):
    line = str(raw).strip()
    changed = True
    while changed:
        changed = False
        for bullet in BULLETS:
            if line.startswith(bullet):
                line = line[len(bullet):].strip()
                changed = True
    return line


def _split_label(line):
    cut = -1
    for marker in (":", "="):
        found = line.find(marker)
        if found >= 0 and (cut < 0 or found < cut):
            cut = found
    if cut < 0:
        return "", ""
    return line[:cut].strip(), line[cut + 1:].strip()


def _norm_words(text):
    return " ".join(str(text).replace("\u2014", " ").replace("\u2013", " ").split()).casefold()


def _dec(text, field):
    body = str(text).strip()
    if not DEC_RE.fullmatch(body):
        raise BriefError(field + " must be a number")
    try:
        value = Decimal(body)
    except InvalidOperation as exc:
        raise BriefError(field + " must be a number") from exc
    if not value.is_finite():
        raise BriefError(field + " must be a finite number")
    return value


def _pi(text, field):
    body = str(text).strip()
    if not INT_RE.fullmatch(body):
        raise BriefError(field + " must be a whole number")
    return int(body)


def _date_iso(text, field):
    body = str(text).strip()
    if not ISO_RE.fullmatch(body):
        raise BriefError(field + " must be an ISO date")
    try:
        return datetime.date(int(body[0:4]), int(body[5:7]), int(body[8:10])).isoformat()
    except ValueError as exc:
        raise BriefError(field + " must be a real calendar date") from exc


def _minutes(text, field):
    match = TIME_RE.fullmatch(str(text).strip())
    if match is None:
        raise BriefError(field + " must read HH:MM")
    return int(match.group(1)) * 60 + int(match.group(2))


def _money(value):
    return format(Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _hours(value):
    return format(Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _pct(value):
    return format(Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _yes(flag):
    return "yes" if flag else "no"


def _verdict(ok):
    return "PASS" if ok else "FAIL"


def _flag(text, field):
    body = str(text).strip().lower()
    if body in ("yes", "y", "1", "true"):
        return True
    if body in ("no", "n", "0", "false", "na"):
        return False
    raise BriefError(field + " must read yes or no")


def _params(brief, names):
    if tuple(sorted(brief.params)) != tuple(sorted(names)):
        raise BriefError("use exactly the parameter names this task declares")


def _param(brief, name):
    if name not in brief.params:
        raise BriefError("parameter " + name + " is missing")
    return brief.params[name]


def _pdec(brief, name):
    return _dec(_param(brief, name), name)


def _pint(brief, name):
    return _pi(_param(brief, name), name)


def _records(brief, count, shape):
    if len(brief.records) < 1:
        raise BriefError("the record line needs at least one record")
    for record in brief.records:
        if len(record["fields"]) != count:
            raise BriefError("record " + record["id"] + " must print " + str(count) + " pipe fields for " + shape)
    return brief.records


def _record_ids(brief):
    return [record["id"] for record in brief.records]


def _is_continuation(line, previous):
    if previous is None:
        return False
    if re.match(r"^(?:task|task_id|entity|date)\b\s*[:=]", line, re.I):
        return False
    if ENTITY_HEAD_RE.match(line) or PLAIN_HEAD_RE.match(line) or BARE_HEAD_RE.match(line) or DATE_ONE_RE.match(line):
        return False
    label = _slug(_split_label(line)[0]) if _split_label(line)[0] else ""
    if label in KNOWN_LABELS:
        return False
    if previous.endswith(";") or previous.endswith(","):
        return True
    if "|" in line and ":" not in line.split("|", 1)[0] and "=" not in line.split("|", 1)[0]:
        return True
    return False


def _logical_lines(raw_lines):
    logical = []
    for raw in raw_lines:
        if not isinstance(raw, str):
            raise BriefError("every lines entry must be text")
        text = raw.replace("\r\n", "\n").replace("\r", "\n")
        for piece in text.split("\n"):
            line = _clean(piece)
            if not line:
                continue
            if _is_continuation(line, logical[-1] if logical else None):
                logical[-1] = logical[-1] + " " + line
            else:
                logical.append(line)
    if not logical:
        raise BriefError("the reply is empty")
    return logical


def _extract_card(text):
    body = text.strip()
    try:
        return json.loads(body)
    except ValueError:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        start, end = body.find(opener), body.rfind(closer)
        if start >= 0 and end > start:
            try:
                return json.loads(body[start:end + 1])
            except ValueError:
                continue
    return None


def _parse_sections(logical):
    entity = None
    iso = None
    hint = None
    sections = []
    for line in logical:
        if "<" in line or ">" in line:
            raise BriefError("copy real data lines, never angle-bracket placeholders")
        match = TASK_RE.match(line)
        if match is not None:
            hint = match.group(1).strip()
            continue
        match = ENTITY_HEAD_RE.match(line)
        if match is not None:
            if entity is not None:
                raise BriefError("the brief carries more than one Entity header")
            entity = match.group(1).strip()
            iso = _date_iso(match.group(2), "date")
            continue
        match = PLAIN_HEAD_RE.match(line)
        if match is not None:
            if entity is not None:
                raise BriefError("the brief carries more than one Entity header")
            entity = match.group(1).strip()
            iso = _date_iso(match.group(2), "date")
            continue
        match = BARE_HEAD_RE.match(line)
        if match is not None:
            if entity is not None:
                raise BriefError("the brief carries more than one Entity header")
            entity = match.group(1).strip()
            iso = _date_iso(match.group(2), "date")
            continue
        match = ENTITY_ONE_RE.match(line)
        if match is not None:
            entity = match.group(1).strip()
            continue
        match = DATE_ONE_RE.match(line)
        if match is not None:
            iso = _date_iso(match.group(1), "date")
            continue
        label, body = _split_label(line)
        if not label or not body:
            if _norm_words(line) in {_norm_words(cue) for cue in CUES} or line in TASK_IDS:
                hint = line.strip()
            continue
        slug = _slug(label)
        if slug in ("task", "task_id", "title", "brief", "heading"):
            continue
        sections.append((label, body))
    if entity is None or iso is None:
        raise BriefError("the brief must carry Entity and Date")
    if len(sections) != 2:
        raise BriefError("the reply must carry one parameter line and one record line")
    return entity, iso, hint, sections


def _resolve_task(hint, sections):
    keyed = SIG_BY_KEY.get((_slug(sections[0][0]), _slug(sections[1][0])))
    if keyed is None:
        raise BriefError("the two data labels do not name any supported task")
    explicit = None
    cue_task = None
    if hint:
        if hint in TASK_IDS:
            explicit = hint
        else:
            matched = CUES.get(hint) or CUES.get(_norm_words(hint)) or CUES.get(_norm_words(hint).title())
            if matched is None:
                for cue, task in CUES.items():
                    if _norm_words(cue) == _norm_words(hint):
                        matched = task
                        break
            if matched is None:
                raise BriefError("the Task line must copy a cue or task_id from the table")
            cue_task = matched
    for other in (keyed, cue_task):
        if explicit is not None and other is not None and other != explicit:
            raise BriefError("set task_id to " + other)
    if keyed != cue_task and keyed and cue_task:
        raise BriefError("set task_id to " + keyed)
    return keyed


def _parse_params(body):
    params = {}
    for part in body.split(";"):
        item = part.strip()
        if not item:
            continue
        label, value = _split_label(item)
        if not label or not value:
            raise BriefError("parameter pairs must read key=value")
        key = _slug(label)
        if key in params:
            raise BriefError("the parameter line repeats " + key)
        params[key] = value.strip()
    if not params:
        raise BriefError("the parameter line is empty")
    return params


def _parse_records(body):
    records = []
    for part in body.split(";"):
        item = part.strip()
        if not item:
            continue
        fields = [cell.strip() for cell in item.split("|")]
        if len(fields) < 2 or not fields[0]:
            raise BriefError("record rows must start with an id and pipe fields")
        records.append({"id": fields[0], "fields": fields[1:]})
    if not records:
        raise BriefError("the record line is empty")
    return records


def parse_reply(raw):
    text = str(raw) if raw is not None else ""
    if not text.strip():
        raise BriefError("the reply is empty")
    card = _extract_card(text)
    hint = None
    if isinstance(card, dict):
        if "lines" not in card:
            raise BriefError("the reply must hold task_id and lines")
        raw_lines = card.get("lines")
        if not isinstance(raw_lines, list):
            raise BriefError("lines must be an array of text rows")
        if isinstance(card.get("task_id"), str):
            hint = card["task_id"].strip()
    elif isinstance(card, list):
        raw_lines = card
    else:
        raw_lines = text.splitlines()
    logical = _logical_lines(raw_lines)
    entity, iso, line_hint, sections = _parse_sections(logical)
    task_hint = hint if hint else line_hint
    task_id = _resolve_task(task_hint, sections)
    params = _parse_params(sections[0][1])
    records = _parse_records(sections[1][1])
    return Brief(task_id, entity, iso, params, records, sections[0][0], sections[1][0], sections[0][1], sections[1][1])


def _fdp_limit(report_hour, segments, aug):
    band = FDP_BANDS[0]
    for start in FDP_BANDS:
        if report_hour >= start:
            band = start
    column = min(max(segments, 1), 7) - 1
    return Decimal(FDP_TABLE[band][column] + aug)


def _solve_split(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    cap = _pdec(brief, "cap")
    split = _pdec(brief, "split")
    rate = _pdec(brief, "rate")
    if cap <= 0 or split <= 0 or rate <= 0:
        raise BriefError("Split values must be positive")
    records = _records(brief, 3, "week core fri")
    weeks = {}
    for record in records:
        week = record["fields"][0].upper()
        if week not in ("W1", "W2"):
            raise BriefError("record " + record["id"] + " must name week W1 or W2")
        if week in weeks:
            raise BriefError("the card repeats week " + week)
        core = _dec(record["fields"][1], "core hours")
        friday = _dec(record["fields"][2], "Friday hours")
        if core < 0 or friday < 0:
            raise BriefError("hours must not be negative")
        weeks[week] = (core, friday)
    if "W1" not in weeks or "W2" not in weeks:
        raise BriefError("the card needs one W1 row and one W2 row")
    core1, friday1 = weeks["W1"]
    core2, friday2 = weeks["W2"]
    if split > friday1:
        raise BriefError("split must not exceed the week one Friday hours")
    week_a = core1 + split
    week_b = (friday1 - split) + core2 + friday2
    total = week_a + week_b
    overtime = max(Decimal(0), week_a - cap) + max(Decimal(0), week_b - cap)
    straight = total - overtime
    rows = [
        ("week_a_h", _hours(week_a)),
        ("week_b_h", _hours(week_b)),
        ("total_h", _hours(total)),
        ("ot_h", _hours(overtime)),
        ("straight_ct", _money(straight * rate)),
        ("ot_ct", _money(overtime * rate * Decimal("1.5"))),
        ("split_even", _yes(split * 2 == friday1)),
        ("verdict", _verdict(week_a == cap and week_b == cap)),
    ]
    return rows, _record_ids(brief)


def _solve_attendance(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    grace = _pint(brief, "grace")
    early_grace = _pint(brief, "early")
    if grace < 0 or early_grace < 0:
        raise BriefError("grace minutes must not be negative")
    records = _records(brief, 3, "late early flag")
    counts = {"On-Time": 0, "Grace-Period": 0, "Tardy": 0, "Early-Out": 0, "Excused-LOA": 0, "No-Call-No-Show": 0}
    for record in records:
        late_text = record["fields"][0]
        early = _pi(record["fields"][1], "early-out minutes")
        flag = record["fields"][2].strip().lower()
        if early < 0:
            raise BriefError("early-out minutes must not be negative")
        if flag not in ("ok", "loa"):
            raise BriefError("record " + record["id"] + " must flag ok or loa")
        if flag == "loa":
            counts["Excused-LOA"] += 1
            continue
        if late_text.strip().lower() == "na":
            counts["No-Call-No-Show"] += 1
            continue
        late = _pi(late_text, "late minutes")
        if late < 0:
            raise BriefError("late minutes must not be negative")
        if late > grace:
            counts["Tardy"] += 1
        elif early > early_grace:
            counts["Early-Out"] += 1
        elif late > 0 or early > 0:
            counts["Grace-Period"] += 1
        else:
            counts["On-Time"] += 1
    total = sum(counts.values())
    rows = [
        ("on_time", str(counts["On-Time"])),
        ("grace_ct", str(counts["Grace-Period"])),
        ("tardy_ct", str(counts["Tardy"])),
        ("early_ct", str(counts["Early-Out"])),
        ("loa_ct", str(counts["Excused-LOA"])),
        ("ncns_ct", str(counts["No-Call-No-Show"])),
        ("rows", str(len(records))),
        ("classify_ok", _yes(total == len(records))),
        ("verdict", _verdict(counts["No-Call-No-Show"] == 0 and counts["Tardy"] == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_bilingual(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    open_min = _minutes(_param(brief, "open"), "open")
    close_min = _minutes(_param(brief, "close"), "close")
    cap = _pdec(brief, "cap")
    if close_min <= open_min or (close_min - open_min) % 30 != 0:
        raise BriefError("Clinic must hold whole 30 minute slots")
    if cap <= 0:
        raise BriefError("cap must be positive")
    records = _records(brief, 4, "name start end tag")
    staff = []
    for record in records:
        name = record["fields"][0].strip()
        start = _minutes(record["fields"][1], "start")
        end = _minutes(record["fields"][2], "end")
        tag = record["fields"][3].strip().lower()
        if not name or start >= end:
            raise BriefError("record " + record["id"] + " must end after it starts")
        if tag not in ("es", "asl", "both", "none"):
            raise BriefError("record " + record["id"] + " must tag es, asl, both or none")
        staff.append((record["id"], name, start, end, tag))
    slots = (close_min - open_min) // 30
    covered = 0
    es_slots = 0
    asl_slots = 0
    for index in range(slots):
        slot_start = open_min + index * 30
        slot_end = slot_start + 30
        has_any = False
        has_es = False
        has_asl = False
        for _, _, start, end, tag in staff:
            if start <= slot_start and end >= slot_end:
                if tag in ("es", "both"):
                    has_es = True
                if tag in ("asl", "both"):
                    has_asl = True
                if tag in ("es", "asl", "both"):
                    has_any = True
        covered += 1 if has_any else 0
        es_slots += 1 if has_es else 0
        asl_slots += 1 if has_asl else 0
    hours_by_name = {}
    spans_by_name = {}
    for _, name, start, end, _tag in staff:
        hours_by_name[name] = hours_by_name.get(name, Decimal(0)) + Decimal(end - start) / Decimal(60)
        spans_by_name.setdefault(name, []).append((start, end))
    double_booked = 0
    for spans in spans_by_name.values():
        ordered = sorted(spans)
        for index in range(1, len(ordered)):
            if ordered[index][0] < ordered[index - 1][1]:
                double_booked += 1
    over_cap = sum(1 for hours in hours_by_name.values() if hours > cap)
    rows = [
        ("slots", str(slots)),
        ("covered", str(covered)),
        ("gaps", str(slots - covered)),
        ("es_slots", str(es_slots)),
        ("asl_slots", str(asl_slots)),
        ("double_booked", str(double_booked)),
        ("over_cap", str(over_cap)),
        ("verdict", _verdict(slots - covered == 0 and double_booked == 0 and over_cap == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_break_relief(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    shift = _pint(brief, "shift")
    floaters = _pint(brief, "floaters")
    min_break = _pint(brief, "minbrk")
    if shift <= 0 or floaters <= 0 or min_break < 0:
        raise BriefError("Line values must be positive")
    records = _records(brief, 3, "station start end")
    windows = []
    for record in records:
        start = _pi(record["fields"][1], "start")
        end = _pi(record["fields"][2], "end")
        if start < 0 or end <= start or end > shift:
            raise BriefError("record " + record["id"] + " must stay inside the shift")
        windows.append((start, end))
    need = sum(end - start for start, end in windows)
    short = sum(1 for start, end in windows if end - start < min_break)
    events = []
    for start, end in windows:
        events.append((start, 1))
        events.append((end, -1))
    events.sort(key=lambda item: (item[0], item[1]))
    active = 0
    peak = 0
    for _, delta in events:
        active += delta
        peak = max(peak, active)
    capacity = floaters * shift
    rows = [
        ("windows", str(len(windows))),
        ("need_min", str(need)),
        ("peak", str(peak)),
        ("floaters", str(floaters)),
        ("slack_min", str(capacity - need)),
        ("short_breaks", str(short)),
        ("disjoint_ok", _yes(peak <= floaters)),
        ("verdict", _verdict(peak <= floaters and short == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_acgme(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    cap = _pdec(brief, "cap")
    call_cap = _pdec(brief, "call")
    rest_floor = _pdec(brief, "rest")
    if cap <= 0 or call_cap <= 0 or rest_floor < 0:
        raise BriefError("Residency caps must be positive")
    records = _records(brief, 5, "name hours call rest off")
    max_hours = Decimal(0)
    max_call = Decimal(0)
    min_rest = None
    min_off = None
    cap_fails = call_fails = rest_fails = off_fails = 0
    for record in records:
        hours = _dec(record["fields"][1], "hours")
        call = _dec(record["fields"][2], "call hours")
        rest = _dec(record["fields"][3], "rest hours")
        off = _pi(record["fields"][4], "days off")
        if hours < 0 or call < 0 or rest < 0 or off < 0:
            raise BriefError("record " + record["id"] + " values must not be negative")
        max_hours = max(max_hours, hours)
        max_call = max(max_call, call)
        min_rest = rest if min_rest is None else min(min_rest, rest)
        min_off = off if min_off is None else min(min_off, off)
        cap_fails += 1 if hours > cap else 0
        call_fails += 1 if call > call_cap else 0
        rest_fails += 1 if rest < rest_floor else 0
        off_fails += 1 if off < 1 else 0
    rows = [
        ("residents", str(len(records))),
        ("week_h", _hours(max_hours)),
        ("max_call_h", _hours(max_call)),
        ("min_rest_h", _hours(min_rest if min_rest is not None else Decimal(0))),
        ("days_off", str(min_off if min_off is not None else 0)),
        ("cap_fails", str(cap_fails)),
        ("call_fails", str(call_fails)),
        ("rest_fails", str(rest_fails)),
        ("off_fails", str(off_fails)),
        ("verdict", _verdict(cap_fails == 0 and call_fails == 0 and rest_fails == 0 and off_fails == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_clopening(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    gap = _pdec(brief, "gap")
    close_min = _minutes(_param(brief, "close"), "close")
    open_min = _minutes(_param(brief, "open"), "open")
    if gap <= 0:
        raise BriefError("gap must be positive")
    records = _records(brief, 4, "worker day start end")
    shifts = []
    for record in records:
        worker = record["fields"][0].strip()
        day = _pi(record["fields"][1], "day")
        start = _minutes(record["fields"][2], "start")
        end = _minutes(record["fields"][3], "end")
        if not worker or day < 1 or day > 7 or start >= end:
            raise BriefError("record " + record["id"] + " needs a worker, a day 1 to 7 and an end after start")
        shifts.append({"worker": worker, "day": day, "start": start, "end": end,
                       "abs_start": (day - 1) * 1440 + start, "abs_end": (day - 1) * 1440 + end})
    by_worker = {}
    for shift in shifts:
        by_worker.setdefault(shift["worker"], []).append(shift)
    workers = sorted(by_worker)
    clopen = 0
    violations = 0
    swaps = 0
    min_gap = None
    for worker in workers:
        ordered = sorted(by_worker[worker], key=lambda item: item["abs_start"])
        for index in range(1, len(ordered)):
            prev, nxt = ordered[index - 1], ordered[index]
            if prev["end"] < close_min or nxt["start"] > open_min:
                continue
            clopen += 1
            gap_h = Decimal(nxt["abs_start"] - prev["abs_end"]) / Decimal(60)
            min_gap = gap_h if min_gap is None else min(min_gap, gap_h)
            if gap_h < gap:
                violations += 1
                for other in workers:
                    if other == worker:
                        continue
                    coverage = [item for item in by_worker[other] if item["day"] == nxt["day"] - 1]
                    if all(item["end"] < close_min for item in coverage):
                        swaps += 1
                        break
    rows = [
        ("workers", str(len(workers))),
        ("shifts", str(len(shifts))),
        ("clopen", str(clopen)),
        ("violations", str(violations)),
        ("min_gap_h", _hours(min_gap if min_gap is not None else Decimal(24))),
        ("swaps", str(swaps)),
        ("verdict", _verdict(violations == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_aws_election(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    need = _pint(brief, "need")
    ballot = _pint(brief, "ballot")
    cap = _pdec(brief, "cap")
    if not 0 <= need <= 100 or not 0 <= ballot <= 100 or cap <= 0:
        raise BriefError("Plan values must be percentages and a positive cap")
    records = _records(brief, 4, "name days hours elected")
    daily_total = Decimal(0)
    weekly_total = Decimal(0)
    overtime_total = Decimal(0)
    elected = 0
    invalid = 0
    for record in records:
        days = _pi(record["fields"][1], "days")
        hours = _dec(record["fields"][2], "hours")
        is_elected = _flag(record["fields"][3], "elected")
        if days < 1 or hours <= 0:
            raise BriefError("record " + record["id"] + " needs positive days and hours")
        weekly = Decimal(days) * hours
        daily_ot = max(Decimal(0), hours - cap) * days
        weekly_ot = max(Decimal(0), weekly - daily_ot - Decimal(40))
        overtime_total += daily_ot + weekly_ot
        daily_total += daily_ot
        weekly_total += weekly_ot
        elected += 1 if is_elected else 0
        if (hours > cap or weekly > Decimal(40)) and not is_elected:
            invalid += 1
    rows = [
        ("crew", str(len(records))),
        ("elected", str(elected)),
        ("ballot_pct", str(ballot)),
        ("need_pct", str(need)),
        ("daily_ot_h", _hours(daily_total)),
        ("weekly_ot_h", _hours(weekly_total)),
        ("ot_h", _hours(overtime_total)),
        ("invalid", str(invalid)),
        ("verdict", _verdict(ballot >= need and invalid == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_credential(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    lead = _pdec(brief, "lead")
    cap = _pdec(brief, "cap")
    if lead < 0 or cap <= 0:
        raise BriefError("Gate values must be positive")
    records = _records(brief, 4, "name cert hours slack")
    expired = missing = over_cap = 0
    min_slack = None
    workers = []
    for record in records:
        name = record["fields"][0].strip()
        cert = record["fields"][1].strip().lower()
        hours = _dec(record["fields"][2], "hours")
        slack = _dec(record["fields"][3], "slack hours")
        if not name or hours <= 0:
            raise BriefError("record " + record["id"] + " needs a worker and positive hours")
        workers.append(name)
        if cert == "none":
            missing += 1
        if slack < lead:
            expired += 1
        if hours > cap:
            over_cap += 1
        min_slack = slack if min_slack is None else min(min_slack, slack)
    rows = [
        ("shifts", str(len(records))),
        ("workers", str(len(set(workers)))),
        ("expired", str(expired)),
        ("missing", str(missing)),
        ("over_cap", str(over_cap)),
        ("min_slack_h", _hours(min_slack if min_slack is not None else Decimal(0))),
        ("verdict", _verdict(expired == 0 and missing == 0 and over_cap == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_skill_matrix(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    need = _pint(brief, "need")
    backup = _pint(brief, "backup")
    if need < 1 or backup < 0:
        raise BriefError("Station values must be positive")
    records = _records(brief, 3, "station worker cert")
    stations = {}
    workers = set()
    for record in records:
        station = record["fields"][0].strip()
        worker = record["fields"][1].strip()
        cert = _flag(record["fields"][2], "cert")
        if not station or not worker:
            raise BriefError("record " + record["id"] + " needs a station and a worker")
        workers.add(worker)
        stations.setdefault(station, 0)
        if cert:
            stations[station] += 1
    below = sum(1 for count in stations.values() if count < need)
    critical = sum(1 for count in stations.values() if max(0, count - 1) <= backup)
    rows = [
        ("stations", str(len(stations))),
        ("workers", str(len(workers))),
        ("below_need", str(below)),
        ("critical", str(critical)),
        ("smallest", str(min(stations.values()))),
        ("verdict", _verdict(below == 0 and critical == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_hos(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    drive_cap = _pdec(brief, "drive")
    duty_cap = _pdec(brief, "duty")
    break_floor = _pint(brief, "brk")
    cycle_cap = _pdec(brief, "cycle")
    if drive_cap <= 0 or duty_cap <= 0 or break_floor < 0 or cycle_cap <= 0:
        raise BriefError("Cycle values must be positive")
    records = _records(brief, 5, "driver drive duty break cycle")
    drive_over = duty_over = short_breaks = cycle_over = 0
    max_drive = Decimal(0)
    max_duty = Decimal(0)
    drivers = set()
    for record in records:
        driver = record["fields"][0].strip()
        drive = _dec(record["fields"][1], "drive hours")
        duty = _dec(record["fields"][2], "duty hours")
        brk = _pi(record["fields"][3], "break minutes")
        cycle = _dec(record["fields"][4], "cycle hours")
        if not driver or drive < 0 or duty < 0 or brk < 0 or cycle < 0:
            raise BriefError("record " + record["id"] + " values must not be negative")
        drivers.add(driver)
        max_drive = max(max_drive, drive)
        max_duty = max(max_duty, duty)
        drive_over += 1 if drive > drive_cap else 0
        duty_over += 1 if duty > duty_cap else 0
        short_breaks += 1 if drive > Decimal(8) and brk < break_floor else 0
        cycle_over += 1 if cycle > cycle_cap else 0
    violations = drive_over + duty_over + short_breaks + cycle_over
    rows = [
        ("logs", str(len(records))),
        ("drivers", str(len(drivers))),
        ("max_drive_h", _hours(max_drive)),
        ("max_duty_h", _hours(max_duty)),
        ("short_breaks", str(short_breaks)),
        ("drive_over", str(drive_over)),
        ("duty_over", str(duty_over)),
        ("cycle_over", str(cycle_over)),
        ("violations", str(violations)),
        ("verdict", _verdict(violations == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_evv(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    unit = _pint(brief, "unit")
    late_cap = _pint(brief, "late")
    fence = _pdec(brief, "fence")
    if unit <= 0 or late_cap < 0 or fence < 0:
        raise BriefError("Auth values must be positive")
    records = _records(brief, 6, "name sched in out auth miles")
    late_starts = fence_fails = 0
    auth_units = billed_units = 0
    for record in records:
        sched = _minutes(record["fields"][1], "scheduled start")
        start = _minutes(record["fields"][2], "clock in")
        end = _minutes(record["fields"][3], "clock out")
        auth = _pi(record["fields"][4], "authorized minutes")
        miles = _dec(record["fields"][5], "fence miles")
        if start >= end or auth <= 0 or miles < 0:
            raise BriefError("record " + record["id"] + " must end after it starts with positive auth")
        delivered = end - start
        late_starts += 1 if start - sched > late_cap else 0
        fence_fails += 1 if miles > fence else 0
        authorized = auth // unit
        billed = min(delivered, auth) // unit
        auth_units += authorized
        billed_units += billed
    unbilled = auth_units - billed_units
    rows = [
        ("visits", str(len(records))),
        ("late_starts", str(late_starts)),
        ("fence_fails", str(fence_fails)),
        ("auth_units", str(auth_units)),
        ("billed_units", str(billed_units)),
        ("unbilled", str(max(0, unbilled))),
        ("verdict", _verdict(late_starts == 0 and fence_fails == 0 and unbilled <= 0)),
    ]
    return rows, _record_ids(brief)


def _solve_part117(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    rest_floor = _pdec(brief, "rest")
    aug = _pint(brief, "aug")
    if rest_floor < 0 or aug < 0:
        raise BriefError("Roster values must not be negative")
    records = _records(brief, 5, "name report segments fdp rest")
    over_fdp = rest_fails = 0
    max_over = Decimal(0)
    for record in records:
        report = _minutes(record["fields"][1], "report time")
        segments = _pi(record["fields"][2], "segments")
        fdp = _dec(record["fields"][3], "FDP hours")
        rest = _dec(record["fields"][4], "rest hours")
        if segments < 1 or fdp < 0 or rest < 0:
            raise BriefError("record " + record["id"] + " values must be positive")
        limit = _fdp_limit(report // 60, segments, aug)
        if fdp > limit:
            over_fdp += 1
            max_over = max(max_over, fdp - limit)
        rest_fails += 1 if rest < rest_floor else 0
    rows = [
        ("crews", str(len(records))),
        ("over_fdp", str(over_fdp)),
        ("rest_fails", str(rest_fails)),
        ("max_over_h", _hours(max_over)),
        ("aug_h", str(aug)),
        ("verdict", _verdict(over_fdp == 0 and rest_fails == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_rotation(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    max_nights = _pint(brief, "maxn")
    recovery = _pint(brief, "recov")
    if max_nights < 1 or recovery < 0:
        raise BriefError("Rotation values must be positive")
    records = _records(brief, 3, "name day code")
    ranks = {"D": 0, "S": 1, "N": 2}
    by_worker = {}
    for record in records:
        name = record["fields"][0].strip()
        day = _pi(record["fields"][1], "day")
        code = record["fields"][2].strip().upper()
        if not name or day < 1 or code not in ranks:
            raise BriefError("record " + record["id"] + " needs a worker, a day and D, S or N")
        by_worker.setdefault(name, []).append((day, code))
    workers = sorted(by_worker)
    backward = long_nights = short_recovery = 0
    days_needed = recovery // 24
    for worker in workers:
        ordered = sorted(by_worker[worker])
        for index in range(1, len(ordered)):
            if (ranks[ordered[index][1]] - ranks[ordered[index - 1][1]]) % 3 == 2:
                backward += 1
        index = 0
        while index < len(ordered):
            if ordered[index][1] != "N":
                index += 1
                continue
            end = index
            while end + 1 < len(ordered) and ordered[end + 1][1] == "N" and ordered[end + 1][0] == ordered[end][0] + 1:
                end += 1
            run = end - index + 1
            if run > max_nights:
                long_nights += 1
            if run >= 3 and end + 1 < len(ordered):
                if ordered[end + 1][0] - ordered[end][0] <= days_needed:
                    short_recovery += 1
            index = end + 1
    rows = [
        ("workers", str(len(workers))),
        ("shifts", str(len(records))),
        ("backward", str(backward)),
        ("long_nights", str(long_nights)),
        ("short_recov", str(short_recovery)),
        ("verdict", _verdict(backward == 0 and long_nights == 0 and short_recovery == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_perdiem(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    cut = _pdec(brief, "cut")
    per_diem = _pdec(brief, "per")
    rig_rate = _pdec(brief, "rig")
    if cut <= 0 or per_diem < 0 or rig_rate < 0:
        raise BriefError("Zone values must be positive")
    records = _records(brief, 4, "site miles nights rig")
    local = overnight = missed = 0
    per_total = Decimal(0)
    rig_total = Decimal(0)
    for record in records:
        miles = _pi(record["fields"][1], "miles")
        nights = _pi(record["fields"][2], "nights")
        rig_hours = _dec(record["fields"][3], "rig hours")
        if miles < 0 or nights < 0 or rig_hours < 0:
            raise BriefError("record " + record["id"] + " values must not be negative")
        if miles > cut:
            overnight += 1
            per_total += per_diem * nights
            if nights == 0:
                missed += 1
        else:
            local += 1
        rig_total += rig_rate * rig_hours
    total = per_total + rig_total
    rows = [
        ("jobs", str(len(records))),
        ("local", str(local)),
        ("overnight", str(overnight)),
        ("per_ct", _money(per_total)),
        ("rig_ct", _money(rig_total)),
        ("total_ct", _money(total)),
        ("missed_nights", str(missed)),
        ("verdict", _verdict(missed == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_holiday(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    need = _pint(brief, "need")
    hols = _pint(brief, "hols")
    if need < 1 or hols < 1:
        raise BriefError("Signup values must be positive")
    records = _records(brief, 4, "name hol rank vol")
    present = []
    entries = []
    for record in records:
        name = record["fields"][0].strip()
        hol = record["fields"][1].strip().upper()
        rank = _pi(record["fields"][2], "rank")
        vol = _flag(record["fields"][3], "volunteered")
        if not name or hol not in HOLIDAY_ORDER or rank < 1:
            raise BriefError("record " + record["id"] + " needs a worker, TG, XM or NY, and a rank")
        if hol not in present:
            present.append(hol)
        entries.append({"name": name, "hol": hol, "rank": rank, "vol": vol})
    order = sorted(present, key=lambda code: HOLIDAY_ORDER[code])
    if len(order) != hols:
        raise BriefError("the record line must name exactly the hols holidays")
    assigned = {code: [] for code in order}
    assigned_names = {}
    for position, code in enumerate(order):
        candidates = sorted((entry for entry in entries if entry["hol"] == code), key=lambda item: (item["rank"], item["name"]))
        for entry in candidates:
            if len(assigned[code]) >= need:
                break
            if entry["name"] in assigned[code]:
                continue
            if position > 0 and entry["name"] in assigned[order[position - 1]] and not entry["vol"]:
                continue
            assigned[code].append(entry["name"])
        for name in assigned[code]:
            assigned_names.setdefault(name, []).append(code)
    assigned_total = sum(len(names) for names in assigned.values())
    cons_viol = 0
    for name, codes in assigned_names.items():
        ordered = sorted(codes, key=lambda code: HOLIDAY_ORDER[code])
        for index in range(1, len(ordered)):
            if HOLIDAY_ORDER[ordered[index]] - HOLIDAY_ORDER[ordered[index - 1]] == 1:
                vol = any(entry["name"] == name and entry["hol"] == ordered[index] and entry["vol"] for entry in entries)
                if not vol:
                    cons_viol += 1
    slots = need * hols
    coverage = Decimal(assigned_total * 100) / Decimal(slots)
    rows = [
        ("workers", str(len({entry["name"] for entry in entries}))),
        ("assigned", str(assigned_total)),
        ("coverage_pct", _pct(coverage)),
        ("unfilled", str(slots - assigned_total)),
        ("cons_viol", str(cons_viol)),
        ("verdict", _verdict(assigned_total == slots and cons_viol == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_shrinkage(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    sched = _pint(brief, "sched")
    max_pct = _pdec(brief, "maxpct")
    if sched <= 0 or max_pct < 0:
        raise BriefError("Interval values must be positive")
    records = _records(brief, 3, "name code minutes")
    buckets = {"pto": 0, "sick": 0, "train": 0, "meet": 0, "coach": 0}
    per_agent = {}
    agents = set()
    for record in records:
        name = record["fields"][0].strip()
        code = record["fields"][1].strip().lower()
        minutes = _pi(record["fields"][2], "minutes")
        if not name or code not in buckets or minutes < 0:
            raise BriefError("record " + record["id"] + " needs a worker, a bucket and minutes")
        agents.add(name)
        buckets[code] += minutes
        per_agent[name] = per_agent.get(name, 0) + minutes
    tie_ok = all(total <= sched for total in per_agent.values())
    total_bucket = sum(buckets.values())
    productive = len(agents) * sched - total_bucket
    shrink = Decimal(total_bucket * 100) / Decimal(len(agents) * sched)
    rows = [
        ("agents", str(len(agents))),
        ("sched_min", str(len(agents) * sched)),
        ("pto_min", str(buckets["pto"])),
        ("sick_min", str(buckets["sick"])),
        ("train_min", str(buckets["train"])),
        ("meet_min", str(buckets["meet"])),
        ("coach_min", str(buckets["coach"])),
        ("productive_min", str(productive)),
        ("shrink_pct", _pct(shrink)),
        ("tie_ok", _yes(tie_ok)),
        ("verdict", _verdict(tie_ok and shrink <= max_pct)),
    ]
    return rows, _record_ids(brief)


def _solve_badge(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    window = _pint(brief, "window")
    allowance = _pint(brief, "allowance")
    if window < 0 or allowance < 0:
        raise BriefError("Access values must not be negative")
    records = _records(brief, 5, "name kind clock badge mode")
    flagged = remote = 0
    max_delta = 0
    for record in records:
        kind = record["fields"][1].strip().lower()
        clock = _minutes(record["fields"][2], "clock time")
        badge_text = record["fields"][3].strip().lower()
        mode = record["fields"][4].strip().lower()
        if kind not in ("in", "out") or mode not in ("site", "remote"):
            raise BriefError("record " + record["id"] + " must read in or out and site or remote")
        if mode == "remote":
            remote += 1
            continue
        if badge_text == "na":
            flagged += 1
            continue
        badge = _minutes(record["fields"][3], "badge time")
        delta = abs(badge - clock)
        max_delta = max(max_delta, delta)
        flagged += 1 if delta > window else 0
    rows = [
        ("events", str(len(records))),
        ("flagged", str(flagged)),
        ("remote", str(remote)),
        ("max_delta", str(max_delta)),
        ("verdict", _verdict(flagged <= allowance)),
    ]
    return rows, _record_ids(brief)


def _solve_meal_waiver(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    first = _pdec(brief, "first")
    second = _pdec(brief, "second")
    if first <= 0 or second <= first:
        raise BriefError("Waiver bounds must rise")
    records = _records(brief, 5, "name hours w1 w2 meal2")
    first_valid = second_valid = invalid = missing = 0
    for record in records:
        hours = _dec(record["fields"][1], "hours")
        w1 = _flag(record["fields"][2], "first waiver")
        w2 = _flag(record["fields"][3], "second waiver")
        meal2 = _flag(record["fields"][4], "second meal")
        if hours <= 0:
            raise BriefError("record " + record["id"] + " needs positive hours")
        if hours <= first:
            first_valid += 1 if w1 else 0
        elif hours <= second:
            if w2 and meal2:
                second_valid += 1
            else:
                missing += 1
        else:
            invalid += 1
    rows = [
        ("shifts", str(len(records))),
        ("first_valid", str(first_valid)),
        ("second_valid", str(second_valid)),
        ("invalid", str(invalid)),
        ("missing", str(missing)),
        ("verdict", _verdict(invalid == 0 and missing == 0)),
    ]
    return rows, _record_ids(brief)


def _solve_labor_charge(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    rate = _pdec(brief, "rate")
    ot_mult = _pdec(brief, "ot")
    burden = _pdec(brief, "burden")
    if rate <= 0 or ot_mult < 1 or burden < 0:
        raise BriefError("Charge values must be positive")
    records = _records(brief, 3, "name regular ot")
    reg_hours = Decimal(0)
    ot_hours = Decimal(0)
    wage_total = Decimal(0)
    ot_total = Decimal(0)
    burden_total = Decimal(0)
    card_total = Decimal(0)
    for record in records:
        regular = _dec(record["fields"][1], "regular hours")
        overtime = _dec(record["fields"][2], "overtime hours")
        if regular < 0 or overtime < 0:
            raise BriefError("record " + record["id"] + " hours must not be negative")
        wage = regular * rate
        ot_pay = overtime * rate * ot_mult
        cut = ((wage + ot_pay) * burden / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        reg_hours += regular
        ot_hours += overtime
        wage_total += wage
        ot_total += ot_pay
        burden_total += cut
        card_total += wage + ot_pay + cut
    bulk = (wage_total + ot_total + (wage_total + ot_total) * burden / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tie_ok = card_total == bulk
    rows = [
        ("cards", str(len(records))),
        ("reg_h", _hours(reg_hours)),
        ("ot_h", _hours(ot_hours)),
        ("wage_ct", _money(wage_total)),
        ("ot_ct", _money(ot_total)),
        ("burden_ct", _money(burden_total)),
        ("total_ct", _money(card_total)),
        ("bulk_ct", _money(bulk)),
        ("tie_ok", _yes(tie_ok)),
        ("verdict", _verdict(tie_ok)),
    ]
    return rows, _record_ids(brief)


def _solve_nurse_mix(brief):
    _params(brief, PARAM_NAMES[brief.task_id])
    ratio = _pint(brief, "ratio")
    cap = _pdec(brief, "cap")
    if ratio < 1 or cap <= 0:
        raise BriefError("Unit values must be positive")
    records = _records(brief, 6, "shift census rn lpn charge hours")
    census_total = rn_total = lpn_total = rn_need_total = 0
    short = charge_fails = over_cap = 0
    for record in records:
        shift = record["fields"][0].strip()
        census = _pi(record["fields"][1], "census")
        rn = _pi(record["fields"][2], "RN count")
        lpn = _pi(record["fields"][3], "LPN count")
        charge = _flag(record["fields"][4], "charge nurse")
        hours = _dec(record["fields"][5], "hours")
        if not shift or census < 0 or rn < 0 or lpn < 0 or hours < 0:
            raise BriefError("record " + record["id"] + " values must not be negative")
        need = -((-census) // ratio)
        rn_need_total += need
        short += max(0, need - rn)
        charge_fails += 0 if charge else 1
        over_cap += 1 if hours > cap else 0
        census_total += census
        rn_total += rn
        lpn_total += lpn
    rows = [
        ("blocks", str(len(records))),
        ("census", str(census_total)),
        ("rn", str(rn_total)),
        ("lpn", str(lpn_total)),
        ("rn_need", str(rn_need_total)),
        ("short", str(short)),
        ("charge_fails", str(charge_fails)),
        ("over_cap", str(over_cap)),
        ("verdict", _verdict(short == 0 and charge_fails == 0 and over_cap == 0)),
    ]
    return rows, _record_ids(brief)


SOLVERS = {
    "hr-wfm-9-80-flsa-workweek-split": _solve_split,
    "hr-wfm-attendance-no-call-noshow": _solve_attendance,
    "hr-wfm-bilingual-shift-coverage": _solve_bilingual,
    "hr-wfm-break-relief-floater-sim": _solve_break_relief,
    "hr-wfm-campus-resident-duty-80h": _solve_acgme,
    "hr-wfm-clopening-11h-gap-lint": _solve_clopening,
    "hr-wfm-compressed-4x10-election": _solve_aws_election,
    "hr-wfm-credential-gated-shifts": _solve_credential,
    "hr-wfm-cross-train-skill-matrix": _solve_skill_matrix,
    "hr-wfm-dot-hos-11h-14h-60h-qa": _solve_hos,
    "hr-wfm-evv-caregiver-gps-tie": _solve_evv,
    "hr-wfm-faa-part117-duty-limits": _solve_part117,
    "hr-wfm-fatigue-night-rotation": _solve_rotation,
    "hr-wfm-field-crew-perdiem-zones": _solve_perdiem,
    "hr-wfm-holiday-sign-up-lottery": _solve_holiday,
    "hr-wfm-interval-shrinkage-audit": _solve_shrinkage,
    "hr-wfm-kiosk-badge-tailgate-qa": _solve_badge,
    "hr-wfm-labor-law-meal-waiver-qa": _solve_meal_waiver,
    "hr-wfm-multi-site-labor-charge": _solve_labor_charge,
    "hr-wfm-nurse-skillmix-12h-grid": _solve_nurse_mix,
}


def _proof(brief, rows):
    parts = [brief.task_id, brief.entity, brief.iso, brief.param_body, brief.data_body]
    parts.extend(label + "=" + value for label, value in rows)
    return hashlib.sha256("\n".join(parts).encode("ascii")).hexdigest()[:16]


def answer(brief):
    rows, ids = SOLVERS[brief.task_id](brief)
    computed = [("entity", brief.entity), ("date", brief.iso), ("ids", " ".join(ids))]
    digest = _proof(brief, rows)
    lines = [label + ": " + value for label, value in computed + rows]
    lines.append("proof: " + digest)
    return lines


FIX_JSON = "FIX: the output is not valid JSON."
FIX_SHAPE = "FIX: the output must be one JSON object with exactly task_id and lines."
FIX_TASK_ID = "FIX: task_id must be one of the twenty task ids."
FIX_TASK = "FIX: task_id must match the task named by the brief."
FIX_BRIEF = "FIX: the brief is missing or malformed."
FIX_ROW_SHAPE = "FIX: every lines row must read label: value."
FIX_ROWS = "FIX: lines must hold the recomputed rows for this task in order."
FIX_GROUND = "FIX: the entity, date, and every record id must be copied from the brief."


class OutputError(Exception):
    """An output card the checker will not accept."""


def _candidate(output):
    text = str(output).strip() if output is not None else ""
    if not text:
        raise OutputError(FIX_JSON)
    try:
        card = json.loads(text)
    except ValueError as exc:
        raise OutputError(FIX_JSON) from exc
    if not isinstance(card, dict):
        raise OutputError(FIX_SHAPE)
    if set(card) != {"task_id", "lines"}:
        raise OutputError(FIX_SHAPE)
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        raise OutputError(FIX_TASK_ID)
    lines = card.get("lines")
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        raise OutputError(FIX_SHAPE)
    rows = []
    for entry in lines:
        if not isinstance(entry, str):
            raise OutputError(FIX_ROW_SHAPE)
        label, value = _split_label(entry)
        if not label or not value:
            raise OutputError(FIX_ROW_SHAPE)
        rows.append((label.strip(), value.strip()))
    return task_id, rows


def check_runtime(input_text, output):
    try:
        brief = parse_reply(input_text)
    except BriefError:
        return [FIX_BRIEF]
    try:
        task_id, rows = _candidate(output)
    except OutputError as exc:
        return [str(exc)]
    if task_id != brief.task_id:
        return [FIX_TASK]
    try:
        want_rows = [_split_label(line) for line in answer(brief)]
    except BriefError:
        return [FIX_BRIEF]
    if len(rows) != len(want_rows):
        return [FIX_ROWS]
    fixes = []
    for index in range(len(rows)):
        got_label, got_value = rows[index]
        want_label, want_value = want_rows[index]
        if _slug(got_label) != _slug(want_label):
            fixes.append("FIX: lines[" + str(index) + "] must be the " + want_label + " row.")
        elif got_value != want_value:
            fixes.append("FIX: lines[" + str(index) + "] does not match the recomputed " + want_label + " value.")
    if fixes:
        return fixes
    source = str(input_text)
    if brief.entity not in source or brief.iso not in source:
        return [FIX_GROUND]
    for record_id in _record_ids(brief):
        if record_id not in source:
            return [FIX_GROUND]
    return []


def _rows_map(rows):
    return {_slug(label): value for label, value in rows}


def _num(value):
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _int(value):
    if value is None:
        return None
    try:
        return int(str(value))
    except ValueError:
        return None


def _exact(rows, expected):
    if len(rows) != len(expected):
        return ["FAIL: lines must hold the expected row count."]
    fixes = []
    for index in range(len(rows)):
        got_label, got_value = rows[index]
        want_label, want_value = expected[index]
        if _slug(got_label) != _slug(want_label):
            fixes.append("FAIL: lines[" + str(index) + "] must be the " + want_label + " row.")
        elif got_value != want_value:
            fixes.append("FAIL: the " + want_label + " value does not match the expected card.")
    return fixes


def _tie(fixes, message, ok):
    if ok is False:
        fixes.append(message)


def _grade_split(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    a, b, total, overtime = _num(m.get("week_a_h")), _num(m.get("week_b_h")), _num(m.get("total_h")), _num(m.get("ot_h"))
    if None in (a, b, total, overtime):
        return fixes + ["FAIL: the split hours must be numeric."]
    if a + b != total:
        fixes.append("FAIL: the two halves must tie to the total hours.")
    if overtime == 0 and a != b:
        fixes.append("FAIL: a zero overtime card must split 40 and 40.")
    if m.get("verdict") == "PASS" and overtime != 0:
        fixes.append("FAIL: a passing card must carry zero overtime.")
    return fixes


def _grade_attendance(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    keys = ("on_time", "grace_ct", "tardy_ct", "early_ct", "loa_ct", "ncns_ct")
    values = [_int(m.get(key)) for key in keys]
    if None in values:
        return fixes + ["FAIL: the classification counts must be whole numbers."]
    total = _int(m.get("rows"))
    ids = m.get("ids", "").split()
    if total is None or sum(values) != total or total != len(ids):
        fixes.append("FAIL: the counts must classify every row exactly once.")
    if m.get("verdict") == "PASS" and (values[2] or values[5]):
        fixes.append("FAIL: a passing card has no tardy and no no-call row.")
    return fixes


def _grade_bilingual(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    slots, covered, gaps = _int(m.get("slots")), _int(m.get("covered")), _int(m.get("gaps"))
    es, asl = _int(m.get("es_slots")), _int(m.get("asl_slots"))
    double, over = _int(m.get("double_booked")), _int(m.get("over_cap"))
    if None in (slots, covered, gaps, es, asl, double, over):
        return fixes + ["FAIL: the coverage counts must be whole numbers."]
    if covered + gaps != slots:
        fixes.append("FAIL: covered and gap slots must tie to the slot total.")
    if es > covered or asl > covered:
        fixes.append("FAIL: a language slot cannot exceed covered slots.")
    if (gaps == 0 and double == 0 and over == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the coverage, double-book and cap checks.")
    return fixes


def _grade_break_relief(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    need, peak, floaters, short = _int(m.get("need_min")), _int(m.get("peak")), _int(m.get("floaters")), _int(m.get("short_breaks"))
    if None in (need, peak, floaters, short):
        return fixes + ["FAIL: the relief counts must be whole numbers."]
    if peak > floaters and m.get("disjoint_ok") == "yes":
        fixes.append("FAIL: the floater count must cover the peak overlap.")
    if peak <= floaters and m.get("disjoint_ok") != "yes":
        fixes.append("FAIL: a covering floater count must set disjoint_ok.")
    if ((peak <= floaters and short == 0) != (m.get("verdict") == "PASS")):
        fixes.append("FAIL: the verdict must follow the overlap and break length checks.")
    return fixes


def _grade_acgme(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    residents = _int(m.get("residents"))
    fails = [_int(m.get(key)) for key in ("cap_fails", "call_fails", "rest_fails", "off_fails")]
    if residents is None or None in fails:
        return fixes + ["FAIL: the duty counts must be whole numbers."]
    if any(value > residents for value in fails):
        fixes.append("FAIL: a failure count cannot exceed the resident total.")
    if (any(fails) is False) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the four duty caps.")
    return fixes


def _grade_clopening(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    clopen, violations = _int(m.get("clopen")), _int(m.get("violations"))
    if clopen is None or violations is None:
        return fixes + ["FAIL: the turn counts must be whole numbers."]
    if violations > clopen:
        fixes.append("FAIL: a violation cannot outnumber a close-open pair.")
    if (violations == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the eleven hour gap check.")
    return fixes


def _grade_aws_election(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    daily, weekly, overtime = _num(m.get("daily_ot_h")), _num(m.get("weekly_ot_h")), _num(m.get("ot_h"))
    crew, elected, invalid = _int(m.get("crew")), _int(m.get("elected")), _int(m.get("invalid"))
    ballot, need = _int(m.get("ballot_pct")), _int(m.get("need_pct"))
    if None in (daily, weekly, overtime, crew, elected, invalid, ballot, need):
        return fixes + ["FAIL: the election counts must be numeric."]
    if daily + weekly != overtime:
        fixes.append("FAIL: the daily and weekly overtime must tie to the total.")
    if elected > crew or invalid > crew:
        fixes.append("FAIL: an election count cannot exceed the crew.")
    if m.get("verdict") == "PASS" and (ballot < need or invalid != 0):
        fixes.append("FAIL: a passing election needs the ballot floor and no invalid row.")
    return fixes


def _grade_credential(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    shifts = _int(m.get("shifts"))
    expired, missing, over = _int(m.get("expired")), _int(m.get("missing")), _int(m.get("over_cap"))
    if shifts is None or None in (expired, missing, over):
        return fixes + ["FAIL: the gate counts must be whole numbers."]
    if max(expired, missing, over) > shifts:
        fixes.append("FAIL: a gate count cannot exceed the shift total.")
    if (expired == 0 and missing == 0 and over == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the expiry, missing and cap checks.")
    return fixes


def _grade_skill_matrix(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    stations = _int(m.get("stations"))
    below, critical = _int(m.get("below_need")), _int(m.get("critical"))
    if stations is None or None in (below, critical):
        return fixes + ["FAIL: the matrix counts must be whole numbers."]
    if below > stations or critical > stations:
        fixes.append("FAIL: a station count cannot exceed the station total.")
    if (below == 0 and critical == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the need and backup floors.")
    return fixes


def _grade_hos(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    parts = [_int(m.get(key)) for key in ("drive_over", "duty_over", "short_breaks", "cycle_over")]
    total, logs = _int(m.get("violations")), _int(m.get("logs"))
    if None in parts or total is None or logs is None:
        return fixes + ["FAIL: the hours counts must be whole numbers."]
    if sum(parts) != total:
        fixes.append("FAIL: the four rule counts must tie to the violation total.")
    if any(value > logs for value in parts):
        fixes.append("FAIL: a rule count cannot exceed the log total.")
    if (total == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the hours rule totals.")
    return fixes


def _grade_evv(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    auth, billed, unbilled = _int(m.get("auth_units")), _int(m.get("billed_units")), _int(m.get("unbilled"))
    late, fence = _int(m.get("late_starts")), _int(m.get("fence_fails"))
    if None in (auth, billed, unbilled, late, fence):
        return fixes + ["FAIL: the visit counts must be whole numbers."]
    if billed + unbilled != auth:
        fixes.append("FAIL: billed and unbilled units must tie to the authorized units.")
    if (late == 0 and fence == 0 and unbilled == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the late, fence and unit checks.")
    return fixes


def _grade_part117(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    over, rest = _int(m.get("over_fdp")), _int(m.get("rest_fails"))
    crews = _int(m.get("crews"))
    if None in (over, rest, crews):
        return fixes + ["FAIL: the crew counts must be whole numbers."]
    if over > crews or rest > crews:
        fixes.append("FAIL: a crew failure count cannot exceed the crew total.")
    if (over == 0 and rest == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the FDP and rest checks.")
    return fixes


def _grade_rotation(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    backward, long_nights, recovery = _int(m.get("backward")), _int(m.get("long_nights")), _int(m.get("short_recov"))
    shifts = _int(m.get("shifts"))
    if None in (backward, long_nights, recovery, shifts):
        return fixes + ["FAIL: the rotation counts must be whole numbers."]
    if backward + long_nights + recovery > shifts:
        fixes.append("FAIL: the rule counts cannot exceed the shift total.")
    if (backward == 0 and long_nights == 0 and recovery == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the rotation and recovery checks.")
    return fixes


def _grade_perdiem(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    local, overnight, jobs = _int(m.get("local")), _int(m.get("overnight")), _int(m.get("jobs"))
    per, rig, total = _num(m.get("per_ct")), _num(m.get("rig_ct")), _num(m.get("total_ct"))
    missed = _int(m.get("missed_nights"))
    if None in (local, overnight, jobs, per, rig, total, missed):
        return fixes + ["FAIL: the zone counts must be numeric."]
    if local + overnight != jobs:
        fixes.append("FAIL: local and overnight jobs must tie to the job total.")
    if per + rig != total:
        fixes.append("FAIL: per diem and rig pay must tie to the total cents.")
    if (missed == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the missed night count.")
    return fixes


def _grade_holiday(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    assigned, unfilled = _int(m.get("assigned")), _int(m.get("unfilled"))
    cons = _int(m.get("cons_viol"))
    pct = _num(m.get("coverage_pct"))
    if None in (assigned, unfilled, cons, pct):
        return fixes + ["FAIL: the lottery counts must be numeric."]
    if assigned + unfilled <= 0:
        fixes.append("FAIL: the lottery needs at least one slot.")
    else:
        want = (Decimal(assigned * 100) / Decimal(assigned + unfilled)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if pct != want:
            fixes.append("FAIL: the coverage percent must tie to the assigned and unfilled slots.")
    if (unfilled == 0 and cons == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow coverage and consecutive holiday checks.")
    return fixes


def _grade_shrinkage(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    parts = [_int(m.get(key)) for key in ("pto_min", "sick_min", "train_min", "meet_min", "coach_min", "productive_min")]
    sched, pct = _int(m.get("sched_min")), _num(m.get("shrink_pct"))
    if None in parts or sched is None or pct is None:
        return fixes + ["FAIL: the shrinkage minutes must be whole numbers."]
    if sum(parts) != sched:
        fixes.append("FAIL: the buckets and productive minutes must tie to the scheduled minutes.")
    bucket = sum(parts[:-1])
    if sched <= 0:
        fixes.append("FAIL: the scheduled minutes must be positive.")
    else:
        want = (Decimal(bucket * 100) / Decimal(sched)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if pct != want:
            fixes.append("FAIL: the shrinkage percent must tie to the bucket minutes.")
    if m.get("verdict") == "PASS" and m.get("tie_ok") != "yes":
        fixes.append("FAIL: a passing shrinkage card must tie out.")
    return fixes


def _grade_badge(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    events, flagged, remote = _int(m.get("events")), _int(m.get("flagged")), _int(m.get("remote"))
    if None in (events, flagged, remote):
        return fixes + ["FAIL: the badge counts must be whole numbers."]
    if flagged + remote > events:
        fixes.append("FAIL: flagged and remote punches cannot exceed the event total.")
    if m.get("verdict") == "FAIL" and flagged == 0:
        fixes.append("FAIL: a failing badge card needs a flagged punch above the allowance.")
    return fixes


def _grade_meal_waiver(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    shifts = _int(m.get("shifts"))
    parts = [_int(m.get(key)) for key in ("first_valid", "second_valid", "invalid", "missing")]
    if shifts is None or None in parts:
        return fixes + ["FAIL: the waiver counts must be whole numbers."]
    if sum(parts) != shifts:
        fixes.append("FAIL: the waiver buckets must cover every shift exactly once.")
    if (parts[2] == 0 and parts[3] == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the invalid and missing waiver counts.")
    return fixes


def _grade_labor_charge(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    wage, overtime, burden, total, bulk = (_num(m.get(key)) for key in ("wage_ct", "ot_ct", "burden_ct", "total_ct", "bulk_ct"))
    cards = _int(m.get("cards"))
    if None in (wage, overtime, burden, total, bulk, cards):
        return fixes + ["FAIL: the charge cents must be numeric."]
    if wage + overtime + burden != total:
        fixes.append("FAIL: wage, overtime and burden must tie to the total cents.")
    if (total == bulk) != (m.get("tie_ok") == "yes"):
        fixes.append("FAIL: tie_ok must follow the card and bulk cents.")
    if (m.get("tie_ok") == "yes") != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the cent tie out.")
    return fixes


def _grade_nurse_mix(rows, expected):
    fixes = _exact(rows, expected)
    m = _rows_map(rows)
    need, short = _int(m.get("rn_need")), _int(m.get("short"))
    charge, over = _int(m.get("charge_fails")), _int(m.get("over_cap"))
    blocks = _int(m.get("blocks"))
    if None in (need, short, charge, over, blocks):
        return fixes + ["FAIL: the skill mix counts must be whole numbers."]
    if short > need:
        fixes.append("FAIL: an RN shortfall cannot exceed the required RN total.")
    if charge > blocks or over > blocks:
        fixes.append("FAIL: a block failure count cannot exceed the block total.")
    if (short == 0 and charge == 0 and over == 0) != (m.get("verdict") == "PASS"):
        fixes.append("FAIL: the verdict must follow the ratio, charge and cap checks.")
    return fixes


GRADERS = {
    "hr-wfm-9-80-flsa-workweek-split": _grade_split,
    "hr-wfm-attendance-no-call-noshow": _grade_attendance,
    "hr-wfm-bilingual-shift-coverage": _grade_bilingual,
    "hr-wfm-break-relief-floater-sim": _grade_break_relief,
    "hr-wfm-campus-resident-duty-80h": _grade_acgme,
    "hr-wfm-clopening-11h-gap-lint": _grade_clopening,
    "hr-wfm-compressed-4x10-election": _grade_aws_election,
    "hr-wfm-credential-gated-shifts": _grade_credential,
    "hr-wfm-cross-train-skill-matrix": _grade_skill_matrix,
    "hr-wfm-dot-hos-11h-14h-60h-qa": _grade_hos,
    "hr-wfm-evv-caregiver-gps-tie": _grade_evv,
    "hr-wfm-faa-part117-duty-limits": _grade_part117,
    "hr-wfm-fatigue-night-rotation": _grade_rotation,
    "hr-wfm-field-crew-perdiem-zones": _grade_perdiem,
    "hr-wfm-holiday-sign-up-lottery": _grade_holiday,
    "hr-wfm-interval-shrinkage-audit": _grade_shrinkage,
    "hr-wfm-kiosk-badge-tailgate-qa": _grade_badge,
    "hr-wfm-labor-law-meal-waiver-qa": _grade_meal_waiver,
    "hr-wfm-multi-site-labor-charge": _grade_labor_charge,
    "hr-wfm-nurse-skillmix-12h-grid": _grade_nurse_mix,
}


def check_grade(case, output):
    if not isinstance(case, dict):
        return [FIX_BRIEF]
    source = case.get("input")
    if not isinstance(source, str):
        return [FIX_BRIEF]
    fixes = check_runtime(source, output)
    if fixes:
        return fixes
    expected = case.get("expected")
    if not isinstance(expected, dict) or "task_id" not in expected or "lines" not in expected:
        return ["FAIL: The case expected card is malformed."]
    try:
        brief = parse_reply(source)
    except BriefError:
        return [FIX_BRIEF]
    if expected.get("task_id") != brief.task_id:
        return ["FAIL: The case expected card is malformed."]
    expected_lines = expected.get("lines")
    if not isinstance(expected_lines, list):
        return ["FAIL: The case expected card is malformed."]
    expected_rows = []
    for entry in expected_lines:
        if not isinstance(entry, str):
            return ["FAIL: The case expected card is malformed."]
        label, value = _split_label(entry)
        if not label or not value:
            return ["FAIL: The case expected card is malformed."]
        expected_rows.append((label.strip(), value.strip()))
    _task_id, rows = _candidate(output)
    try:
        return GRADERS[brief.task_id](rows, expected_rows)
    except Exception:
        return ["FAIL: The grader could not evaluate the card."]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"], help="Alias for the positional phase")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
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
