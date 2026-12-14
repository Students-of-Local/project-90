#!/usr/bin/env python3
"""Two-layer checker for the twenty-task legal and public records compliance card engine.

Runtime: reads only the brief and recomputes the whole result with the same Decimal rules,
then compares every copied header, record identifier and amount plus the proof digest.
Grade: reruns runtime and applies one dedicated per-task grader that checks the exact
tie-out and domain invariants against the expected card. Pure standard library, read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

TASK_IDS = (
    "leg-nara-grs-retention-map",
    "leg-native-slipsheet-parity",
    "leg-nda-five-exceptions-audit",
    "leg-nda-mutual-classifier",
    "leg-negotiation-concession-log",
    "leg-nepa-eis-comment-window",
    "leg-nice-class-id-manual-map",
    "leg-nis2-24h-72h-notice-calc",
    "leg-nist-800-53-baseline-lint",
    "leg-nist-csf-2-tier-gap",
    "leg-nonprofit-990-indep-board",
    "leg-nonsolicit-scope-extract",
    "leg-novation-assignment-audit",
    "leg-nrc-dose-limit-10cfr20",
    "leg-ny-biennial-pub-llc-audit",
    "leg-nydfs-500-annual-cert",
    "leg-ocg-billing-guidelines-qa",
    "leg-ocr-alto-lowconf-triage",
    "leg-oem-royalty-schedule",
    "leg-ofac-sdn-disposition-audit",
)

CUE = {
    "leg-nara-grs-retention-map": "nara grs retention map",
    "leg-native-slipsheet-parity": "native slipsheet parity",
    "leg-nda-five-exceptions-audit": "nda five exceptions audit",
    "leg-nda-mutual-classifier": "nda mutual classifier",
    "leg-negotiation-concession-log": "negotiation concession log",
    "leg-nepa-eis-comment-window": "nepa comment window",
    "leg-nice-class-id-manual-map": "nice class map",
    "leg-nis2-24h-72h-notice-calc": "nis2 notice clock",
    "leg-nist-800-53-baseline-lint": "nist baseline lint",
    "leg-nist-csf-2-tier-gap": "csf tier gap",
    "leg-nonprofit-990-indep-board": "990 board independence",
    "leg-nonsolicit-scope-extract": "nonsolicit scope extract",
    "leg-novation-assignment-audit": "novation assignment audit",
    "leg-nrc-dose-limit-10cfr20": "nrc dose limit",
    "leg-ny-biennial-pub-llc-audit": "ny llc publication audit",
    "leg-nydfs-500-annual-cert": "nydfs annual cert",
    "leg-ocg-billing-guidelines-qa": "ocg billing audit",
    "leg-ocr-alto-lowconf-triage": "alto lowconf triage",
    "leg-oem-royalty-schedule": "oem royalty schedule",
    "leg-ofac-sdn-disposition-audit": "ofac sdn disposition",
}

PARAM_KEY = {
    "leg-nara-grs-retention-map": "Schedule",
    "leg-native-slipsheet-parity": "Production",
    "leg-nda-five-exceptions-audit": "Clause",
    "leg-nda-mutual-classifier": "Terms",
    "leg-negotiation-concession-log": "Rounds",
    "leg-nepa-eis-comment-window": "Timing",
    "leg-nice-class-id-manual-map": "Filing",
    "leg-nis2-24h-72h-notice-calc": "Awareness",
    "leg-nist-800-53-baseline-lint": "Baseline",
    "leg-nist-csf-2-tier-gap": "Assessment",
    "leg-nonprofit-990-indep-board": "Board",
    "leg-nonsolicit-scope-extract": "Covenant",
    "leg-novation-assignment-audit": "Novation",
    "leg-nrc-dose-limit-10cfr20": "Dose",
    "leg-ny-biennial-pub-llc-audit": "Publication",
    "leg-nydfs-500-annual-cert": "Evidence",
    "leg-ocg-billing-guidelines-qa": "Rules",
    "leg-ocr-alto-lowconf-triage": "Batch",
    "leg-oem-royalty-schedule": "License",
    "leg-ofac-sdn-disposition-audit": "Screening",
}

RECORD_KEY = {
    "leg-nara-grs-retention-map": "Series",
    "leg-native-slipsheet-parity": "Natives",
    "leg-nda-five-exceptions-audit": "Prongs",
    "leg-nda-mutual-classifier": "Sections",
    "leg-negotiation-concession-log": "Positions",
    "leg-nepa-eis-comment-window": "Milestones",
    "leg-nice-class-id-manual-map": "Goods",
    "leg-nis2-24h-72h-notice-calc": "Incidents",
    "leg-nist-800-53-baseline-lint": "Catalog",
    "leg-nist-csf-2-tier-gap": "Subcats",
    "leg-nonprofit-990-indep-board": "Directors",
    "leg-nonsolicit-scope-extract": "Carveouts",
    "leg-novation-assignment-audit": "Parties",
    "leg-nrc-dose-limit-10cfr20": "Workers",
    "leg-ny-biennial-pub-llc-audit": "Newspapers",
    "leg-nydfs-500-annual-cert": "Controls",
    "leg-ocg-billing-guidelines-qa": "Entries",
    "leg-ocr-alto-lowconf-triage": "Pages",
    "leg-oem-royalty-schedule": "Quarters",
    "leg-ofac-sdn-disposition-audit": "Alerts",
}

SIGNATURE = {tid: (PARAM_KEY[tid], RECORD_KEY[tid]) for tid in TASK_IDS}

ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")
THOUSAND = Decimal(1000)

ANGLE = re.compile(r"<[^<>\n]+>")
TASK_LINE = re.compile(r"(?i)^task\s*[:=]\s*(.+)$")
ED_MAIN = re.compile(
    r"(?i)^\s*entity\s*[:=]\s*(?P<ent>.+?)\s*[|;]\s*(?:(?:[a-z]+\s+){0,2}date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$"
)
ED_BARE = re.compile(
    r"(?i)^(?P<ent>[^|;]+?)\s*[|;]\s*(?:(?:[a-z]+\s+){0,2}date|as\s+of)\s*[:=]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$"
)
ED_COMPACT = re.compile(r"(?i)^(?P<ent>[^|;]+?)\s*[|;]\s*(?P<day>\d{4}-\d{2}-\d{2})\s*$")
LABEL = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,30}?)\s*[:=]\s*(.+)$")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
STAMP = re.compile(r"^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):(\d{2})Z$")
HEX = re.compile(r"^[0-9a-f]+$")
GRS_CITE = re.compile(r"^GRS \d{1,2}\.\d{1,2}$")
KV_FRAGMENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,30}\s*=\s*\S")


class SkillError(Exception):
    """A card that cannot be rendered from its own lines."""


class Misroute(SkillError):
    """The copied key signature belongs to a different task."""


def _fail(message):
    raise SkillError(message)


def _norm_label(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).lower())


_PARAM_OWNER = {_norm_label(key): tid for tid, key in PARAM_KEY.items()}
_RECORD_OWNER = {_norm_label(key): tid for tid, key in RECORD_KEY.items()}
_CUE_OWNER = {_norm_label(cue): tid for tid, cue in CUE.items()}
_ID_OWNER = {_norm_label(tid): tid for tid in TASK_IDS}
_KNOWN_LABELS = set(_PARAM_OWNER) | set(_RECORD_OWNER)


def _cue_owner(text):
    if not text:
        return None
    key = _norm_label(text)
    if key in _CUE_OWNER:
        return _CUE_OWNER[key]
    return _ID_OWNER.get(key)


def _owner(label):
    if label is None:
        return None
    key = _norm_label(label)
    if key in _PARAM_OWNER:
        return "param", _PARAM_OWNER[key]
    if key in _RECORD_OWNER:
        return "record", _RECORD_OWNER[key]
    return None


def _top_label(text):
    match = LABEL.match(text)
    if match is None:
        return None
    label = match.group(1)
    return label if _norm_label(label) in _KNOWN_LABELS else None


def _strip_bullet(line):
    text = line.strip()
    while text[:2] in ("- ", "* ", "+ ", "\u2022 "):
        text = text[2:].strip()
    return text


def _dec(raw, label):
    if raw is None:
        _fail("missing " + label)
    text = str(raw).replace(",", "").replace("$", "").replace("%", "").strip()
    match = NUMBER.search(text)
    if match is None:
        _fail("bad " + label)
    return Decimal(match.group(0))


def _int(raw, label):
    return int(_dec(raw, label))


def _money(value):
    return str(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP))


def _num(value, places):
    step = Decimal(1).scaleb(-places)
    return str(Decimal(value).quantize(step, rounding=ROUND_HALF_UP))


def _flag(raw, label):
    text = str(raw).strip().lower()
    if text in ("yes", "y", "true", "t", "1"):
        return True
    if text in ("no", "n", "false", "f", "0"):
        return False
    _fail("bad yes or no value for " + label)


def _date(raw, label):
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError:
        _fail("bad date for " + label)


def _add_days(day, days):
    return day + timedelta(days=days)


def _add_years(day, years):
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def _add_months(day, months):
    index = day.month - 1 + months
    year = day.year + index // 12
    month = index % 12 + 1
    for candidate in range(day.day, 0, -1):
        try:
            return date(year, month, candidate)
        except ValueError:
            continue
    _fail("bad month arithmetic")


def _stamp(raw, label):
    match = STAMP.match(str(raw).strip())
    if match is None:
        _fail("bad timestamp for " + label)
    day, hour, minute, second = match.groups()
    try:
        return datetime.fromisoformat(day + "T" + hour + ":" + minute + ":" + second)
    except ValueError:
        _fail("bad timestamp for " + label)


def _stamp_text(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _add_months_stamp(moment, months):
    moved = _add_months(moment.date(), months)
    return datetime(moved.year, moved.month, moved.day, moment.hour, moment.minute, moment.second)


def _pairs(body):
    out = {}
    for chunk in re.split(r"[;|]", body):
        piece = chunk.strip()
        if not piece:
            continue
        cut = [index for index in (piece.find("="), piece.find(":")) if index > 0]
        if not cut:
            _fail("bad key value pair")
        at = min(cut)
        key = piece[:at].strip().lower()
        val = piece[at + 1 :].strip()
        if not key or not val:
            _fail("bad key value pair")
        out[key] = val
    return out


def _rows(body):
    rows = []
    for chunk in body.split(";"):
        piece = chunk.strip()
        if not piece:
            continue
        row = {}
        for field in piece.split("|"):
            item = field.strip()
            if not item:
                continue
            if "=" in item:
                key, val = item.split("=", 1)
                row[key.strip().lower()] = val.strip()
            elif re.match(r"^[A-Za-z][A-Za-z0-9_]{0,30}\s*:", item):
                key, val = item.split(":", 1)
                row[key.strip().lower()] = val.strip()
            else:
                if "id" not in row:
                    row["id"] = item
                else:
                    row["v" + str(len(row))] = item
        if row:
            rows.append(row)
    return rows


class Doc:
    __slots__ = ("entity", "date", "params", "rows", "cue", "task")

    def __init__(self, entity, day, cue, params, rows, task=None):
        self.entity = entity
        self.date = day
        self.cue = cue
        self.params = params
        self.rows = rows
        self.task = task

    def p(self, key):
        if key not in self.params:
            _fail("missing " + key)
        return self.params[key]

    def row_id(self, row):
        return row.get("id", "")


def _logical_lines(lines):
    physical = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("every line must be a string")
        text = raw.replace("\r\n", "\n").replace("\r", "\n")
        for piece in text.split("\n"):
            line = _strip_bullet(piece)
            if not line:
                continue
            if ANGLE.search(line):
                _fail("angle-bracket placeholders are not allowed")
            physical.append(line)
    logical = []
    for text in physical:
        if logical:
            previous = logical[-1]
            label = _top_label(previous)
            owner = _owner(label)
            wrapped_pair = bool(KV_FRAGMENT.match(text)) and label is not None and "|" not in text
            wrapped_list = text[0] in ";," and label is not None
            wrapped_record = "|" in text and owner is not None and owner[0] == "record"
            if wrapped_pair or wrapped_list or wrapped_record:
                if text[0] in ";,":
                    logical[-1] = previous + text
                else:
                    logical[-1] = previous + " " + text
                continue
        logical.append(text)
    return logical


def parse_brief(lines, task_id=None):
    cleaned = _logical_lines(lines)
    if not cleaned:
        _fail("the brief is empty")
    cue = ""
    entity = ""
    day = ""
    data = []
    labels = []
    for text in cleaned:
        task_match = TASK_LINE.match(text)
        if task_match is not None:
            cue = task_match.group(1).strip()
            continue
        if text.startswith("#"):
            continue
        ed = ED_MAIN.match(text) or ED_BARE.match(text) or ED_COMPACT.match(text)
        if ed is not None:
            entity = ed.group("ent").strip()
            day = ed.group("day").strip()
            continue
        label_match = LABEL.match(text)
        label_key = _norm_label(label_match.group(1)) if label_match is not None else ""
        if label_match is not None and label_key in ("entity", "date"):
            if label_key == "entity":
                entity = label_match.group(2).strip()
            else:
                day = label_match.group(2).strip()
            continue
        if "=" not in text and "|" not in text:
            if _cue_owner(text) is not None:
                cue = text
            continue
        if label_match is not None and label_key not in ("task",):
            if label_key in _KNOWN_LABELS:
                body = label_match.group(2).strip()
                rest = text[label_match.end(1) :].lstrip()
                usable = True
                if rest.startswith("=") and "|" not in body:
                    try:
                        _pairs(body)
                    except SkillError:
                        usable = False
                if usable:
                    labels.append(label_match.group(1))
                    data.append((label_match.group(1), body))
                    continue
                data.append((None, text))
                continue
            rest = text[label_match.end(1) :].lstrip()
            if rest.startswith(":"):
                data.append((None, label_match.group(2).strip()))
            else:
                data.append((None, text))
            continue
        data.append((None, text))
    if not entity or not day:
        _fail("the entity and date header is missing")
    _date(day, "header")
    known = [owner for owner in (_owner(label) for label in labels) if owner is not None]
    cue_task = _cue_owner(cue)
    if task_id is not None:
        foreign = [owner[1] for owner in known if owner[1] != task_id]
        if foreign:
            raise Misroute("set task_id to " + foreign[0])
        if cue_task is not None and cue_task != task_id:
            raise Misroute("set task_id to " + cue_task)
    if not data:
        _fail("the params and records lines are missing")
    params_body = None
    record_bodies = []
    for label, body in data:
        owner = _owner(label)
        if owner is not None and task_id is not None and owner[1] == task_id:
            if owner[0] == "param":
                if params_body is None:
                    params_body = body
                else:
                    record_bodies.append(body)
            else:
                record_bodies.append(body)
        elif label is None or owner is None:
            if params_body is None and "|" not in body:
                params_body = body
            else:
                record_bodies.append(body)
        elif params_body is None:
            params_body = body
        else:
            record_bodies.append(body)
    if params_body is None:
        _fail("the params line is missing")
    if not record_bodies:
        _fail("the records line is missing")
    params = _pairs(params_body)
    rows = []
    for body in record_bodies:
        rows.extend(_rows(body))
    if not params:
        _fail("the params line is empty")
    if not rows:
        _fail("the records line is empty")
    if known:
        detected = known[0][1]
    else:
        detected = cue_task
    return Doc(entity, day, cue, params, rows, detected)


# ENGINE-END




def _solve_grs(doc):
    as_of = _date(doc.date, "date")
    max_years = _int(doc.p("max_years"), "max_years")
    series = []
    temporary = 0
    permanent = 0
    eligible = 0
    long_schedule = 0
    cites = True
    for row in doc.rows:
        disp = row.get("d", "").strip().upper()
        if disp not in ("T", "P"):
            _fail("d must be T or P")
        years = _int(row.get("y"), "y")
        closed = _date(row.get("cl"), "cl")
        cite = row.get("c", "").strip()
        cite_ok = GRS_CITE.match(cite) is not None
        cites = cites and cite_ok
        years_ok = 0 <= years <= max_years
        if not years_ok:
            long_schedule += 1
        if disp == "T":
            temporary += 1
            destroy = _add_years(closed, years)
            destroy_text = destroy.isoformat()
            cut_ok = destroy <= as_of
        else:
            permanent += 1
            destroy_text = "permanent"
            cut_ok = False
        eligible += 1 if cut_ok else 0
        series.append(
            {
                "id": doc.row_id(row),
                "disp": disp,
                "cite_ok": cite_ok,
                "years_ok": years_ok,
                "destroy_after": destroy_text,
                "eligible": cut_ok,
            }
        )
    return {
        "as_of": as_of.isoformat(),
        "series": series,
        "temporary": temporary,
        "permanent": permanent,
        "eligible": eligible,
        "long_schedule": long_schedule,
        "all_cites_ok": cites,
    }


def _solve_native(doc):
    hex_len = _int(doc.p("hex_len"), "hex_len")
    prefix = doc.p("prefix").strip()
    natives = []
    matched = 0
    duplicates = 0
    orphans = 0
    seen = set()
    for row in doc.rows:
        ext = row.get("e", "").strip().lower()
        digest = row.get("h", "").strip()
        bates = row.get("b", "").strip()
        ext_ok = ext in ("xlsx", "csv", "mp4")
        hash_ok = len(digest) == hex_len and HEX.match(digest) is not None
        duplicate = bool(bates) and bates in seen
        if duplicate:
            duplicates += 1
        if bates:
            seen.add(bates)
        else:
            orphans += 1
        bates_ok = bool(bates) and bates.startswith(prefix) and len(bates) > len(prefix) and not duplicate
        ok = ext_ok and hash_ok and bates_ok
        matched += 1 if ok else 0
        natives.append(
            {
                "id": doc.row_id(row),
                "ext": ext,
                "ext_ok": ext_ok,
                "hash_ok": hash_ok,
                "bates_ok": bates_ok,
            }
        )
    overall = duplicates == 0 and orphans == 0 and matched == len(natives)
    return {
        "hex_len": hex_len,
        "prefix": prefix,
        "natives": natives,
        "matched": matched,
        "duplicates": duplicates,
        "orphans": orphans,
        "overall": overall,
    }


def _solve_prongs(doc):
    minimum = _int(doc.p("minimum"), "minimum")
    canonical = ("public", "prior", "thirdparty", "indep", "order")
    found = set()
    extra = []
    prongs = []
    for row in doc.rows:
        keys = [key for key in row if key != "id"]
        if not keys:
            _fail("a prong row needs one exception key")
        prong = keys[0].strip().lower()
        present = _flag(row.get(prong), prong)
        known = prong in canonical
        if known and present:
            found.add(prong)
        if not known:
            extra.append(prong)
        prongs.append(
            {"id": doc.row_id(row), "prong": prong, "present": present, "known": known}
        )
    missing = sorted(set(canonical) - found)
    compliant = not missing and not extra and len(found) >= minimum
    return {
        "prongs": prongs,
        "found": len(found),
        "missing": missing,
        "extra": extra,
        "compliant": compliant,
    }


def _solve_mutual(doc):
    survival = _int(doc.p("survival"), "survival")
    residuals = _flag(doc.p("residuals"), "residuals")
    trigger = doc.p("trigger").strip().lower()
    if trigger not in ("return", "destroy", "either"):
        _fail("trigger must be return, destroy or either")
    sections = []
    obligated = 0
    for row in doc.rows:
        party = row.get("p", "").strip().lower()
        owed = _flag(row.get("on"), "on")
        obligated += 1 if owed else 0
        sections.append({"id": doc.row_id(row), "party": party, "obligated": owed})
    mutual = len(sections) == 2 and obligated == 2
    one_way = len(sections) == 2 and obligated == 1
    complete = (mutual or one_way) and survival > 0
    return {
        "sections": sections,
        "mutual": mutual,
        "one_way": one_way,
        "survival": survival,
        "residuals": residuals,
        "trigger": trigger,
        "complete": complete,
    }


def _solve_concession(doc):
    cap = _int(doc.p("cap"), "cap")
    positions = []
    net = 0
    regressions = 0
    bad = 0
    for row in doc.rows:
        seq = [_int(row.get(key), key) for key in ("a", "b", "c", "d")]
        fallback = _int(row.get("f"), "f")
        monotonic = all(seq[index] <= seq[index + 1] for index in range(len(seq) - 1))
        if not monotonic:
            regressions += 1
        for value in seq:
            if value < 0 or value > cap:
                bad += 1
        if fallback < 0 or fallback > cap:
            bad += 1
        final = seq[-1]
        within = final <= fallback
        net += final - seq[0]
        positions.append(
            {
                "id": doc.row_id(row),
                "delta": final - seq[0],
                "final": final,
                "monotonic": monotonic,
                "within_fallback": within,
            }
        )
    converged = regressions == 0 and bad == 0 and all(item["within_fallback"] for item in positions)
    return {
        "positions": positions,
        "net": net,
        "regressions": regressions,
        "converged": converged,
    }


def _solve_nepa(doc):
    comment = _int(doc.p("comment"), "comment")
    cooling = _int(doc.p("cooling"), "cooling")
    noa = _date(doc.date, "date")
    milestones = [{"id": "NOA", "event": "NOA", "date": noa.isoformat()}]
    events = {}
    for row in doc.rows:
        event = row.get("e", "").strip().upper()
        day = _date(row.get("d"), "d")
        events[event] = day
        milestones.append({"id": doc.row_id(row), "event": event, "date": day.isoformat()})
    for needed in ("DEIS", "FEIS", "ROD"):
        if needed not in events:
            _fail("the milestone list is incomplete")
    deis = events["DEIS"]
    feis = events["FEIS"]
    rod = events["ROD"]
    comment_end = _add_days(deis, comment)
    rod_earliest = _add_days(feis, cooling)
    feis_ok = feis >= comment_end
    order_ok = noa <= deis <= feis <= rod and feis_ok and rod >= rod_earliest
    shortfall = max(0, (comment_end - feis).days) + max(0, (rod_earliest - rod).days)
    return {
        "milestones": milestones,
        "comment_end": comment_end.isoformat(),
        "rod_earliest": rod_earliest.isoformat(),
        "feis_ok": feis_ok,
        "order_ok": order_ok,
        "shortfall_days": shortfall,
    }


def _solve_nice(doc):
    fee = _dec(doc.p("fee"), "fee")
    max_class = _int(doc.p("max_class"), "max_class")
    goods = []
    classes = set()
    bad = 0
    for row in doc.rows:
        cls = _int(row.get("k"), "k")
        manual = _flag(row.get("m"), "m")
        valid = 1 <= cls <= max_class
        if valid:
            classes.add(cls)
        else:
            bad += 1
        goods.append({"id": doc.row_id(row), "class": cls, "valid": valid, "manual": manual})
    fees = fee * Decimal(len(classes))
    return {"goods": goods, "fees": _money(fees), "classes": len(classes), "bad": bad}


def _solve_nis2(doc):
    early = _int(doc.p("early"), "early")
    notify = _int(doc.p("notify"), "notify")
    incidents = []
    for row in doc.rows:
        aware = _stamp(row.get("t"), "t")
        incidents.append(
            {
                "id": doc.row_id(row),
                "early": _stamp_text(aware + timedelta(hours=early)),
                "notify": _stamp_text(aware + timedelta(hours=notify)),
                "final": _stamp_text(_add_months_stamp(aware, 1)),
            }
        )
    return {"incidents": incidents, "count": len(incidents)}


def _solve_nist_baseline(doc):
    level = doc.p("level").strip().lower()
    ranks = {"low": 1, "moderate": 2, "high": 3}
    if level not in ranks:
        _fail("level must be low, moderate or high")
    ids = set(doc.row_id(row) for row in doc.rows)
    catalog = []
    included = 0
    missing = []
    ok = True
    for row in doc.rows:
        tier = row.get("tier", "").strip().lower()
        if tier not in ranks:
            _fail("tier must be low, moderate or high")
        inside = ranks[tier] <= ranks[level]
        odp_ok = _flag(row.get("odp"), "odp")
        inherit = row.get("inh", "none").strip()
        inherit_ok = inherit.lower() in ("none", "") or inherit in ids
        if not inherit_ok:
            missing.append(inherit)
        if inside:
            included += 1
            ok = ok and odp_ok and inherit_ok
        catalog.append(
            {
                "id": doc.row_id(row),
                "included": inside,
                "odp_ok": odp_ok,
                "inherit_ok": inherit_ok,
            }
        )
    coverage = _num(Decimal(included) / Decimal(len(doc.rows)), 4)
    return {
        "level": level,
        "catalog": catalog,
        "coverage": coverage,
        "missing_refs": sorted(set(missing)),
        "compliant": included > 0 and ok,
    }


def _solve_csf(doc):
    span = _int(doc.p("span"), "span")
    functions = ("GV", "ID", "PR", "DE", "RS", "RC")
    subcats = []
    total = 0
    valid = True
    seen = set()
    widest = ""
    widest_delta = -1
    for row in doc.rows:
        func = row.get("f", "").strip().upper()
        current = _int(row.get("c"), "c")
        aim = _int(row.get("a"), "a")
        if func not in functions or not 1 <= current <= span or not 1 <= aim <= span:
            valid = False
        seen.add(func)
        delta = max(0, aim - current)
        total += delta
        ident = doc.row_id(row)
        if delta > widest_delta or (delta == widest_delta and (widest == "" or ident < widest)):
            widest = ident
            widest_delta = delta
        subcats.append({"id": ident, "func": func, "delta": delta})
    return {
        "subcats": subcats,
        "widest": widest,
        "widest_delta": widest_delta,
        "gap_total": total,
        "functions": len(seen),
        "all_valid": valid,
    }


def _solve_board(doc):
    vendor_cap = _dec(doc.p("vendor_cap"), "vendor_cap")
    seats = _int(doc.p("seats"), "seats")
    directors = []
    independent = 0
    for row in doc.rows:
        paid = _dec(row.get("p"), "p")
        vendor = _dec(row.get("v"), "v")
        family = _flag(row.get("f"), "f")
        clean = paid == ZERO and vendor < vendor_cap and not family
        independent += 1 if clean else 0
        directors.append({"id": doc.row_id(row), "independent": clean})
    majority = independent * 2 > seats
    ratio = _num(Decimal(independent) / Decimal(seats), 4) if seats > 0 else "0.0000"
    return {
        "directors": directors,
        "independent": independent,
        "seats": seats,
        "majority": majority,
        "ratio": ratio,
    }


def _solve_nonsolicit(doc):
    months = _int(doc.p("months"), "months")
    cap = _int(doc.p("cap"), "cap")
    banned = doc.p("banned").strip().lower()
    canonical = ("posting", "ads", "inbound")
    found = set()
    unknown = 0
    carveouts = []
    for row in doc.rows:
        carve = row.get("k", "").strip().lower()
        present = _flag(row.get("on"), "on")
        known = carve in canonical
        if known and present:
            found.add(carve)
        if not known:
            unknown += 1
        carveouts.append({"id": doc.row_id(row), "carve": carve, "present": present})
    posting_ok = "posting" in found
    compliant = 1 <= months <= cap and posting_ok and unknown == 0
    return {
        "months": months,
        "banned": banned,
        "carveouts": carveouts,
        "found": len(found),
        "posting_ok": posting_ok,
        "compliant": compliant,
    }


def _solve_novation(doc):
    effective = _date(doc.date, "date")
    release = doc.p("release").strip().lower()
    if release not in ("prior", "all", "none"):
        _fail("release must be prior, all or none")
    wanted = ("assignor", "assignee", "obligor")
    counts = {role: 0 for role in wanted}
    names = {role: "none" for role in wanted}
    parties = []
    for row in doc.rows:
        role = row.get("r", "").strip().lower()
        name = row.get("n", "").strip()
        if role in counts:
            counts[role] += 1
            names[role] = name
        parties.append({"id": doc.row_id(row), "role": role, "name": name})
    complete = all(counts[role] == 1 for role in wanted) and len(parties) == 3
    return {
        "parties": parties,
        "assignor": names["assignor"],
        "assignee": names["assignee"],
        "obligor": names["obligor"],
        "effective": effective.isoformat(),
        "release": release,
        "complete": complete,
    }


def _solve_dose(doc):
    limit = _int(doc.p("limit"), "limit")
    preg_limit = _int(doc.p("preg_limit"), "preg_limit")
    workers = []
    over = 0
    maximum = 0
    for row in doc.rows:
        total = 0
        for key in ("q1", "q2", "q3", "q4"):
            total += _int(row.get(key), key)
        cap = preg_limit if _flag(row.get("g"), "g") else limit
        within = total <= cap
        over += 0 if within else 1
        maximum = max(maximum, total)
        workers.append({"id": doc.row_id(row), "total": total, "cap": cap, "within": within})
    return {"workers": workers, "over": over, "max_total": maximum, "all_within": over == 0}


def _solve_ny_llc(doc):
    deadline_days = _int(doc.p("deadline"), "deadline")
    weeks = _int(doc.p("weeks"), "weeks")
    formation = _date(doc.date, "date")
    deadline = _add_days(formation, deadline_days)
    papers = []
    weeks_ok = True
    cert_ok = True
    for row in doc.rows:
        run = _int(row.get("w"), "w")
        consecutive = _flag(row.get("c"), "c")
        filed = _date(row.get("f"), "f")
        paper_ok = run >= weeks and consecutive
        weeks_ok = weeks_ok and paper_ok
        cert_ok = cert_ok and formation <= filed <= deadline
        papers.append(
            {
                "id": doc.row_id(row),
                "weeks": run,
                "ok": paper_ok,
                "filed": filed.isoformat(),
            }
        )
    compliant = len(papers) >= 2 and weeks_ok and cert_ok
    return {
        "papers": papers,
        "count": len(papers),
        "weeks_ok": weeks_ok,
        "cert_ok": cert_ok,
        "deadline": deadline.isoformat(),
        "compliant": compliant,
    }


def _solve_nydfs(doc):
    deadline = _date(doc.date, "date")
    minimum = _int(doc.p("minimum"), "minimum")
    required = ("mfa", "enc", "ciso", "pentest", "event72")
    present = set()
    controls = []
    for row in doc.rows:
        control = row.get("k", "").strip().lower()
        status = _flag(row.get("ok"), "ok")
        ok = control in required and status
        if ok:
            present.add(control)
        controls.append(
            {"id": doc.row_id(row), "control": control, "required": control in required, "ok": ok}
        )
    missing = sorted(set(required) - present)
    compliant = len(present) >= minimum and not missing
    return {
        "controls": controls,
        "present": len(present),
        "missing": missing,
        "compliant": compliant,
        "deadline": deadline.isoformat(),
    }


def _solve_ocg(doc):
    day_cap = _dec(doc.p("day_cap"), "day_cap")
    rate_cap = _dec(doc.p("rate_cap"), "rate_cap")
    approved = doc.p("approved").strip().upper()
    clerical = ("A101", "A102", "A103")
    groups = {}
    parsed = []
    for row in doc.rows:
        tk = row.get("k", "").strip().upper()
        day = row.get("d", "").strip()
        hours = _dec(row.get("h"), "h")
        rate = _dec(row.get("r"), "r")
        code = row.get("c", "").strip().upper()
        key = (tk, day)
        groups[key] = groups.get(key, ZERO) + hours
        parsed.append((row, tk, day, hours, rate, code))
    entries = []
    disallowed = ZERO
    allowed = ZERO
    flagged = 0
    for row, tk, day, hours, rate, code in parsed:
        flags = []
        if tk != approved:
            flags.append("timekeeper")
        if groups[(tk, day)] > day_cap:
            flags.append("day_cap")
        if code in clerical:
            flags.append("clerical")
        if rate > rate_cap:
            flags.append("rate")
        fee = hours * rate
        if flags:
            disallowed += fee
            flagged += 1
        else:
            allowed += fee
        entries.append(
            {
                "id": doc.row_id(row),
                "tk": tk,
                "hours": _num(hours, 2),
                "fee": _money(fee),
                "flags": flags,
            }
        )
    return {
        "entries": entries,
        "disallowed": _money(disallowed),
        "allowed": _money(allowed),
        "flagged": flagged,
    }


def _solve_ocr(doc):
    threshold = _dec(doc.p("threshold"), "threshold")
    min_words = _int(doc.p("min_words"), "min_words")
    pages = []
    queued = []
    low = 0
    blank = 0
    for row in doc.rows:
        words = _int(row.get("w"), "w")
        conf = _dec(row.get("c"), "c")
        reasons = []
        if conf < threshold:
            reasons.append("low_conf")
            low += 1
        if words < min_words:
            reasons.append("blank")
            blank += 1
        ident = doc.row_id(row)
        pages.append(
            {
                "id": ident,
                "words": words,
                "conf": _num(conf, 2),
                "reason": "+".join(reasons) if reasons else "ok",
            }
        )
        if reasons:
            queued.append((conf, ident))
    queued.sort(key=lambda item: (item[0], item[1]))
    return {
        "pages": pages,
        "queue": [item[1] for item in queued],
        "low": low,
        "blank": blank,
        "clean": not queued,
    }


def _solve_oem(doc):
    pct = _dec(doc.p("pct"), "pct")
    minimum = _int(doc.p("min_cents"), "min_cents")
    basis = doc.p("basis").strip().lower()
    if basis != "net":
        _fail("basis must be net")
    quarters = []
    annual = 0
    for row in doc.rows:
        net = _int(row.get("n"), "n")
        royalty = int((Decimal(net) * pct / Decimal(100)).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        annual += royalty
        quarters.append({"id": doc.row_id(row), "royalty_cents": royalty})
    met = annual >= minimum
    shortfall = 0 if met else minimum - annual
    return {
        "pct": _num(pct, 2),
        "quarters": quarters,
        "annual_cents": annual,
        "met": met,
        "shortfall_cents": shortfall,
    }


def _solve_ofac(doc):
    floor = _dec(doc.p("floor"), "floor")
    signoff = _flag(doc.p("signoff"), "signoff")
    alerts = []
    above = 0
    invalid = []
    for row in doc.rows:
        score = _dec(row.get("s"), "s")
        dispo = row.get("d", "").strip().lower()
        identifiers = _int(row.get("i"), "i")
        hit = score >= floor
        if hit:
            above += 1
        cleared = dispo == "cleared" and identifiers >= 2
        escalated = dispo == "escalated"
        ok = (not hit) or cleared or escalated
        if hit and not ok:
            invalid.append(doc.row_id(row))
        alerts.append({"id": doc.row_id(row), "above": hit, "ok": ok})
    return {
        "alerts": alerts,
        "above": above,
        "invalid": invalid,
        "signoff": signoff,
        "compliant": signoff and not invalid,
    }


SOLVERS = {
    "leg-nara-grs-retention-map": _solve_grs,
    "leg-native-slipsheet-parity": _solve_native,
    "leg-nda-five-exceptions-audit": _solve_prongs,
    "leg-nda-mutual-classifier": _solve_mutual,
    "leg-negotiation-concession-log": _solve_concession,
    "leg-nepa-eis-comment-window": _solve_nepa,
    "leg-nice-class-id-manual-map": _solve_nice,
    "leg-nis2-24h-72h-notice-calc": _solve_nis2,
    "leg-nist-800-53-baseline-lint": _solve_nist_baseline,
    "leg-nist-csf-2-tier-gap": _solve_csf,
    "leg-nonprofit-990-indep-board": _solve_board,
    "leg-nonsolicit-scope-extract": _solve_nonsolicit,
    "leg-novation-assignment-audit": _solve_novation,
    "leg-nrc-dose-limit-10cfr20": _solve_dose,
    "leg-ny-biennial-pub-llc-audit": _solve_ny_llc,
    "leg-nydfs-500-annual-cert": _solve_nydfs,
    "leg-ocg-billing-guidelines-qa": _solve_ocg,
    "leg-ocr-alto-lowconf-triage": _solve_ocr,
    "leg-oem-royalty-schedule": _solve_oem,
    "leg-ofac-sdn-disposition-audit": _solve_ofac,
}


def _digest(payload):
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def output_object(task_id, entity, day, result):
    payload = {"task_id": task_id, "entity": entity, "date": day, "result": result}
    return dict(payload, proof=_digest(payload))


def load_card(raw):
    if not isinstance(raw, str) or not raw.strip():
        _fail("the reply is empty")
    try:
        card = json.loads(raw)
    except ValueError:
        _fail("the reply is not valid JSON")
    if not isinstance(card, dict):
        _fail("the reply must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        _fail("the card must have only task_id and lines")
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        _fail("task_id is not one of the twenty listed values")
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        _fail("lines must be an array of two to sixteen lines")
    if not all(isinstance(line, str) for line in lines):
        _fail("every line must be a string")
    return task_id, lines


def render(raw):
    task_id, lines = load_card(raw)
    doc = parse_brief(lines, task_id)
    result = SOLVERS[task_id](doc)
    return output_object(task_id, doc.entity, doc.date, result)




# --- checker layer -----------------------------------------------------------

FIX_EMPTY = "FIX: the reply is empty"
FIX_JSON = "FIX: the reply is not valid JSON"
FIX_OBJECT = "FIX: the reply must be one JSON object"
FIX_KEYS = "FIX: the result must have exactly task_id, entity, date, result and proof"
FIX_TASK = "FIX: output task_id does not match the brief"
FIX_ENTITY = "FIX: entity must copy the brief header exactly"
FIX_DATE = "FIX: date must copy the brief header exactly"
FIX_RESULT = "FIX: result does not match the brief lines"
FIX_PROOF = "FIX: proof digest does not match the result"
FIX_BRIEF = "FIX: the brief lines cannot be read"
FIX_CASE = "FIX: the case has no usable brief and expected result"


def _issue(issues, message):
    if message not in issues:
        issues.append(message)


def _dec_value(value):
    return Decimal(str(value))


def _sum_values(values):
    total = ZERO
    for value in values:
        total += _dec_value(value)
    return total


def _brief_lines(case_input):
    if isinstance(case_input, str):
        text = case_input
    elif isinstance(case_input, (dict, list)):
        text = json.dumps(case_input, ensure_ascii=False)
    else:
        return []
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            card = json.loads(stripped)
        except ValueError:
            card = None
        if isinstance(card, dict) and isinstance(card.get("lines"), list):
            return [item for item in card["lines"] if isinstance(item, str)]
    return text.splitlines()


def _doc(case_input):
    return parse_brief(_brief_lines(case_input), None)


def check_runtime(case_input, output_text):
    """Rule-only FIX lines for a result that disagrees with the brief. Empty means pass."""
    text = output_text.strip() if isinstance(output_text, str) else ""
    if not text:
        return [FIX_EMPTY]
    try:
        obj = json.loads(text)
    except ValueError:
        return [FIX_JSON]
    if not isinstance(obj, dict):
        return [FIX_OBJECT]
    try:
        doc = _doc(case_input)
        task = doc.task
        if task not in SOLVERS:
            return [FIX_BRIEF]
        want = output_object(task, doc.entity, doc.date, SOLVERS[task](doc))
    except SkillError:
        return [FIX_BRIEF]
    issues = []
    if set(obj) != set(want):
        _issue(issues, FIX_KEYS)
    if obj.get("task_id") != task:
        _issue(issues, FIX_TASK)
    if obj.get("entity") != doc.entity:
        _issue(issues, FIX_ENTITY)
    if obj.get("date") != doc.date:
        _issue(issues, FIX_DATE)
    if obj.get("result") != want["result"]:
        _issue(issues, FIX_RESULT)
    if obj.get("proof") != want["proof"]:
        _issue(issues, FIX_PROOF)
    return issues


def _grade_core(obj, expected):
    issues = []
    for key in ("task_id", "entity", "date", "result", "proof"):
        if obj.get(key) != expected.get(key):
            _issue(issues, "FIX: " + key + " differs from the expected result")
    if set(obj) != set(expected):
        _issue(issues, "FIX: top-level keys differ from the expected result")
    return issues


def _grade_grs(obj, expected, doc):
    result = obj.get("result") or {}
    series = result.get("series") or []
    issues = []
    temporary = sum(1 for item in series if item.get("disp") == "T")
    permanent = sum(1 for item in series if item.get("disp") == "P")
    if result.get("temporary") != temporary or result.get("permanent") != permanent:
        _issue(issues, "FIX: temporary and permanent counts must follow the series flags")
    eligible = sum(1 for item in series if item.get("eligible"))
    if result.get("eligible") != eligible:
        _issue(issues, "FIX: eligible count must follow the series rows")
    for row in doc.rows:
        item = next((entry for entry in series if entry.get("id") == doc.row_id(row)), None)
        if item is None:
            _issue(issues, "FIX: every series row needs its identifier")
            continue
        if item.get("disp") == "T":
            want = _add_years(_date(row.get("cl"), "cl"), _int(row.get("y"), "y"))
            if item.get("destroy_after") != want.isoformat():
                _issue(issues, "FIX: a temporary destroy date must be closure plus retention years")
    return issues


def _grade_native(obj, expected, doc):
    result = obj.get("result") or {}
    natives = result.get("natives") or []
    issues = []
    if result.get("matched") != sum(1 for item in natives if item.get("ext_ok") and item.get("hash_ok") and item.get("bates_ok")):
        _issue(issues, "FIX: matched count must follow the three per-file checks")
    if result.get("overall") != (result.get("matched") == len(natives) and not result.get("duplicates") and not result.get("orphans")):
        _issue(issues, "FIX: overall flag must follow the parity tie-out")
    if int(result.get("duplicates", 0)) < 0 or int(result.get("orphans", 0)) < 0:
        _issue(issues, "FIX: duplicate and orphan counts cannot be negative")
    if int(result.get("hex_len", 0)) != _int(doc.p("hex_len"), "hex_len"):
        _issue(issues, "FIX: the hash length must copy the production terms")
    return issues


def _grade_prongs(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    canonical = ("public", "prior", "thirdparty", "indep", "order")
    present = set(
        item.get("prong") for item in result.get("prongs") or [] if item.get("present") and item.get("known")
    )
    if result.get("found") != len(present):
        _issue(issues, "FIX: found count must follow the present known prongs")
    if list(result.get("missing") or []) != sorted(set(canonical) - present):
        _issue(issues, "FIX: missing prongs must be the canonical prongs not present")
    if result.get("compliant") and not result.get("missing") and result.get("extra"):
        _issue(issues, "FIX: a compliant check has no missing or extra prong")
    return issues


def _grade_mutual(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    sections = result.get("sections") or []
    obligated = sum(1 for item in sections if item.get("obligated"))
    mutual = len(sections) == 2 and obligated == 2
    one_way = len(sections) == 2 and obligated == 1
    if result.get("mutual") != mutual:
        _issue(issues, "FIX: mutual flag must follow two obligated parties")
    if result.get("one_way") != one_way:
        _issue(issues, "FIX: one-way flag must follow one obligated party")
    if result.get("complete") and _int(result.get("survival"), "survival") <= 0:
        _issue(issues, "FIX: a complete classification needs a positive survival term")
    return issues


def _grade_concession(obj, expected, doc):
    result = obj.get("result") or {}
    positions = result.get("positions") or []
    issues = []
    if result.get("net") != sum(int(item.get("delta", 0)) for item in positions):
        _issue(issues, "FIX: net movement must sum the clause deltas")
    if result.get("regressions") != sum(1 for item in positions if not item.get("monotonic")):
        _issue(issues, "FIX: regression count must follow the stance monotonicity")
    if result.get("converged") and (result.get("regressions") or any(not item.get("within_fallback") for item in positions)):
        _issue(issues, "FIX: converged requires no regression and every final stance within fallback")
    return issues


def _grade_nepa(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    events = {}
    for item in result.get("milestones") or []:
        events[item.get("event")] = item.get("date")
    comment_end = _add_days(_date(events.get("DEIS"), "deis"), _int(doc.p("comment"), "comment")).isoformat()
    if result.get("comment_end") != comment_end:
        _issue(issues, "FIX: comment end must be the draft notice plus the comment window")
    rod_earliest = _add_days(_date(events.get("FEIS"), "feis"), _int(doc.p("cooling"), "cooling")).isoformat()
    if result.get("rod_earliest") != rod_earliest:
        _issue(issues, "FIX: record of decision earliest date must be the final notice plus the cooling period")
    if result.get("feis_ok") != (_date(events.get("FEIS"), "feis") >= _date(comment_end, "comment_end")):
        _issue(issues, "FIX: feis_ok must follow the 45-day comment window")
    if int(result.get("shortfall_days", 0)) < 0:
        _issue(issues, "FIX: shortfall days cannot be negative")
    return issues


def _grade_nice(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    goods = result.get("goods") or []
    classes = set(item.get("class") for item in goods if item.get("valid"))
    if result.get("classes") != len(classes):
        _issue(issues, "FIX: class count must follow the distinct valid classes")
    if _dec_value(result.get("fees")) != _dec_value(doc.p("fee")) * Decimal(len(classes)):
        _issue(issues, "FIX: fees must be the per-class fee times the distinct valid classes")
    return issues


def _grade_nis2(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    by_id = {doc.row_id(row): row for row in doc.rows}
    for item in result.get("incidents") or []:
        row = by_id.get(item.get("id"))
        if row is None:
            _issue(issues, "FIX: every incident needs its identifier")
            continue
        aware = _stamp(row.get("t"), "t")
        if item.get("early") != _stamp_text(aware + timedelta(hours=_int(doc.p("early"), "early"))):
            _issue(issues, "FIX: early warning must be awareness plus the early hours")
        if item.get("notify") != _stamp_text(aware + timedelta(hours=_int(doc.p("notify"), "notify"))):
            _issue(issues, "FIX: incident notification must be awareness plus the notify hours")
    return issues


def _grade_nist_baseline(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    catalog = result.get("catalog") or []
    included = sum(1 for item in catalog if item.get("included"))
    if len(catalog) != len(doc.rows):
        _issue(issues, "FIX: every catalog control needs one row")
    if _num(Decimal(included) / Decimal(len(doc.rows)), 4) != result.get("coverage"):
        _issue(issues, "FIX: coverage must be the included controls over all controls")
    ok = all((not item.get("included")) or (item.get("odp_ok") and item.get("inherit_ok")) for item in catalog)
    if result.get("compliant") != (included > 0 and ok):
        _issue(issues, "FIX: compliant must follow the included control parameters and refs")
    return issues


def _grade_csf(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    subcats = result.get("subcats") or []
    if result.get("gap_total") != sum(int(item.get("delta", 0)) for item in subcats):
        _issue(issues, "FIX: gap total must sum the subcategory deltas")
    deltas = [int(item.get("delta", 0)) for item in subcats]
    if deltas and result.get("widest_delta") != max(deltas):
        _issue(issues, "FIX: widest delta must be the largest subcategory gap")
    if result.get("functions") != len(set(item.get("func") for item in subcats)):
        _issue(issues, "FIX: function count must follow distinct function codes")
    return issues


def _grade_board(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    directors = result.get("directors") or []
    independent = sum(1 for item in directors if item.get("independent"))
    if result.get("independent") != independent:
        _issue(issues, "FIX: independent count must follow the director rows")
    if result.get("majority") != (independent * 2 > int(result.get("seats", 0))):
        _issue(issues, "FIX: majority must be a strict independent voting majority")
    if int(result.get("seats", 0)) > 0:
        want = _num(Decimal(independent) / Decimal(int(result.get("seats"))), 4)
        if result.get("ratio") != want:
            _issue(issues, "FIX: independent ratio must be independent directors over seats")
    return issues


def _grade_nonsolicit(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    canonical = ("posting", "ads", "inbound")
    found = set(
        item.get("carve") for item in result.get("carveouts") or [] if item.get("present") and item.get("carve") in canonical
    )
    if result.get("found") != len(found):
        _issue(issues, "FIX: found count must follow the present known carve-outs")
    if result.get("posting_ok") != ("posting" in found):
        _issue(issues, "FIX: posting_ok must follow the required carve-out")
    months = int(result.get("months", 0))
    if result.get("compliant") and not 1 <= months <= _int(doc.p("cap"), "cap"):
        _issue(issues, "FIX: compliant covenant months must sit inside the cap")
    return issues


def _grade_novation(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    parties = result.get("parties") or []
    if result.get("complete"):
        if len(parties) != 3:
            _issue(issues, "FIX: a complete novation has exactly three parties")
        for role in ("assignor", "assignee", "obligor"):
            if result.get(role) in ("", "none"):
                _issue(issues, "FIX: a complete novation names every role")
    if result.get("effective") != _date(doc.date, "date").isoformat():
        _issue(issues, "FIX: the effective date must copy the assignment terms")
    return issues


def _grade_dose(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    by_id = {doc.row_id(row): row for row in doc.rows}
    for item in result.get("workers") or []:
        row = by_id.get(item.get("id"))
        if row is None:
            _issue(issues, "FIX: every worker needs its identifier")
            continue
        total = 0
        for key in ("q1", "q2", "q3", "q4"):
            total += _int(row.get(key), key)
        if item.get("total") != total:
            _issue(issues, "FIX: the annual dose must sum the four quarterly readings")
        if item.get("within") != (total <= int(item.get("cap", 0))):
            _issue(issues, "FIX: the within flag must follow the applicable dose cap")
    if result.get("over") != sum(1 for item in result.get("workers") or [] if not item.get("within")):
        _issue(issues, "FIX: over count must follow the worker flags")
    return issues


def _grade_ny_llc(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    deadline = _add_days(_date(doc.date, "date"), _int(doc.p("deadline"), "deadline")).isoformat()
    if result.get("deadline") != deadline:
        _issue(issues, "FIX: the filing deadline must be formation plus the statutory days")
    if result.get("count") != len(result.get("papers") or []):
        _issue(issues, "FIX: the newspaper count must follow the paper rows")
    if result.get("compliant") and (int(result.get("count", 0)) < 2 or not result.get("weeks_ok") or not result.get("cert_ok")):
        _issue(issues, "FIX: compliant needs two consecutive papers and a timely certificate")
    return issues


def _grade_nydfs(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    controls = result.get("controls") or []
    present = set(item.get("control") for item in controls if item.get("ok"))
    if result.get("present") != len(present):
        _issue(issues, "FIX: present count must follow the evidenced controls")
    required = ("mfa", "enc", "ciso", "pentest", "event72")
    if list(result.get("missing") or []) != sorted(set(required) - present):
        _issue(issues, "FIX: missing controls must be the required controls not evidenced")
    if result.get("deadline") != _date(doc.date, "date").isoformat():
        _issue(issues, "FIX: the certification deadline must copy the filing terms")
    return issues


def _grade_ocg(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    entries = result.get("entries") or []
    if result.get("flagged") != sum(1 for item in entries if item.get("flags")):
        _issue(issues, "FIX: flagged count must follow the entry flags")
    total = _sum_values([item.get("fee") for item in entries])
    if abs(_dec_value(result.get("disallowed")) + _dec_value(result.get("allowed")) - total) > Decimal("0.01"):
        _issue(issues, "FIX: allowed plus disallowed fees must sum the entry fees")
    return issues


def _grade_ocr(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    pages = result.get("pages") or []
    queued = result.get("queue") or []
    low = sum(1 for item in pages if "low_conf" in str(item.get("reason", "")))
    blank = sum(1 for item in pages if "blank" in str(item.get("reason", "")))
    if result.get("low") != low or result.get("blank") != blank:
        _issue(issues, "FIX: low and blank counts must follow the page reasons")
    if result.get("clean") != (not queued):
        _issue(issues, "FIX: clean must follow an empty review queue")
    conf = {item.get("id"): item.get("conf") for item in pages}
    want = sorted((item_id for item_id in queued), key=lambda item_id: (conf.get(item_id, ""), item_id))
    if queued != want:
        _issue(issues, "FIX: the review queue must sort by confidence then identifier")
    return issues


def _grade_oem(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    quarters = result.get("quarters") or []
    annual = sum(int(item.get("royalty_cents", 0)) for item in quarters)
    if result.get("annual_cents") != annual:
        _issue(issues, "FIX: annual royalties must sum the quarterly royalties")
    minimum = _int(doc.p("min_cents"), "min_cents")
    if result.get("met") != (annual >= minimum):
        _issue(issues, "FIX: met must follow the annual minimum commitment")
    if result.get("shortfall_cents") != max(0, minimum - annual):
        _issue(issues, "FIX: shortfall cents must be the unmet minimum commitment")
    return issues


def _grade_ofac(obj, expected, doc):
    result = obj.get("result") or {}
    issues = []
    alerts = result.get("alerts") or []
    if result.get("above") != sum(1 for item in alerts if item.get("above")):
        _issue(issues, "FIX: above count must follow the screening scores")
    invalid = [item.get("id") for item in alerts if item.get("above") and not item.get("ok")]
    if list(result.get("invalid") or []) != invalid:
        _issue(issues, "FIX: the invalid list must name every unresolved hit above the floor")
    if result.get("compliant") != (bool(result.get("signoff")) and not invalid):
        _issue(issues, "FIX: compliant needs signoff and no invalid hit")
    return issues


GRADERS = {
    "leg-nara-grs-retention-map": _grade_grs,
    "leg-native-slipsheet-parity": _grade_native,
    "leg-nda-five-exceptions-audit": _grade_prongs,
    "leg-nda-mutual-classifier": _grade_mutual,
    "leg-negotiation-concession-log": _grade_concession,
    "leg-nepa-eis-comment-window": _grade_nepa,
    "leg-nice-class-id-manual-map": _grade_nice,
    "leg-nis2-24h-72h-notice-calc": _grade_nis2,
    "leg-nist-800-53-baseline-lint": _grade_nist_baseline,
    "leg-nist-csf-2-tier-gap": _grade_csf,
    "leg-nonprofit-990-indep-board": _grade_board,
    "leg-nonsolicit-scope-extract": _grade_nonsolicit,
    "leg-novation-assignment-audit": _grade_novation,
    "leg-nrc-dose-limit-10cfr20": _grade_dose,
    "leg-ny-biennial-pub-llc-audit": _grade_ny_llc,
    "leg-nydfs-500-annual-cert": _grade_nydfs,
    "leg-ocg-billing-guidelines-qa": _grade_ocg,
    "leg-ocr-alto-lowconf-triage": _grade_ocr,
    "leg-oem-royalty-schedule": _grade_oem,
    "leg-ofac-sdn-disposition-audit": _grade_ofac,
}


def check_grade(case, output_text):
    """FIX lines for a result that disagrees with the case expected card."""
    if not isinstance(case, dict):
        return [FIX_CASE]
    issues = check_runtime(case.get("input"), output_text)
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return issues + [FIX_CASE]
    text = output_text.strip() if isinstance(output_text, str) else ""
    try:
        obj = json.loads(text)
    except ValueError:
        return issues or [FIX_JSON]
    if not isinstance(obj, dict):
        return issues or [FIX_OBJECT]
    task = expected.get("task_id")
    if task not in GRADERS:
        return issues or [FIX_CASE]
    try:
        doc = _doc(case.get("input"))
    except SkillError:
        return issues or [FIX_BRIEF]
    for line in _grade_core(obj, expected):
        _issue(issues, line)
    try:
        extra = GRADERS[task](obj, expected, doc)
    except Exception:
        extra = [FIX_RESULT]
    for line in extra:
        _issue(issues, line)
    return issues


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    phase = ""
    if args and not args[0].startswith("-"):
        phase = args[0]
        args = args[1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    parsed = parser.parse_args(args)
    if not phase:
        phase = parsed.mode or ""
    if phase not in ("runtime", "grade"):
        print("FIX: phase must be runtime or grade")
        return 1
    try:
        case = json.loads(Path(parsed.case).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        print("FIX: the case file could not be read")
        return 1
    try:
        output = Path(parsed.output).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("FIX: the output file could not be read")
        return 1
    try:
        issues = check_runtime(case.get("input"), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: the output cannot be checked")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
