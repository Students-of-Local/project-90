#!/usr/bin/env python3
"""Deterministic transcript-first parser & renderer for n95-audio-01."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from typing import Any

_MAX_INT_DIGITS = 12
_VALID_QUALITIES = ("clear_speech", "no_speech_silence", "static_or_noise", "cut_off_incomplete")

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}

_CARRIERS = {"ups": "UPS", "fedex": "FedEx", "usps": "USPS", "dhl": "DHL"}
_UNITS = {
    "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb",
    "kg": "kg", "kgs": "kg", "kilo": "kg", "kilos": "kg", "kilogram": "kg", "kilograms": "kg",
}
_WF_MARKERS: tuple[tuple[str, str], ...] = (
    ("photo caption", "ops-omni-spoken-photo-caption-iptc"),
    ("retro card", "ops-omni-spoken-retro-items"),
    ("book highlight", "voice-book-highlights-note"),
    ("expense log", "voice-expense-log"),
    ("invoice draft", "voice-invoice-line-capture"),
    ("action item", "voice-memo-actions"),
    ("mileage trip", "voice-mileage-trip-log"),
    ("shipping manifest", "voice-shipping-manifest"),
    ("symptom log", "voice-symptom-timeline"),
)


def _clean_text(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip().lower()
    s = re.sub(r"^[\s,.:;!?\"']+|[\s,.:;!?\"']+$", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _is_clean_field(val: str, *, csv_safe: bool = False) -> bool:
    if not val or "," in val:
        return False
    if any(unicodedata.category(c) in ("Cc", "Cf") or c in ("\u2028", "\u2029") for c in val):
        return False
    if csv_safe and val[0] in ("=", "+", "-", "@"):
        return False
    return True


def _to_int(val: Any) -> int | None:
    if type(val) is bool or val is None:
        return None
    if type(val) is int:
        return val
    if type(val) is float and val.is_integer():
        return int(val)
    s = str(val).strip().lower().rstrip(",.;!?").replace("$", "")
    s = re.sub(r"\s+", " ", s).strip()
    if s in _NUM_WORDS:
        return _NUM_WORDS[s]
    if re.fullmatch(r"-?[0-9]{1,3}(?:,[0-9]{3}){0,3}", s):
        digits = s.replace(",", "")
        return int(digits) if len(digits.lstrip("-")) <= _MAX_INT_DIGITS else None
    if re.fullmatch(r"-?[0-9]{1,12}", s):
        return int(s)
    if re.fullmatch(r"-?[0-9]{1,12}\.0{1,6}", s):
        return int(s.split(".", 1)[0])
    return None


def _norm_iso_date(val: Any) -> str | None:
    s = _clean_text(val)
    m = re.fullmatch(r"([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})", s)
    if m:
        try:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        except ValueError:
            return None
    m2 = re.fullmatch(r"([a-z]+)\s+([0-9]{1,2})(?:st|nd|rd|th)?,?\s+([0-9]{4})", s)
    if m2 and m2.group(1) in _MONTHS:
        try:
            return datetime.date(int(m2.group(3)), _MONTHS[m2.group(1)], int(m2.group(2))).isoformat()
        except ValueError:
            return None
    return None


def _norm_time(val: Any) -> str | None:
    s = _clean_text(val)
    m = re.fullmatch(r"([0-9]{1,2})[:.\s]+([0-9]{2})(?:\s*(a\.?m\.?|p\.?m\.?))?", s)
    if not m:
        m = re.fullmatch(r"([0-9]{2})([0-9]{2})(?:\s*(a\.?m\.?|p\.?m\.?))?", s)
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    ap = (m.group(3) or "").replace(".", "")
    if ap:
        if not (1 <= hh <= 12) or not (0 <= mm <= 59):
            return None
        if ap == "pm" and hh < 12:
            hh += 12
        elif ap == "am" and hh == 12:
            hh = 0
        return f"{hh:02d}:{mm:02d}"
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return f"{hh:02d}:{mm:02d}"
    return None


def _parse_amount_cents(text: str) -> tuple[int, int] | None:
    s = text.strip()
    if not s or s.startswith("-") or re.search(r"(?:^|\s)-\s*\$?\s*[0-9]", s):
        return None
    m1 = re.fullmatch(r"\$?\s*([0-9]{1,3}(?:,[0-9]{3}){0,3}|[0-9]{1,9})\.([0-9]{1,2})\s*(?:dollars?)?", s, re.I)
    if m1:
        digits = m1.group(1).replace(",", "")
        if len(digits) > _MAX_INT_DIGITS:
            return None
        return int(digits), int(m1.group(2).ljust(2, "0"))
    m2 = re.fullmatch(r"\$?\s*([0-9]{1,9})\s+dollars?\s+(?:and\s+)?([0-9]{1,3})\s+cents?", s, re.I)
    if m2:
        c = int(m2.group(2))
        if not (0 <= c < 100):
            return None
        return int(m2.group(1)), c
    mc = re.fullmatch(r"([0-9]{1,9})\s+cents?", s, re.I)
    if mc:
        total_c = int(mc.group(1))
        return total_c // 100, total_c % 100
    m3 = re.fullmatch(r"\$?\s*([0-9]{1,3}(?:,[0-9]{3}){0,3}|[0-9]{1,9})\s*(?:dollars?)?", s, re.I)
    if m3:
        digits = m3.group(1).replace(",", "")
        if len(digits) > _MAX_INT_DIGITS:
            return None
        return int(digits), 0
    return None


def _refuse(wf: str) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "reason": "unintelligible_audio"}


def _invalid(wf: str, reason: str) -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": reason}


def _detect_workflow(heard: str) -> str:
    h = heard.lower()
    best_pos: int | None = None
    best_wf = "unknown"
    for phrase, wf in _WF_MARKERS:
        pos = h.find(phrase)
        if pos != -1 and (best_pos is None or pos < best_pos):
            best_pos = pos
            best_wf = wf
    return best_wf


_KW_PATTERNS: dict[str, re.Pattern[str]] = {
    "frame": re.compile(r"\bframe(?::\s*|\s+)"),
    "city": re.compile(r"\bcity(?::\s*|\s+)"),
    "date": re.compile(r"\bdate(?::\s*|\s+)"),
    "caption": re.compile(r"\bcaption(?::\s*|\s+)"),
    "column": re.compile(r"\b(?:column|col\.?)(?::\s*|\s+)"),
    "speaker": re.compile(r"\bspeaker(?::\s*|\s+)"),
    "owner": re.compile(r"\bowner(?::\s*|\s+)"),
    "note": re.compile(r"\bnotes?(?::\s*|\s+)"),
    "title": re.compile(r"\btitle(?::\s*|\s+)"),
    "chapter": re.compile(r"\bchapter(?::\s*|\s+)"),
    "page": re.compile(r"\bpage(?::\s*|\s+)"),
    "topic": re.compile(r"\btopic(?::\s*|\s+)"),
    "category": re.compile(r"\bcategory(?::\s*|\s+)"),
    "amount": re.compile(r"\bamount(?::\s*|\s+)"),
    "vendor": re.compile(r"\bvendor(?::\s*|\s+)"),
    "client": re.compile(r"\bclient(?::\s*|\s+)"),
    "hours": re.compile(r"\bhours?(?::\s*|\s+)"),
    "rate": re.compile(r"\brate(?::\s*|\s+)"),
    "materials": re.compile(r"\bmaterials(?::\s*|\s+)"),
    "due": re.compile(r"\bdue(?::\s*|\s+)|\bdo(?::\s*|\s+(?=[0-9]|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))"),
    "task": re.compile(r"\btask(?::\s*|\s+)"),
    "origin": re.compile(r"\bfrom(?::\s*|\s+)"),
    "dest": re.compile(r"\bto(?::\s*|\s+)"),
    "purpose": re.compile(r"\bpurpose(?::\s*|\s+)"),
    "start": re.compile(r"\bstart(?::\s*|\s+)"),
    "end": re.compile(r"\bend(?::\s*|\s+)|\band(?::\s*|\s+(?=[0-9]))"),
    "order": re.compile(r"\border(?::\s*|\s+)"),
    "boxes": re.compile(r"\bboxes(?::\s*|\s+)"),
    "weight": re.compile(r"\bweight(?::\s*|\s+)"),
    "carrier": re.compile(r"\bcarrier(?::\s*|\s+)"),
    "time": re.compile(r"\btime(?::\s*|\s+)"),
    "severity": re.compile(r"\bseverity(?::\s*|\s+)"),
    "sym_note": re.compile(r"\b(?:notes?|symptoms?)(?::\s*|\s+)"),
}


def _extract_fields(text: str, specs: tuple[tuple[str, str], ...]) -> dict[str, str] | None:
    """Segment sequential keyword-labeled raw field values directly to the next field keyword.

    Preserves internal periods (`St. Louis`, `Dr. Sarah`), commas (`$1,250.50`), decimals (`2.5`),
    and mid-field corrections (`$24.50; actually $240.50`) so strict fullmatch parsers validate
    the entire raw value without truncation or skipped gaps.
    """
    out: dict[str, str] = {}
    pos = 0
    n = len(specs)
    for i, (name, key) in enumerate(specs):
        kw_re = _KW_PATTERNS[key]
        m_kw = kw_re.search(text[pos:])
        if not m_kw:
            return None
        val_start = pos + m_kw.end()
        if i == n - 1:
            raw = text[val_start:]
            pos = len(text)
        else:
            next_kw_re = _KW_PATTERNS[specs[i + 1][1]]
            m_next = next_kw_re.search(text[val_start:])
            if not m_next:
                return None
            raw = text[val_start : val_start + m_next.start()]
            pos = val_start + m_next.start()
        out[name] = raw.lstrip(" \t\r\n").rstrip(" \t\r\n,.;")
    return out


def render_from_heard(heard: str, quality: str) -> dict[str, Any]:
    if quality in ("no_speech_silence", "static_or_noise") or not heard.strip():
        return _refuse("unknown")
    wf = _detect_workflow(heard)
    if quality != "clear_speech":
        return _refuse(wf)
    h = heard.strip()
    hl = h.lower()

    if wf == "ops-omni-spoken-photo-caption-iptc":
        f = _extract_fields(hl, (("frame", "frame"), ("city", "city"), ("date", "date"), ("caption", "caption")))
        if not f:
            return _refuse(wf)
        mf = re.fullmatch(r"(?:img[_\s]*)?([0-9]{1,3}(?:,[0-9]{3}){0,3}|[0-9]{1,12})", f["frame"].strip().lower().rstrip(",.;!?"))
        city = _clean_text(f["city"])
        iso = _norm_iso_date(f["date"])
        cap = _clean_text(f["caption"])
        if not mf or not (iso and _is_clean_field(city, csv_safe=True) and _is_clean_field(cap, csv_safe=True)):
            return _refuse(wf)
        digits = mf.group(1).replace(",", "")
        if not digits or len(digits) > _MAX_INT_DIGITS:
            return _refuse(wf)
        fid = f"IMG_{digits}"
        return {"task_id": wf, "status": "valid", "frame_id": fid, "city": city, "date": iso, "caption": cap, "iptc_csv": f"{fid},{city},{iso},{cap}"}

    if wf == "ops-omni-spoken-retro-items":
        f = _extract_fields(
            hl,
            (
                ("column", "column"),
                ("speaker", "speaker"),
                ("owner", "owner"),
                ("note", "note"),
            ),
        )
        if not f:
            mcol = re.search(r"\b(went[\s_]+well|improves?|actions?)(?=[,.;\s]+speaker\b)", hl)
            if not mcol:
                return _refuse(wf)
            rest = _extract_fields(hl[mcol.end(1) :], (("speaker", "speaker"), ("owner", "owner"), ("note", "note")))
            if not rest:
                return _refuse(wf)
            f = {"column": mcol.group(1), **rest}
        col_raw = _clean_text(f["column"]).replace(" ", "_").replace("-", "_")
        col_map = {
            "went_well": "went_well", "well": "went_well", "wentwell": "went_well",
            "improve": "improve", "improves": "improve",
            "action": "action", "actions": "action",
        }
        col = col_map.get(col_raw)
        speaker, owner, note = _clean_text(f["speaker"]), _clean_text(f["owner"]), _clean_text(f["note"])
        if not col or not (_is_clean_field(speaker) and _is_clean_field(owner) and _is_clean_field(note)):
            return _refuse(wf)
        return {"task_id": wf, "status": "valid", "column": col, "speaker": speaker, "owner": owner, "note": note}

    if wf == "voice-book-highlights-note":
        f = _extract_fields(
            hl,
            (("title", "title"), ("chapter", "chapter"), ("page", "page"), ("topic", "topic"), ("note", "note")),
        )
        if not f:
            return _refuse(wf)
        title = _clean_text(f["title"])
        ch, pg = _to_int(f["chapter"]), _to_int(f["page"])
        topic = _clean_text(f["topic"])
        note = _clean_text(f["note"])
        if ch is None or pg is None or ch <= 0 or pg <= 0 or topic not in ("history", "nature", "science", "leadership", "faith") or not (_is_clean_field(title) and _is_clean_field(note)):
            return _refuse(wf)
        return {"task_id": wf, "status": "valid", "title": title, "chapter": ch, "page": pg, "topic": topic, "note": note}

    if wf == "voice-expense-log":
        f = _extract_fields(
            hl,
            (("date", "date"), ("category", "category"), ("amount", "amount"), ("vendor", "vendor")),
        )
        if not f:
            return _refuse(wf)
        iso = _norm_iso_date(f["date"])
        cat = _clean_text(f["category"])
        ac_pair = _parse_amount_cents(f["amount"])
        vendor = _clean_text(f["vendor"])
        if not (iso and ac_pair and _is_clean_field(vendor, csv_safe=True)) or cat not in ("meals", "travel", "office", "software", "supplies"):
            return _refuse(wf)
        d, c = ac_pair
        usd = f"{d}.{c:02d}"
        return {"task_id": wf, "status": "valid", "date": iso, "category": cat, "amount_cents": d * 100 + c, "amount_usd": usd, "vendor": vendor, "csv_row": f"{iso},{cat},{usd},{vendor}"}

    if wf == "voice-invoice-line-capture":
        f = _extract_fields(
            hl,
            (("client", "client"), ("hours", "hours"), ("rate", "rate"), ("materials", "materials")),
        )
        if not f:
            return _refuse(wf)
        client = _clean_text(f["client"])
        hours, rate, mats = _to_int(f["hours"]), _to_int(f["rate"]), _to_int(f["materials"])
        if not _is_clean_field(client) or hours is None or rate is None or mats is None or hours <= 0 or rate <= 0 or mats < 0:
            return _refuse(wf)
        labor = hours * rate
        return {"task_id": wf, "status": "valid", "client": client, "hours": hours, "rate_usd": rate, "labor_usd": labor, "materials_usd": mats, "total_usd": labor + mats}

    if wf == "voice-memo-actions":
        f = _extract_fields(hl, (("owner", "owner"), ("due", "due"), ("task", "task")))
        if not f:
            return _refuse(wf)
        owner = _clean_text(f["owner"])
        due = _norm_iso_date(f["due"])
        task = _clean_text(f["task"])
        if not (due and _is_clean_field(owner) and _is_clean_field(task)):
            return _refuse(wf)
        return {"task_id": wf, "status": "valid", "owner": owner, "due_date": due, "task": task, "ics_summary": f"{task} (due {due})"}

    if wf == "voice-mileage-trip-log":
        f = _extract_fields(
            hl,
            (("date", "date"), ("origin", "origin"), ("dest", "dest"), ("purpose", "purpose"), ("start", "start"), ("end", "end")),
        )
        if not f:
            return _refuse(wf)
        iso = _norm_iso_date(f["date"])
        og, ds = _clean_text(f["origin"]), _clean_text(f["dest"])
        purp = _clean_text(f["purpose"])
        s0, e0 = _to_int(f["start"]), _to_int(f["end"])
        if not (iso and _is_clean_field(og, csv_safe=True) and _is_clean_field(ds, csv_safe=True)) or purp not in ("client", "delivery", "training", "site") or s0 is None or e0 is None or s0 < 0 or e0 <= s0:
            return _refuse(wf)
        miles = e0 - s0
        return {"task_id": wf, "status": "valid", "date": iso, "origin": og, "destination": ds, "purpose": purp, "start_odo": s0, "end_odo": e0, "miles": miles, "csv_row": f"{iso},{og},{ds},{purp},{miles}"}

    if wf == "voice-shipping-manifest":
        f = _extract_fields(
            hl,
            (("order", "order"), ("boxes", "boxes"), ("weight", "weight"), ("carrier", "carrier")),
        )
        if not f:
            return _refuse(wf)
        oid, boxes = _to_int(f["order"]), _to_int(f["boxes"])
        mw = re.fullmatch(r"([a-z0-9.,]+)[,\s]*(pounds?|lbs?|kilograms?|kilos?|kgs?)", f["weight"].strip().lower().rstrip(",.;!?"))
        mc = re.fullmatch(r"(u[\s.\-]*p[\s.\-]*s|fed[\s.\-]*ex|u[\s.\-]*s[\s.\-]*p[\s.\-]*s|d[\s.\-]*h[\s.\-]*l)", _clean_text(f["carrier"]))
        if not mw or not mc:
            return _refuse(wf)
        wt = _to_int(mw.group(1))
        unit = _UNITS.get(mw.group(2))
        carrier = _CARRIERS.get(re.sub(r"[\s.\-]", "", mc.group(1)))
        if oid is None or boxes is None or wt is None or oid <= 0 or boxes <= 0 or wt <= 0 or not unit or not carrier:
            return _refuse(wf)
        return {"task_id": wf, "status": "valid", "order_id": oid, "boxes": boxes, "weight": wt, "unit": unit, "carrier": carrier, "csv_row": f"{oid},{boxes},{wt},{unit},{carrier}"}

    if wf == "voice-symptom-timeline":
        f = _extract_fields(
            hl,
            (("date", "date"), ("time", "time"), ("severity", "severity"), ("note", "sym_note")),
        )
        if not f:
            return _refuse(wf)
        iso = _norm_iso_date(f["date"])
        tm = _norm_time(f["time"])
        sev = _to_int(f["severity"])
        note = _clean_text(f["note"])
        if not (iso and tm and _is_clean_field(note, csv_safe=True)) or sev is None or not (1 <= sev <= 10):
            return _refuse(wf)
        return {"task_id": wf, "status": "valid", "date": iso, "time": tm, "severity": sev, "note": note, "csv_row": f"{iso},{tm},{sev},{note}"}

    if wf == "unknown":
        return _invalid("unknown", f"unrecognized_workflow:{h[:32]}")
    return _refuse(wf)


def _parse_pairs_unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate field {k}")
        out[k] = v
    return out


def _forbid_nonfinite(tok: str) -> Any:
    raise ValueError(f"non-finite JSON constant {tok}")


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "--input":
        if len(sys.argv) < 3:
            print("FIX: missing --input path")
            return 1
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            raw = fh.read().strip()
    else:
        raw = sys.stdin.read().strip()
    if not raw:
        print("FIX: empty input")
        return 1
    try:
        data = json.loads(raw, object_pairs_hook=_parse_pairs_unique, parse_constant=_forbid_nonfinite)
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"FIX: malformed JSON ({exc})")
        return 1
    if not isinstance(data, dict) or set(data.keys()) != {"heard", "quality"}:
        print("FIX: input must be a JSON object with exact keys heard and quality")
        return 1
    heard, quality = data["heard"], data["quality"]
    if type(heard) is not str:
        print("FIX: heard must be a string")
        return 1
    if type(quality) is not str or quality not in _VALID_QUALITIES:
        print(f"FIX: quality must be one of {_VALID_QUALITIES}")
        return 1
    print(json.dumps(render_from_heard(heard, quality), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
