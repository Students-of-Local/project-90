#!/usr/bin/env python3
"""Clean-room independent verifier for calendar-ics."""
from __future__ import annotations
import re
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

    def fn_check_cal_ics(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["event_text"], 200)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for chunk in txt.split(";"):
            s = chunk.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        allowed_k = {"title", "date", "start", "end", "loc", "alarm_min"}
        if not {"title", "date", "start", "end"}.issubset(mp) or set(mp) - allowed_k:
            return u.inv(tid, "bad_input")
        day = u.parse_date(mp["date"])
        t1, t2 = mp["start"], mp["end"]
        if day is None or len(t1) != 4 or len(t2) != 4 or not (u.digits(t1) and u.digits(t2)):
            return u.inv(tid, "bad_input")
        h1, m1, h2, m2 = int(t1[:2]), int(t1[2:]), int(t2[:2]), int(t2[2:])
        if h1 >= 24 or m1 >= 60 or h2 >= 24 or m2 >= 60:
            return u.inv(tid, "bad_input")
        span = (h2 * 60 + m2) - (h1 * 60 + m1)
        if span <= 0:
            return u.inv(tid, "bad_input")
        al = 0
        if "alarm_min" in mp:
            if not u.digits(mp["alarm_min"]):
                return u.inv(tid, "bad_input")
            al = int(mp["alarm_min"])
            if al > 1440:
                return u.inv(tid, "bad_input")
        def esc(v):
            out_c = []
            for ch in v:
                if ch in ("\\", ";", ","):
                    out_c.append("\\" + ch)
                else:
                    out_c.append(ch)
            return "".join(out_c)
        d8 = f"{day.year:04d}{day.month:02d}{day.day:02d}"
        ds = f"{d8}T{t1}00Z"
        de = f"{d8}T{t2}00Z"
        ics = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//P90//Cal//EN",
            "BEGIN:VEVENT",
            f"UID:{d8}-{t1}@p90.local",
            f"DTSTART:{ds}",
            f"DTEND:{de}",
            f"SUMMARY:{esc(mp['title'])}",
        ]
        if "loc" in mp:
            ics.append(f"LOCATION:{esc(mp['loc'])}")
        if al > 0:
            ics.append("BEGIN:VALARM")
            ics.append("ACTION:DISPLAY")
            ics.append(f"TRIGGER:-PT{al}M")
            ics.append("END:VALARM")
        ics.append("END:VEVENT")
        ics.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "summary": mp["title"],
            "dtstart": ds,
            "dtend": de,
            "dur_min": span,
            "has_alarm": al > 0,
            "ics_lines": ics,
        }

    def fn_check_ice_card(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["contacts_raw"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        out_cards = []
        no_ph = 0
        no_pol = 0
        for row in txt.split("|"):
            cols = [c.strip() for c in row.split(";")]
            if len(cols) != 4 or any(not c for c in cols):
                return u.inv(tid, "bad_input")
            rl, nm, ph, pl = cols
            if ph.lower() == "none":
                no_ph += 1
                ph_norm = "none"
            else:
                digs = len([ch for ch in ph if "0" <= ch <= "9"])
                if digs < 7 or any(not (("0" <= ch <= "9") or ch in "-+() ") for ch in ph):
                    return u.inv(tid, "bad_input")
                ph_norm = ph
            if pl.lower() == "none":
                no_pol += 1
                pl_norm = "none"
            else:
                pl_norm = pl
            out_cards.append({"role": rl, "name": nm, "phone": ph_norm, "policy": pl_norm})
        if not out_cards:
            return u.inv(tid, "bad_input")
        out_cards.sort(key=lambda item: (item["role"], item["name"]))
        return {
            "task_id": tid,
            "status": "valid",
            "contact_count": len(out_cards),
            "miss_phones": no_ph,
            "miss_policies": no_pol,
            "ice_cards": out_cards,
            "card_ready": (no_ph == 0) and (no_pol == 0),
        }
    def fn_check_file_rename(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        fr = u.str_id(d["files_raw"], 210)
        st = d["style"]
        if fr is None or st not in ("snake", "kebab"):
            return u.inv(tid, "bad_input")
        glue = "_" if st == "snake" else "-"
        items = [p.strip() for p in fr.split("|")]
        if not items or any((not p) or ("/" in p) or ("\\" in p) for p in items):
            return u.inv(tid, "bad_input")
        seen = set()
        plan = []
        chg = 0
        col = 0
        for fn in items:
            idx = fn.rfind(".")
            s_part = fn[:idx] if idx > 0 else fn
            e_part = fn[idx + 1:] if idx > 0 else ""
            toks = []
            cur = []
            for c in s_part.lower():
                if ("a" <= c <= "z") or ("0" <= c <= "9"):
                    cur.append(c)
                elif cur:
                    toks.append("".join(cur))
                    cur = []
            if cur:
                toks.append("".join(cur))
            base = glue.join(toks) if toks else "file"
            ext = "".join(c for c in e_part.lower() if ("a" <= c <= "z") or ("0" <= c <= "9"))
            dst = (base + "." + ext) if ext else base
            if dst in seen:
                col += 1
                k = 2
                while ((f"{base}{glue}{k}.{ext}" if ext else f"{base}{glue}{k}") in seen):
                    k += 1
                dst = f"{base}{glue}{k}.{ext}" if ext else f"{base}{glue}{k}"
            seen.add(dst)
            if dst != fn:
                chg += 1
            plan.append({"src": fn, "dst": dst})
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(items),
            "renamed_count": chg,
            "collisions_resolved": col,
            "manifest": plan,
        }

    def fn_check_folder_sort(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ftxt = u.str_id(d["files_raw"], 200)
        rtxt = u.str_id(d["rules_raw"], 200)
        if ftxt is None or rtxt is None:
            return u.inv(tid, "bad_input")
        rules = {}
        for tok in rtxt.split("|"):
            eq = tok.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            ex, dest = tok[:eq].strip().lower(), tok[eq + 1:].strip()
            if not ex or not dest or ex in rules or "/" in dest or "\\" in dest:
                return u.inv(tid, "bad_input")
            rules[ex] = dest
        flist = [x.strip() for x in ftxt.split(",")]
        if not flist or any(not x or "/" in x or "\\" in x for x in flist):
            return u.inv(tid, "bad_input")
        moves = []
        miss_f = []
        hit = 0
        for name in flist:
            pos = name.rfind(".")
            sfx = name[pos + 1:].lower() if pos > 0 else ""
            dst = rules.get(sfx)
            if dst is not None:
                hit += 1
                moves.append({"file": name, "folder": dst})
            else:
                miss_f.append(name)
                moves.append({"file": name, "folder": "Unsorted"})
        miss_f.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(flist),
            "matched_count": hit,
            "unmatched_files": miss_f,
            "move_plan": moves,
            "all_routed": not miss_f,
        }
    def fn_check_gift_budget(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["people_cnt"], 1, 500)
        out = u.int_in(d["spent_cents"], 0, 100000000)
        lim = u.int_in(d["cap_cents"], 1, 100000000)
        if any(v is None for v in (cnt, out, lim)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        left = lim - out
        per_p = rhe(out, cnt)
        ubps = rhe(out * 10000, lim)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cents": left,
            "avg_cents": per_p,
            "util_bps": ubps,
            "under_cap": out <= lim,
        }

    CHECK_FNS = {
        "calendar-ics": fn_check_cal_ics,
        "emergency-contact-card": fn_check_ice_card,
        "file-rename-plan": fn_check_file_rename,
        "folder-sort-rules": fn_check_folder_sort,
        "gift-budget-tracker": fn_check_gift_budget,
    }
    return CHECK_FNS


def _init_b1():
    from datetime import timedelta

    ROUTES = {
        "grocery_mrg": "grocery-list-merge",
        "home_inv_ins": "home-inventory-insure",
        "lib_due_ics": "library-due-date-ics",
        "meal_macros": "meal-plan-macro-sum",
        "move_truck": "moving-truck-volume-calc",
    }

    def fn_check_grocery_mrg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["items_raw"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        acc = {}
        n_raw = 0
        for entry in txt.split("|"):
            cols = [x.strip() for x in entry.split(";")]
            if len(cols) != 4 or not cols[0] or not cols[2] or not cols[3] or not u.digits(cols[1]):
                return u.inv(tid, "bad_input")
            qv = int(cols[1])
            if qv < 1 or qv > 999:
                return u.inv(tid, "bad_input")
            k_tup = (cols[3].lower(), cols[0].lower(), cols[2].lower())
            acc[k_tup] = acc.get(k_tup, 0) + qv
            n_raw += 1
        if n_raw == 0:
            return u.inv(tid, "bad_input")
        rows = [{"aisle": k[0], "item": k[1], "qty": acc[k], "unit": k[2]} for k in sorted(acc)]
        return {
            "task_id": tid,
            "status": "valid",
            "raw_count": n_raw,
            "merged_count": len(rows),
            "aisle_count": len({r["aisle"] for r in rows}),
            "aisle_list": rows,
        }
    def fn_check_home_inv_ins(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["items_raw"], 210)
        cap = u.int_in(d["limit_cents"], 1, 1000000000)
        if txt is None or cap is None:
            return u.inv(tid, "bad_input")
        rooms = {}
        n_it = 0
        sum_c = 0
        for row in txt.split("|"):
            ps = [x.strip() for x in row.split(";")]
            if len(ps) != 3 or not ps[0] or not ps[1] or not u.digits(ps[2]):
                return u.inv(tid, "bad_input")
            cents = int(ps[2])
            if cents < 1 or cents > 100000000:
                return u.inv(tid, "bad_input")
            prev = rooms.get(ps[0], (0, 0))
            rooms[ps[0]] = (prev[0] + 1, prev[1] + cents)
            n_it += 1
            sum_c += cents
        if n_it == 0:
            return u.inv(tid, "bad_input")
        rtbl = [{"room": k, "items": rooms[k][0], "repl_cents": rooms[k][1]} for k in sorted(rooms)]
        shortfall = sum_c - cap if sum_c > cap else 0
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": n_it,
            "total_repl_cents": sum_c,
            "coverage_gap_cents": shortfall,
            "room_totals": rtbl,
            "fully_insured": shortfall == 0,
        }
    def fn_check_lib_due_ics(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["receipt_text"], 210)
        days = u.int_in(d["remind_days"], 1, 14)
        if txt is None or days is None:
            return u.inv(tid, "bad_input")
        rows = []
        for blk in txt.split("|"):
            mp = {}
            for seg in blk.split(";"):
                s = seg.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"bk", "due", "ren"}:
                return u.inv(tid, "bad_input")
            dd = u.parse_date(mp["due"])
            if dd is None or not u.digits(mp["ren"]) or int(mp["ren"]) > 10:
                return u.inv(tid, "bad_input")
            rm = dd - timedelta(days=days)
            rows.append({"book": mp["bk"], "due": dd.isoformat(), "remind": rm.isoformat(), "can_renew": int(mp["ren"]) > 0})
        if not rows:
            return u.inv(tid, "bad_input")
        rows.sort(key=lambda r: (r["due"], r["book"]))
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//LibDue//EN"]
        for i, r in enumerate(rows, 1):
            d8 = r["remind"].replace("-", "")
            tag = "RENEW_OR_RETURN" if r["can_renew"] else "RETURN_DUE"
            lines.append("BEGIN:VEVENT")
            lines.append(f"UID:lib-{i}-{d8}@p90.local")
            lines.append(f"DTSTART;VALUE=DATE:{d8}")
            bk_esc = r["book"].replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            lines.append(f"SUMMARY:{tag} {bk_esc} (due {r['due']})")
            lines.append("END:VEVENT")
        lines.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(rows),
            "renewable_count": len([r for r in rows if r["can_renew"]]),
            "earliest_due": rows[0]["due"],
            "reminders": rows,
            "ics_lines": lines,
        }

    def fn_check_meal_macros(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        p_g = u.int_in(d["prot_g"], 0, 1000)
        c_g = u.int_in(d["carb_g"], 0, 2000)
        f_g = u.int_in(d["fat_g"], 0, 1000)
        cap = u.int_in(d["kcal_cap"], 500, 10000)
        if any(x is None for x in (p_g, c_g, f_g, cap)):
            return u.inv(tid, "bad_input")
        if (p_g + c_g + f_g) < 1:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        p_cal = p_g * 4
        tot_c = p_cal + c_g * 4 + f_g * 9
        pbps = rhe(p_cal * 10000, tot_c)
        return {
            "task_id": tid,
            "status": "valid",
            "total_kcal": tot_c,
            "prot_kcal_bps": pbps,
            "under_kcal": tot_c <= cap,
        }

    def fn_check_move_truck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        fur = u.int_in(d["furn_cf"], 0, 5000)
        cnt = u.int_in(d["boxes_cnt"], 0, 2000)
        vol = u.int_in(d["box_cf"], 1, 20)
        cap = u.int_in(d["truck_cf"], 100, 5000)
        if any(v is None for v in (fur, cnt, vol, cap)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        used = fur + cnt * vol
        rem = cap - used
        fbps = rhe(used * 10000, cap)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cf": used,
            "spare_cf": rem,
            "fill_bps": fbps,
            "fits_truck": used <= cap,
        }

    CHECK_FNS = {
        "grocery-list-merge": fn_check_grocery_mrg,
        "home-inventory-insure": fn_check_home_inv_ins,
        "library-due-date-ics": fn_check_lib_due_ics,
        "meal-plan-macro-sum": fn_check_meal_macros,
        "moving-truck-volume-calc": fn_check_move_truck,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "aqua_topoff": "ops-home-aquaponics-water-topoff",
        "sitter_sheet": "ops-home-babysitter-care-sheet",
        "dog_pack": "ops-home-dog-boarding-pack-list",
        "med_pillbox": "ops-home-eldercare-med-pillbox",
        "estate_map": "ops-home-estate-contact-asset-map",
    }

    def fn_check_aqua_topoff(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        vol = u.int_in(d["tank_l"], 20, 50000)
        loss = u.int_in(d["evap_l"], 0, 50000)
        food = u.int_in(d["feed_g"], 1, 50000)
        area = u.int_in(d["bed_m2"], 1, 1000)
        if any(v is None for v in (vol, loss, food, area)) or loss >= vol:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ebps = rhe(loss * 10000, vol)
        rate = rhe(food, area)
        return {
            "task_id": tid,
            "status": "valid",
            "topoff_l": loss,
            "evap_bps": ebps,
            "feed_per_m2": rate,
            "ratio_ok": (rate > 39) and (rate < 81),
        }

    def fn_check_sitter_sheet(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ktxt = u.str_id(d["kids_raw"], 210)
        ptxt = u.str_id(d["ice_phone"], 40)
        if ktxt is None or ptxt is None:
            return u.inv(tid, "bad_input")
        if ptxt.lower() == "none":
            ice_ok = False
        else:
            if len([c for c in ptxt if "0" <= c <= "9"]) < 7 or any(not (("0" <= c <= "9") or c in "-+() ") for c in ptxt):
                return u.inv(tid, "bad_input")
            ice_ok = True
        rows = []
        n_alg = 0
        n_med = 0
        for blk in ktxt.split("|"):
            ps = [x.strip() for x in blk.split(";")]
            if len(ps) != 3 or any(not x for x in ps):
                return u.inv(tid, "bad_input")
            if ps[1].lower() != "none":
                n_alg += 1
            if ps[2].lower() != "none":
                n_med += 1
            rows.append({"kid": ps[0], "allergy": ps[1], "med_time": ps[2]})
        if not rows:
            return u.inv(tid, "bad_input")
        rows.sort(key=lambda r: r["kid"])
        return {
            "task_id": tid,
            "status": "valid",
            "kid_count": len(rows),
            "allergy_count": n_alg,
            "med_count": n_med,
            "has_ice": ice_ok,
            "sitter_sheet": rows,
            "sheet_ready": ice_ok and len(rows) > 0,
        }
    def fn_check_dog_pack(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        dys = u.int_in(d["nights"], 1, 90)
        fd = u.int_in(d["cups_day"], 1, 20)
        md = u.int_in(d["doses_day"], 0, 10)
        if any(v is None for v in (dys, fd, md)):
            return u.inv(tid, "bad_input")
        def calc_bag(n, c, m):
            base = n * c
            return base, (n + 1) * c, n * m
        bc, pc, dm = calc_bag(dys, fd, md)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cups": bc,
            "pack_cups": pc,
            "total_doses": dm,
            "needs_meds": dm >= 1,
        }

    def fn_check_med_pillbox(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["rx_raw"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        slots = {"AM": [], "Noon": [], "PM": [], "Bed": []}
        tot_d = 0
        n_rx = 0
        for row in txt.split("|"):
            ps = [x.strip() for x in row.split(";")]
            if len(ps) != 3 or not ps[0] or ps[1] not in slots or not u.digits(ps[2]):
                return u.inv(tid, "bad_input")
            cnt = int(ps[2])
            if cnt < 1 or cnt > 20:
                return u.inv(tid, "bad_input")
            slots[ps[1]].append(ps[0] + " (" + str(cnt) + ")")
            tot_d += cnt
            n_rx += 1
        if n_rx == 0:
            return u.inv(tid, "bad_input")
        for s_k in ("AM", "Noon", "PM", "Bed"):
            slots[s_k].sort()
        return {
            "task_id": tid,
            "status": "valid",
            "daily_pills": tot_d,
            "weekly_pills": 7 * tot_d,
            "heavy_day": tot_d >= 8,
            "pillbox_chart": slots,
        }
    def fn_check_estate_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["assets_raw"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        out_m = []
        n_mb = 0
        n_md = 0
        for row in txt.split("|"):
            ps = [x.strip() for x in row.split(";")]
            if len(ps) != 4 or any(not x for x in ps) or ps[3].lower() not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            is_none_b = ps[2].lower() == "none"
            if is_none_b:
                n_mb += 1
            filed_ok = ps[3].lower() == "yes"
            if not filed_ok:
                n_md += 1
            out_m.append({"inst": ps[0], "kind": ps[1], "benef": "none" if is_none_b else ps[2], "doc_filed": filed_ok})
        if not out_m:
            return u.inv(tid, "bad_input")
        out_m.sort(key=lambda r: (r["inst"], r["kind"]))
        return {
            "task_id": tid,
            "status": "valid",
            "account_count": len(out_m),
            "miss_benef": n_mb,
            "miss_docs": n_md,
            "asset_map": out_m,
            "exec_ready": (n_mb == 0) and (n_md == 0),
        }
    CHECK_FNS = {
        "ops-home-aquaponics-water-topoff": fn_check_aqua_topoff,
        "ops-home-babysitter-care-sheet": fn_check_sitter_sheet,
        "ops-home-dog-boarding-pack-list": fn_check_dog_pack,
        "ops-home-eldercare-med-pillbox": fn_check_med_pillbox,
        "ops-home-estate-contact-asset-map": fn_check_estate_map,
    }
    return CHECK_FNS


def _init_b3():
    from datetime import timedelta

    ROUTES = {
        "firewood_cd": "ops-home-firewood-cord-volume",
        "seed_frost": "ops-home-garden-seed-frost-plan",
        "gen_load": "ops-home-generator-load-plan",
        "gym_rack": "ops-home-home-gym-rack-clearance",
        "paint_gal": "ops-home-home-paint-gallon-calc",
    }

    def fn_check_firewood_cd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        l_f = u.int_in(d["len_ft"], 1, 200)
        h_f = u.int_in(d["ht_ft"], 1, 20)
        w_f = u.int_in(d["wid_ft"], 1, 20)
        btu = u.int_in(d["mbtu_cord"], 10, 40)
        if any(v is None for v in (l_f, h_f, w_f, btu)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        cf = l_f * h_f * w_f
        cc = rhe(cf * 100, 128)
        en = rhe(cf * btu, 128)
        return {
            "task_id": tid,
            "status": "valid",
            "vol_cf": cf,
            "centi_cords": cc,
            "total_mbtu": en,
            "full_cord": cf > 127,
        }

    def fn_check_seed_frost(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        frost = u.parse_date(d["last_frost"])
        txt = u.str_id(d["packets_raw"], 210)
        if frost is None or txt is None:
            return u.inv(tid, "bad_input")
        rows = []
        for blk in txt.split("|"):
            mp = {}
            for seg in blk.split(";"):
                s = seg.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"crop", "wk", "mode"} or mp["mode"] not in ("indoor", "direct", "transplant"):
                return u.inv(tid, "bad_input")
            ws = mp["wk"]
            sgn = -1 if ws.startswith("-") else 1
            wb = ws[1:] if ws.startswith("-") else ws
            if not u.digits(wb):
                return u.inv(tid, "bad_input")
            wk = sgn * int(wb)
            if wk < -12 or wk > 12:
                return u.inv(tid, "bad_input")
            pd = (frost + timedelta(weeks=wk)).isoformat()
            rows.append({"crop": mp["crop"], "mode": mp["mode"], "offset_wks": wk, "plant_date": pd})
        if not rows:
            return u.inv(tid, "bad_input")
        rows.sort(key=lambda x: (x["plant_date"], x["crop"]))
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//Garden//EN"]
        for idx, r in enumerate(rows, 1):
            d8 = r["plant_date"].replace("-", "")
            lines.append("BEGIN:VEVENT")
            lines.append(f"UID:seed-{idx}-{d8}@p90.local")
            lines.append(f"DTSTART;VALUE=DATE:{d8}")
            cr_esc = r["crop"].replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            lines.append(f"SUMMARY:{r['mode'].upper()} {cr_esc}")
            lines.append("END:VEVENT")
        lines.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "packet_count": len(rows),
            "indoor_count": len([r for r in rows if r["mode"] == "indoor"]),
            "earliest_date": rows[0]["plant_date"],
            "latest_date": rows[-1]["plant_date"],
            "schedule": rows,
            "ics_lines": lines,
        }

    def fn_check_gen_load(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        g_r = u.int_in(d["gen_run"], 500, 100000)
        g_s = u.int_in(d["gen_surge"], 500, 150000)
        a_r = u.int_in(d["app_run"], 100, 100000)
        a_s = u.int_in(d["app_surge"], 100, 150000)
        if any(v is None for v in (g_r, g_s, a_r, a_s)) or g_s < g_r or a_s < a_r:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rm = g_r - a_r
        sm = g_s - a_s
        lbps = rhe(a_r * 10000, g_r)
        return {
            "task_id": tid,
            "status": "valid",
            "run_margin_w": rm,
            "surge_margin_w": sm,
            "load_bps": lbps,
            "plan_safe": (a_r <= g_r) and (a_s <= g_s),
        }

    def fn_check_gym_rack(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        wid = u.int_in(d["room_in"], 60, 600)
        bar = u.int_in(d["bar_in"], 48, 120)
        rck = u.int_in(d["rack_in"], 60, 120)
        clg = u.int_in(d["ceil_in"], 72, 240)
        if any(x is None for x in (wid, bar, rck, clg)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            an = -n if neg else n
            q0, r0 = divmod(an, q)
            if r0 * 2 > q or (r0 * 2 == q and q0 % 2 == 1):
                q0 += 1
            return -q0 if neg else q0
        sd = rhe(wid - bar, 2)
        tp = clg - rck
        return {
            "task_id": tid,
            "status": "valid",
            "side_clear_in": sd,
            "top_clear_in": tp,
            "clear_pass": (sd > 17) and (tp > 5),
        }

    def fn_check_paint_gal(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        w_a = u.int_in(d["wall_sf"], 50, 50000)
        o_a = u.int_in(d["open_sf"], 0, 50000)
        n_c = u.int_in(d["coats"], 1, 6)
        px = u.int_in(d["gal_cents"], 500, 20000)
        if any(v is None for v in (w_a, o_a, n_c, px)) or o_a >= w_a:
            return u.inv(tid, "bad_input")
        def calc_gal(area):
            q, r = divmod(area, 350)
            return q + (1 if r else 0)
        net_a = (w_a - o_a) * n_c
        gl = calc_gal(net_a)
        tot_c = gl * px
        return {
            "task_id": tid,
            "status": "valid",
            "paint_sf": net_a,
            "gallons": gl,
            "cost_cents": tot_c,
        }

    CHECK_FNS = {
        "ops-home-firewood-cord-volume": fn_check_firewood_cd,
        "ops-home-garden-seed-frost-plan": fn_check_seed_frost,
        "ops-home-generator-load-plan": fn_check_gen_load,
        "ops-home-home-gym-rack-clearance": fn_check_gym_rack,
        "ops-home-home-paint-gallon-calc": fn_check_paint_gal,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Event text to valid RFC 5545 .ics calendar file": "calendar-ics",
  "Family contacts, doctors & policies to printable structured ICE JSON": "emergency-contact-card",
  "Messy filenames to collision-free rename manifest": "file-rename-plan",
  "File listing to deterministic folder-move plan": "folder-sort-rules",
  "Recipient list + spending caps to reconciled holiday/event budget JSON": "gift-budget-tracker",
  "Recipe ingredients to deduplicated aisle list": "grocery-list-merge",
  "Room-by-room item list to replacement-value insurance ledger JSON": "home-inventory-insure",
  "Public library checkout receipt text to return/renewal-reminder .ics": "library-due-date-ics",
  "Daily meal entries + nutrition table to exact calorie & macro totals": "meal-plan-macro-sum",
  "Room furniture & box counts to cubic-feet sum & truck-size match JSON": "moving-truck-volume-calc",
  "Aquaponics tank evaporation & fish-feed grams to top-off & ratio check": "ops-home-aquaponics-water-topoff",
  "Child allergies, schedules & emergency contacts to structured sitter JSON": "ops-home-babysitter-care-sheet",
  "Pet boarding nights + daily kibble cups & med doses to exact bag counts": "ops-home-dog-boarding-pack-list",
  "Daily prescription schedule JSON to 7-day AM/Noon/PM/Bed pillbox chart": "ops-home-eldercare-med-pillbox",
  "Family institution & policy list (zero secrets) to executor readiness QA": "ops-home-estate-contact-asset-map",
  "Stacked firewood pile LxHxW dimensions + wood species to cords & BTU": "ops-home-firewood-cord-volume",
  "Seed packet frost-offset weeks + local last-frost date to planting .ics": "ops-home-garden-seed-frost-plan",
  "Backup generator watts + home appliance running/surge watts to load plan": "ops-home-generator-load-plan",
  "Room LxWxH dims + 7ft barbell + rack specs to plate-loading clearance QA": "ops-home-home-gym-rack-clearance",
  "Room wall dimensions, openings & coats to exact paint gallons & cost": "ops-home-home-paint-gallon-calc"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
