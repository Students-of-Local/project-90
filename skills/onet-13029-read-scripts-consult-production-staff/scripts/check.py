#!/usr/bin/env python3
"""Clean-room independent verifier for onet-13029-read-scripts-consult-production-staff."""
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

    def fn_check_script_plan(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["scenes"], 1, 2000)
        done = u.int_in(d["consulted"], 0, 2000)
        revs = u.int_in(d["revisions"], 0, 500)
        if any(v is None for v in (tot, done, revs)) or done > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - done
        bps = rhe(done * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unplanned_scenes": rem,
            "plan_bps": bps,
            "plan_ready": rem == 0,
        }

    def fn_check_tx_monitor(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pwr = u.int_in(d["tx_watts"], 1, 2000000)
        cap = u.int_in(d["rated_watts"], 1, 2000000)
        rows = u.int_in(d["log_rows"], 0, 1000)
        if any(x is None for x in (pwr, cap, rows)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        diff = pwr - cap
        lbps = rhe(pwr * 10000, cap)
        ok = (lbps >= 9000) and (lbps <= 10500) and (rows > 3)
        return {
            "task_id": tid,
            "status": "valid",
            "power_delta_w": diff,
            "load_bps": lbps,
            "in_spec": ok,
        }

    def fn_check_station_id(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        hrs = u.int_in(d["show_hrs"], 1, 168)
        ids = u.int_in(d["id_breaks"], 1, 500)
        hit = u.int_in(d["cues_hit"], 0, 500)
        if any(v is None for v in (hrs, ids, hit)) or hit > ids:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = hrs - ids if hrs > ids else 0
        bps = rhe(hit * 10000, ids)
        return {
            "task_id": tid,
            "status": "valid",
            "short_ids": gap,
            "cue_bps": bps,
            "fcc_id_ok": (gap == 0) and (hit == ids),
        }

    def fn_check_proof_spell(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["words"], 1, 500000)
        bad = u.int_in(d["typos_found"], 0, 500000)
        rep = u.int_in(d["typos_cured"], 0, 500000)
        if any(x is None for x in (tot, bad, rep)) or bad > tot or rep > bad:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = bad - rep
        bps = rhe(bad * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "open_typos": rem,
            "typo_bps": bps,
            "clean_copy": rem == 0,
        }

    def fn_check_compile_notes(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["packets"], 1, 5000)
        scr = u.int_in(d["scripts_ok"], 0, 5000)
        nts = u.int_in(d["notes_ok"], 0, 5000)
        if any(v is None for v in (tot, scr, nts)) or scr > tot or nts > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gs = tot - scr
        gn = tot - nts
        lo = scr if scr < nts else nts
        bps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_scripts": gs,
            "miss_notes": gn,
            "ready_bps": bps,
            "book_ready": (gs == 0) and (gn == 0),
        }

    CHECK_FNS = {
        "onet-13029-read-scripts-consult-production-staff": fn_check_script_plan,
        "onet-18653-monitor-log-transmitter-readings": fn_check_tx_monitor,
        "onet-20887-identify-stations-introduce-close-shows": fn_check_station_id,
        "onet-21183-proofread-transcripts-correct-spelling-words": fn_check_proof_spell,
        "onet-22528-compile-scripts-program-notes-material": fn_check_compile_notes,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_col_draft(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cur = u.int_in(d["draft_words"], 1, 100000)
        tgt = u.int_in(d["goal_words"], 10, 100000)
        rev = u.int_in(d["edits_done"], 0, 500)
        if any(v is None for v in (cur, tgt, rev)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        diff = cur - tgt
        fbps = rhe(cur * 10000, tgt)
        band = rhe(tgt, 10)
        mag = -diff if diff < 0 else diff
        return {
            "task_id": tid,
            "status": "valid",
            "word_delta": diff,
            "fill_bps": fbps,
            "on_length": mag <= band,
        }

    def fn_check_news_report(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["facts"], 1, 5000)
        cit = u.int_in(d["sourced"], 0, 5000)
        lede = u.int_in(d["lead_words"], 1, 500)
        if any(x is None for x in (tot, cit, lede)) or cit > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - cit
        bps = rhe(cit * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unsourced_facts": gap,
            "source_bps": bps,
            "air_ready": (gap == 0) and (lede < 41),
        }

    def fn_check_cust_script(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["sentences"], 1, 10000)
        jrg = u.int_in(d["jargon_hits"], 0, 10000)
        grd = u.int_in(d["grade_lvl"], 1, 20)
        if any(v is None for v in (tot, jrg, grd)) or jrg > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ok_s = tot - jrg
        bps = rhe(ok_s * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "clear_sentences": ok_s,
            "clarity_bps": bps,
            "plain_ok": (jrg == 0) and (grd < 9),
        }

    def fn_check_air_conform(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["segments"], 1, 5000)
        ok = u.int_in(d["compliant"], 0, 5000)
        flg = u.int_in(d["flags_cnt"], 0, 5000)
        if any(x is None for x in (tot, ok, flg)) or ok > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bad = tot - ok
        bps = rhe(ok * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "non_compliant": bad,
            "compliant_bps": bps,
            "policy_pass": (bad == 0) and (flg == 0),
        }

    def fn_check_desk_rundown(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        n_s = u.int_in(d["news_sec"], 1, 7200)
        s_s = u.int_in(d["sports_sec"], 0, 7200)
        w_s = u.int_in(d["wx_sec"], 0, 7200)
        cap = u.int_in(d["slot_sec"], 60, 14400)
        if any(v is None for v in (n_s, s_s, w_s, cap)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        run = n_s + s_s + w_s
        rem = cap - run
        nbps = rhe(n_s * 10000, run)
        return {
            "task_id": tid,
            "status": "valid",
            "total_sec": run,
            "margin_sec": rem,
            "news_bps": nbps,
            "on_clock": run <= cap,
        }

    CHECK_FNS = {
        "onet-22623-write-commentaries-columns-scripts-computers": fn_check_col_draft,
        "onet-22634-report-news-stories-publication-broadcast": fn_check_news_report,
        "onet-22672-write-customers-terms-level-script": fn_check_cust_script,
        "onet-3896-monitor-broadcasts-programs-conform-station": fn_check_air_conform,
        "onet-3924-prepare-deliver-news-sports-weather": fn_check_desk_rundown,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_manual_dev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["chapters"], 1, 500)
        wrt = u.int_in(d["drafted"], 0, 500)
        chk = u.int_in(d["reviewed"], 0, 500)
        if any(v is None for v in (tot, wrt, chk)) or wrt > tot or chk > wrt:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem_d = tot - wrt
        rem_r = wrt - chk
        bps = rhe(chk * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_draft": rem_d,
            "pending_review": rem_r,
            "done_bps": bps,
            "pub_ready": (rem_d == 0) and (rem_r == 0),
        }

    def fn_check_prog_logs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["air_blocks"], 1, 5000)
        rec = u.int_in(d["logged"], 0, 5000)
        sig = u.int_in(d["signed_cnt"], 0, 5000)
        if any(x is None for x in (tot, rec, sig)) or rec > tot or sig > rec:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - rec
        bps = rhe(rec * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_blocks": gap,
            "log_bps": bps,
            "fcc_log_ok": (gap == 0) and (sig == tot),
        }

    def fn_check_tv_sched(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["slots"], 1, 5000)
        set_n = u.int_in(d["booked"], 0, 5000)
        clash = u.int_in(d["conflicts"], 0, 5000)
        if any(v is None for v in (tot, set_n, clash)) or set_n > tot or clash > set_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - set_n
        bps = rhe(set_n * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "open_slots": rem,
            "fill_bps": bps,
            "grid_clean": (rem == 0) and (clash == 0),
        }

    def fn_check_equip_spec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["specs"], 1, 5000)
        ok = u.int_in(d["passed_cnt"], 0, 5000)
        hrs = u.int_in(d["bench_hrs"], 0, 10000)
        if any(x is None for x in (tot, ok, hrs)) or ok > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - ok
        bps = rhe(ok * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_specs": rem,
            "spec_bps": bps,
            "signoff_ok": rem == 0,
        }

    def fn_check_prog_report(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        old_n = u.int_in(d["past_shows"], 0, 5000)
        new_n = u.int_in(d["next_shows"], 0, 5000)
        chk_n = u.int_in(d["reviewed_cnt"], 0, 10000)
        if any(v is None for v in (old_n, new_n, chk_n)):
            return u.inv(tid, "bad_input")
        all_n = old_n + new_n
        if all_n < 1 or chk_n > all_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = all_n - chk_n
        bps = rhe(chk_n * 10000, all_n)
        return {
            "task_id": tid,
            "status": "valid",
            "total_shows": all_n,
            "unreviewed": rem,
            "review_bps": bps,
            "report_ready": rem == 0,
        }

    CHECK_FNS = {
        "onet-4005-develop-manuals-texts-workbooks-use": fn_check_manual_dev,
        "onet-4007-maintain-programming-logs-required-station": fn_check_prog_logs,
        "onet-4021-schedule-programming-read-television-programming": fn_check_tv_sched,
        "onet-4026-design-modify-equipment-employer-specifications": fn_check_equip_spec,
        "onet-4027-prepare-reports-outlining-past-future": fn_check_prog_report,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_key_timecode(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["reels"], 1, 5000)
        ok = u.int_in(d["tc_matched"], 0, 5000)
        dr = u.int_in(d["frame_drift"], 0, 10000)
        if any(v is None for v in (tot, ok, dr)) or ok > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - ok
        bps = rhe(ok * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "tc_mismatches": gap,
            "match_bps": bps,
            "tc_locked": (gap == 0) and (dr == 0),
        }

    def fn_check_raw_stringout(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["raw_clips"], 1, 50000)
        kept = u.int_in(d["used_clips"], 1, 50000)
        dur = u.int_in(d["cut_sec"], 1, 86400)
        if any(x is None for x in (tot, kept, dur)) or kept > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        out_n = tot - kept
        sbps = rhe(kept * 10000, tot)
        mean_s = rhe(dur, kept)
        return {
            "task_id": tid,
            "status": "valid",
            "dropped_clips": out_n,
            "select_bps": sbps,
            "avg_clip_sec": mean_s,
        }

    def fn_check_gfx_prog(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["frames"], 1, 1000000)
        fin = u.int_in(d["rend_cnt"], 0, 1000000)
        bad = u.int_in(d["drop_frames"], 0, 1000000)
        if any(v is None for v in (tot, fin, bad)) or fin > tot or bad > fin:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        left = tot - fin
        bps = rhe(fin * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_frames": left,
            "done_bps": bps,
            "render_clean": (left == 0) and (bad == 0),
        }

    def fn_check_anim_seq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["shots"], 1, 10000)
        fin = u.int_in(d["inked_shots"], 0, 10000)
        days = u.int_in(d["days_left"], 1, 365)
        if any(x is None for x in (tot, fin, days)) or fin > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        left = tot - fin
        dbps = rhe(fin * 10000, tot)
        rate = rhe(left * 100, days)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_shots": left,
            "done_bps": dbps,
            "centi_shots_day": rate,
            "on_pace": rate < 501,
        }

    def fn_check_equip_repair(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["faults"], 1, 5000)
        done = u.int_in(d["repaired"], 0, 5000)
        crit = u.int_in(d["open_crit"], 0, 5000)
        if any(v is None for v in (tot, done, crit)) or done > tot:
            return u.inv(tid, "bad_input")
        left = tot - done
        if crit > left:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        bps = rhe(done * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "open_faults": left,
            "repair_bps": bps,
            "studio_clear": (left == 0) and (crit == 0),
        }

    CHECK_FNS = {
        "onet-4056-verify-key-numbers-time-codes": fn_check_key_timecode,
        "onet-4057-organize-string-together-raw-footage": fn_check_raw_stringout,
        "onet-4059-program-computerized-graphic-effects": fn_check_gfx_prog,
        "onet-6887-script-plan-create-animated-narrative": fn_check_anim_seq,
        "onet-7724-report-equipment-problems-required-repairs": fn_check_equip_repair,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Read scripts and consult directors and other production staff to develop design concepts and plan productions": "onet-13029-read-scripts-consult-production-staff",
  "Monitor and log transmitter readings": "onet-18653-monitor-log-transmitter-readings",
  "Identify stations, and introduce or close shows, ad-libbing or using memorized or read scripts": "onet-20887-identify-stations-introduce-close-shows",
  "Proofread transcripts for correct spelling of words": "onet-21183-proofread-transcripts-correct-spelling-words",
  "Compile scripts, program notes, and other material related to productions": "onet-22528-compile-scripts-program-notes-material",
  "Write commentaries, columns, or scripts, using computers": "onet-22623-write-commentaries-columns-scripts-computers",
  "Report news stories for publication or broadcast, describing the background and details of events": "onet-22634-report-news-stories-publication-broadcast",
  "Write to customers in their terms and on their level so that the script, story": "onet-22672-write-customers-terms-level-script",
  "Monitor broadcasts to ensure that programs conform to station or network policies and regulations": "onet-3896-monitor-broadcasts-programs-conform-station",
  "Prepare and deliver news, sports, or weather reports": "onet-3924-prepare-deliver-news-sports-weather",
  "Develop manuals, texts, workbooks": "onet-4005-develop-manuals-texts-workbooks-use",
  "Maintain programming logs as required by station management and the Federal Communications Commission": "onet-4007-maintain-programming-logs-required-station",
  "Schedule programming or read television programming logs to determine which programs are to be recorded or aired": "onet-4021-schedule-programming-read-television-programming",
  "Design and modify equipment to employer specifications": "onet-4026-design-modify-equipment-employer-specifications",
  "Prepare reports outlining past and future programs, including content": "onet-4027-prepare-reports-outlining-past-future",
  "Verify key numbers and time codes on materials": "onet-4056-verify-key-numbers-time-codes",
  "Organize and string together raw footage into a continuous whole according": "onet-4057-organize-string-together-raw-footage",
  "Program computerized graphic effects": "onet-4059-program-computerized-graphic-effects",
  "Script, plan, and create animated narrative sequences under tight deadlines": "onet-6887-script-plan-create-animated-narrative",
  "Report equipment problems and ensure that required repairs are made": "onet-7724-report-equipment-problems-required-repairs"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
