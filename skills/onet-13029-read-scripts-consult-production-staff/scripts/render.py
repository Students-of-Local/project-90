#!/usr/bin/env python3
"""Deterministic renderer for onet-13029-read-scripts-consult-production-staff."""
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
  "onet-13029-read-scripts-consult-production-staff": "onet-13029-read-scripts-consult-production-staff",
  "onet-18653-monitor-log-transmitter-readings": "onet-18653-monitor-log-transmitter-readings",
  "onet-20887-identify-stations-introduce-close-shows": "onet-20887-identify-stations-introduce-close-shows",
  "onet-21183-proofread-transcripts-correct-spelling-words": "onet-21183-proofread-transcripts-correct-spelling-words",
  "onet-22528-compile-scripts-program-notes-material": "onet-22528-compile-scripts-program-notes-material",
  "onet-22623-write-commentaries-columns-scripts-computers": "onet-22623-write-commentaries-columns-scripts-computers",
  "onet-22634-report-news-stories-publication-broadcast": "onet-22634-report-news-stories-publication-broadcast",
  "onet-22672-write-customers-terms-level-script": "onet-22672-write-customers-terms-level-script",
  "onet-3896-monitor-broadcasts-programs-conform-station": "onet-3896-monitor-broadcasts-programs-conform-station",
  "onet-3924-prepare-deliver-news-sports-weather": "onet-3924-prepare-deliver-news-sports-weather",
  "onet-4005-develop-manuals-texts-workbooks-use": "onet-4005-develop-manuals-texts-workbooks-use",
  "onet-4007-maintain-programming-logs-required-station": "onet-4007-maintain-programming-logs-required-station",
  "onet-4021-schedule-programming-read-television-programming": "onet-4021-schedule-programming-read-television-programming",
  "onet-4026-design-modify-equipment-employer-specifications": "onet-4026-design-modify-equipment-employer-specifications",
  "onet-4027-prepare-reports-outlining-past-future": "onet-4027-prepare-reports-outlining-past-future",
  "onet-4056-verify-key-numbers-time-codes": "onet-4056-verify-key-numbers-time-codes",
  "onet-4057-organize-string-together-raw-footage": "onet-4057-organize-string-together-raw-footage",
  "onet-4059-program-computerized-graphic-effects": "onet-4059-program-computerized-graphic-effects",
  "onet-6887-script-plan-create-animated-narrative": "onet-6887-script-plan-create-animated-narrative",
  "onet-7724-report-equipment-problems-required-repairs": "onet-7724-report-equipment-problems-required-repairs"
}
REQ_FIELDS = {
  "onet-13029-read-scripts-consult-production-staff": [
    "scenes",
    "consulted",
    "revisions"
  ],
  "onet-18653-monitor-log-transmitter-readings": [
    "tx_watts",
    "rated_watts",
    "log_rows"
  ],
  "onet-20887-identify-stations-introduce-close-shows": [
    "show_hrs",
    "id_breaks",
    "cues_hit"
  ],
  "onet-21183-proofread-transcripts-correct-spelling-words": [
    "words",
    "typos_found",
    "typos_cured"
  ],
  "onet-22528-compile-scripts-program-notes-material": [
    "packets",
    "scripts_ok",
    "notes_ok"
  ],
  "onet-22623-write-commentaries-columns-scripts-computers": [
    "draft_words",
    "goal_words",
    "edits_done"
  ],
  "onet-22634-report-news-stories-publication-broadcast": [
    "facts",
    "sourced",
    "lead_words"
  ],
  "onet-22672-write-customers-terms-level-script": [
    "sentences",
    "jargon_hits",
    "grade_lvl"
  ],
  "onet-3896-monitor-broadcasts-programs-conform-station": [
    "segments",
    "compliant",
    "flags_cnt"
  ],
  "onet-3924-prepare-deliver-news-sports-weather": [
    "news_sec",
    "sports_sec",
    "wx_sec",
    "slot_sec"
  ],
  "onet-4005-develop-manuals-texts-workbooks-use": [
    "chapters",
    "drafted",
    "reviewed"
  ],
  "onet-4007-maintain-programming-logs-required-station": [
    "air_blocks",
    "logged",
    "signed_cnt"
  ],
  "onet-4021-schedule-programming-read-television-programming": [
    "slots",
    "booked",
    "conflicts"
  ],
  "onet-4026-design-modify-equipment-employer-specifications": [
    "specs",
    "passed_cnt",
    "bench_hrs"
  ],
  "onet-4027-prepare-reports-outlining-past-future": [
    "past_shows",
    "next_shows",
    "reviewed_cnt"
  ],
  "onet-4056-verify-key-numbers-time-codes": [
    "reels",
    "tc_matched",
    "frame_drift"
  ],
  "onet-4057-organize-string-together-raw-footage": [
    "raw_clips",
    "used_clips",
    "cut_sec"
  ],
  "onet-4059-program-computerized-graphic-effects": [
    "frames",
    "rend_cnt",
    "drop_frames"
  ],
  "onet-6887-script-plan-create-animated-narrative": [
    "shots",
    "inked_shots",
    "days_left"
  ],
  "onet-7724-report-equipment-problems-required-repairs": [
    "faults",
    "repaired",
    "open_crit"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-13029-read-scripts-consult-production-staff": [
    "consulted",
    "revisions",
    "scenes"
  ],
  "onet-18653-monitor-log-transmitter-readings": [
    "log_rows",
    "rated_watts",
    "tx_watts"
  ],
  "onet-20887-identify-stations-introduce-close-shows": [
    "cues_hit",
    "id_breaks",
    "show_hrs"
  ],
  "onet-21183-proofread-transcripts-correct-spelling-words": [
    "typos_cured",
    "typos_found",
    "words"
  ],
  "onet-22528-compile-scripts-program-notes-material": [
    "notes_ok",
    "packets",
    "scripts_ok"
  ],
  "onet-22623-write-commentaries-columns-scripts-computers": [
    "draft_words",
    "edits_done",
    "goal_words"
  ],
  "onet-22634-report-news-stories-publication-broadcast": [
    "facts",
    "lead_words",
    "sourced"
  ],
  "onet-22672-write-customers-terms-level-script": [
    "grade_lvl",
    "jargon_hits",
    "sentences"
  ],
  "onet-3896-monitor-broadcasts-programs-conform-station": [
    "compliant",
    "flags_cnt",
    "segments"
  ],
  "onet-3924-prepare-deliver-news-sports-weather": [
    "news_sec",
    "slot_sec",
    "sports_sec",
    "wx_sec"
  ],
  "onet-4005-develop-manuals-texts-workbooks-use": [
    "chapters",
    "drafted",
    "reviewed"
  ],
  "onet-4007-maintain-programming-logs-required-station": [
    "air_blocks",
    "logged",
    "signed_cnt"
  ],
  "onet-4021-schedule-programming-read-television-programming": [
    "booked",
    "conflicts",
    "slots"
  ],
  "onet-4026-design-modify-equipment-employer-specifications": [
    "bench_hrs",
    "passed_cnt",
    "specs"
  ],
  "onet-4027-prepare-reports-outlining-past-future": [
    "next_shows",
    "past_shows",
    "reviewed_cnt"
  ],
  "onet-4056-verify-key-numbers-time-codes": [
    "frame_drift",
    "reels",
    "tc_matched"
  ],
  "onet-4057-organize-string-together-raw-footage": [
    "cut_sec",
    "raw_clips",
    "used_clips"
  ],
  "onet-4059-program-computerized-graphic-effects": [
    "drop_frames",
    "frames",
    "rend_cnt"
  ],
  "onet-6887-script-plan-create-animated-narrative": [
    "days_left",
    "inked_shots",
    "shots"
  ],
  "onet-7724-report-equipment-problems-required-repairs": [
    "faults",
    "open_crit",
    "repaired"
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

    def fn_render_script_plan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sc = u.int_in(d["scenes"], 1, 2000)
        cn = u.int_in(d["consulted"], 0, 2000)
        rv = u.int_in(d["revisions"], 0, 500)
        if None in (sc, cn, rv) or cn > sc:
            return u.inv(tid, "bad_input")
        unplanned = sc - cn
        plan_bps = u.div_he(cn * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "unplanned_scenes": unplanned,
            "plan_bps": plan_bps,
            "plan_ready": unplanned == 0,
        }

    def fn_render_tx_monitor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tx = u.int_in(d["tx_watts"], 1, 2000000)
        rt = u.int_in(d["rated_watts"], 1, 2000000)
        lg = u.int_in(d["log_rows"], 0, 1000)
        if None in (tx, rt, lg):
            return u.inv(tid, "bad_input")
        load_bps = u.div_he(tx * 10000, rt)
        delta = tx - rt
        return {
            "task_id": tid,
            "status": "valid",
            "power_delta_w": delta,
            "load_bps": load_bps,
            "in_spec": 9000 <= load_bps <= 10500 and lg >= 4,
        }

    def fn_render_station_id(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hr = u.int_in(d["show_hrs"], 1, 168)
        br = u.int_in(d["id_breaks"], 1, 500)
        cu = u.int_in(d["cues_hit"], 0, 500)
        if None in (hr, br, cu) or cu > br:
            return u.inv(tid, "bad_input")
        short_ids = max(0, hr - br)
        cue_bps = u.div_he(cu * 10000, br)
        return {
            "task_id": tid,
            "status": "valid",
            "short_ids": short_ids,
            "cue_bps": cue_bps,
            "fcc_id_ok": short_ids == 0 and cu == br,
        }

    def fn_render_proof_spell(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        wd = u.int_in(d["words"], 1, 500000)
        tf = u.int_in(d["typos_found"], 0, 500000)
        tc = u.int_in(d["typos_cured"], 0, 500000)
        if None in (wd, tf, tc) or tf > wd or tc > tf:
            return u.inv(tid, "bad_input")
        open_t = tf - tc
        err_bps = u.div_he(tf * 10000, wd)
        return {
            "task_id": tid,
            "status": "valid",
            "open_typos": open_t,
            "typo_bps": err_bps,
            "clean_copy": open_t == 0,
        }

    def fn_render_compile_notes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pk = u.int_in(d["packets"], 1, 5000)
        sk = u.int_in(d["scripts_ok"], 0, 5000)
        nk = u.int_in(d["notes_ok"], 0, 5000)
        if None in (pk, sk, nk) or sk > pk or nk > pk:
            return u.inv(tid, "bad_input")
        ms = pk - sk
        mn = pk - nk
        ready_bps = u.div_he(min(sk, nk) * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_scripts": ms,
            "miss_notes": mn,
            "ready_bps": ready_bps,
            "book_ready": ms == 0 and mn == 0,
        }

    RENDER_FNS = {
        "onet-13029-read-scripts-consult-production-staff": fn_render_script_plan,
        "onet-18653-monitor-log-transmitter-readings": fn_render_tx_monitor,
        "onet-20887-identify-stations-introduce-close-shows": fn_render_station_id,
        "onet-21183-proofread-transcripts-correct-spelling-words": fn_render_proof_spell,
        "onet-22528-compile-scripts-program-notes-material": fn_render_compile_notes,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_col_draft(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dw = u.int_in(d["draft_words"], 1, 100000)
        gw = u.int_in(d["goal_words"], 10, 100000)
        ed = u.int_in(d["edits_done"], 0, 500)
        if None in (dw, gw, ed):
            return u.inv(tid, "bad_input")
        delta = dw - gw
        fill_bps = u.div_he(dw * 10000, gw)
        tol = u.div_he(gw, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "word_delta": delta,
            "fill_bps": fill_bps,
            "on_length": abs(delta) <= tol,
        }

    def fn_render_news_report(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fc = u.int_in(d["facts"], 1, 5000)
        sr = u.int_in(d["sourced"], 0, 5000)
        lw = u.int_in(d["lead_words"], 1, 500)
        if None in (fc, sr, lw) or sr > fc:
            return u.inv(tid, "bad_input")
        unsourced = fc - sr
        src_bps = u.div_he(sr * 10000, fc)
        return {
            "task_id": tid,
            "status": "valid",
            "unsourced_facts": unsourced,
            "source_bps": src_bps,
            "air_ready": unsourced == 0 and lw <= 40,
        }

    def fn_render_cust_script(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sn = u.int_in(d["sentences"], 1, 10000)
        jg = u.int_in(d["jargon_hits"], 0, 10000)
        gl = u.int_in(d["grade_lvl"], 1, 20)
        if None in (sn, jg, gl) or jg > sn:
            return u.inv(tid, "bad_input")
        clear = sn - jg
        cl_bps = u.div_he(clear * 10000, sn)
        return {
            "task_id": tid,
            "status": "valid",
            "clear_sentences": clear,
            "clarity_bps": cl_bps,
            "plain_ok": jg == 0 and gl <= 8,
        }

    def fn_render_air_conform(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sg = u.int_in(d["segments"], 1, 5000)
        cp = u.int_in(d["compliant"], 0, 5000)
        fl = u.int_in(d["flags_cnt"], 0, 5000)
        if None in (sg, cp, fl) or cp > sg:
            return u.inv(tid, "bad_input")
        non_cp = sg - cp
        cp_bps = u.div_he(cp * 10000, sg)
        return {
            "task_id": tid,
            "status": "valid",
            "non_compliant": non_cp,
            "compliant_bps": cp_bps,
            "policy_pass": non_cp == 0 and fl == 0,
        }

    def fn_render_desk_rundown(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ns = u.int_in(d["news_sec"], 1, 7200)
        sp = u.int_in(d["sports_sec"], 0, 7200)
        wx = u.int_in(d["wx_sec"], 0, 7200)
        sl = u.int_in(d["slot_sec"], 60, 14400)
        if None in (ns, sp, wx, sl):
            return u.inv(tid, "bad_input")
        tot = ns + sp + wx
        margin = sl - tot
        news_bps = u.div_he(ns * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_sec": tot,
            "margin_sec": margin,
            "news_bps": news_bps,
            "on_clock": margin >= 0,
        }

    RENDER_FNS = {
        "onet-22623-write-commentaries-columns-scripts-computers": fn_render_col_draft,
        "onet-22634-report-news-stories-publication-broadcast": fn_render_news_report,
        "onet-22672-write-customers-terms-level-script": fn_render_cust_script,
        "onet-3896-monitor-broadcasts-programs-conform-station": fn_render_air_conform,
        "onet-3924-prepare-deliver-news-sports-weather": fn_render_desk_rundown,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_manual_dev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ch = u.int_in(d["chapters"], 1, 500)
        dr = u.int_in(d["drafted"], 0, 500)
        rv = u.int_in(d["reviewed"], 0, 500)
        if None in (ch, dr, rv) or dr > ch or rv > dr:
            return u.inv(tid, "bad_input")
        pend_d = ch - dr
        pend_r = dr - rv
        done_bps = u.div_he(rv * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_draft": pend_d,
            "pending_review": pend_r,
            "done_bps": done_bps,
            "pub_ready": pend_d == 0 and pend_r == 0,
        }

    def fn_render_prog_logs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ab = u.int_in(d["air_blocks"], 1, 5000)
        lg = u.int_in(d["logged"], 0, 5000)
        sg = u.int_in(d["signed_cnt"], 0, 5000)
        if None in (ab, lg, sg) or lg > ab or sg > lg:
            return u.inv(tid, "bad_input")
        unlogged = ab - lg
        log_bps = u.div_he(lg * 10000, ab)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_blocks": unlogged,
            "log_bps": log_bps,
            "fcc_log_ok": unlogged == 0 and sg == ab,
        }

    def fn_render_tv_sched(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sl = u.int_in(d["slots"], 1, 5000)
        bk = u.int_in(d["booked"], 0, 5000)
        cf = u.int_in(d["conflicts"], 0, 5000)
        if None in (sl, bk, cf) or bk > sl or cf > bk:
            return u.inv(tid, "bad_input")
        open_s = sl - bk
        fill_bps = u.div_he(bk * 10000, sl)
        return {
            "task_id": tid,
            "status": "valid",
            "open_slots": open_s,
            "fill_bps": fill_bps,
            "grid_clean": open_s == 0 and cf == 0,
        }

    def fn_render_equip_spec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sp = u.int_in(d["specs"], 1, 5000)
        ps = u.int_in(d["passed_cnt"], 0, 5000)
        bh = u.int_in(d["bench_hrs"], 0, 10000)
        if None in (sp, ps, bh) or ps > sp:
            return u.inv(tid, "bad_input")
        failed = sp - ps
        spec_bps = u.div_he(ps * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_specs": failed,
            "spec_bps": spec_bps,
            "signoff_ok": failed == 0,
        }

    def fn_render_prog_report(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ps = u.int_in(d["past_shows"], 0, 5000)
        ns = u.int_in(d["next_shows"], 0, 5000)
        rv = u.int_in(d["reviewed_cnt"], 0, 10000)
        if None in (ps, ns, rv) or (ps + ns) == 0 or rv > ps + ns:
            return u.inv(tid, "bad_input")
        total = ps + ns
        unrev = total - rv
        rev_bps = u.div_he(rv * 10000, total)
        return {
            "task_id": tid,
            "status": "valid",
            "total_shows": total,
            "unreviewed": unrev,
            "review_bps": rev_bps,
            "report_ready": unrev == 0,
        }

    RENDER_FNS = {
        "onet-4005-develop-manuals-texts-workbooks-use": fn_render_manual_dev,
        "onet-4007-maintain-programming-logs-required-station": fn_render_prog_logs,
        "onet-4021-schedule-programming-read-television-programming": fn_render_tv_sched,
        "onet-4026-design-modify-equipment-employer-specifications": fn_render_equip_spec,
        "onet-4027-prepare-reports-outlining-past-future": fn_render_prog_report,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_key_timecode(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rl = u.int_in(d["reels"], 1, 5000)
        tm = u.int_in(d["tc_matched"], 0, 5000)
        fd = u.int_in(d["frame_drift"], 0, 10000)
        if None in (rl, tm, fd) or tm > rl:
            return u.inv(tid, "bad_input")
        mism = rl - tm
        match_bps = u.div_he(tm * 10000, rl)
        return {
            "task_id": tid,
            "status": "valid",
            "tc_mismatches": mism,
            "match_bps": match_bps,
            "tc_locked": mism == 0 and fd == 0,
        }

    def fn_render_raw_stringout(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rc = u.int_in(d["raw_clips"], 1, 50000)
        uc = u.int_in(d["used_clips"], 1, 50000)
        cs = u.int_in(d["cut_sec"], 1, 86400)
        if None in (rc, uc, cs) or uc > rc:
            return u.inv(tid, "bad_input")
        dropped = rc - uc
        sel_bps = u.div_he(uc * 10000, rc)
        avg_sec = u.div_he(cs, uc)
        return {
            "task_id": tid,
            "status": "valid",
            "dropped_clips": dropped,
            "select_bps": sel_bps,
            "avg_clip_sec": avg_sec,
        }

    def fn_render_gfx_prog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fr = u.int_in(d["frames"], 1, 1000000)
        rd = u.int_in(d["rend_cnt"], 0, 1000000)
        dr = u.int_in(d["drop_frames"], 0, 1000000)
        if None in (fr, rd, dr) or rd > fr or dr > rd:
            return u.inv(tid, "bad_input")
        rem = fr - rd
        done_bps = u.div_he(rd * 10000, fr)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_frames": rem,
            "done_bps": done_bps,
            "render_clean": rem == 0 and dr == 0,
        }

    def fn_render_anim_seq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sh = u.int_in(d["shots"], 1, 10000)
        ik = u.int_in(d["inked_shots"], 0, 10000)
        dl = u.int_in(d["days_left"], 1, 365)
        if None in (sh, ik, dl) or ik > sh:
            return u.inv(tid, "bad_input")
        rem = sh - ik
        done_bps = u.div_he(ik * 10000, sh)
        pace = u.div_he(rem * 100, dl)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_shots": rem,
            "done_bps": done_bps,
            "centi_shots_day": pace,
            "on_pace": pace <= 500,
        }

    def fn_render_equip_repair(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fl = u.int_in(d["faults"], 1, 5000)
        rp = u.int_in(d["repaired"], 0, 5000)
        oc = u.int_in(d["open_crit"], 0, 5000)
        if None in (fl, rp, oc) or rp > fl or oc > (fl - rp):
            return u.inv(tid, "bad_input")
        open_f = fl - rp
        rep_bps = u.div_he(rp * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "open_faults": open_f,
            "repair_bps": rep_bps,
            "studio_clear": open_f == 0 and oc == 0,
        }

    RENDER_FNS = {
        "onet-4056-verify-key-numbers-time-codes": fn_render_key_timecode,
        "onet-4057-organize-string-together-raw-footage": fn_render_raw_stringout,
        "onet-4059-program-computerized-graphic-effects": fn_render_gfx_prog,
        "onet-6887-script-plan-create-animated-narrative": fn_render_anim_seq,
        "onet-7724-report-equipment-problems-required-repairs": fn_render_equip_repair,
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
