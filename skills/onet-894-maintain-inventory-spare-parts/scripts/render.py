#!/usr/bin/env python3
"""Deterministic renderer for onet-894-maintain-inventory-spare-parts."""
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
  "onet-894-maintain-inventory-spare-parts": "onet-894-maintain-inventory-spare-parts",
  "onet-898-feasibility-standardized-equipment-develop-specific": "onet-898-feasibility-standardized-equipment-develop-specific",
  "onet-899-enter-computer-copy-program-draw": "onet-899-enter-computer-copy-program-draw",
  "onet-901-develop-modify-industrial-electronic-devices": "onet-901-develop-modify-industrial-electronic-devices",
  "onet-9758-examine-passenger-documentation-destinations-assig": "onet-9758-examine-passenger-documentation-destinations-assig",
  "ops-hobby-songwriting-syllable-sc": "ops-hobby-songwriting-syllable-sc",
  "ops-hobby-sudoku-puzzle-valid": "ops-hobby-sudoku-puzzle-valid",
  "ops-hobby-synth-patch-sysex-len": "ops-hobby-synth-patch-sysex-len",
  "ops-hobby-terrarium-substrate-vol": "ops-hobby-terrarium-substrate-vol",
  "ops-hobby-ttrpg-xp-encounter-cr": "ops-hobby-ttrpg-xp-encounter-cr",
  "ops-hobby-weaving-warp-reed-calc": "ops-hobby-weaving-warp-reed-calc",
  "prorated-refund-calc": "prorated-refund-calc",
  "rc-lipo-charge-safety": "rc-lipo-charge-safety",
  "status-page-composer": "status-page-composer",
  "support-pii-scrub": "support-pii-scrub",
  "support-staffing-erlang-c": "support-staffing-erlang-c",
  "telescope-eyepiece-table": "telescope-eyepiece-table",
  "ttrpg-dice-odds-table": "ttrpg-dice-odds-table",
  "tutorial-prereq-checklist": "tutorial-prereq-checklist",
  "woodwork-plywood-cutlist": "woodwork-plywood-cutlist"
}
REQ_FIELDS = {
  "onet-894-maintain-inventory-spare-parts": [
    "on_hand",
    "reorder_pt",
    "unit_usd"
  ],
  "onet-898-feasibility-standardized-equipment-develop-specific": [
    "std_usd",
    "cust_usd",
    "units_n"
  ],
  "onet-899-enter-computer-copy-program-draw": [
    "sheets_n",
    "rev_num",
    "drc_err"
  ],
  "onet-901-develop-modify-industrial-electronic-devices": [
    "v_in_mv",
    "v_out_mv",
    "i_load_ma"
  ],
  "onet-9758-examine-passenger-documentation-destinations-assig": [
    "pax_tot",
    "docs_ok",
    "seats_rem"
  ],
  "ops-hobby-songwriting-syllable-sc": [
    "line1_syl",
    "line2_syl",
    "target_syl"
  ],
  "ops-hobby-sudoku-puzzle-valid": [
    "clues_n",
    "dup_cells",
    "empty_cells"
  ],
  "ops-hobby-synth-patch-sysex-len": [
    "sysex_hex"
  ],
  "ops-hobby-terrarium-substrate-vol": [
    "len_cm",
    "wid_cm",
    "depth_cm"
  ],
  "ops-hobby-ttrpg-xp-encounter-cr": [
    "party_n",
    "monsters_n",
    "raw_xp"
  ],
  "ops-hobby-weaving-warp-reed-calc": [
    "wid_in",
    "epi",
    "len_in",
    "waste_in"
  ],
  "prorated-refund-calc": [
    "bill_cents",
    "cycle_days",
    "used_days"
  ],
  "rc-lipo-charge-safety": [
    "mah",
    "cells_s",
    "c_rate"
  ],
  "status-page-composer": [
    "down_min",
    "aff_users",
    "sev_tier"
  ],
  "support-pii-scrub": [
    "tickets_n",
    "pii_hits",
    "redacted_n"
  ],
  "support-staffing-erlang-c": [
    "calls_hr",
    "aht_sec",
    "agents_n"
  ],
  "telescope-eyepiece-table": [
    "ap_mm",
    "fl_mm",
    "ep_mm"
  ],
  "ttrpg-dice-odds-table": [
    "n_dice",
    "sides",
    "mod_val"
  ],
  "tutorial-prereq-checklist": [
    "doc_md"
  ],
  "woodwork-plywood-cutlist": [
    "part_w_in",
    "part_l_in",
    "qty"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-894-maintain-inventory-spare-parts": [
    "on_hand",
    "reorder_pt",
    "unit_usd"
  ],
  "onet-898-feasibility-standardized-equipment-develop-specific": [
    "cust_usd",
    "std_usd",
    "units_n"
  ],
  "onet-899-enter-computer-copy-program-draw": [
    "drc_err",
    "rev_num",
    "sheets_n"
  ],
  "onet-901-develop-modify-industrial-electronic-devices": [
    "i_load_ma",
    "v_in_mv",
    "v_out_mv"
  ],
  "onet-9758-examine-passenger-documentation-destinations-assig": [
    "docs_ok",
    "pax_tot",
    "seats_rem"
  ],
  "ops-hobby-songwriting-syllable-sc": [
    "line1_syl",
    "line2_syl",
    "target_syl"
  ],
  "ops-hobby-sudoku-puzzle-valid": [
    "clues_n",
    "dup_cells",
    "empty_cells"
  ],
  "ops-hobby-synth-patch-sysex-len": [
    "sysex_hex"
  ],
  "ops-hobby-terrarium-substrate-vol": [
    "depth_cm",
    "len_cm",
    "wid_cm"
  ],
  "ops-hobby-ttrpg-xp-encounter-cr": [
    "monsters_n",
    "party_n",
    "raw_xp"
  ],
  "ops-hobby-weaving-warp-reed-calc": [
    "epi",
    "len_in",
    "waste_in",
    "wid_in"
  ],
  "prorated-refund-calc": [
    "bill_cents",
    "cycle_days",
    "used_days"
  ],
  "rc-lipo-charge-safety": [
    "c_rate",
    "cells_s",
    "mah"
  ],
  "status-page-composer": [
    "aff_users",
    "down_min",
    "sev_tier"
  ],
  "support-pii-scrub": [
    "pii_hits",
    "redacted_n",
    "tickets_n"
  ],
  "support-staffing-erlang-c": [
    "agents_n",
    "aht_sec",
    "calls_hr"
  ],
  "telescope-eyepiece-table": [
    "ap_mm",
    "ep_mm",
    "fl_mm"
  ],
  "ttrpg-dice-odds-table": [
    "mod_val",
    "n_dice",
    "sides"
  ],
  "tutorial-prereq-checklist": [
    "doc_md"
  ],
  "woodwork-plywood-cutlist": [
    "part_l_in",
    "part_w_in",
    "qty"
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
        "sp_inv": "onet-894-maintain-inventory-spare-parts",
        "eq_std": "onet-898-feasibility-standardized-equipment-develop-specific",
        "cad_sc": "onet-899-enter-computer-copy-program-draw",
        "el_dev": "onet-901-develop-modify-industrial-electronic-devices",
        "tut_pr": "tutorial-prereq-checklist",
    }

    def fn_render_sp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oh = u.int_in(d["on_hand"], 0, 100000)
        rp = u.int_in(d["reorder_pt"], 1, 100000)
        uu = u.int_in(d["unit_usd"], 1, 100000)
        if None in (oh, rp, uu):
            return u.inv(tid, "bad_input")
        gap = max(0, rp - oh)
        return {
            "task_id": tid,
            "status": "valid",
            "stock_val_usd": oh * uu,
            "order_qty": gap,
            "reorder_now": oh <= rp,
        }

    def fn_render_st(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        su = u.int_in(d["std_usd"], 1, 10000000)
        cu = u.int_in(d["cust_usd"], 1, 10000000)
        un = u.int_in(d["units_n"], 1, 10000)
        if None in (su, cu, un):
            return u.inv(tid, "bad_input")
        sav = (cu - su) * un
        return {
            "task_id": tid,
            "status": "valid",
            "total_std_usd": su * un,
            "savings_usd": sav,
            "prefer_std": su <= cu,
        }

    def fn_render_cd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["sheets_n"], 1, 500)
        rv = u.int_in(d["rev_num"], 1, 200)
        dr = u.int_in(d["drc_err"], 0, 10000)
        if None in (sh, rv, dr):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "next_rev": rv + 1,
            "drc_clean": dr == 0,
        }

    def fn_render_el(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vi = u.int_in(d["v_in_mv"], 1000, 60000)
        vo = u.int_in(d["v_out_mv"], 500, 48000)
        il = u.int_in(d["i_load_ma"], 1, 50000)
        if None in (vi, vo, il) or vo > vi:
            return u.inv(tid, "bad_input")
        # Linear regulator power dissipation in mW = (vi - vo) * il / 1000
        pd_mw = u.div_he((vi - vo) * il, 1000)
        po_mw = u.div_he(vo * il, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "p_out_mw": po_mw,
            "p_diss_mw": pd_mw,
            "heatsink_req": pd_mw >= 1000,
        }

    def fn_render_tp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["doc_md"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000) or s.count("`") % 2 != 0:
            return u.inv(tid, "bad_input")
        if "#" not in s and "`" not in s:
            return u.inv(tid, "bad_input")
        tools = set()
        pinned = set()
        parts = s.split("`")
        for idx in range(1, len(parts), 2):
            span = parts[idx].strip()
            if not span:
                return u.inv(tid, "bad_input")
            tok = span.split()[0]
            op = ">=" if ">=" in tok else ("==" if "==" in tok else "")
            if op:
                nm, ver = tok.split(op, 1)
                if not (1 <= len(nm) <= 24) or not ("a" <= nm[0] <= "z") or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-") for c in nm):
                    return u.inv(tid, "bad_input")
                if not ver or any(not (("0" <= c <= "9") or c == ".") for c in ver) or ver[0] == "." or ver[-1] == ".":
                    return u.inv(tid, "bad_input")
                tools.add(nm)
                pinned.add(nm + op + ver)
            else:
                if (1 <= len(tok) <= 24) and ("a" <= tok[0] <= "z") and all(("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-" for c in tok):
                    tools.add(tok)
        envs = set()
        n = len(s)
        i = 0
        while i < n:
            if s[i] == "$":
                if i + 1 < n and s[i + 1] == "{":
                    close = s.find("}", i + 2)
                    if close == -1:
                        return u.inv(tid, "bad_input")
                    nm = s[i + 2:close]
                    if not (2 <= len(nm) <= 32) or not ("A" <= nm[0] <= "Z") or any(not (("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_") for c in nm):
                        return u.inv(tid, "bad_input")
                    envs.add(nm)
                    i = close + 1
                else:
                    j = i + 1
                    while j < n and (("A" <= s[j] <= "Z") or ("0" <= s[j] <= "9") or s[j] == "_"):
                        j += 1
                    nm = s[i + 1:j]
                    if len(nm) >= 2 and ("A" <= nm[0] <= "Z") and len(nm) <= 32:
                        envs.add(nm)
                    i = j
            else:
                i += 1
        return {
            "task_id": tid,
            "status": "valid",
            "tool_count": len(tools),
            "cli_tools": sorted(tools),
            "pinned_versions": sorted(pinned),
            "env_vars": sorted(envs),
            "all_pinned": len(tools) > 0 and len(pinned) == len(tools),
        }

    RENDER_FNS = {
        "onet-894-maintain-inventory-spare-parts": fn_render_sp,
        "onet-898-feasibility-standardized-equipment-develop-specific": fn_render_st,
        "onet-899-enter-computer-copy-program-draw": fn_render_cd,
        "onet-901-develop-modify-industrial-electronic-devices": fn_render_el,
        "tutorial-prereq-checklist": fn_render_tp,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "sng_sy": "ops-hobby-songwriting-syllable-sc",
        "sdk_vl": "ops-hobby-sudoku-puzzle-valid",
        "syx_ln": "ops-hobby-synth-patch-sysex-len",
        "ter_vl": "ops-hobby-terrarium-substrate-vol",
        "rpg_xp": "ops-hobby-ttrpg-xp-encounter-cr",
    }

    def fn_render_sg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        l1 = u.int_in(d["line1_syl"], 1, 40)
        l2 = u.int_in(d["line2_syl"], 1, 40)
        tg = u.int_in(d["target_syl"], 1, 40)
        if None in (l1, l2, tg):
            return u.inv(tid, "bad_input")
        err = abs(l1 - tg) + abs(l2 - tg)
        return {
            "task_id": tid,
            "status": "valid",
            "total_syl": l1 + l2,
            "meter_err": err,
            "on_meter": err == 0,
        }

    def fn_render_sd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clues_n"], 1, 81)
        dp = u.int_in(d["dup_cells"], 0, 81)
        em = u.int_in(d["empty_cells"], 0, 81)
        if None in (cl, dp, em):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "filled_cells": 81 - em,
            "min_clues_ok": cl >= 17,
            "solved_valid": dp == 0 and em == 0 and cl >= 17,
        }

    def fn_render_sx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["sysex_hex"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        toks = s.split()
        if not (4 <= len(toks) <= 256):
            return u.inv(tid, "bad_input")
        hexd = "0123456789abcdefABCDEF"
        bs = []
        for t in toks:
            if len(t) != 2 or t[0] not in hexd or t[1] not in hexd:
                return u.inv(tid, "bad_input")
            bs.append(int(t, 16))
        framed = (bs[0] == 0xF0) and (bs[-1] == 0xF7) and all(b < 0x80 for b in bs[1:-1])
        exp_chk = (128 - (sum(bs[1:-2]) % 128)) % 128
        chk_ok = bs[-2] == exp_chk
        return {
            "task_id": tid,
            "status": "valid",
            "byte_count": len(bs),
            "payload_bytes": len(bs) - 2,
            "mfr_hex": f"{bs[1]:02X}",
            "framed_ok": framed,
            "checksum_ok": chk_ok,
            "sysex_valid": framed and chk_ok,
        }

    def fn_render_tr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["len_cm"], 10, 500)
        wd = u.int_in(d["wid_cm"], 10, 500)
        dp = u.int_in(d["depth_cm"], 1, 100)
        if None in (ln, wd, dp):
            return u.inv(tid, "bad_input")
        cm3 = ln * wd * dp
        lit_x10 = u.div_he(cm3, 100)
        bags_4l = (cm3 + 3999) // 4000
        return {
            "task_id": tid,
            "status": "valid",
            "vol_cm3": cm3,
            "liters_x10": lit_x10,
            "bags_4l": bags_4l,
        }

    def fn_render_xp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["party_n"], 1, 12)
        mn = u.int_in(d["monsters_n"], 1, 30)
        rx = u.int_in(d["raw_xp"], 10, 1000000)
        if None in (pn, mn, rx):
            return u.inv(tid, "bad_input")
        mult_x10 = 10 if mn == 1 else (15 if mn == 2 else (20 if mn <= 6 else 25))
        adj = u.div_he(rx * mult_x10, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "mult_x10": mult_x10,
            "adj_xp": adj,
            "xp_per_pc": rx // pn,
        }

    RENDER_FNS = {
        "ops-hobby-songwriting-syllable-sc": fn_render_sg,
        "ops-hobby-sudoku-puzzle-valid": fn_render_sd,
        "ops-hobby-synth-patch-sysex-len": fn_render_sx,
        "ops-hobby-terrarium-substrate-vol": fn_render_tr,
        "ops-hobby-ttrpg-xp-encounter-cr": fn_render_xp,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "wv_wp": "ops-hobby-weaving-warp-reed-calc",
        "rc_lp": "rc-lipo-charge-safety",
        "tel_e": "telescope-eyepiece-table",
        "dic_o": "ttrpg-dice-odds-table",
        "ply_c": "woodwork-plywood-cutlist",
    }

    def fn_render_wv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wi = u.int_in(d["wid_in"], 2, 120)
        ep = u.int_in(d["epi"], 4, 100)
        li = u.int_in(d["len_in"], 10, 1000)
        wa = u.int_in(d["waste_in"], 6, 120)
        if None in (wi, ep, li, wa):
            return u.inv(tid, "bad_input")
        ends = wi * ep
        tot_in = ends * (li + wa)
        return {
            "task_id": tid,
            "status": "valid",
            "warp_ends": ends,
            "warp_yd": (tot_in + 35) // 36,
        }

    def fn_render_lp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mh = u.int_in(d["mah"], 100, 30000)
        cs = u.int_in(d["cells_s"], 1, 12)
        cr = u.int_in(d["c_rate"], 1, 10)
        if None in (mh, cs, cr):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "chg_ma_1c": mh,
            "storage_mv": cs * 3850,
            "full_mv": cs * 4200,
            "safe_rate": cr <= 2,
        }

    def fn_render_tl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ap = u.int_in(d["ap_mm"], 50, 1000)
        fl = u.int_in(d["fl_mm"], 200, 5000)
        ep = u.int_in(d["ep_mm"], 2, 56)
        if None in (ap, fl, ep):
            return u.inv(tid, "bad_input")
        mag = u.div_he(fl, ep)
        ex_x10 = u.div_he(ap * 10, mag)
        return {
            "task_id": tid,
            "status": "valid",
            "mag_x": mag,
            "exit_pupil_x10": ex_x10,
            "within_limit": mag <= ap * 2,
        }

    def fn_render_dc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nd = u.int_in(d["n_dice"], 1, 20)
        sd = u.int_in(d["sides"], 4, 100)
        mv = u.int_in(d["mod_val"], -20, 50)
        if None in (nd, sd, mv):
            return u.inv(tid, "bad_input")
        mn = nd + mv
        mx = nd * sd + mv
        mean_x10 = (nd * (sd + 1) * 5) + mv * 10
        return {
            "task_id": tid,
            "status": "valid",
            "min_roll": mn,
            "max_roll": mx,
            "mean_x10": mean_x10,
        }

    def fn_render_pl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pw = u.int_in(d["part_w_in"], 2, 48)
        pl = u.int_in(d["part_l_in"], 2, 96)
        qt = u.int_in(d["qty"], 1, 200)
        if None in (pw, pl, qt):
            return u.inv(tid, "bad_input")
        area = pw * pl * qt
        # 4x8 sheet = 48*96 = 4608 sq in
        sheets = (area + 4607) // 4608
        return {
            "task_id": tid,
            "status": "valid",
            "area_sq_in": area,
            "min_sheets": sheets,
            "waste_sq_in": sheets * 4608 - area,
        }

    RENDER_FNS = {
        "ops-hobby-weaving-warp-reed-calc": fn_render_wv,
        "rc-lipo-charge-safety": fn_render_lp,
        "telescope-eyepiece-table": fn_render_tl,
        "ttrpg-dice-odds-table": fn_render_dc,
        "woodwork-plywood-cutlist": fn_render_pl,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "pax_bp": "onet-9758-examine-passenger-documentation-destinations-assig",
        "pro_rf": "prorated-refund-calc",
        "st_pg": "status-page-composer",
        "pii_sc": "support-pii-scrub",
        "erl_st": "support-staffing-erlang-c",
    }

    def fn_render_px(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pax_tot"], 1, 1000)
        dk = u.int_in(d["docs_ok"], 0, 1000)
        sr = u.int_in(d["seats_rem"], 0, 1000)
        if None in (pt, dk, sr) or dk > pt:
            return u.inv(tid, "bad_input")
        boardable = min(dk, sr)
        return {
            "task_id": tid,
            "status": "valid",
            "boarded": boardable,
            "denied_docs": pt - dk,
            "standby_needed": dk > sr,
        }

    def fn_render_rf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["bill_cents"], 100, 100000000)
        cd = u.int_in(d["cycle_days"], 1, 366)
        ud = u.int_in(d["used_days"], 0, 366)
        if None in (bc, cd, ud) or ud > cd:
            return u.inv(tid, "bad_input")
        rem = cd - ud
        ref = u.div_he(bc * rem, cd)
        return {
            "task_id": tid,
            "status": "valid",
            "unused_days": rem,
            "refund_cents": ref,
            "retained_cents": bc - ref,
        }

    def fn_render_pg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm = u.int_in(d["down_min"], 0, 43200)
        au = u.int_in(d["aff_users"], 0, 10000000)
        st = u.int_in(d["sev_tier"], 1, 3)
        if None in (dm, au, st):
            return u.inv(tid, "bad_input")
        # Monthly 30-day = 43200 min
        up_bps = u.div_he((43200 - dm) * 10000, 43200)
        return {
            "task_id": tid,
            "status": "valid",
            "uptime_bps": up_bps,
            "user_min_impact": dm * au,
            "major_outage": st == 1 or dm >= 60,
        }

    def fn_render_pi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tickets_n"], 1, 1000000)
        ph = u.int_in(d["pii_hits"], 0, 10000000)
        rn = u.int_in(d["redacted_n"], 0, 10000000)
        if None in (tn, ph, rn) or rn > ph:
            return u.inv(tid, "bad_input")
        rem = ph - rn
        return {
            "task_id": tid,
            "status": "valid",
            "unredacted_hits": rem,
            "scrub_bps": 10000 if ph == 0 else u.div_he(rn * 10000, ph),
            "zero_pii": rem == 0,
        }

    def fn_render_er(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["calls_hr"], 1, 100000)
        ah = u.int_in(d["aht_sec"], 10, 7200)
        ag = u.int_in(d["agents_n"], 1, 5000)
        if None in (ch, ah, ag):
            return u.inv(tid, "bad_input")
        # Traffic intensity A in milli-erlangs = calls_hr * aht_sec * 1000 / 3600
        merl = u.div_he(ch * ah * 1000, 3600)
        occ_bps = u.div_he(merl * 10, ag)
        return {
            "task_id": tid,
            "status": "valid",
            "milli_erlangs": merl,
            "occ_bps": occ_bps,
            "stable_queue": merl < ag * 1000,
        }

    RENDER_FNS = {
        "onet-9758-examine-passenger-documentation-destinations-assig": fn_render_px,
        "prorated-refund-calc": fn_render_rf,
        "status-page-composer": fn_render_pg,
        "support-pii-scrub": fn_render_pi,
        "support-staffing-erlang-c": fn_render_er,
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
