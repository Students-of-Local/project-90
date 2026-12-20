#!/usr/bin/env python3
"""Clean-room independent verifier for onet-894-maintain-inventory-spare-parts."""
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

    def fn_check_sp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["on_hand"], 0, 100000)
        r = u.int_in(d["reorder_pt"], 1, 100000)
        c = u.int_in(d["unit_usd"], 1, 100000)
        if any(x is None for x in (h, r, c)):
            return u.inv(tid, "bad_input")
        df = r - h if r > h else 0
        return {
            "task_id": tid,
            "status": "valid",
            "stock_val_usd": h * c,
            "order_qty": df,
            "reorder_now": h <= r,
        }

    def fn_check_st(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["std_usd"], 1, 10000000)
        c = u.int_in(d["cust_usd"], 1, 10000000)
        n = u.int_in(d["units_n"], 1, 10000)
        if any(x is None for x in (s, c, n)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "total_std_usd": n * s,
            "savings_usd": n * c - n * s,
            "prefer_std": s <= c,
        }

    def fn_check_cd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sheets_n"], 1, 500)
        r = u.int_in(d["rev_num"], 1, 200)
        e = u.int_in(d["drc_err"], 0, 10000)
        if any(x is None for x in (s, r, e)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "next_rev": 1 + r,
            "drc_clean": e == 0,
        }

    def fn_check_el(tid, d, u):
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
        vin = u.int_in(d["v_in_mv"], 1000, 60000)
        vout = u.int_in(d["v_out_mv"], 500, 48000)
        ma = u.int_in(d["i_load_ma"], 1, 50000)
        if any(x is None for x in (vin, vout, ma)) or vout > vin:
            return u.inv(tid, "bad_input")
        pd = rhe((vin - vout) * ma, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "p_out_mw": rhe(vout * ma, 1000),
            "p_diss_mw": pd,
            "heatsink_req": pd >= 1000,
        }

    def fn_check_tp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["doc_md"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        bt_pos = [idx for idx, ch in enumerate(body) if ch == "`"]
        if len(bt_pos) % 2 != 0:
            return u.inv(tid, "bad_input")
        if body.find("#") == -1 and not bt_pos:
            return u.inv(tid, "bad_input")
        cli = set()
        pins = set()
        for k in range(0, len(bt_pos), 2):
            seg = body[bt_pos[k] + 1:bt_pos[k + 1]].strip()
            if not seg:
                return u.inv(tid, "bad_input")
            head = seg.split(" ")[0]
            pos_ge = head.find(">=")
            pos_eq = head.find("==")
            if pos_ge != -1 or pos_eq != -1:
                op = ">=" if pos_ge != -1 else "=="
                idx_op = pos_ge if pos_ge != -1 else pos_eq
                nm = head[:idx_op]
                vr = head[idx_op + 2:]
                if len(nm) < 1 or len(nm) > 24 or not ("a" <= nm[0] <= "z"):
                    return u.inv(tid, "bad_input")
                for c in nm:
                    if not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-"):
                        return u.inv(tid, "bad_input")
                if not vr or vr[0] == "." or vr[-1] == ".":
                    return u.inv(tid, "bad_input")
                for c in vr:
                    if not (("0" <= c <= "9") or c == "."):
                        return u.inv(tid, "bad_input")
                cli.add(nm)
                pins.add(nm + op + vr)
            else:
                ok_nm = 1 <= len(head) <= 24 and ("a" <= head[0] <= "z")
                if ok_nm:
                    for c in head:
                        if not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-"):
                            ok_nm = False
                            break
                if ok_nm:
                    cli.add(head)
        evars = set()
        pos = 0
        ln = len(body)
        while pos < ln:
            if body[pos] == "$":
                if pos + 1 < ln and body[pos + 1] == "{":
                    end = body.find("}", pos + 2)
                    if end == -1:
                        return u.inv(tid, "bad_input")
                    vname = body[pos + 2:end]
                    if len(vname) < 2 or len(vname) > 32 or not ("A" <= vname[0] <= "Z"):
                        return u.inv(tid, "bad_input")
                    for c in vname:
                        if not (("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_"):
                            return u.inv(tid, "bad_input")
                    evars.add(vname)
                    pos = end + 1
                else:
                    end = pos + 1
                    while end < ln and (("A" <= body[end] <= "Z") or ("0" <= body[end] <= "9") or body[end] == "_"):
                        end += 1
                    vname = body[pos + 1:end]
                    if 2 <= len(vname) <= 32 and ("A" <= vname[0] <= "Z"):
                        evars.add(vname)
                    pos = end
            else:
                pos += 1
        return {
            "task_id": tid,
            "status": "valid",
            "tool_count": len(cli),
            "cli_tools": sorted(cli),
            "pinned_versions": sorted(pins),
            "env_vars": sorted(evars),
            "all_pinned": (len(cli) > 0) and (len(pins) == len(cli)),
        }

    CHECK_FNS = {
        "onet-894-maintain-inventory-spare-parts": fn_check_sp,
        "onet-898-feasibility-standardized-equipment-develop-specific": fn_check_st,
        "onet-899-enter-computer-copy-program-draw": fn_check_cd,
        "onet-901-develop-modify-industrial-electronic-devices": fn_check_el,
        "tutorial-prereq-checklist": fn_check_tp,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "sng_sy": "ops-hobby-songwriting-syllable-sc",
        "sdk_vl": "ops-hobby-sudoku-puzzle-valid",
        "syx_ln": "ops-hobby-synth-patch-sysex-len",
        "ter_vl": "ops-hobby-terrarium-substrate-vol",
        "rpg_xp": "ops-hobby-ttrpg-xp-encounter-cr",
    }

    def fn_check_sg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["line1_syl"], 1, 40)
        b = u.int_in(d["line2_syl"], 1, 40)
        t = u.int_in(d["target_syl"], 1, 40)
        if any(x is None for x in (a, b, t)):
            return u.inv(tid, "bad_input")
        d1 = a - t if a >= t else t - a
        d2 = b - t if b >= t else t - b
        return {
            "task_id": tid,
            "status": "valid",
            "total_syl": a + b,
            "meter_err": d1 + d2,
            "on_meter": d1 + d2 == 0,
        }

    def fn_check_sd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clues_n"], 1, 81)
        dp = u.int_in(d["dup_cells"], 0, 81)
        e = u.int_in(d["empty_cells"], 0, 81)
        if any(x is None for x in (c, dp, e)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "filled_cells": 81 - e,
            "min_clues_ok": c >= 17,
            "solved_valid": (dp == 0) and (e == 0) and (c >= 17),
        }

    def fn_check_sx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["sysex_hex"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        items = body.split()
        if len(items) < 4 or len(items) > 256:
            return u.inv(tid, "bad_input")
        vals = []
        for it in items:
            if len(it) != 2:
                return u.inv(tid, "bad_input")
            for c in it:
                if not (("0" <= c <= "9") or ("a" <= c <= "f") or ("A" <= c <= "F")):
                    return u.inv(tid, "bad_input")
            vals.append(int(it, 16))
        body_ok = True
        for b in vals[1:-1]:
            if b >= 128:
                body_ok = False
                break
        fr = (vals[0] == 240) and (vals[-1] == 247) and body_ok
        rem = sum(vals[1:-2]) & 127
        chk = (128 - rem) & 127
        c_ok = vals[-2] == chk
        hchars = "0123456789ABCDEF"
        mfr = hchars[vals[1] >> 4] + hchars[vals[1] & 15]
        return {
            "task_id": tid,
            "status": "valid",
            "byte_count": len(vals),
            "payload_bytes": len(vals) - 2,
            "mfr_hex": mfr,
            "framed_ok": fr,
            "checksum_ok": c_ok,
            "sysex_valid": fr and c_ok,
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
        l = u.int_in(d["len_cm"], 10, 500)
        w = u.int_in(d["wid_cm"], 10, 500)
        dp = u.int_in(d["depth_cm"], 1, 100)
        if any(x is None for x in (l, w, dp)):
            return u.inv(tid, "bad_input")
        v = l * w * dp
        q, rem = divmod(v, 4000)
        return {
            "task_id": tid,
            "status": "valid",
            "vol_cm3": v,
            "liters_x10": rhe(v, 100),
            "bags_4l": q + (1 if rem else 0),
        }

    def fn_check_xp(tid, d, u):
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
        p = u.int_in(d["party_n"], 1, 12)
        m = u.int_in(d["monsters_n"], 1, 30)
        x = u.int_in(d["raw_xp"], 10, 1000000)
        if any(v is None for v in (p, m, x)):
            return u.inv(tid, "bad_input")
        if m == 1:
            mx = 10
        elif m == 2:
            mx = 15
        elif m <= 6:
            mx = 20
        else:
            mx = 25
        return {
            "task_id": tid,
            "status": "valid",
            "mult_x10": mx,
            "adj_xp": rhe(x * mx, 10),
            "xp_per_pc": x // p,
        }

    CHECK_FNS = {
        "ops-hobby-songwriting-syllable-sc": fn_check_sg,
        "ops-hobby-sudoku-puzzle-valid": fn_check_sd,
        "ops-hobby-synth-patch-sysex-len": fn_check_sx,
        "ops-hobby-terrarium-substrate-vol": fn_check_tr,
        "ops-hobby-ttrpg-xp-encounter-cr": fn_check_xp,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "wv_wp": "ops-hobby-weaving-warp-reed-calc",
        "rc_lp": "rc-lipo-charge-safety",
        "tel_e": "telescope-eyepiece-table",
        "dic_o": "ttrpg-dice-odds-table",
        "ply_c": "woodwork-plywood-cutlist",
    }

    def fn_check_wv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wid_in"], 2, 120)
        e = u.int_in(d["epi"], 4, 100)
        l = u.int_in(d["len_in"], 10, 1000)
        wa = u.int_in(d["waste_in"], 6, 120)
        if any(x is None for x in (w, e, l, wa)):
            return u.inv(tid, "bad_input")
        en = w * e
        q, rem = divmod(en * (l + wa), 36)
        return {
            "task_id": tid,
            "status": "valid",
            "warp_ends": en,
            "warp_yd": q + (1 if rem else 0),
        }

    def fn_check_lp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mah"], 100, 30000)
        s = u.int_in(d["cells_s"], 1, 12)
        c = u.int_in(d["c_rate"], 1, 10)
        if any(x is None for x in (m, s, c)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "chg_ma_1c": m,
            "storage_mv": 3850 * s,
            "full_mv": 4200 * s,
            "safe_rate": c <= 2,
        }

    def fn_check_tl(tid, d, u):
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
        a = u.int_in(d["ap_mm"], 50, 1000)
        f = u.int_in(d["fl_mm"], 200, 5000)
        e = u.int_in(d["ep_mm"], 2, 56)
        if any(x is None for x in (a, f, e)):
            return u.inv(tid, "bad_input")
        mg = rhe(f, e)
        return {
            "task_id": tid,
            "status": "valid",
            "mag_x": mg,
            "exit_pupil_x10": rhe(a * 10, mg),
            "within_limit": mg <= 2 * a,
        }

    def fn_check_dc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["n_dice"], 1, 20)
        s = u.int_in(d["sides"], 4, 100)
        m = u.int_in(d["mod_val"], -20, 50)
        if any(x is None for x in (n, s, m)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "min_roll": n + m,
            "max_roll": n * s + m,
            "mean_x10": 5 * n * (s + 1) + 10 * m,
        }

    def fn_check_pl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["part_w_in"], 2, 48)
        l = u.int_in(d["part_l_in"], 2, 96)
        q = u.int_in(d["qty"], 1, 200)
        if any(x is None for x in (w, l, q)):
            return u.inv(tid, "bad_input")
        ar = w * l * q
        sh, rem = divmod(ar, 4608)
        tot_sh = sh + (1 if rem else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "area_sq_in": ar,
            "min_sheets": tot_sh,
            "waste_sq_in": tot_sh * 4608 - ar,
        }

    CHECK_FNS = {
        "ops-hobby-weaving-warp-reed-calc": fn_check_wv,
        "rc-lipo-charge-safety": fn_check_lp,
        "telescope-eyepiece-table": fn_check_tl,
        "ttrpg-dice-odds-table": fn_check_dc,
        "woodwork-plywood-cutlist": fn_check_pl,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "pax_bp": "onet-9758-examine-passenger-documentation-destinations-assig",
        "pro_rf": "prorated-refund-calc",
        "st_pg": "status-page-composer",
        "pii_sc": "support-pii-scrub",
        "erl_st": "support-staffing-erlang-c",
    }

    def fn_check_px(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pax_tot"], 1, 1000)
        ok = u.int_in(d["docs_ok"], 0, 1000)
        s = u.int_in(d["seats_rem"], 0, 1000)
        if any(x is None for x in (p, ok, s)) or ok > p:
            return u.inv(tid, "bad_input")
        bd = ok if ok <= s else s
        return {
            "task_id": tid,
            "status": "valid",
            "boarded": bd,
            "denied_docs": p - ok,
            "standby_needed": ok > s,
        }

    def fn_check_rf(tid, d, u):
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
        b = u.int_in(d["bill_cents"], 100, 100000000)
        c = u.int_in(d["cycle_days"], 1, 366)
        us = u.int_in(d["used_days"], 0, 366)
        if any(x is None for x in (b, c, us)) or us > c:
            return u.inv(tid, "bad_input")
        left = c - us
        rf = rhe(b * left, c)
        return {
            "task_id": tid,
            "status": "valid",
            "unused_days": left,
            "refund_cents": rf,
            "retained_cents": b - rf,
        }

    def fn_check_pg(tid, d, u):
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
        m = u.int_in(d["down_min"], 0, 43200)
        us = u.int_in(d["aff_users"], 0, 10000000)
        s = u.int_in(d["sev_tier"], 1, 3)
        if any(x is None for x in (m, us, s)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "uptime_bps": rhe((43200 - m) * 10000, 43200),
            "user_min_impact": m * us,
            "major_outage": (s == 1) or (m >= 60),
        }

    def fn_check_pi(tid, d, u):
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
        t = u.int_in(d["tickets_n"], 1, 1000000)
        p = u.int_in(d["pii_hits"], 0, 10000000)
        r = u.int_in(d["redacted_n"], 0, 10000000)
        if any(x is None for x in (t, p, r)) or r > p:
            return u.inv(tid, "bad_input")
        left = p - r
        return {
            "task_id": tid,
            "status": "valid",
            "unredacted_hits": left,
            "scrub_bps": 10000 if p == 0 else rhe(r * 10000, p),
            "zero_pii": left == 0,
        }

    def fn_check_er(tid, d, u):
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
        c = u.int_in(d["calls_hr"], 1, 100000)
        h = u.int_in(d["aht_sec"], 10, 7200)
        a = u.int_in(d["agents_n"], 1, 5000)
        if any(x is None for x in (c, h, a)):
            return u.inv(tid, "bad_input")
        me = rhe(c * h * 1000, 3600)
        return {
            "task_id": tid,
            "status": "valid",
            "milli_erlangs": me,
            "occ_bps": rhe(me * 10, a),
            "stable_queue": me < 1000 * a,
        }

    CHECK_FNS = {
        "onet-9758-examine-passenger-documentation-destinations-assig": fn_check_px,
        "prorated-refund-calc": fn_check_rf,
        "status-page-composer": fn_check_pg,
        "support-pii-scrub": fn_check_pi,
        "support-staffing-erlang-c": fn_check_er,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Maintain inventory of spare parts": "onet-894-maintain-inventory-spare-parts",
  "Determine feasibility of using standardized equipment or develop specifications for equipment required": "onet-898-feasibility-standardized-equipment-develop-specific",
  "Enter information into computer to copy program or to draw, modify, or store schematics": "onet-899-enter-computer-copy-program-draw",
  "Develop or modify industrial electronic devices, circuits, or equipment, according to available specifications": "onet-901-develop-modify-industrial-electronic-devices",
  "Examine passenger documentation to determine destinations and to assign boarding passes": "onet-9758-examine-passenger-documentation-destinations-assig",
  "Song lyric stanzas + target meter template to syllable-count & rhyme QA": "ops-hobby-songwriting-syllable-sc",
  "9x9 Sudoku clue & candidate solution strings to Latin-box & clue QA": "ops-hobby-sudoku-puzzle-valid",
  "MIDI SysEx patch hex dump to F0..F7 framing, byte count & checksum QA": "ops-hobby-synth-patch-sysex-len",
  "Enclosure base cm + drainage/charcoal/ABG layer depths to liter bags": "ops-hobby-terrarium-substrate-vol",
  "Party levels + monster CR/XP list to encounter multiplier & loot split": "ops-hobby-ttrpg-xp-encounter-cr",
  "Weaving width/length, EPI/PPI, shrinkage & loom waste to warp & weft yd": "ops-hobby-weaving-warp-reed-calc",
  "Billing cycle dates + cancel date to exact prorated refund JSON": "prorated-refund-calc",
  "LiPo pack specs (mAh, S-count, C-rating) to 1C charge amps & storage V": "rc-lipo-charge-safety",
  "Incident telemetry card to structured status-page update": "status-page-composer",
  "Support ticket export to zero-PII training/analytics dataset": "support-pii-scrub",
  "Hourly ticket volume, AHT & target SLA % to Erlang-C agent staffing table": "support-staffing-erlang-c",
  "Telescope aperture/focal-length + eyepiece list to mag, exit-pupil & TFOV": "telescope-eyepiece-table",
  "Dice expression (e.g. 4d6kh3, 2d20adv+5) to exact mean, min, max & PMF": "ttrpg-dice-odds-table",
  "Technical tutorial Markdown to extracted CLI tools, versions & env vars": "tutorial-prereq-checklist",
  "Cabinet part dimensions + blade kerf to 4x8 sheet cut-plan & board-feet": "woodwork-plywood-cutlist"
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
