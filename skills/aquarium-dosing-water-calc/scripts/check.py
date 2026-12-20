#!/usr/bin/env python3
"""Clean-room independent verifier for aquarium-dosing-water-calc."""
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
  "aquarium-dosing-water-calc": "aquarium-dosing-water-calc",
  "chess-pgn-header-lint": "chess-pgn-header-lint",
  "music-midi-note-freq-map": "music-midi-note-freq-map",
  "ops-hobby-abc-notation-transpose": "ops-hobby-abc-notation-transpose",
  "ops-hobby-astro-subframe-snr-plan": "ops-hobby-astro-subframe-snr-plan",
  "ops-hobby-bonsai-soil-sieve-mix": "ops-hobby-bonsai-soil-sieve-mix",
  "ops-hobby-bookbinding-signature": "ops-hobby-bookbinding-signature",
  "ops-hobby-calligraphy-nib-xheight": "ops-hobby-calligraphy-nib-xheight",
  "ops-hobby-cocktail-batch-dilution": "ops-hobby-cocktail-batch-dilution",
  "ops-hobby-coffee-water-mineral": "ops-hobby-coffee-water-mineral",
  "ops-hobby-crochet-amigurumi-rnd": "ops-hobby-crochet-amigurumi-rnd",
  "ops-hobby-crossstitch-floss-skein": "ops-hobby-crossstitch-floss-skein",
  "ops-hobby-crossword-grid-sym-qa": "ops-hobby-crossword-grid-sym-qa",
  "ops-hobby-darkroom-fstop-timing": "ops-hobby-darkroom-fstop-timing",
  "ops-hobby-drum-rudiment-tempo": "ops-hobby-drum-rudiment-tempo",
  "ops-hobby-espresso-dialin-ratio": "ops-hobby-espresso-dialin-ratio",
  "ops-hobby-ferment-brine-salt-pct": "ops-hobby-ferment-brine-salt-pct",
  "ops-hobby-film-dev-reciproc-math": "ops-hobby-film-dev-reciproc-math",
  "ops-hobby-fpv-vtx-channel-band": "ops-hobby-fpv-vtx-channel-band",
  "ops-hobby-geocache-checksum-puzzle": "ops-hobby-geocache-checksum-puzzle"
}
REQ_FIELDS = {
  "aquarium-dosing-water-calc": [
    "len_in",
    "wid_in",
    "hgt_in"
  ],
  "chess-pgn-header-lint": [
    "str_tags",
    "res_match",
    "move_errs"
  ],
  "music-midi-note-freq-map": [
    "midi_note",
    "a4_hz",
    "semi_off"
  ],
  "ops-hobby-abc-notation-transpose": [
    "notes",
    "semi_shift",
    "meter_ok"
  ],
  "ops-hobby-astro-subframe-snr-plan": [
    "sess_min",
    "sub_sec",
    "overhead_s"
  ],
  "ops-hobby-bonsai-soil-sieve-mix": [
    "len_cm",
    "wid_cm",
    "dep_cm"
  ],
  "ops-hobby-bookbinding-signature": [
    "pages",
    "sheets_sig",
    "blank_ok"
  ],
  "ops-hobby-calligraphy-nib-xheight": [
    "nib_mm10",
    "x_nibs",
    "asc_nibs"
  ],
  "ops-hobby-cocktail-batch-dilution": [
    "base_ml",
    "guests",
    "dil_pct"
  ],
  "ops-hobby-coffee-water-mineral": [
    "liters",
    "gh_ppm",
    "kh_ppm"
  ],
  "ops-hobby-crochet-amigurumi-rnd": [
    "prev_st",
    "inc_st",
    "dec_st"
  ],
  "ops-hobby-crossstitch-floss-skein": [
    "stitches",
    "aida_ct",
    "strands"
  ],
  "ops-hobby-crossword-grid-sym-qa": [
    "black_sq",
    "asym_err",
    "short_wds"
  ],
  "ops-hobby-darkroom-fstop-timing": [
    "base_ds",
    "add_pct",
    "sub_pct"
  ],
  "ops-hobby-drum-rudiment-tempo": [
    "cur_bpm",
    "goal_bpm",
    "step_bpm"
  ],
  "ops-hobby-espresso-dialin-ratio": [
    "dose_g10",
    "yield_g10",
    "tds_bps"
  ],
  "ops-hobby-ferment-brine-salt-pct": [
    "prod_g",
    "water_g",
    "sal_bps"
  ],
  "ops-hobby-film-dev-reciproc-math": [
    "meter_s",
    "corr_pct",
    "dev_temp_c"
  ],
  "ops-hobby-fpv-vtx-channel-band": [
    "pilots",
    "min_sep_mhz",
    "imd_hits"
  ],
  "ops-hobby-geocache-checksum-puzzle": [
    "lat_sum",
    "lon_sum",
    "exp_root"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "aquarium-dosing-water-calc": [
    "hgt_in",
    "len_in",
    "wid_in"
  ],
  "chess-pgn-header-lint": [
    "move_errs",
    "res_match",
    "str_tags"
  ],
  "music-midi-note-freq-map": [
    "a4_hz",
    "midi_note",
    "semi_off"
  ],
  "ops-hobby-abc-notation-transpose": [
    "meter_ok",
    "notes",
    "semi_shift"
  ],
  "ops-hobby-astro-subframe-snr-plan": [
    "overhead_s",
    "sess_min",
    "sub_sec"
  ],
  "ops-hobby-bonsai-soil-sieve-mix": [
    "dep_cm",
    "len_cm",
    "wid_cm"
  ],
  "ops-hobby-bookbinding-signature": [
    "blank_ok",
    "pages",
    "sheets_sig"
  ],
  "ops-hobby-calligraphy-nib-xheight": [
    "asc_nibs",
    "nib_mm10",
    "x_nibs"
  ],
  "ops-hobby-cocktail-batch-dilution": [
    "base_ml",
    "dil_pct",
    "guests"
  ],
  "ops-hobby-coffee-water-mineral": [
    "gh_ppm",
    "kh_ppm",
    "liters"
  ],
  "ops-hobby-crochet-amigurumi-rnd": [
    "dec_st",
    "inc_st",
    "prev_st"
  ],
  "ops-hobby-crossstitch-floss-skein": [
    "aida_ct",
    "stitches",
    "strands"
  ],
  "ops-hobby-crossword-grid-sym-qa": [
    "asym_err",
    "black_sq",
    "short_wds"
  ],
  "ops-hobby-darkroom-fstop-timing": [
    "add_pct",
    "base_ds",
    "sub_pct"
  ],
  "ops-hobby-drum-rudiment-tempo": [
    "cur_bpm",
    "goal_bpm",
    "step_bpm"
  ],
  "ops-hobby-espresso-dialin-ratio": [
    "dose_g10",
    "tds_bps",
    "yield_g10"
  ],
  "ops-hobby-ferment-brine-salt-pct": [
    "prod_g",
    "sal_bps",
    "water_g"
  ],
  "ops-hobby-film-dev-reciproc-math": [
    "corr_pct",
    "dev_temp_c",
    "meter_s"
  ],
  "ops-hobby-fpv-vtx-channel-band": [
    "imd_hits",
    "min_sep_mhz",
    "pilots"
  ],
  "ops-hobby-geocache-checksum-puzzle": [
    "exp_root",
    "lat_sum",
    "lon_sum"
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

    def fn_check_aqua_dose(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        l_v = u.int_in(d["len_in"], 6, 240)
        w_v = u.int_in(d["wid_in"], 6, 120)
        h_v = u.int_in(d["hgt_in"], 6, 120)
        if any(v is None for v in (l_v, w_v, h_v)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        vol = l_v * w_v * h_v
        gx10 = rhe(vol * 10, 231)
        ltr = rhe(vol * 16387, 1000000)
        dose = rhe(gx10, 100)
        if dose < 1:
            dose = 1
        return {
            "task_id": tid,
            "status": "valid",
            "gallons_x10": gx10,
            "liters": ltr,
            "fert_ml": dose,
        }

    def fn_check_chess_pgn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        t_n = u.int_in(d["str_tags"], 0, 7)
        r_m = u.int_in(d["res_match"], 0, 1)
        m_e = u.int_in(d["move_errs"], 0, 1000)
        if any(v is None for v in (t_n, r_m, m_e)):
            return u.inv(tid, "bad_input")
        gap = 7 - t_n
        ok = (gap == 0) and (r_m == 1) and (m_e == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_str_tags": gap,
            "pgn_valid": ok,
        }

    def fn_check_midi_freq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        note = u.int_in(d["midi_note"], 0, 127)
        ref = u.int_in(d["a4_hz"], 415, 466)
        off = u.int_in(d["semi_off"], -24, 24)
        if any(v is None for v in (note, ref, off)):
            return u.inv(tid, "bad_input")
        tgt = note + off
        valid_r = (tgt >= 0) and (tgt <= 127)
        cts = (tgt - 69) * 100
        return {
            "task_id": tid,
            "status": "valid",
            "target_midi": tgt,
            "cents_from_a4": cts,
            "in_midi_range": valid_r,
        }

    def fn_check_abc_trans(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["notes"], 1, 50000)
        sft = u.int_in(d["semi_shift"], -12, 12)
        mtr = u.int_in(d["meter_ok"], 0, 1)
        if any(v is None for v in (cnt, sft, mtr)):
            return u.inv(tid, "bad_input")
        m12 = ((sft % 12) + 12) % 12
        return {
            "task_id": tid,
            "status": "valid",
            "mod12_shift": m12,
            "notes_transposed": cnt,
            "abc_valid": mtr == 1,
        }

    def fn_check_astro_snr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mins = u.int_in(d["sess_min"], 10, 720)
        exp = u.int_in(d["sub_sec"], 10, 1800)
        ovh = u.int_in(d["overhead_s"], 0, 120)
        if any(v is None for v in (mins, exp, ovh)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        step = exp + ovh
        cnt = (mins * 60) // step
        imin = rhe(cnt * exp, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "subframe_count": cnt,
            "integration_min": imin,
            "session_viable": cnt >= 10,
        }

    CHECK_FNS = {
        "aquarium-dosing-water-calc": fn_check_aqua_dose,
        "chess-pgn-header-lint": fn_check_chess_pgn,
        "music-midi-note-freq-map": fn_check_midi_freq,
        "ops-hobby-abc-notation-transpose": fn_check_abc_trans,
        "ops-hobby-astro-subframe-snr-plan": fn_check_astro_snr,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_bonsai_mix(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        l_v = u.int_in(d["len_cm"], 5, 150)
        w_v = u.int_in(d["wid_cm"], 5, 150)
        d_v = u.int_in(d["dep_cm"], 2, 60)
        if any(v is None for v in (l_v, w_v, d_v)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        tot = l_v * w_v * d_v
        aka = rhe(tot, 2)
        pum = rhe(tot, 4)
        lav = tot - aka - pum
        return {
            "task_id": tid,
            "status": "valid",
            "total_ml": tot,
            "akadama_ml": aka,
            "pumice_ml": pum,
            "lava_ml": lav,
        }

    def fn_check_book_sig(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        p_n = u.int_in(d["pages"], 4, 2000)
        s_n = u.int_in(d["sheets_sig"], 1, 16)
        b_o = u.int_in(d["blank_ok"], 0, 1)
        if any(v is None for v in (p_n, s_n, b_o)):
            return u.inv(tid, "bad_input")
        pps = s_n * 4
        q, r = divmod(p_n, pps)
        n_sig = q + (1 if r > 0 else 0)
        pad = n_sig * pps - p_n
        return {
            "task_id": tid,
            "status": "valid",
            "signatures": n_sig,
            "blank_pages": pad,
            "imposition_ok": (pad == 0) or (b_o == 1),
        }

    def fn_check_callig_nib(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        w10 = u.int_in(d["nib_mm10"], 5, 120)
        x_w = u.int_in(d["x_nibs"], 2, 10)
        a_w = u.int_in(d["asc_nibs"], 1, 8)
        if any(v is None for v in (w10, x_w, a_w)):
            return u.inv(tid, "bad_input")
        xh = w10 * x_w
        ah = w10 * a_w
        th = xh + ah + ah
        return {
            "task_id": tid,
            "status": "valid",
            "x_height_mm10": xh,
            "ascender_mm10": ah,
            "total_line_mm10": th,
        }

    def fn_check_cktl_batch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        srv = u.int_in(d["base_ml"], 30, 500)
        cnt = u.int_in(d["guests"], 1, 500)
        pct = u.int_in(d["dil_pct"], 0, 50)
        if any(v is None for v in (srv, cnt, pct)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        raw = srv * cnt
        h2o = rhe(raw * pct, 100)
        tot = raw + h2o
        return {
            "task_id": tid,
            "status": "valid",
            "spirits_ml": raw,
            "water_ml": h2o,
            "batch_total_ml": tot,
        }

    def fn_check_coffee_min(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        vol = u.int_in(d["liters"], 1, 100)
        g_p = u.int_in(d["gh_ppm"], 0, 500)
        k_p = u.int_in(d["kh_ppm"], 0, 500)
        if any(v is None for v in (vol, g_p, k_p)):
            return u.inv(tid, "bad_input")
        g_ok = (g_p >= 50) and (g_p <= 175)
        k_ok = (k_p >= 20) and (k_p <= 75)
        mg = vol * (g_p + k_p)
        return {
            "task_id": tid,
            "status": "valid",
            "total_minerals_mg": mg,
            "sca_gh_ok": g_ok,
            "sca_pass": g_ok and k_ok,
        }

    CHECK_FNS = {
        "ops-hobby-bonsai-soil-sieve-mix": fn_check_bonsai_mix,
        "ops-hobby-bookbinding-signature": fn_check_book_sig,
        "ops-hobby-calligraphy-nib-xheight": fn_check_callig_nib,
        "ops-hobby-cocktail-batch-dilution": fn_check_cktl_batch,
        "ops-hobby-coffee-water-mineral": fn_check_coffee_min,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_croch_rnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        prv = u.int_in(d["prev_st"], 3, 500)
        inc = u.int_in(d["inc_st"], 0, 500)
        dec = u.int_in(d["dec_st"], 0, 500)
        if any(v is None for v in (prv, inc, dec)) or dec * 2 > prv:
            return u.inv(tid, "bad_input")
        dlt = inc - dec
        nxt = prv + dlt
        return {
            "task_id": tid,
            "status": "valid",
            "next_stitches": nxt,
            "net_delta": dlt,
            "round_valid": nxt >= 3,
        }

    def fn_check_xstitch_f(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["stitches"], 10, 500000)
        fab = u.int_in(d["aida_ct"], 11, 22)
        str_n = u.int_in(d["strands"], 1, 6)
        if any(v is None for v in (cnt, fab, str_n)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        cm = rhe(cnt * str_n * 42, fab)
        q, r = divmod(cm, 4800)
        sk = q + (1 if r > 0 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "floss_cm": cm,
            "dmc_skeins": sk,
        }

    def fn_check_xword_sym(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        blk = u.int_in(d["black_sq"], 0, 225)
        asy = u.int_in(d["asym_err"], 0, 225)
        sht = u.int_in(d["short_wds"], 0, 225)
        if any(v is None for v in (blk, asy, sht)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bps = rhe(blk * 10000, 225)
        dens = blk <= 38
        return {
            "task_id": tid,
            "status": "valid",
            "black_bps": bps,
            "density_ok": dens,
            "grid_valid": (asy == 0) and (sht == 0) and dens,
        }

    def fn_check_dark_fstop(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        base = u.int_in(d["base_ds"], 10, 6000)
        add_p = u.int_in(d["add_pct"], 0, 200)
        sub_p = u.int_in(d["sub_pct"], 0, 90)
        if any(v is None for v in (base, add_p, sub_p)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        brn = rhe(base * add_p, 100)
        ddg = rhe(base * sub_p, 100)
        net = base + brn - ddg
        return {
            "task_id": tid,
            "status": "valid",
            "burn_ds": brn,
            "dodge_ds": ddg,
            "net_exposure_ds": net,
        }

    def fn_check_drum_bpm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cur = u.int_in(d["cur_bpm"], 30, 300)
        gol = u.int_in(d["goal_bpm"], 30, 300)
        stp = u.int_in(d["step_bpm"], 1, 20)
        if any(v is None for v in (cur, gol, stp)) or gol < cur:
            return u.inv(tid, "bad_input")
        diff = gol - cur
        q, r = divmod(diff, stp)
        cnt = q + (1 if r > 0 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "bpm_gap": diff,
            "sessions_needed": cnt,
            "goal_reached": diff == 0,
        }

    CHECK_FNS = {
        "ops-hobby-crochet-amigurumi-rnd": fn_check_croch_rnd,
        "ops-hobby-crossstitch-floss-skein": fn_check_xstitch_f,
        "ops-hobby-crossword-grid-sym-qa": fn_check_xword_sym,
        "ops-hobby-darkroom-fstop-timing": fn_check_dark_fstop,
        "ops-hobby-drum-rudiment-tempo": fn_check_drum_bpm,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_espr_dial(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        d10 = u.int_in(d["dose_g10"], 50, 350)
        y10 = u.int_in(d["yield_g10"], 100, 1000)
        tds = u.int_in(d["tds_bps"], 400, 2000)
        if any(v is None for v in (d10, y10, tds)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rat = rhe(y10 * 100, d10)
        ext = rhe(y10 * tds, d10)
        return {
            "task_id": tid,
            "status": "valid",
            "brew_ratio_x100": rat,
            "extraction_bps": ext,
            "in_sweet_spot": (ext >= 1800) and (ext <= 2200),
        }

    def fn_check_brine_pct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pr = u.int_in(d["prod_g"], 50, 50000)
        wt = u.int_in(d["water_g"], 0, 50000)
        sl = u.int_in(d["sal_bps"], 150, 500)
        if any(v is None for v in (pr, wt, sl)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        mass = pr + wt
        s10 = rhe(mass * sl, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_mass_g": mass,
            "salt_g10": s10,
            "lacto_safe": (sl >= 200) and (sl <= 350),
        }

    def fn_check_film_recip(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mtr = u.int_in(d["meter_s"], 1, 3600)
        pct = u.int_in(d["corr_pct"], 100, 500)
        tmp = u.int_in(d["dev_temp_c"], 15, 30)
        if any(v is None for v in (mtr, pct, tmp)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        cor = rhe(mtr * pct, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "corrected_sec": cor,
            "extra_sec": cor - mtr,
            "temp_in_range": (tmp >= 18) and (tmp <= 24),
        }

    def fn_check_fpv_vtx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        plt = u.int_in(d["pilots"], 2, 16)
        sep = u.int_in(d["min_sep_mhz"], 1, 200)
        imd = u.int_in(d["imd_hits"], 0, 100)
        if any(v is None for v in (plt, sep, imd)):
            return u.inv(tid, "bad_input")
        s_ok = sep >= 35
        return {
            "task_id": tid,
            "status": "valid",
            "separation_ok": s_ok,
            "heat_clean": s_ok and (imd == 0) and (plt <= 8),
        }

    def fn_check_geo_chksum(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        lt = u.int_in(d["lat_sum"], 1, 10000)
        ln = u.int_in(d["lon_sum"], 1, 10000)
        ex = u.int_in(d["exp_root"], 1, 9)
        if any(v is None for v in (lt, ln, ex)):
            return u.inv(tid, "bad_input")
        sm = lt + ln
        dr = sm % 9
        if dr == 0:
            dr = 9
        return {
            "task_id": tid,
            "status": "valid",
            "coord_sum": sm,
            "digital_root": dr,
            "checksum_pass": dr == ex,
        }

    CHECK_FNS = {
        "ops-hobby-espresso-dialin-ratio": fn_check_espr_dial,
        "ops-hobby-ferment-brine-salt-pct": fn_check_brine_pct,
        "ops-hobby-film-dev-reciproc-math": fn_check_film_recip,
        "ops-hobby-fpv-vtx-channel-band": fn_check_fpv_vtx,
        "ops-hobby-geocache-checksum-puzzle": fn_check_geo_chksum,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Tank LxWxH dims to exact gallons/liters, substrate lbs & fert mL doses": "aquarium-dosing-water-calc",
  "Raw chess PGN file to Seven Tag Roster, result-match & move-number audit": "chess-pgn-header-lint",
  "MIDI note numbers / pitch names + A4 reference Hz to exact Hz & cents": "music-midi-note-freq-map",
  "ABC music notation tune + target key to transposed ABC keeping meter": "ops-hobby-abc-notation-transpose",
  "Session night hours, subframe sec & LRGB/SHO ratios to sub count plan": "ops-hobby-astro-subframe-snr-plan",
  "Bonsai pot interior LxWxD cm + Akadema/pumice/lava ratios to component L": "ops-hobby-bonsai-soil-sieve-mix",
  "Page count + sheets-per-signature (4/8) to folded folio imposition": "ops-hobby-bookbinding-signature",
  "Broad-edge nib width mm + script ascender/x/descender ratio to sheet mm": "ops-hobby-calligraphy-nib-xheight",
  "Single cocktail recipe mL + guest servings + ice dilution % to batch mL": "ops-hobby-cocktail-batch-dilution",
  "RO/distilled water liters + mineral drops/g to SCA GH & KH ppm recipe": "ops-hobby-coffee-water-mineral",
  "Crochet round-by-round pattern text to stitch-count continuity QA": "ops-hobby-crochet-amigurumi-rnd",
  "Cross-stitch symbol counts + Aida fabric ct + strands to DMC skeins": "ops-hobby-crossstitch-floss-skein",
  "15x15 crossword black-square grid to 180-deg symmetry & word-len >=3 QA": "ops-hobby-crossword-grid-sym-qa",
  "Base darkroom print seconds + f-stop dodge/burn fractions to timer table": "ops-hobby-darkroom-fstop-timing",
  "Drumming practice log BPM + target tempo goal to progressive BPM plan": "ops-hobby-drum-rudiment-tempo",
  "Espresso dose g, yield g, shot sec & TDS % to brew ratio & extraction %": "ops-hobby-espresso-dialin-ratio",
  "Produce + water total grams + target 2-3.5% salinity to exact salt g": "ops-hobby-ferment-brine-salt-pct",
  "Film stock reciprocity exponent + metered seconds to true exposure time": "ops-hobby-film-dev-reciproc-math",
  "Multi-pilot FPV 5.8GHz VTX heat roster to IMD-free channel assignment": "ops-hobby-fpv-vtx-channel-band",
  "Mystery cache clue text + A=1/digital-root rules to verified N/W coords": "ops-hobby-geocache-checksum-puzzle"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
