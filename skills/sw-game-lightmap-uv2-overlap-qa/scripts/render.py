#!/usr/bin/env python3
"""Deterministic renderer for sw-game-lightmap-uv2-overlap-qa."""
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

    def fn_render_uv(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["charts"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        seen = set()
        boxes = []
        oob = 0
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 5 or not ps[0] or ps[0] in seen:
                return u.inv(tid, "bad_input")
            vals = [u.csv_int(ps[i], -500, 1500) for i in range(1, 5)]
            if None in vals or vals[0] >= vals[2] or vals[1] >= vals[3]:
                return u.inv(tid, "bad_input")
            seen.add(ps[0])
            u0, v0, u1, v1 = vals
            if u0 < 0 or v0 < 0 or u1 > 1000 or v1 > 1000:
                oob += 1
            boxes.append((u0, v0, u1, v1))
        ovl = 0
        for i in range(len(boxes)):
            a = boxes[i]
            for j in range(i + 1, len(boxes)):
                b = boxes[j]
                if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                    ovl += 1
        return {
            "task_id": tid,
            "status": "valid",
            "charts_n": len(boxes),
            "oob_cnt": oob,
            "overlap_pairs": ovl,
            "uv2_clean": oob == 0 and ovl == 0,
        }

    def fn_render_gl(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        txt, gly = d["text"], d["font_glyphs"]
        for s in (txt, gly):
            if type(s) is not str or not s.isascii() or "\n" in s or "\r" in s or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
        need = {c for c in txt if c != " "}
        have = {c for c in gly if c != " "}
        if not need or not have:
            return u.inv(tid, "bad_input")
        missing = sorted(need - have)
        cov = len(need) - len(missing)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_chars": len(need),
            "covered_chars": cov,
            "missing_glyphs": "".join(missing),
            "cov_bps": u.div_he(cov * 10000, len(need)),
            "glyph_ok": len(missing) == 0,
        }

    def fn_render_lk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["sim_src"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        pairs = {")": "(", "}": "{", "]": "["}
        stk = []
        in_sq = False
        clean_chars = []
        for ch in s:
            if in_sq:
                if ch == "'":
                    in_sq = False
                clean_chars.append(" ")
            else:
                if ch == "'":
                    in_sq = True
                    clean_chars.append(" ")
                else:
                    if ch in "({[":
                        stk.append(ch)
                    elif ch in ")}]":
                        if not stk or stk[-1] != pairs[ch]:
                            return u.inv(tid, "bad_input")
                        stk.pop()
                    clean_chars.append(ch)
        if in_sq or stk:
            return u.inv(tid, "bad_input")
        masked = "".join(clean_chars)
        stmts = [p.strip() for p in masked.split(";") if p.strip()]
        if not stmts:
            return u.inv(tid, "bad_input")
        rng_set = {"Math.random", "Random.Range", "rand", "srand", "random"}
        clk_set = {"Date.now", "Time.time", "clock", "Instant.now"}
        flt_set = {"Math.sin", "Math.cos", "Math.tan", "Math.pow", "sin", "cos", "tan", "pow", "exp", "log"}
        hits = 0
        flagged = set()
        cats = set()
        n = len(masked)
        i = 0
        while i < n:
            c = masked[i]
            if c.isalpha() or c == "_":
                j = i + 1
                while j < n and (masked[j].isalnum() or masked[j] in "_."):
                    j += 1
                tok = masked[i:j]
                k = j
                while k < n and masked[k] == " ":
                    k += 1
                if k < n and masked[k] == "(":
                    if tok in rng_set:
                        hits += 1
                        flagged.add(tok)
                        cats.add("rng")
                    elif tok in clk_set:
                        hits += 1
                        flagged.add(tok)
                        cats.add("clock")
                    elif tok in flt_set:
                        hits += 1
                        flagged.add(tok)
                        cats.add("float_math")
                i = j
            else:
                i += 1
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(stmts),
            "nondet_hits": hits,
            "categories": sorted(cats),
            "flagged_apis": sorted(flagged),
            "rollback_safe": hits == 0,
        }

    def fn_render_ld(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["lods"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (2 <= len(rows) <= 6):
            return u.inv(tid, "bad_input")
        parsed = []
        for idx, r in enumerate(rows):
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 3 or not all(u.digits(x) for x in ps):
                return u.inv(tid, "bad_input")
            lv, tris, slots = int(ps[0]), int(ps[1]), int(ps[2])
            if lv != idx or not (1 <= tris <= 10000000) or not (1 <= slots <= 64):
                return u.inv(tid, "bad_input")
            parsed.append((tris, slots))
        base_slots = parsed[0][1]
        slot_diffs = sum(1 for _, sl in parsed[1:] if sl != base_slots)
        max_bps = 0
        for i in range(1, len(parsed)):
            bps = u.div_he(parsed[i][0] * 10000, parsed[i - 1][0])
            if bps > max_bps:
                max_bps = bps
        return {
            "task_id": tid,
            "status": "valid",
            "lods_n": len(parsed),
            "max_step_bps": max_bps,
            "slot_diffs": slot_diffs,
            "lod_ok": slot_diffs == 0 and max_bps <= 5500,
        }

    def fn_render_pv(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["frames"]
        mj = u.int_in(d["max_jitter_px"], 0, 100)
        if mj is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        seen = set()
        xs, ys = [], []
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 3 or not ps[0] or ps[0] in seen:
                return u.inv(tid, "bad_input")
            px = u.csv_int(ps[1], -512, 512)
            py = u.csv_int(ps[2], -512, 512)
            if px is None or py is None:
                return u.inv(tid, "bad_input")
            seen.add(ps[0])
            xs.append(px)
            ys.append(py)
        dx = max(xs) - min(xs)
        dy = max(ys) - min(ys)
        return {
            "task_id": tid,
            "status": "valid",
            "frames_n": len(xs),
            "dx_span": dx,
            "dy_span": dy,
            "pivot_ok": dx <= mj and dy <= mj,
        }

    RENDER_FNS = {
        "sw-game-lightmap-uv2-overlap-qa": fn_render_uv,
        "sw-game-localization-font-glyphs": fn_render_gl,
        "sw-game-lockstep-determinism-lint": fn_render_lk,
        "sw-game-lod-triangle-ratio-qa": fn_render_ld,
        "sw-game-sprite-pivot-consistency": fn_render_pv,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "dk_qa": "sw-game-steam-deck-verified-qa",
        "dp_vd": "sw-game-steam-store-depot-vdf",
        "sb_cp": "sw-game-subtitle-cps-timing-qa",
        "hr_ad": "onet-7856-perform-administrative-duties-hiring-employees",
        "pt_rc": "onet-9387-maintain-patients-records",
    }

    def fn_render_dk(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["build_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in [x.strip() for x in raw.strip().split(";") if x.strip()]:
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            k, v = seg.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"font_pt", "fps_min", "res", "controller", "cloud"}:
            return u.inv(tid, "bad_input")
        fp = u.csv_int(kv["font_pt"], 4, 72)
        fps = u.csv_int(kv["fps_min"], 1, 240)
        cl = u.csv_bool(kv["cloud"])
        ctl = kv["controller"]
        res = kv["res"]
        if None in (fp, fps, cl) or ctl not in ("full", "partial", "none") or "x" not in res:
            return u.inv(tid, "bad_input")
        rw, rh = res.split("x", 1)
        if not (u.digits(rw) and u.digits(rh)) or int(rw) < 320 or int(rh) < 200:
            return u.inv(tid, "bad_input")
        fails = []
        if fp < 9:
            fails.append("small_font")
        if fps < 30:
            fails.append("low_fps")
        if res not in ("1280x800", "1280x720"):
            fails.append("bad_res")
        if ctl != "full":
            fails.append("controller_incomplete")
        if not cl:
            fails.append("no_cloud_save")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "failed_checks": fails,
            "deck_verified": len(fails) == 0,
        }

    def fn_render_dp(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["vdf_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        depots = set()
        os_set = set()
        excl_n = 0
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 5 or not u.digits(ps[0]) or ps[1] not in ("windows", "linux", "macos", "all"):
                return u.inv(tid, "bad_input")
            lp, dp = ps[2], ps[3]
            if not lp or not dp or ".." in lp or ".." in dp or lp.startswith("/") or dp.startswith("/"):
                return u.inv(tid, "bad_input")
            depots.add(ps[0])
            os_set.add(ps[1])
            if ps[4] != "-":
                ex = [x.strip() for x in ps[4].split(",") if x.strip()]
                if not ex:
                    return u.inv(tid, "bad_input")
                excl_n += len(ex)
        return {
            "task_id": tid,
            "status": "valid",
            "depots_n": len(depots),
            "mappings_n": len(rows),
            "excl_rules": excl_n,
            "os_list": sorted(os_set),
            "vdf_ok": len(depots) >= 1 and len(rows) >= len(depots),
        }

    def fn_render_sb(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["cues"]
        mc = u.int_in(d["max_cps"], 5, 40)
        if mc is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        seen = set()
        prev_st = -1
        max_end = -1
        over_n = 0
        ovl_n = 0
        max_cps_x10 = 0
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 4 or not ps[0] or ps[0] in seen or not (u.digits(ps[1]) and u.digits(ps[2])) or not ps[3]:
                return u.inv(tid, "bad_input")
            st, en = int(ps[1]), int(ps[2])
            if st < prev_st or en <= st or en > 86400000:
                return u.inv(tid, "bad_input")
            if max_end != -1 and st < max_end:
                ovl_n += 1
            seen.add(ps[0])
            prev_st = st
            if en > max_end:
                max_end = en
            cps_x10 = u.div_he(len(ps[3]) * 10000, en - st)
            if cps_x10 > max_cps_x10:
                max_cps_x10 = cps_x10
            if cps_x10 > mc * 10:
                over_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "cues_n": len(rows),
            "max_cps_x10": max_cps_x10,
            "over_cps_n": over_n,
            "overlaps_n": ovl_n,
            "subs_ok": over_n == 0 and ovl_n == 0,
        }

    def fn_render_hr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["open_roles"], 1, 500)
        hn = u.int_in(d["hired_n"], 0, 500)
        pp = u.int_in(d["po_pending"], 0, 500)
        if None in (op, hn, pp) or hn > op:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "roles_left": op - hn,
            "fill_bps": u.div_he(hn * 10000, op),
            "queue_clear": hn == op and pp == 0,
        }

    def fn_render_pt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["charts_tot"], 1, 100000)
        un = u.int_in(d["updated_n"], 0, 100000)
        ms = u.int_in(d["missing_sig"], 0, 100000)
        if None in (ct, un, ms) or un > ct or ms > ct:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "updated_bps": u.div_he(un * 10000, ct),
            "charts_compliant": un == ct and ms == 0,
        }

    RENDER_FNS = {
        "sw-game-steam-deck-verified-qa": fn_render_dk,
        "sw-game-steam-store-depot-vdf": fn_render_dp,
        "sw-game-subtitle-cps-timing-qa": fn_render_sb,
        "onet-7856-perform-administrative-duties-hiring-employees": fn_render_hr,
        "onet-9387-maintain-patients-records": fn_render_pt,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "tr_dc": "onet-9413-transcribe-dictation-variety-medical-reports",
        "rv_tr": "onet-9414-review-edit-transcribed-reports-dictated",
        "jg_ex": "onet-9417-translate-medical-jargon-abbreviations-expanded",
        "md_ck": "onet-9419-identify-mistakes-reports-check-doctors",
        "dt_rt": "onet-9420-perform-data-entry-data-retrieval",
    }

    def fn_render_tr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        am = u.int_in(d["audio_min"], 1, 10000)
        lo = u.int_in(d["lines_out"], 1, 1000000)
        sm = u.int_in(d["sla_min"], 1, 10000)
        if None in (am, lo, sm):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "lines_per_min": u.div_he(lo, am),
            "within_sla": am <= sm,
        }

    def fn_render_rv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["reports_n"], 1, 10000)
        en = u.int_in(d["edits_n"], 0, 100000)
        ce = u.int_in(d["crit_err"], 0, 10000)
        if None in (rn, en, ce):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "edits_per_rep_x10": u.div_he(en * 10, rn),
            "qa_pass": ce == 0,
        }

    def fn_render_jg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["abbr_tot"], 1, 50000)
        ex = u.int_in(d["expanded_n"], 0, 50000)
        am = u.int_in(d["ambig_n"], 0, 50000)
        if None in (at, ex, am) or ex > at or am > at:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "expanded_bps": u.div_he(ex * 10000, at),
            "clean_expand": ex == at and am == 0,
        }

    def fn_render_md(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["flags_n"], 1, 10000)
        rn = u.int_in(d["resolved_n"], 0, 10000)
        pm = u.int_in(d["pend_md"], 0, 10000)
        if None in (fn, rn, pm) or rn > fn or pm > (fn - rn):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_flags": fn - rn,
            "resolved_bps": u.div_he(rn * 10000, fn),
            "all_verified": rn == fn,
        }

    def fn_render_dt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ri = u.int_in(d["recs_in"], 1, 1000000)
        er = u.int_in(d["err_recs"], 0, 1000000)
        as_s = u.int_in(d["avg_sec"], 1, 3600)
        if None in (ri, er, as_s) or er > ri:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_recs": ri - er,
            "acc_bps": u.div_he((ri - er) * 10000, ri),
            "total_min": u.div_he(ri * as_s, 60),
        }

    RENDER_FNS = {
        "onet-9413-transcribe-dictation-variety-medical-reports": fn_render_tr,
        "onet-9414-review-edit-transcribed-reports-dictated": fn_render_rv,
        "onet-9417-translate-medical-jargon-abbreviations-expanded": fn_render_jg,
        "onet-9419-identify-mistakes-reports-check-doctors": fn_render_md,
        "onet-9420-perform-data-entry-data-retrieval": fn_render_dt,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "md_rp": "onet-9421-produce-medical-reports-correspondence-records",
        "cl_of": "onet-9424-perform-variety-clerical-office-tasks",
        "ap_sc": "onet-9426-receive-patients-schedule-appointments-maintain",
        "pcr_m": "pcr-mastermix-recipe",
        "coc_l": "sample-chain-custody",
    }

    def fn_render_mr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["reports_done"], 0, 10000)
        ld = u.int_in(d["letters_done"], 0, 10000)
        td = u.int_in(d["target_docs"], 1, 20000)
        if None in (rd, ld, td):
            return u.inv(tid, "bad_input")
        tot = rd + ld
        return {
            "task_id": tid,
            "status": "valid",
            "total_docs": tot,
            "attain_bps": u.div_he(tot * 10000, td),
            "met_target": tot >= td,
        }

    def fn_render_cl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tasks_n"], 1, 10000)
        dn = u.int_in(d["done_n"], 0, 10000)
        ov = u.int_in(d["overdue_n"], 0, 10000)
        if None in (tn, dn, ov) or dn > tn or ov > (tn - dn):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_tasks": tn - dn,
            "done_bps": u.div_he(dn * 10000, tn),
            "on_schedule": ov == 0,
        }

    def fn_render_ap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["slots_tot"], 1, 1000)
        bn = u.int_in(d["booked_n"], 0, 1000)
        ns = u.int_in(d["noshow_n"], 0, 1000)
        if None in (st, bn, ns) or bn > st or ns > bn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "seen_patients": bn - ns,
            "util_bps": u.div_he((bn - ns) * 10000, st),
        }

    def fn_render_pc(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rx = u.int_in(d["rxns"], 1, 384)
        ov = u.int_in(d["overage_pct"], 0, 50)
        raw = d["reagents"]
        if None in (rx, ov) or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        seen = set()
        tot_x10 = 0
        recipe = []
        eff_x100 = rx * (100 + ov)
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 2 or not ps[0] or ps[0] in seen or not u.digits(ps[1]):
                return u.inv(tid, "bad_input")
            v1x = int(ps[1])
            if not (1 <= v1x <= 5000):
                return u.inv(tid, "bad_input")
            seen.add(ps[0])
            amt = u.div_he(v1x * eff_x100, 100)
            tot_x10 += amt
            recipe.append(f"{ps[0]}:{amt}")
        return {
            "task_id": tid,
            "status": "valid",
            "reagents_n": len(rows),
            "eff_rxns_x100": eff_x100,
            "total_mix_ul_x10": tot_x10,
            "recipe": recipe,
        }

    def fn_render_cc(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["transfers"]
        mt = u.int_in(d["max_temp_c"], -80, 60)
        if mt is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        prev_ts = -1
        prev_to = None
        unsig = 0
        excur = 0
        gaps = 0
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 5 or not ps[1] or not ps[2]:
                return u.inv(tid, "bad_input")
            ts_s, frm, to_, sg_s, tc_s = ps
            if len(ts_s) != 16 or ts_s[10] != "T" or ts_s[13] != ":":
                return u.inv(tid, "bad_input")
            dt = u.parse_date(ts_s[:10])
            hh, mm = ts_s[11:13], ts_s[14:16]
            sg = u.csv_bool(sg_s)
            tc = u.csv_int(tc_s, -80, 60)
            if dt is None or not (u.digits(hh) and u.digits(mm)) or sg is None or tc is None:
                return u.inv(tid, "bad_input")
            h_v, m_v = int(hh), int(mm)
            if h_v > 23 or m_v > 59:
                return u.inv(tid, "bad_input")
            cur_ts = dt.toordinal() * 1440 + h_v * 60 + m_v
            if cur_ts < prev_ts:
                return u.inv(tid, "bad_input")
            if prev_to is not None and frm != prev_to:
                gaps += 1
            if not sg:
                unsig += 1
            if tc > mt:
                excur += 1
            prev_ts = cur_ts
            prev_to = to_
        return {
            "task_id": tid,
            "status": "valid",
            "transfers_n": len(rows),
            "unsigned_n": unsig,
            "temp_excursions": excur,
            "handover_gaps": gaps,
            "custody_valid": unsig == 0 and excur == 0 and gaps == 0,
        }

    RENDER_FNS = {
        "onet-9421-produce-medical-reports-correspondence-records": fn_render_mr,
        "onet-9424-perform-variety-clerical-office-tasks": fn_render_cl,
        "onet-9426-receive-patients-schedule-appointments-maintain": fn_render_ap,
        "pcr-mastermix-recipe": fn_render_pc,
        "sample-chain-custody": fn_render_cc,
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
