#!/usr/bin/env python3
"""Clean-room independent verifier for sw-game-lightmap-uv2-overlap-qa."""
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
  "onet-7856-perform-administrative-duties-hiring-employees": "onet-7856-perform-administrative-duties-hiring-employees",
  "onet-9387-maintain-patients-records": "onet-9387-maintain-patients-records",
  "onet-9413-transcribe-dictation-variety-medical-reports": "onet-9413-transcribe-dictation-variety-medical-reports",
  "onet-9414-review-edit-transcribed-reports-dictated": "onet-9414-review-edit-transcribed-reports-dictated",
  "onet-9417-translate-medical-jargon-abbreviations-expanded": "onet-9417-translate-medical-jargon-abbreviations-expanded",
  "onet-9419-identify-mistakes-reports-check-doctors": "onet-9419-identify-mistakes-reports-check-doctors",
  "onet-9420-perform-data-entry-data-retrieval": "onet-9420-perform-data-entry-data-retrieval",
  "onet-9421-produce-medical-reports-correspondence-records": "onet-9421-produce-medical-reports-correspondence-records",
  "onet-9424-perform-variety-clerical-office-tasks": "onet-9424-perform-variety-clerical-office-tasks",
  "onet-9426-receive-patients-schedule-appointments-maintain": "onet-9426-receive-patients-schedule-appointments-maintain",
  "pcr-mastermix-recipe": "pcr-mastermix-recipe",
  "sample-chain-custody": "sample-chain-custody",
  "sw-game-lightmap-uv2-overlap-qa": "sw-game-lightmap-uv2-overlap-qa",
  "sw-game-localization-font-glyphs": "sw-game-localization-font-glyphs",
  "sw-game-lockstep-determinism-lint": "sw-game-lockstep-determinism-lint",
  "sw-game-lod-triangle-ratio-qa": "sw-game-lod-triangle-ratio-qa",
  "sw-game-sprite-pivot-consistency": "sw-game-sprite-pivot-consistency",
  "sw-game-steam-deck-verified-qa": "sw-game-steam-deck-verified-qa",
  "sw-game-steam-store-depot-vdf": "sw-game-steam-store-depot-vdf",
  "sw-game-subtitle-cps-timing-qa": "sw-game-subtitle-cps-timing-qa"
}
REQ_FIELDS = {
  "onet-7856-perform-administrative-duties-hiring-employees": [
    "open_roles",
    "hired_n",
    "po_pending"
  ],
  "onet-9387-maintain-patients-records": [
    "charts_tot",
    "updated_n",
    "missing_sig"
  ],
  "onet-9413-transcribe-dictation-variety-medical-reports": [
    "audio_min",
    "lines_out",
    "sla_min"
  ],
  "onet-9414-review-edit-transcribed-reports-dictated": [
    "reports_n",
    "edits_n",
    "crit_err"
  ],
  "onet-9417-translate-medical-jargon-abbreviations-expanded": [
    "abbr_tot",
    "expanded_n",
    "ambig_n"
  ],
  "onet-9419-identify-mistakes-reports-check-doctors": [
    "flags_n",
    "resolved_n",
    "pend_md"
  ],
  "onet-9420-perform-data-entry-data-retrieval": [
    "recs_in",
    "err_recs",
    "avg_sec"
  ],
  "onet-9421-produce-medical-reports-correspondence-records": [
    "reports_done",
    "letters_done",
    "target_docs"
  ],
  "onet-9424-perform-variety-clerical-office-tasks": [
    "tasks_n",
    "done_n",
    "overdue_n"
  ],
  "onet-9426-receive-patients-schedule-appointments-maintain": [
    "slots_tot",
    "booked_n",
    "noshow_n"
  ],
  "pcr-mastermix-recipe": [
    "rxns",
    "overage_pct",
    "reagents"
  ],
  "sample-chain-custody": [
    "transfers",
    "max_temp_c"
  ],
  "sw-game-lightmap-uv2-overlap-qa": [
    "charts"
  ],
  "sw-game-localization-font-glyphs": [
    "text",
    "font_glyphs"
  ],
  "sw-game-lockstep-determinism-lint": [
    "sim_src"
  ],
  "sw-game-lod-triangle-ratio-qa": [
    "lods"
  ],
  "sw-game-sprite-pivot-consistency": [
    "frames",
    "max_jitter_px"
  ],
  "sw-game-steam-deck-verified-qa": [
    "build_spec"
  ],
  "sw-game-steam-store-depot-vdf": [
    "vdf_spec"
  ],
  "sw-game-subtitle-cps-timing-qa": [
    "cues",
    "max_cps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-7856-perform-administrative-duties-hiring-employees": [
    "hired_n",
    "open_roles",
    "po_pending"
  ],
  "onet-9387-maintain-patients-records": [
    "charts_tot",
    "missing_sig",
    "updated_n"
  ],
  "onet-9413-transcribe-dictation-variety-medical-reports": [
    "audio_min",
    "lines_out",
    "sla_min"
  ],
  "onet-9414-review-edit-transcribed-reports-dictated": [
    "crit_err",
    "edits_n",
    "reports_n"
  ],
  "onet-9417-translate-medical-jargon-abbreviations-expanded": [
    "abbr_tot",
    "ambig_n",
    "expanded_n"
  ],
  "onet-9419-identify-mistakes-reports-check-doctors": [
    "flags_n",
    "pend_md",
    "resolved_n"
  ],
  "onet-9420-perform-data-entry-data-retrieval": [
    "avg_sec",
    "err_recs",
    "recs_in"
  ],
  "onet-9421-produce-medical-reports-correspondence-records": [
    "letters_done",
    "reports_done",
    "target_docs"
  ],
  "onet-9424-perform-variety-clerical-office-tasks": [
    "done_n",
    "overdue_n",
    "tasks_n"
  ],
  "onet-9426-receive-patients-schedule-appointments-maintain": [
    "booked_n",
    "noshow_n",
    "slots_tot"
  ],
  "pcr-mastermix-recipe": [
    "rxns",
    "overage_pct",
    "reagents"
  ],
  "sample-chain-custody": [
    "transfers",
    "max_temp_c"
  ],
  "sw-game-lightmap-uv2-overlap-qa": [
    "charts"
  ],
  "sw-game-localization-font-glyphs": [
    "text",
    "font_glyphs"
  ],
  "sw-game-lockstep-determinism-lint": [
    "sim_src"
  ],
  "sw-game-lod-triangle-ratio-qa": [
    "lods"
  ],
  "sw-game-sprite-pivot-consistency": [
    "frames",
    "max_jitter_px"
  ],
  "sw-game-steam-deck-verified-qa": [
    "build_spec"
  ],
  "sw-game-steam-store-depot-vdf": [
    "vdf_spec"
  ],
  "sw-game-subtitle-cps-timing-qa": [
    "cues",
    "max_cps"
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
        "uv2_ov": "sw-game-lightmap-uv2-overlap-qa",
        "loc_gl": "sw-game-localization-font-glyphs",
        "lks_dt": "sw-game-lockstep-determinism-lint",
        "lod_tr": "sw-game-lod-triangle-ratio-qa",
        "spr_pv": "sw-game-sprite-pivot-consistency",
    }

    def fn_check_uv(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_in = d["charts"]
        if type(s_in) is not str or not s_in.isascii() or "\n" in s_in or "\r" in s_in or any(ord(c) < 32 or ord(c) == 127 for c in s_in):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in s_in.strip().split(";") if x.strip()]
        if not (1 <= len(items) <= 30):
            return u.inv(tid, "bad_input")
        ids = set()
        rects = []
        out_b = 0
        for it in items:
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 5 or not cols[0] or cols[0] in ids:
                return u.inv(tid, "bad_input")
            nums = [u.csv_int(cols[k], -500, 1500) for k in range(1, 5)]
            if any(v is None for v in nums) or nums[0] >= nums[2] or nums[1] >= nums[3]:
                return u.inv(tid, "bad_input")
            ids.add(cols[0])
            x0, y0, x1, y1 = nums
            if x0 < 0 or y0 < 0 or x1 > 1000 or y1 > 1000:
                out_b += 1
            rects.append((x0, y0, x1, y1))
        ov = 0
        n_r = len(rects)
        for i in range(n_r):
            ax0, ay0, ax1, ay1 = rects[i]
            for j in range(i + 1, n_r):
                bx0, by0, bx1, by1 = rects[j]
                if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                    ov += 1
        return {"task_id": tid, "status": "valid", "charts_n": n_r, "oob_cnt": out_b, "overlap_pairs": ov, "uv2_clean": (out_b == 0) and (ov == 0)}

    def fn_check_gl(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        t_s, g_s = d["text"], d["font_glyphs"]
        for val in (t_s, g_s):
            if type(val) is not str or not val.isascii() or "\n" in val or "\r" in val or any(ord(c) < 32 or ord(c) == 127 for c in val):
                return u.inv(tid, "bad_input")
        req_c = {c for c in t_s if c != " "}
        fnt_c = {c for c in g_s if c != " "}
        if not req_c or not fnt_c:
            return u.inv(tid, "bad_input")
        miss_c = sorted(req_c - fnt_c)
        got = len(req_c) - len(miss_c)
        q, rem = divmod(got * 10000, len(req_c))
        cbps = q + (1 if (rem * 2 > len(req_c) or (rem * 2 == len(req_c) and (q & 1) == 1)) else 0)
        return {"task_id": tid, "status": "valid", "uniq_chars": len(req_c), "covered_chars": got, "missing_glyphs": "".join(miss_c), "cov_bps": cbps, "glyph_ok": len(miss_c) == 0}

    def fn_check_lk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["sim_src"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        stack = []
        sq = False
        buf = []
        for ch in body:
            if sq:
                if ch == "'":
                    sq = False
                buf.append(" ")
                continue
            if ch == "'":
                sq = True
                buf.append(" ")
                continue
            if ch == "(" or ch == "[" or ch == "{":
                stack.append(ch)
            elif ch == ")":
                if not stack or stack.pop() != "(":
                    return u.inv(tid, "bad_input")
            elif ch == "]":
                if not stack or stack.pop() != "[":
                    return u.inv(tid, "bad_input")
            elif ch == "}":
                if not stack or stack.pop() != "{":
                    return u.inv(tid, "bad_input")
            buf.append(ch)
        if sq or stack:
            return u.inv(tid, "bad_input")
        code = "".join(buf)
        stmt_n = 0
        for seg in code.split(";"):
            if seg.strip():
                stmt_n += 1
        if stmt_n == 0:
            return u.inv(tid, "bad_input")
        api_map = {
            "Math.random": "rng", "Random.Range": "rng", "rand": "rng", "srand": "rng", "random": "rng",
            "Date.now": "clock", "Time.time": "clock", "clock": "clock", "Instant.now": "clock",
            "Math.sin": "float_math", "Math.cos": "float_math", "Math.tan": "float_math", "Math.pow": "float_math",
            "sin": "float_math", "cos": "float_math", "tan": "float_math", "pow": "float_math", "exp": "float_math", "log": "float_math",
        }
        total = 0
        apis = set()
        tags = set()
        idx = 0
        ln = len(code)
        while idx < ln:
            ch = code[idx]
            if ("A" <= ch <= "Z") or ("a" <= ch <= "z") or ch == "_":
                end = idx + 1
                while end < ln:
                    c2 = code[end]
                    if ("A" <= c2 <= "Z") or ("a" <= c2 <= "z") or ("0" <= c2 <= "9") or c2 in "_.":
                        end += 1
                    else:
                        break
                word = code[idx:end]
                p = end
                while p < ln and code[p] == " ":
                    p += 1
                if p < ln and code[p] == "(" and word in api_map:
                    total += 1
                    apis.add(word)
                    tags.add(api_map[word])
                idx = end
            else:
                idx += 1
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": stmt_n,
            "nondet_hits": total,
            "categories": sorted(tags),
            "flagged_apis": sorted(apis),
            "rollback_safe": total == 0,
        }

    def fn_check_ld(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_in = d["lods"]
        if type(s_in) is not str or not s_in.isascii() or "\n" in s_in or "\r" in s_in or any(ord(c) < 32 or ord(c) == 127 for c in s_in):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in s_in.strip().split(";") if x.strip()]
        if not (2 <= len(items) <= 6):
            return u.inv(tid, "bad_input")
        lvls = []
        for idx, it in enumerate(items):
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 3 or not all(u.digits(c) for c in cols):
                return u.inv(tid, "bad_input")
            lv, tr, sl = int(cols[0]), int(cols[1]), int(cols[2])
            if lv != idx or tr < 1 or tr > 10000000 or sl < 1 or sl > 64:
                return u.inv(tid, "bad_input")
            lvls.append((tr, sl))
        sdiff = sum(1 for _, sl in lvls[1:] if sl != lvls[0][1])
        hi_bps = 0
        for k in range(1, len(lvls)):
            num, den = lvls[k][0] * 10000, lvls[k - 1][0]
            q, rem = divmod(num, den)
            bps = q + (1 if (rem * 2 > den or (rem * 2 == den and (q & 1) == 1)) else 0)
            if bps > hi_bps:
                hi_bps = bps
        return {"task_id": tid, "status": "valid", "lods_n": len(lvls), "max_step_bps": hi_bps, "slot_diffs": sdiff, "lod_ok": (sdiff == 0) and (hi_bps <= 5500)}

    def fn_check_pv(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_in = d["frames"]
        lim = u.int_in(d["max_jitter_px"], 0, 100)
        if lim is None or type(s_in) is not str or not s_in.isascii() or "\n" in s_in or "\r" in s_in or any(ord(c) < 32 or ord(c) == 127 for c in s_in):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in s_in.strip().split(";") if x.strip()]
        if not (1 <= len(items) <= 30):
            return u.inv(tid, "bad_input")
        ids = set()
        pxs, pys = [], []
        for it in items:
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 3 or not cols[0] or cols[0] in ids:
                return u.inv(tid, "bad_input")
            xv, yv = u.csv_int(cols[1], -512, 512), u.csv_int(cols[2], -512, 512)
            if xv is None or yv is None:
                return u.inv(tid, "bad_input")
            ids.add(cols[0])
            pxs.append(xv)
            pys.append(yv)
        sx, sy = max(pxs) - min(pxs), max(pys) - min(pys)
        return {"task_id": tid, "status": "valid", "frames_n": len(pxs), "dx_span": sx, "dy_span": sy, "pivot_ok": (sx <= lim) and (sy <= lim)}

    CHECK_FNS = {
        "sw-game-lightmap-uv2-overlap-qa": fn_check_uv,
        "sw-game-localization-font-glyphs": fn_check_gl,
        "sw-game-lockstep-determinism-lint": fn_check_lk,
        "sw-game-lod-triangle-ratio-qa": fn_check_ld,
        "sw-game-sprite-pivot-consistency": fn_check_pv,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "dk_qa": "sw-game-steam-deck-verified-qa",
        "dp_vd": "sw-game-steam-store-depot-vdf",
        "sb_cp": "sw-game-subtitle-cps-timing-qa",
        "hr_ad": "onet-7856-perform-administrative-duties-hiring-employees",
        "pt_rc": "onet-9387-maintain-patients-records",
    }

    def fn_check_dk(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_in = d["build_spec"]
        if type(s_in) is not str or not s_in.isascii() or "\n" in s_in or "\r" in s_in or any(ord(c) < 32 or ord(c) == 127 for c in s_in):
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in [x.strip() for x in s_in.strip().split(";") if x.strip()]:
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            k, v = seg.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"font_pt", "fps_min", "res", "controller", "cloud"}:
            return u.inv(tid, "bad_input")
        fpt = u.csv_int(mp["font_pt"], 4, 72)
        fps = u.csv_int(mp["fps_min"], 1, 240)
        cld = u.csv_bool(mp["cloud"])
        ctl, rs = mp["controller"], mp["res"]
        if any(x is None for x in (fpt, fps, cld)) or ctl not in ("full", "partial", "none") or "x" not in rs:
            return u.inv(tid, "bad_input")
        w_s, h_s = rs.split("x", 1)
        if not (u.digits(w_s) and u.digits(h_s)) or int(w_s) < 320 or int(h_s) < 200:
            return u.inv(tid, "bad_input")
        errs = []
        if fpt < 9: errs.append("small_font")
        if fps < 30: errs.append("low_fps")
        if rs not in ("1280x800", "1280x720"): errs.append("bad_res")
        if ctl != "full": errs.append("controller_incomplete")
        if not cld: errs.append("no_cloud_save")
        return {"task_id": tid, "status": "valid", "failed_checks": sorted(errs), "deck_verified": len(errs) == 0}

    def fn_check_dp(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_in = d["vdf_spec"]
        if type(s_in) is not str or not s_in.isascii() or "\n" in s_in or "\r" in s_in or any(ord(c) < 32 or ord(c) == 127 for c in s_in):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in s_in.strip().split(";") if x.strip()]
        if not (1 <= len(items) <= 20):
            return u.inv(tid, "bad_input")
        deps, oss, ex_n = set(), set(), 0
        for it in items:
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 5 or not u.digits(cols[0]) or cols[1] not in ("windows", "linux", "macos", "all"):
                return u.inv(tid, "bad_input")
            l_p, d_p = cols[2], cols[3]
            if not l_p or not d_p or ".." in l_p or ".." in d_p or l_p.startswith("/") or d_p.startswith("/"):
                return u.inv(tid, "bad_input")
            deps.add(cols[0])
            oss.add(cols[1])
            if cols[4] != "-":
                exs = [x.strip() for x in cols[4].split(",") if x.strip()]
                if not exs:
                    return u.inv(tid, "bad_input")
                ex_n += len(exs)
        return {"task_id": tid, "status": "valid", "depots_n": len(deps), "mappings_n": len(items), "excl_rules": ex_n, "os_list": sorted(oss), "vdf_ok": len(deps) >= 1 and len(items) >= len(deps)}

    def fn_check_sb(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_in = d["cues"]
        cap = u.int_in(d["max_cps"], 5, 40)
        if cap is None or type(s_in) is not str or not s_in.isascii() or "\n" in s_in or "\r" in s_in or any(ord(c) < 32 or ord(c) == 127 for c in s_in):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in s_in.strip().split(";") if x.strip()]
        if not (1 <= len(items) <= 30):
            return u.inv(tid, "bad_input")
        ids, prev_s, hi_e, ov_c, ov_t, hi_cps = set(), -1, -1, 0, 0, 0
        for it in items:
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 4 or not cols[0] or cols[0] in ids or not (u.digits(cols[1]) and u.digits(cols[2])) or not cols[3]:
                return u.inv(tid, "bad_input")
            st_v, en_v = int(cols[1]), int(cols[2])
            if st_v < prev_s or en_v <= st_v or en_v > 86400000:
                return u.inv(tid, "bad_input")
            if hi_e != -1 and st_v < hi_e:
                ov_t += 1
            ids.add(cols[0])
            prev_s = st_v
            if en_v > hi_e:
                hi_e = en_v
            dur = en_v - st_v
            q, rem = divmod(len(cols[3]) * 10000, dur)
            c10 = q + (1 if (rem * 2 > dur or (rem * 2 == dur and (q & 1) == 1)) else 0)
            if c10 > hi_cps:
                hi_cps = c10
            if c10 > cap * 10:
                ov_c += 1
        return {"task_id": tid, "status": "valid", "cues_n": len(items), "max_cps_x10": hi_cps, "over_cps_n": ov_c, "overlaps_n": ov_t, "subs_ok": (ov_c == 0) and (ov_t == 0)}

    def fn_check_hr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["open_roles"], 1, 500)
        h = u.int_in(d["hired_n"], 0, 500)
        p = u.int_in(d["po_pending"], 0, 500)
        if any(x is None for x in (o, h, p)) or h > o:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "roles_left": o - h,
            "fill_bps": rhe(h * 10000, o),
            "queue_clear": (o == h) and (p == 0),
        }

    def fn_check_pt(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["charts_tot"], 1, 100000)
        up = u.int_in(d["updated_n"], 0, 100000)
        m = u.int_in(d["missing_sig"], 0, 100000)
        if any(x is None for x in (c, up, m)) or up > c or m > c:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "updated_bps": rhe(up * 10000, c),
            "charts_compliant": (c == up) and (m == 0),
        }

    CHECK_FNS = {
        "sw-game-steam-deck-verified-qa": fn_check_dk,
        "sw-game-steam-store-depot-vdf": fn_check_dp,
        "sw-game-subtitle-cps-timing-qa": fn_check_sb,
        "onet-7856-perform-administrative-duties-hiring-employees": fn_check_hr,
        "onet-9387-maintain-patients-records": fn_check_pt,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "tr_dc": "onet-9413-transcribe-dictation-variety-medical-reports",
        "rv_tr": "onet-9414-review-edit-transcribed-reports-dictated",
        "jg_ex": "onet-9417-translate-medical-jargon-abbreviations-expanded",
        "md_ck": "onet-9419-identify-mistakes-reports-check-doctors",
        "dt_rt": "onet-9420-perform-data-entry-data-retrieval",
    }

    def fn_check_tr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["audio_min"], 1, 10000)
        l = u.int_in(d["lines_out"], 1, 1000000)
        s = u.int_in(d["sla_min"], 1, 10000)
        if any(x is None for x in (a, l, s)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "lines_per_min": rhe(l, a),
            "within_sla": a <= s,
        }

    def fn_check_rv(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["reports_n"], 1, 10000)
        e = u.int_in(d["edits_n"], 0, 100000)
        c = u.int_in(d["crit_err"], 0, 10000)
        if any(x is None for x in (r, e, c)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "edits_per_rep_x10": rhe(e * 10, r),
            "qa_pass": c == 0,
        }

    def fn_check_jg(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["abbr_tot"], 1, 50000)
        e = u.int_in(d["expanded_n"], 0, 50000)
        m = u.int_in(d["ambig_n"], 0, 50000)
        if any(x is None for x in (a, e, m)) or e > a or m > a:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "expanded_bps": rhe(e * 10000, a),
            "clean_expand": (a == e) and (m == 0),
        }

    def fn_check_md(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["flags_n"], 1, 10000)
        r = u.int_in(d["resolved_n"], 0, 10000)
        p = u.int_in(d["pend_md"], 0, 10000)
        if any(x is None for x in (f, r, p)) or r > f or p > f - r:
            return u.inv(tid, "bad_input")
        op = f - r
        return {
            "task_id": tid,
            "status": "valid",
            "open_flags": op,
            "resolved_bps": rhe(r * 10000, f),
            "all_verified": op == 0,
        }

    def fn_check_dt(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["recs_in"], 1, 1000000)
        e = u.int_in(d["err_recs"], 0, 1000000)
        s = u.int_in(d["avg_sec"], 1, 3600)
        if any(x is None for x in (r, e, s)) or e > r:
            return u.inv(tid, "bad_input")
        ok = r - e
        return {
            "task_id": tid,
            "status": "valid",
            "clean_recs": ok,
            "acc_bps": rhe(ok * 10000, r),
            "total_min": rhe(r * s, 60),
        }

    CHECK_FNS = {
        "onet-9413-transcribe-dictation-variety-medical-reports": fn_check_tr,
        "onet-9414-review-edit-transcribed-reports-dictated": fn_check_rv,
        "onet-9417-translate-medical-jargon-abbreviations-expanded": fn_check_jg,
        "onet-9419-identify-mistakes-reports-check-doctors": fn_check_md,
        "onet-9420-perform-data-entry-data-retrieval": fn_check_dt,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "md_rp": "onet-9421-produce-medical-reports-correspondence-records",
        "cl_of": "onet-9424-perform-variety-clerical-office-tasks",
        "ap_sc": "onet-9426-receive-patients-schedule-appointments-maintain",
        "pcr_m": "pcr-mastermix-recipe",
        "coc_l": "sample-chain-custody",
    }

    def fn_check_mr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["reports_done"], 0, 10000)
        l = u.int_in(d["letters_done"], 0, 10000)
        t = u.int_in(d["target_docs"], 1, 20000)
        if any(x is None for x in (r, l, t)):
            return u.inv(tid, "bad_input")
        sm = r + l
        return {
            "task_id": tid,
            "status": "valid",
            "total_docs": sm,
            "attain_bps": rhe(sm * 10000, t),
            "met_target": sm >= t,
        }

    def fn_check_cl(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tasks_n"], 1, 10000)
        dn = u.int_in(d["done_n"], 0, 10000)
        o = u.int_in(d["overdue_n"], 0, 10000)
        if any(x is None for x in (t, dn, o)) or dn > t or o > t - dn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_tasks": t - dn,
            "done_bps": rhe(dn * 10000, t),
            "on_schedule": o == 0,
        }

    def fn_check_ap(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["slots_tot"], 1, 1000)
        b = u.int_in(d["booked_n"], 0, 1000)
        n = u.int_in(d["noshow_n"], 0, 1000)
        if any(x is None for x in (s, b, n)) or b > s or n > b:
            return u.inv(tid, "bad_input")
        sn = b - n
        return {
            "task_id": tid,
            "status": "valid",
            "seen_patients": sn,
            "util_bps": rhe(sn * 10000, s),
        }

    def fn_check_pc(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rx_n = u.int_in(d["rxns"], 1, 384)
        ov_p = u.int_in(d["overage_pct"], 0, 50)
        s_in = d["reagents"]
        if rx_n is None or ov_p is None or type(s_in) is not str or not s_in.isascii() or "\n" in s_in or "\r" in s_in or any(ord(c) < 32 or ord(c) == 127 for c in s_in):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in s_in.strip().split(";") if x.strip()]
        if not (1 <= len(items) <= 20):
            return u.inv(tid, "bad_input")
        seen, sum_u, out_r = set(), 0, []
        eff = rx_n * (100 + ov_p)
        for it in items:
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 2 or not cols[0] or cols[0] in seen or not u.digits(cols[1]):
                return u.inv(tid, "bad_input")
            v1 = int(cols[1])
            if v1 < 1 or v1 > 5000:
                return u.inv(tid, "bad_input")
            seen.add(cols[0])
            q, rem = divmod(v1 * eff, 100)
            amt = q + (1 if (rem * 2 > 100 or (rem * 2 == 100 and (q & 1) == 1)) else 0)
            sum_u += amt
            out_r.append(cols[0] + ":" + str(amt))
        return {"task_id": tid, "status": "valid", "reagents_n": len(items), "eff_rxns_x100": eff, "total_mix_ul_x10": sum_u, "recipe": out_r}

    def fn_check_cc(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_in = d["transfers"]
        lim_t = u.int_in(d["max_temp_c"], -80, 60)
        if lim_t is None or type(s_in) is not str or not s_in.isascii() or "\n" in s_in or "\r" in s_in or any(ord(c) < 32 or ord(c) == 127 for c in s_in):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in s_in.strip().split(";") if x.strip()]
        if not (1 <= len(items) <= 30):
            return u.inv(tid, "bad_input")
        last_m, last_to, no_sig, hi_t, gap_n = -1, None, 0, 0, 0
        for it in items:
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 5 or not cols[1] or not cols[2]:
                return u.inv(tid, "bad_input")
            ts, fr, to_p, s_b, t_c = cols
            if len(ts) != 16 or ts[10] != "T" or ts[13] != ":":
                return u.inv(tid, "bad_input")
            dt = u.parse_date(ts[:10])
            hh, mm = ts[11:13], ts[14:16]
            sb = u.csv_bool(s_b)
            tv = u.csv_int(t_c, -80, 60)
            if dt is None or not (u.digits(hh) and u.digits(mm)) or sb is None or tv is None:
                return u.inv(tid, "bad_input")
            hv, mv = int(hh), int(mm)
            if hv > 23 or mv > 59:
                return u.inv(tid, "bad_input")
            cur_m = dt.toordinal() * 1440 + hv * 60 + mv
            if cur_m < last_m:
                return u.inv(tid, "bad_input")
            if last_to is not None and fr != last_to:
                gap_n += 1
            if not sb: no_sig += 1
            if tv > lim_t: hi_t += 1
            last_m, last_to = cur_m, to_p
        return {"task_id": tid, "status": "valid", "transfers_n": len(items), "unsigned_n": no_sig, "temp_excursions": hi_t, "handover_gaps": gap_n, "custody_valid": (no_sig == 0) and (hi_t == 0) and (gap_n == 0)}

    CHECK_FNS = {
        "onet-9421-produce-medical-reports-correspondence-records": fn_check_mr,
        "onet-9424-perform-variety-clerical-office-tasks": fn_check_cl,
        "onet-9426-receive-patients-schedule-appointments-maintain": fn_check_ap,
        "pcr-mastermix-recipe": fn_check_pc,
        "sample-chain-custody": fn_check_cc,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Perform administrative duties, such as hiring employees, ordering supplies, or keeping records": "onet-7856-perform-administrative-duties-hiring-employees",
  "Maintain patients' records": "onet-9387-maintain-patients-records",
  "Transcribe dictation for a variety of medical reports": "onet-9413-transcribe-dictation-variety-medical-reports",
  "Review and edit transcribed reports or dictated material for spelling, grammar, clarity, consistency": "onet-9414-review-edit-transcribed-reports-dictated",
  "Translate medical jargon and abbreviations into their expanded forms": "onet-9417-translate-medical-jargon-abbreviations-expanded",
  "Identify mistakes in reports and check with doctors to obtain the correct information": "onet-9419-identify-mistakes-reports-check-doctors",
  "Perform data entry and data retrieval services": "onet-9420-perform-data-entry-data-retrieval",
  "Produce medical reports, correspondence, records, patient-care information, statistics, medical research": "onet-9421-produce-medical-reports-correspondence-records",
  "Perform a variety of clerical and office tasks": "onet-9424-perform-variety-clerical-office-tasks",
  "Receive patients, schedule appointments, and maintain patient records": "onet-9426-receive-patients-schedule-appointments-maintain",
  "Reaction count + 10% overage + 1x reagent uL to exact master-mix table": "pcr-mastermix-recipe",
  "Biobank/lab freezer transfer log to verified chain-of-custody JSON": "sample-chain-custody",
  "Static mesh UV2 chart bounding boxes to [0..1] bounds & overlap audit": "sw-game-lightmap-uv2-overlap-qa",
  "Translated CJK/Cyrillic/Latin game strings to missing font glyph check": "sw-game-localization-font-glyphs",
  "Deterministic sim/rollback netcode AST to non-deterministic API scan": "sw-game-lockstep-determinism-lint",
  "3D mesh LOD0..LOD3 stats JSON to >=50% reduction & material-slot parity": "sw-game-lod-triangle-ratio-qa",
  "Character animation frames atlas JSON to foot-pivot jitter & drift audit": "sw-game-sprite-pivot-consistency",
  "Game build UI font pt, input glyphs, Deck perf & cloud config to QA": "sw-game-steam-deck-verified-qa",
  "Game build folder tree + SteamPipe depot rules to validated .vdf pack": "sw-game-steam-store-depot-vdf",
  "Cutscene subtitle cues & durations JSON to 20-CPS reading-speed QA": "sw-game-subtitle-cps-timing-qa"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
