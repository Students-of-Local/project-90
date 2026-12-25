#!/usr/bin/env python3
"""Deterministic renderer for calendar-ics."""
from __future__ import annotations
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "calendar-ics": "calendar-ics",
  "emergency-contact-card": "emergency-contact-card",
  "file-rename-plan": "file-rename-plan",
  "folder-sort-rules": "folder-sort-rules",
  "gift-budget-tracker": "gift-budget-tracker",
  "grocery-list-merge": "grocery-list-merge",
  "home-inventory-insure": "home-inventory-insure",
  "library-due-date-ics": "library-due-date-ics",
  "meal-plan-macro-sum": "meal-plan-macro-sum",
  "moving-truck-volume-calc": "moving-truck-volume-calc",
  "ops-home-aquaponics-water-topoff": "ops-home-aquaponics-water-topoff",
  "ops-home-babysitter-care-sheet": "ops-home-babysitter-care-sheet",
  "ops-home-dog-boarding-pack-list": "ops-home-dog-boarding-pack-list",
  "ops-home-eldercare-med-pillbox": "ops-home-eldercare-med-pillbox",
  "ops-home-estate-contact-asset-map": "ops-home-estate-contact-asset-map",
  "ops-home-firewood-cord-volume": "ops-home-firewood-cord-volume",
  "ops-home-garden-seed-frost-plan": "ops-home-garden-seed-frost-plan",
  "ops-home-generator-load-plan": "ops-home-generator-load-plan",
  "ops-home-home-gym-rack-clearance": "ops-home-home-gym-rack-clearance",
  "ops-home-home-paint-gallon-calc": "ops-home-home-paint-gallon-calc"
}
REQ_FIELDS = {
  "calendar-ics": [
    "event_text"
  ],
  "emergency-contact-card": [
    "contacts_raw"
  ],
  "file-rename-plan": [
    "files_raw",
    "style"
  ],
  "folder-sort-rules": [
    "files_raw",
    "rules_raw"
  ],
  "gift-budget-tracker": [
    "people_cnt",
    "spent_cents",
    "cap_cents"
  ],
  "grocery-list-merge": [
    "items_raw"
  ],
  "home-inventory-insure": [
    "items_raw",
    "limit_cents"
  ],
  "library-due-date-ics": [
    "receipt_text",
    "remind_days"
  ],
  "meal-plan-macro-sum": [
    "prot_g",
    "carb_g",
    "fat_g",
    "kcal_cap"
  ],
  "moving-truck-volume-calc": [
    "furn_cf",
    "boxes_cnt",
    "box_cf",
    "truck_cf"
  ],
  "ops-home-aquaponics-water-topoff": [
    "tank_l",
    "evap_l",
    "feed_g",
    "bed_m2"
  ],
  "ops-home-babysitter-care-sheet": [
    "kids_raw",
    "ice_phone"
  ],
  "ops-home-dog-boarding-pack-list": [
    "nights",
    "cups_day",
    "doses_day"
  ],
  "ops-home-eldercare-med-pillbox": [
    "rx_raw"
  ],
  "ops-home-estate-contact-asset-map": [
    "assets_raw"
  ],
  "ops-home-firewood-cord-volume": [
    "len_ft",
    "ht_ft",
    "wid_ft",
    "mbtu_cord"
  ],
  "ops-home-garden-seed-frost-plan": [
    "last_frost",
    "packets_raw"
  ],
  "ops-home-generator-load-plan": [
    "gen_run",
    "gen_surge",
    "app_run",
    "app_surge"
  ],
  "ops-home-home-gym-rack-clearance": [
    "room_in",
    "bar_in",
    "rack_in",
    "ceil_in"
  ],
  "ops-home-home-paint-gallon-calc": [
    "wall_sf",
    "open_sf",
    "coats",
    "gal_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "calendar-ics": [
    "event_text"
  ],
  "emergency-contact-card": [
    "contacts_raw"
  ],
  "file-rename-plan": [
    "files_raw",
    "style"
  ],
  "folder-sort-rules": [
    "files_raw",
    "rules_raw"
  ],
  "gift-budget-tracker": [
    "cap_cents",
    "people_cnt",
    "spent_cents"
  ],
  "grocery-list-merge": [
    "items_raw"
  ],
  "home-inventory-insure": [
    "items_raw",
    "limit_cents"
  ],
  "library-due-date-ics": [
    "receipt_text",
    "remind_days"
  ],
  "meal-plan-macro-sum": [
    "carb_g",
    "fat_g",
    "kcal_cap",
    "prot_g"
  ],
  "moving-truck-volume-calc": [
    "box_cf",
    "boxes_cnt",
    "furn_cf",
    "truck_cf"
  ],
  "ops-home-aquaponics-water-topoff": [
    "bed_m2",
    "evap_l",
    "feed_g",
    "tank_l"
  ],
  "ops-home-babysitter-care-sheet": [
    "ice_phone",
    "kids_raw"
  ],
  "ops-home-dog-boarding-pack-list": [
    "cups_day",
    "doses_day",
    "nights"
  ],
  "ops-home-eldercare-med-pillbox": [
    "rx_raw"
  ],
  "ops-home-estate-contact-asset-map": [
    "assets_raw"
  ],
  "ops-home-firewood-cord-volume": [
    "ht_ft",
    "len_ft",
    "mbtu_cord",
    "wid_ft"
  ],
  "ops-home-garden-seed-frost-plan": [
    "last_frost",
    "packets_raw"
  ],
  "ops-home-generator-load-plan": [
    "app_run",
    "app_surge",
    "gen_run",
    "gen_surge"
  ],
  "ops-home-home-gym-rack-clearance": [
    "bar_in",
    "ceil_in",
    "rack_in",
    "room_in"
  ],
  "ops-home-home-paint-gallon-calc": [
    "coats",
    "gal_cents",
    "open_sf",
    "wall_sf"
  ]
}.items()}
CSV_MODES = {}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    ROUTES = {
        "cal_ics": "calendar-ics",
        "ice_card": "emergency-contact-card",
        "file_rename": "file-rename-plan",
        "folder_sort": "folder-sort-rules",
        "gift_budget": "gift-budget-tracker",
    }

    def fn_render_cal_ics(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["event_text"], 200)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if k in kv or not k or not v:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if not {"title", "date", "start", "end"}.issubset(kv) or not set(kv).issubset({"title", "date", "start", "end", "loc", "alarm_min"}):
            return u.inv(tid, "bad_input")
        dt = u.parse_date(kv["date"])
        st, en = kv["start"], kv["end"]
        if dt is None or len(st) != 4 or len(en) != 4 or not (u.digits(st) and u.digits(en)):
            return u.inv(tid, "bad_input")
        sh, sm = int(st[:2]), int(st[2:])
        eh, em = int(en[:2]), int(en[2:])
        if sh > 23 or sm > 59 or eh > 23 or em > 59:
            return u.inv(tid, "bad_input")
        s_min = sh * 60 + sm
        e_min = eh * 60 + em
        if e_min <= s_min:
            return u.inv(tid, "bad_input")
        alm = 0
        if "alarm_min" in kv:
            if not u.digits(kv["alarm_min"]):
                return u.inv(tid, "bad_input")
            alm = int(kv["alarm_min"])
            if alm > 1440:
                return u.inv(tid, "bad_input")
        def _esc(s):
            return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
        ymd = dt.isoformat().replace("-", "")
        dtstart = f"{ymd}T{st}00Z"
        dtend = f"{ymd}T{en}00Z"
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//P90//Cal//EN",
            "BEGIN:VEVENT",
            f"UID:{ymd}-{st}@p90.local",
            f"DTSTART:{dtstart}",
            f"DTEND:{dtend}",
            f"SUMMARY:{_esc(kv['title'])}",
        ]
        if "loc" in kv:
            lines.append(f"LOCATION:{_esc(kv['loc'])}")
        if alm > 0:
            lines.extend(["BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:-PT{alm}M", "END:VALARM"])
        lines.extend(["END:VEVENT", "END:VCALENDAR"])
        out = {
            "task_id": tid,
            "status": "valid",
            "summary": kv["title"],
            "dtstart": dtstart,
            "dtend": dtend,
            "dur_min": e_min - s_min,
            "has_alarm": alm > 0,
            "ics_lines": lines,
        }
        return out

    def fn_render_ice_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["contacts_raw"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        cards = []
        miss_p = 0
        miss_pol = 0
        for rec in raw.split("|"):
            parts = [x.strip() for x in rec.split(";")]
            if len(parts) != 4 or not parts[0] or not parts[1] or not parts[2] or not parts[3]:
                return u.inv(tid, "bad_input")
            role, name, phone, pol = parts
            if phone.lower() == "none":
                miss_p += 1
                phone_out = "none"
            else:
                if not all(("0" <= c <= "9") or c in "-+()" or c == " " for c in phone) or sum(("0" <= c <= "9") for c in phone) < 7:
                    return u.inv(tid, "bad_input")
                phone_out = phone
            if pol.lower() == "none":
                miss_pol += 1
                pol_out = "none"
            else:
                pol_out = pol
            cards.append({"role": role, "name": name, "phone": phone_out, "policy": pol_out})
        if not cards:
            return u.inv(tid, "bad_input")
        cards.sort(key=lambda c: (c["role"], c["name"]))
        return {
            "task_id": tid,
            "status": "valid",
            "contact_count": len(cards),
            "miss_phones": miss_p,
            "miss_policies": miss_pol,
            "ice_cards": cards,
            "card_ready": miss_p == 0 and miss_pol == 0,
        }
    def fn_render_file_rename(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["files_raw"], 210)
        style = d["style"]
        if raw is None or style not in ("snake", "kebab"):
            return u.inv(tid, "bad_input")
        sep = "_" if style == "snake" else "-"
        names = [x.strip() for x in raw.split("|")]
        if not names or any(not x or "/" in x or "\\" in x for x in names):
            return u.inv(tid, "bad_input")
        used = set()
        manifest = []
        renamed = 0
        collisions = 0
        for src in names:
            dot = src.rfind(".")
            if dot > 0:
                stem_raw, ext_raw = src[:dot], src[dot + 1:]
            else:
                stem_raw, ext_raw = src, ""
            buf = []
            prev_sep = True
            for ch in stem_raw.lower():
                if ("a" <= ch <= "z") or ("0" <= ch <= "9"):
                    buf.append(ch)
                    prev_sep = False
                elif not prev_sep:
                    buf.append(sep)
                    prev_sep = True
            stem = "".join(buf).strip(sep) or "file"
            ext = "".join(ch for ch in ext_raw.lower() if ("a" <= ch <= "z") or ("0" <= ch <= "9"))
            cand = f"{stem}.{ext}" if ext else stem
            if cand in used:
                collisions += 1
                n = 2
                while True:
                    alt = f"{stem}{sep}{n}.{ext}" if ext else f"{stem}{sep}{n}"
                    if alt not in used:
                        cand = alt
                        break
                    n += 1
            used.add(cand)
            if cand != src:
                renamed += 1
            manifest.append({"src": src, "dst": cand})
        out = {
            "task_id": tid,
            "status": "valid",
            "file_count": len(names),
            "renamed_count": renamed,
            "collisions_resolved": collisions,
            "manifest": manifest,
        }
        return out

    def fn_render_folder_sort(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        fraw = u.str_id(d["files_raw"], 200)
        rraw = u.str_id(d["rules_raw"], 200)
        if fraw is None or rraw is None:
            return u.inv(tid, "bad_input")
        rmap = {}
        for seg in rraw.split("|"):
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            ext, fld = seg.split("=", 1)
            ext, fld = ext.strip().lower(), fld.strip()
            if not ext or not fld or ext in rmap or "/" in fld or "\\" in fld:
                return u.inv(tid, "bad_input")
            rmap[ext] = fld
        files = [x.strip() for x in fraw.split(",")]
        if not files or any(not f or "/" in f or "\\" in f for f in files):
            return u.inv(tid, "bad_input")
        plan = []
        unmatched = []
        matched = 0
        for fn in files:
            dot = fn.rfind(".")
            ext = fn[dot + 1:].lower() if dot > 0 else ""
            if ext in rmap:
                matched += 1
                plan.append({"file": fn, "folder": rmap[ext]})
            else:
                unmatched.append(fn)
                plan.append({"file": fn, "folder": "Unsorted"})
        unmatched.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(files),
            "matched_count": matched,
            "unmatched_files": unmatched,
            "move_plan": plan,
            "all_routed": len(unmatched) == 0,
        }
    def fn_render_gift_budget(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pc = u.int_in(d["people_cnt"], 1, 500)
        sp = u.int_in(d["spent_cents"], 0, 100000000)
        cp = u.int_in(d["cap_cents"], 1, 100000000)
        if None in (pc, sp, cp):
            return u.inv(tid, "bad_input")
        rem = cp - sp
        avg = u.div_he(sp, pc)
        util_bps = u.div_he(sp * 10000, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cents": rem,
            "avg_cents": avg,
            "util_bps": util_bps,
            "under_cap": rem >= 0,
        }

    RENDER_FNS = {
        "calendar-ics": fn_render_cal_ics,
        "emergency-contact-card": fn_render_ice_card,
        "file-rename-plan": fn_render_file_rename,
        "folder-sort-rules": fn_render_folder_sort,
        "gift-budget-tracker": fn_render_gift_budget,
    }
    return RENDER_FNS


def _init_b1():
    from datetime import timedelta

    ROUTES = {
        "grocery_mrg": "grocery-list-merge",
        "home_inv_ins": "home-inventory-insure",
        "lib_due_ics": "library-due-date-ics",
        "meal_macros": "meal-plan-macro-sum",
        "move_truck": "moving-truck-volume-calc",
    }

    def fn_render_grocery_mrg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["items_raw"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        merged = {}
        raw_n = 0
        for rec in raw.split("|"):
            parts = [x.strip() for x in rec.split(";")]
            if len(parts) != 4 or not parts[0] or not parts[2] or not parts[3] or not u.digits(parts[1]):
                return u.inv(tid, "bad_input")
            qty = int(parts[1])
            if not (1 <= qty <= 999):
                return u.inv(tid, "bad_input")
            key = (parts[3].lower(), parts[0].lower(), parts[2].lower())
            merged[key] = merged.get(key, 0) + qty
            raw_n += 1
        if raw_n == 0:
            return u.inv(tid, "bad_input")
        alist = [{"aisle": a, "item": it, "qty": q, "unit": un} for (a, it, un), q in sorted(merged.items())]
        aisles = {x["aisle"] for x in alist}
        return {
            "task_id": tid,
            "status": "valid",
            "raw_count": raw_n,
            "merged_count": len(alist),
            "aisle_count": len(aisles),
            "aisle_list": alist,
        }
    def fn_render_home_inv_ins(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["items_raw"], 210)
        lim = u.int_in(d["limit_cents"], 1, 1000000000)
        if raw is None or lim is None:
            return u.inv(tid, "bad_input")
        by_room = {}
        icnt = 0
        tot = 0
        for rec in raw.split("|"):
            parts = [x.strip() for x in rec.split(";")]
            if len(parts) != 3 or not parts[0] or not parts[1] or not u.digits(parts[2]):
                return u.inv(tid, "bad_input")
            val = int(parts[2])
            if not (1 <= val <= 100000000):
                return u.inv(tid, "bad_input")
            rm = parts[0]
            if rm not in by_room:
                by_room[rm] = [0, 0]
            by_room[rm][0] += 1
            by_room[rm][1] += val
            icnt += 1
            tot += val
        if icnt == 0:
            return u.inv(tid, "bad_input")
        rtots = [{"room": rm, "items": cnt, "repl_cents": rc} for rm, (cnt, rc) in sorted(by_room.items())]
        gap = max(0, tot - lim)
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": icnt,
            "total_repl_cents": tot,
            "coverage_gap_cents": gap,
            "room_totals": rtots,
            "fully_insured": gap == 0,
        }
    def fn_render_lib_due_ics(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["receipt_text"], 210)
        rd = u.int_in(d["remind_days"], 1, 14)
        if raw is None or rd is None:
            return u.inv(tid, "bad_input")
        recs = []
        for entry in raw.split("|"):
            kv = {}
            for part in entry.split(";"):
                p = part.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if k in kv or not v:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"bk", "due", "ren"}:
                return u.inv(tid, "bad_input")
            due_d = u.parse_date(kv["due"])
            if due_d is None or not u.digits(kv["ren"]):
                return u.inv(tid, "bad_input")
            ren_n = int(kv["ren"])
            if ren_n > 10:
                return u.inv(tid, "bad_input")
            rem_d = due_d - timedelta(days=rd)
            recs.append((due_d.isoformat(), kv["bk"], rem_d.isoformat(), ren_n > 0))
        if not recs:
            return u.inv(tid, "bad_input")
        recs.sort(key=lambda x: (x[0], x[1]))
        reminders = [{"book": b, "due": du, "remind": rm, "can_renew": cr} for du, b, rm, cr in recs]
        ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//LibDue//EN"]
        for idx, r in enumerate(reminders, 1):
            rm8 = r["remind"].replace("-", "")
            act = "RENEW_OR_RETURN" if r["can_renew"] else "RETURN_DUE"
            ics.extend([
                "BEGIN:VEVENT",
                f"UID:lib-{idx}-{rm8}@p90.local",
                f"DTSTART;VALUE=DATE:{rm8}",
                f"SUMMARY:{act} {r['book'].replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,')} (due {r['due']})",
                "END:VEVENT",
            ])
        ics.append("END:VCALENDAR")
        out = {
            "task_id": tid,
            "status": "valid",
            "item_count": len(reminders),
            "renewable_count": sum(1 for r in reminders if r["can_renew"]),
            "earliest_due": reminders[0]["due"],
            "reminders": reminders,
            "ics_lines": ics,
        }
        return out

    def fn_render_meal_macros(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pr = u.int_in(d["prot_g"], 0, 1000)
        cb = u.int_in(d["carb_g"], 0, 2000)
        ft = u.int_in(d["fat_g"], 0, 1000)
        kc = u.int_in(d["kcal_cap"], 500, 10000)
        if None in (pr, cb, ft, kc) or (pr + cb + ft) == 0:
            return u.inv(tid, "bad_input")
        kcal = pr * 4 + cb * 4 + ft * 9
        prot_bps = u.div_he(pr * 4 * 10000, kcal)
        return {
            "task_id": tid,
            "status": "valid",
            "total_kcal": kcal,
            "prot_kcal_bps": prot_bps,
            "under_kcal": kcal <= kc,
        }

    def fn_render_move_truck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fc = u.int_in(d["furn_cf"], 0, 5000)
        bc = u.int_in(d["boxes_cnt"], 0, 2000)
        bx = u.int_in(d["box_cf"], 1, 20)
        tc = u.int_in(d["truck_cf"], 100, 5000)
        if None in (fc, bc, bx, tc):
            return u.inv(tid, "bad_input")
        tot_cf = fc + bc * bx
        spare = tc - tot_cf
        fill_bps = u.div_he(tot_cf * 10000, tc)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cf": tot_cf,
            "spare_cf": spare,
            "fill_bps": fill_bps,
            "fits_truck": spare >= 0,
        }

    RENDER_FNS = {
        "grocery-list-merge": fn_render_grocery_mrg,
        "home-inventory-insure": fn_render_home_inv_ins,
        "library-due-date-ics": fn_render_lib_due_ics,
        "meal-plan-macro-sum": fn_render_meal_macros,
        "moving-truck-volume-calc": fn_render_move_truck,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "aqua_topoff": "ops-home-aquaponics-water-topoff",
        "sitter_sheet": "ops-home-babysitter-care-sheet",
        "dog_pack": "ops-home-dog-boarding-pack-list",
        "med_pillbox": "ops-home-eldercare-med-pillbox",
        "estate_map": "ops-home-estate-contact-asset-map",
    }

    def fn_render_aqua_topoff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tl = u.int_in(d["tank_l"], 20, 50000)
        el = u.int_in(d["evap_l"], 0, 50000)
        fg = u.int_in(d["feed_g"], 1, 50000)
        bm = u.int_in(d["bed_m2"], 1, 1000)
        if None in (tl, el, fg, bm) or el >= tl:
            return u.inv(tid, "bad_input")
        evap_bps = u.div_he(el * 10000, tl)
        fpm = u.div_he(fg, bm)
        return {
            "task_id": tid,
            "status": "valid",
            "topoff_l": el,
            "evap_bps": evap_bps,
            "feed_per_m2": fpm,
            "ratio_ok": 40 <= fpm <= 80,
        }

    def fn_render_sitter_sheet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["kids_raw"], 210)
        ice = u.str_id(d["ice_phone"], 40)
        if raw is None or ice is None:
            return u.inv(tid, "bad_input")
        if ice.lower() == "none":
            has_ice = False
        else:
            if not all(("0" <= c <= "9") or c in "-+()" or c == " " for c in ice) or sum(("0" <= c <= "9") for c in ice) < 7:
                return u.inv(tid, "bad_input")
            has_ice = True
        sheet = []
        alg_n = 0
        med_n = 0
        for rec in raw.split("|"):
            parts = [x.strip() for x in rec.split(";")]
            if len(parts) != 3 or not parts[0] or not parts[1] or not parts[2]:
                return u.inv(tid, "bad_input")
            kid, alg, mt = parts
            if alg.lower() != "none":
                alg_n += 1
            if mt.lower() != "none":
                med_n += 1
            sheet.append({"kid": kid, "allergy": alg, "med_time": mt})
        if not sheet:
            return u.inv(tid, "bad_input")
        sheet.sort(key=lambda x: x["kid"])
        return {
            "task_id": tid,
            "status": "valid",
            "kid_count": len(sheet),
            "allergy_count": alg_n,
            "med_count": med_n,
            "has_ice": has_ice,
            "sitter_sheet": sheet,
            "sheet_ready": has_ice and len(sheet) >= 1,
        }
    def fn_render_dog_pack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        nt = u.int_in(d["nights"], 1, 90)
        cp = u.int_in(d["cups_day"], 1, 20)
        ds = u.int_in(d["doses_day"], 0, 10)
        if None in (nt, cp, ds):
            return u.inv(tid, "bad_input")
        tot_cups = nt * cp
        pack_cups = tot_cups + cp
        tot_doses = nt * ds
        return {
            "task_id": tid,
            "status": "valid",
            "total_cups": tot_cups,
            "pack_cups": pack_cups,
            "total_doses": tot_doses,
            "needs_meds": tot_doses > 0,
        }

    def fn_render_med_pillbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["rx_raw"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        chart = {"AM": [], "Noon": [], "PM": [], "Bed": []}
        daily = 0
        rcnt = 0
        for rec in raw.split("|"):
            parts = [x.strip() for x in rec.split(";")]
            if len(parts) != 3 or not parts[0] or parts[1] not in chart or not u.digits(parts[2]):
                return u.inv(tid, "bad_input")
            p = int(parts[2])
            if not (1 <= p <= 20):
                return u.inv(tid, "bad_input")
            chart[parts[1]].append(f"{parts[0]} ({p})")
            daily += p
            rcnt += 1
        if rcnt == 0:
            return u.inv(tid, "bad_input")
        for k in chart:
            chart[k].sort()
        return {
            "task_id": tid,
            "status": "valid",
            "daily_pills": daily,
            "weekly_pills": daily * 7,
            "heavy_day": daily >= 8,
            "pillbox_chart": chart,
        }
    def fn_render_estate_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["assets_raw"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        amap = []
        mb = 0
        md = 0
        for rec in raw.split("|"):
            parts = [x.strip() for x in rec.split(";")]
            if len(parts) != 4 or not parts[0] or not parts[1] or not parts[2] or parts[3].lower() not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            inst, kind, ben, filed = parts[0], parts[1], parts[2], parts[3].lower()
            if ben.lower() == "none":
                mb += 1
                ben_out = "none"
            else:
                ben_out = ben
            if filed == "no":
                md += 1
            amap.append({"inst": inst, "kind": kind, "benef": ben_out, "doc_filed": filed == "yes"})
        if not amap:
            return u.inv(tid, "bad_input")
        amap.sort(key=lambda x: (x["inst"], x["kind"]))
        return {
            "task_id": tid,
            "status": "valid",
            "account_count": len(amap),
            "miss_benef": mb,
            "miss_docs": md,
            "asset_map": amap,
            "exec_ready": mb == 0 and md == 0,
        }
    RENDER_FNS = {
        "ops-home-aquaponics-water-topoff": fn_render_aqua_topoff,
        "ops-home-babysitter-care-sheet": fn_render_sitter_sheet,
        "ops-home-dog-boarding-pack-list": fn_render_dog_pack,
        "ops-home-eldercare-med-pillbox": fn_render_med_pillbox,
        "ops-home-estate-contact-asset-map": fn_render_estate_map,
    }
    return RENDER_FNS


def _init_b3():
    from datetime import timedelta

    ROUTES = {
        "firewood_cd": "ops-home-firewood-cord-volume",
        "seed_frost": "ops-home-garden-seed-frost-plan",
        "gen_load": "ops-home-generator-load-plan",
        "gym_rack": "ops-home-home-gym-rack-clearance",
        "paint_gal": "ops-home-home-paint-gallon-calc",
    }

    def fn_render_firewood_cd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ln = u.int_in(d["len_ft"], 1, 200)
        ht = u.int_in(d["ht_ft"], 1, 20)
        wd = u.int_in(d["wid_ft"], 1, 20)
        mb = u.int_in(d["mbtu_cord"], 10, 40)
        if None in (ln, ht, wd, mb):
            return u.inv(tid, "bad_input")
        vol = ln * ht * wd
        ccords = u.div_he(vol * 100, 128)
        tot_mbtu = u.div_he(vol * mb, 128)
        return {
            "task_id": tid,
            "status": "valid",
            "vol_cf": vol,
            "centi_cords": ccords,
            "total_mbtu": tot_mbtu,
            "full_cord": vol >= 128,
        }

    def fn_render_seed_frost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lf = u.parse_date(d["last_frost"])
        raw = u.str_id(d["packets_raw"], 210)
        if lf is None or raw is None:
            return u.inv(tid, "bad_input")
        sched = []
        for entry in raw.split("|"):
            kv = {}
            for part in entry.split(";"):
                p = part.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if k in kv or not v:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"crop", "wk", "mode"} or kv["mode"] not in ("indoor", "direct", "transplant"):
                return u.inv(tid, "bad_input")
            wks = kv["wk"]
            neg = wks.startswith("-")
            body = wks[1:] if neg else wks
            if not u.digits(body):
                return u.inv(tid, "bad_input")
            wv = -int(body) if neg else int(body)
            if not (-12 <= wv <= 12):
                return u.inv(tid, "bad_input")
            pdate = (lf + timedelta(days=wv * 7)).isoformat()
            sched.append({"crop": kv["crop"], "mode": kv["mode"], "offset_wks": wv, "plant_date": pdate})
        if not sched:
            return u.inv(tid, "bad_input")
        sched.sort(key=lambda r: (r["plant_date"], r["crop"]))
        ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//Garden//EN"]
        for i, item in enumerate(sched, 1):
            d8 = item["plant_date"].replace("-", "")
            ics.extend([
                "BEGIN:VEVENT",
                f"UID:seed-{i}-{d8}@p90.local",
                f"DTSTART;VALUE=DATE:{d8}",
                f"SUMMARY:{item['mode'].upper()} {item['crop'].replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,')}",
                "END:VEVENT",
            ])
        ics.append("END:VCALENDAR")
        out = {
            "task_id": tid,
            "status": "valid",
            "packet_count": len(sched),
            "indoor_count": sum(1 for s in sched if s["mode"] == "indoor"),
            "earliest_date": sched[0]["plant_date"],
            "latest_date": sched[-1]["plant_date"],
            "schedule": sched,
            "ics_lines": ics,
        }
        return out

    def fn_render_gen_load(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gr = u.int_in(d["gen_run"], 500, 100000)
        gs = u.int_in(d["gen_surge"], 500, 150000)
        ar = u.int_in(d["app_run"], 100, 100000)
        as_w = u.int_in(d["app_surge"], 100, 150000)
        if None in (gr, gs, ar, as_w) or gs < gr or as_w < ar:
            return u.inv(tid, "bad_input")
        run_m = gr - ar
        srg_m = gs - as_w
        load_bps = u.div_he(ar * 10000, gr)
        return {
            "task_id": tid,
            "status": "valid",
            "run_margin_w": run_m,
            "surge_margin_w": srg_m,
            "load_bps": load_bps,
            "plan_safe": run_m >= 0 and srg_m >= 0,
        }

    def fn_render_gym_rack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rw = u.int_in(d["room_in"], 60, 600)
        bi = u.int_in(d["bar_in"], 48, 120)
        rh = u.int_in(d["rack_in"], 60, 120)
        ch = u.int_in(d["ceil_in"], 72, 240)
        if None in (rw, bi, rh, ch):
            return u.inv(tid, "bad_input")
        side = u.div_he(rw - bi, 2)
        top = ch - rh
        return {
            "task_id": tid,
            "status": "valid",
            "side_clear_in": side,
            "top_clear_in": top,
            "clear_pass": side >= 18 and top >= 6,
        }

    def fn_render_paint_gal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ws = u.int_in(d["wall_sf"], 50, 50000)
        os_v = u.int_in(d["open_sf"], 0, 50000)
        ct = u.int_in(d["coats"], 1, 6)
        gc = u.int_in(d["gal_cents"], 500, 20000)
        if None in (ws, os_v, ct, gc) or os_v >= ws:
            return u.inv(tid, "bad_input")
        paint_sf = (ws - os_v) * ct
        gals = (paint_sf + 349) // 350
        cost = gals * gc
        return {
            "task_id": tid,
            "status": "valid",
            "paint_sf": paint_sf,
            "gallons": gals,
            "cost_cents": cost,
        }

    RENDER_FNS = {
        "ops-home-firewood-cord-volume": fn_render_firewood_cd,
        "ops-home-garden-seed-frost-plan": fn_render_seed_frost,
        "ops-home-generator-load-plan": fn_render_gen_load,
        "ops-home-home-gym-rack-clearance": fn_render_gym_rack,
        "ops-home-home-paint-gallon-calc": fn_render_paint_gal,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
