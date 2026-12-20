#!/usr/bin/env python3
"""Deterministic renderer for aquarium-dosing-water-calc."""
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

    def fn_render_aqua_dose(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ln = u.int_in(d["len_in"], 6, 240)
        wd = u.int_in(d["wid_in"], 6, 120)
        ht = u.int_in(d["hgt_in"], 6, 120)
        if None in (ln, wd, ht):
            return u.inv(tid, "bad_input")
        cu_in = ln * wd * ht
        gal_x10 = u.div_he(cu_in * 10, 231)
        liters = u.div_he(cu_in * 16387, 1000000)
        fert_ml = max(1, u.div_he(gal_x10, 100))
        return {
            "task_id": tid,
            "status": "valid",
            "gallons_x10": gal_x10,
            "liters": liters,
            "fert_ml": fert_ml,
        }

    def fn_render_chess_pgn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        st = u.int_in(d["str_tags"], 0, 7)
        rm = u.int_in(d["res_match"], 0, 1)
        me = u.int_in(d["move_errs"], 0, 1000)
        if None in (st, rm, me):
            return u.inv(tid, "bad_input")
        miss_str = 7 - st
        return {
            "task_id": tid,
            "status": "valid",
            "missing_str_tags": miss_str,
            "pgn_valid": miss_str == 0 and rm == 1 and me == 0,
        }

    def fn_render_midi_freq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mn = u.int_in(d["midi_note"], 0, 127)
        a4 = u.int_in(d["a4_hz"], 415, 466)
        so = u.int_in(d["semi_off"], -24, 24)
        if None in (mn, a4, so):
            return u.inv(tid, "bad_input")
        target = mn + so
        in_range = 0 <= target <= 127
        delta_a4 = target - 69
        cents_from_a4 = delta_a4 * 100
        return {
            "task_id": tid,
            "status": "valid",
            "target_midi": target,
            "cents_from_a4": cents_from_a4,
            "in_midi_range": in_range,
        }

    def fn_render_abc_trans(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        nt = u.int_in(d["notes"], 1, 50000)
        sh = u.int_in(d["semi_shift"], -12, 12)
        mo = u.int_in(d["meter_ok"], 0, 1)
        if None in (nt, sh, mo):
            return u.inv(tid, "bad_input")
        mod_shift = sh % 12
        return {
            "task_id": tid,
            "status": "valid",
            "mod12_shift": mod_shift,
            "notes_transposed": nt,
            "abc_valid": mo == 1,
        }

    def fn_render_astro_snr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sm = u.int_in(d["sess_min"], 10, 720)
        ss = u.int_in(d["sub_sec"], 10, 1800)
        ov = u.int_in(d["overhead_s"], 0, 120)
        if None in (sm, ss, ov):
            return u.inv(tid, "bad_input")
        cadence = ss + ov
        subs = (sm * 60) // cadence
        integ_min = u.div_he(subs * ss, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "subframe_count": subs,
            "integration_min": integ_min,
            "session_viable": subs >= 10,
        }

    RENDER_FNS = {
        "aquarium-dosing-water-calc": fn_render_aqua_dose,
        "chess-pgn-header-lint": fn_render_chess_pgn,
        "music-midi-note-freq-map": fn_render_midi_freq,
        "ops-hobby-abc-notation-transpose": fn_render_abc_trans,
        "ops-hobby-astro-subframe-snr-plan": fn_render_astro_snr,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_bonsai_mix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ln = u.int_in(d["len_cm"], 5, 150)
        wd = u.int_in(d["wid_cm"], 5, 150)
        dp = u.int_in(d["dep_cm"], 2, 60)
        if None in (ln, wd, dp):
            return u.inv(tid, "bad_input")
        vol_ml = ln * wd * dp
        akadama_ml = u.div_he(vol_ml, 2)
        pumice_ml = u.div_he(vol_ml, 4)
        lava_ml = vol_ml - akadama_ml - pumice_ml
        return {
            "task_id": tid,
            "status": "valid",
            "total_ml": vol_ml,
            "akadama_ml": akadama_ml,
            "pumice_ml": pumice_ml,
            "lava_ml": lava_ml,
        }

    def fn_render_book_sig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pg = u.int_in(d["pages"], 4, 2000)
        sh = u.int_in(d["sheets_sig"], 1, 16)
        bo = u.int_in(d["blank_ok"], 0, 1)
        if None in (pg, sh, bo):
            return u.inv(tid, "bad_input")
        pg_per_sig = sh * 4
        sigs = (pg + pg_per_sig - 1) // pg_per_sig
        blanks = sigs * pg_per_sig - pg
        return {
            "task_id": tid,
            "status": "valid",
            "signatures": sigs,
            "blank_pages": blanks,
            "imposition_ok": blanks == 0 or bo == 1,
        }

    def fn_render_callig_nib(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        nb = u.int_in(d["nib_mm10"], 5, 120)
        xn = u.int_in(d["x_nibs"], 2, 10)
        an = u.int_in(d["asc_nibs"], 1, 8)
        if None in (nb, xn, an):
            return u.inv(tid, "bad_input")
        x_mm10 = nb * xn
        asc_mm10 = nb * an
        line_mm10 = nb * (xn + an * 2)
        return {
            "task_id": tid,
            "status": "valid",
            "x_height_mm10": x_mm10,
            "ascender_mm10": asc_mm10,
            "total_line_mm10": line_mm10,
        }

    def fn_render_cktl_batch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bm = u.int_in(d["base_ml"], 30, 500)
        gs = u.int_in(d["guests"], 1, 500)
        dp = u.int_in(d["dil_pct"], 0, 50)
        if None in (bm, gs, dp):
            return u.inv(tid, "bad_input")
        spirits_ml = bm * gs
        water_ml = u.div_he(spirits_ml * dp, 100)
        total_ml = spirits_ml + water_ml
        return {
            "task_id": tid,
            "status": "valid",
            "spirits_ml": spirits_ml,
            "water_ml": water_ml,
            "batch_total_ml": total_ml,
        }

    def fn_render_coffee_min(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lt = u.int_in(d["liters"], 1, 100)
        gh = u.int_in(d["gh_ppm"], 0, 500)
        kh = u.int_in(d["kh_ppm"], 0, 500)
        if None in (lt, gh, kh):
            return u.inv(tid, "bad_input")
        gh_ok = 50 <= gh <= 175
        kh_ok = 20 <= kh <= 75
        tot_mg = lt * (gh + kh)
        return {
            "task_id": tid,
            "status": "valid",
            "total_minerals_mg": tot_mg,
            "sca_gh_ok": gh_ok,
            "sca_pass": gh_ok and kh_ok,
        }

    RENDER_FNS = {
        "ops-hobby-bonsai-soil-sieve-mix": fn_render_bonsai_mix,
        "ops-hobby-bookbinding-signature": fn_render_book_sig,
        "ops-hobby-calligraphy-nib-xheight": fn_render_callig_nib,
        "ops-hobby-cocktail-batch-dilution": fn_render_cktl_batch,
        "ops-hobby-coffee-water-mineral": fn_render_coffee_min,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_croch_rnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ps = u.int_in(d["prev_st"], 3, 500)
        ic = u.int_in(d["inc_st"], 0, 500)
        dc = u.int_in(d["dec_st"], 0, 500)
        if None in (ps, ic, dc) or dc * 2 > ps:
            return u.inv(tid, "bad_input")
        next_st = ps + ic - dc
        return {
            "task_id": tid,
            "status": "valid",
            "next_stitches": next_st,
            "net_delta": ic - dc,
            "round_valid": next_st >= 3,
        }

    def fn_render_xstitch_f(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        st = u.int_in(d["stitches"], 10, 500000)
        ac = u.int_in(d["aida_ct"], 11, 22)
        sr = u.int_in(d["strands"], 1, 6)
        if None in (st, ac, sr):
            return u.inv(tid, "bad_input")
        cm_need = u.div_he(st * sr * 42, ac)
        skeins = (cm_need + 4799) // 4800
        return {
            "task_id": tid,
            "status": "valid",
            "floss_cm": cm_need,
            "dmc_skeins": skeins,
        }

    def fn_render_xword_sym(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bs = u.int_in(d["black_sq"], 0, 225)
        ae = u.int_in(d["asym_err"], 0, 225)
        sw = u.int_in(d["short_wds"], 0, 225)
        if None in (bs, ae, sw):
            return u.inv(tid, "bad_input")
        black_bps = u.div_he(bs * 10000, 225)
        density_ok = bs <= 38
        return {
            "task_id": tid,
            "status": "valid",
            "black_bps": black_bps,
            "density_ok": density_ok,
            "grid_valid": ae == 0 and sw == 0 and density_ok,
        }

    def fn_render_dark_fstop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bs = u.int_in(d["base_ds"], 10, 6000)
        ap = u.int_in(d["add_pct"], 0, 200)
        sp = u.int_in(d["sub_pct"], 0, 90)
        if None in (bs, ap, sp):
            return u.inv(tid, "bad_input")
        burn_ds = u.div_he(bs * ap, 100)
        dodge_ds = u.div_he(bs * sp, 100)
        net_ds = bs + burn_ds - dodge_ds
        return {
            "task_id": tid,
            "status": "valid",
            "burn_ds": burn_ds,
            "dodge_ds": dodge_ds,
            "net_exposure_ds": net_ds,
        }

    def fn_render_drum_bpm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cb = u.int_in(d["cur_bpm"], 30, 300)
        gb = u.int_in(d["goal_bpm"], 30, 300)
        sb = u.int_in(d["step_bpm"], 1, 20)
        if None in (cb, gb, sb) or gb < cb:
            return u.inv(tid, "bad_input")
        gap = gb - cb
        steps = (gap + sb - 1) // sb
        return {
            "task_id": tid,
            "status": "valid",
            "bpm_gap": gap,
            "sessions_needed": steps,
            "goal_reached": gap == 0,
        }

    RENDER_FNS = {
        "ops-hobby-crochet-amigurumi-rnd": fn_render_croch_rnd,
        "ops-hobby-crossstitch-floss-skein": fn_render_xstitch_f,
        "ops-hobby-crossword-grid-sym-qa": fn_render_xword_sym,
        "ops-hobby-darkroom-fstop-timing": fn_render_dark_fstop,
        "ops-hobby-drum-rudiment-tempo": fn_render_drum_bpm,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_espr_dial(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ds = u.int_in(d["dose_g10"], 50, 350)
        yl = u.int_in(d["yield_g10"], 100, 1000)
        td = u.int_in(d["tds_bps"], 400, 2000)
        if None in (ds, yl, td):
            return u.inv(tid, "bad_input")
        ratio_x100 = u.div_he(yl * 100, ds)
        ey_bps = u.div_he(yl * td, ds)
        return {
            "task_id": tid,
            "status": "valid",
            "brew_ratio_x100": ratio_x100,
            "extraction_bps": ey_bps,
            "in_sweet_spot": 1800 <= ey_bps <= 2200,
        }

    def fn_render_brine_pct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pg = u.int_in(d["prod_g"], 50, 50000)
        wg = u.int_in(d["water_g"], 0, 50000)
        sb = u.int_in(d["sal_bps"], 150, 500)
        if None in (pg, wg, sb):
            return u.inv(tid, "bad_input")
        tot_g = pg + wg
        salt_g10 = u.div_he(tot_g * sb, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_mass_g": tot_g,
            "salt_g10": salt_g10,
            "lacto_safe": 200 <= sb <= 350,
        }

    def fn_render_film_recip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ms = u.int_in(d["meter_s"], 1, 3600)
        cp = u.int_in(d["corr_pct"], 100, 500)
        tc = u.int_in(d["dev_temp_c"], 15, 30)
        if None in (ms, cp, tc):
            return u.inv(tid, "bad_input")
        adj_s = u.div_he(ms * cp, 100)
        temp_ok = 18 <= tc <= 24
        return {
            "task_id": tid,
            "status": "valid",
            "corrected_sec": adj_s,
            "extra_sec": adj_s - ms,
            "temp_in_range": temp_ok,
        }

    def fn_render_fpv_vtx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pl = u.int_in(d["pilots"], 2, 16)
        ms = u.int_in(d["min_sep_mhz"], 1, 200)
        ih = u.int_in(d["imd_hits"], 0, 100)
        if None in (pl, ms, ih):
            return u.inv(tid, "bad_input")
        sep_ok = ms >= 35
        return {
            "task_id": tid,
            "status": "valid",
            "separation_ok": sep_ok,
            "heat_clean": sep_ok and ih == 0 and pl <= 8,
        }

    def fn_render_geo_chksum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        la = u.int_in(d["lat_sum"], 1, 10000)
        lo = u.int_in(d["lon_sum"], 1, 10000)
        er = u.int_in(d["exp_root"], 1, 9)
        if None in (la, lo, er):
            return u.inv(tid, "bad_input")
        tot = la + lo
        droot = 1 + ((tot - 1) % 9)
        return {
            "task_id": tid,
            "status": "valid",
            "coord_sum": tot,
            "digital_root": droot,
            "checksum_pass": droot == er,
        }

    RENDER_FNS = {
        "ops-hobby-espresso-dialin-ratio": fn_render_espr_dial,
        "ops-hobby-ferment-brine-salt-pct": fn_render_brine_pct,
        "ops-hobby-film-dev-reciproc-math": fn_render_film_recip,
        "ops-hobby-fpv-vtx-channel-band": fn_render_fpv_vtx,
        "ops-hobby-geocache-checksum-puzzle": fn_render_geo_chksum,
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
