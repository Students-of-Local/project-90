#!/usr/bin/env python3
"""Deterministic renderer for ops-omni-podcast-edit-cut-cues."""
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
  "onet-7200-record-collect-pay-off-bets": "onet-7200-record-collect-pay-off-bets",
  "onet-972-review-approve-charts-programs-prior": "onet-972-review-approve-charts-programs-prior",
  "onet-973-evaluate-organization-technology-use-needs": "onet-973-evaluate-organization-technology-use-needs",
  "onet-979-evaluate-data-processing-proposals-assess": "onet-979-evaluate-data-processing-proposals-assess",
  "onet-980-prepare-review-operational-reports-project": "onet-980-prepare-review-operational-reports-project",
  "onet-993-maintain-records-compile-statistical-reports": "onet-993-maintain-records-compile-statistical-reports",
  "onet-994-analyze-statistical-data-reports-identify": "onet-994-analyze-statistical-data-reports-identify",
  "ops-omni-podcast-edit-cut-cues": "ops-omni-podcast-edit-cut-cues",
  "ops-omni-sales-discovery-meddpicc": "ops-omni-sales-discovery-meddpicc",
  "ops-omni-spoken-3dprint-settings": "ops-omni-spoken-3dprint-settings",
  "ops-omni-spoken-book-club-notes": "ops-omni-spoken-book-club-notes",
  "ops-omni-spoken-bug-narration": "ops-omni-spoken-bug-narration",
  "ops-omni-spoken-depo-proper-noun": "ops-omni-spoken-depo-proper-noun",
  "ops-omni-spoken-podcast-ad-read": "ops-omni-spoken-podcast-ad-read",
  "ops-omni-spoken-recipe-dictate": "ops-omni-spoken-recipe-dictate",
  "ops-omni-spoken-vendor-quote": "ops-omni-spoken-vendor-quote",
  "ops-omni-spoken-wetlab-protocol": "ops-omni-spoken-wetlab-protocol",
  "ops-omni-support-call-wrapup": "ops-omni-support-call-wrapup",
  "ops-omni-voicemail-callback-router": "ops-omni-voicemail-callback-router",
  "voicemail-triage-json": "voicemail-triage-json"
}
REQ_FIELDS = {
  "onet-7200-record-collect-pay-off-bets": [
    "handle_c",
    "paid_c",
    "tickets"
  ],
  "onet-972-review-approve-charts-programs-prior": [
    "modules",
    "approved",
    "blockers"
  ],
  "onet-973-evaluate-organization-technology-use-needs": [
    "seats",
    "active",
    "seat_usd"
  ],
  "onet-979-evaluate-data-processing-proposals-assess": [
    "cost_usd",
    "ann_save",
    "cap_mo"
  ],
  "onet-980-prepare-review-operational-reports-project": [
    "planned_h",
    "earned_h",
    "actual_h"
  ],
  "onet-993-maintain-records-compile-statistical-reports": [
    "start_hc",
    "hires",
    "exits"
  ],
  "onet-994-analyze-statistical-data-reports-identify": [
    "base_val",
    "curr_val",
    "alert_bps"
  ],
  "ops-omni-podcast-edit-cut-cues": [
    "raw_sec",
    "cut_sec",
    "cues"
  ],
  "ops-omni-sales-discovery-meddpicc": [
    "evid_cnt",
    "quote_cnt",
    "deal_usd"
  ],
  "ops-omni-spoken-3dprint-settings": [
    "nozzle_c",
    "bed_c",
    "layer_um",
    "retract_x10"
  ],
  "ops-omni-spoken-book-club-notes": [
    "transcript"
  ],
  "ops-omni-spoken-bug-narration": [
    "narration"
  ],
  "ops-omni-spoken-depo-proper-noun": [
    "mentions",
    "fixed",
    "ambig"
  ],
  "ops-omni-spoken-podcast-ad-read": [
    "req_ctas",
    "hit_ctas",
    "dur_sec"
  ],
  "ops-omni-spoken-recipe-dictate": [
    "steps",
    "prep_min",
    "cook_min",
    "servings"
  ],
  "ops-omni-spoken-vendor-quote": [
    "quote_c",
    "dep_bps",
    "net_days"
  ],
  "ops-omni-spoken-wetlab-protocol": [
    "samples",
    "vol_ul",
    "over_bps"
  ],
  "ops-omni-support-call-wrapup": [
    "calls",
    "coded",
    "fup_due"
  ],
  "ops-omni-voicemail-callback-router": [
    "msgs",
    "e164_ok",
    "routed"
  ],
  "voicemail-triage-json": [
    "msgs",
    "urgent",
    "sla_min"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-7200-record-collect-pay-off-bets": [
    "handle_c",
    "paid_c",
    "tickets"
  ],
  "onet-972-review-approve-charts-programs-prior": [
    "approved",
    "blockers",
    "modules"
  ],
  "onet-973-evaluate-organization-technology-use-needs": [
    "active",
    "seat_usd",
    "seats"
  ],
  "onet-979-evaluate-data-processing-proposals-assess": [
    "ann_save",
    "cap_mo",
    "cost_usd"
  ],
  "onet-980-prepare-review-operational-reports-project": [
    "actual_h",
    "earned_h",
    "planned_h"
  ],
  "onet-993-maintain-records-compile-statistical-reports": [
    "exits",
    "hires",
    "start_hc"
  ],
  "onet-994-analyze-statistical-data-reports-identify": [
    "alert_bps",
    "base_val",
    "curr_val"
  ],
  "ops-omni-podcast-edit-cut-cues": [
    "cues",
    "cut_sec",
    "raw_sec"
  ],
  "ops-omni-sales-discovery-meddpicc": [
    "deal_usd",
    "evid_cnt",
    "quote_cnt"
  ],
  "ops-omni-spoken-3dprint-settings": [
    "bed_c",
    "layer_um",
    "nozzle_c",
    "retract_x10"
  ],
  "ops-omni-spoken-book-club-notes": [
    "transcript"
  ],
  "ops-omni-spoken-bug-narration": [
    "narration"
  ],
  "ops-omni-spoken-depo-proper-noun": [
    "ambig",
    "fixed",
    "mentions"
  ],
  "ops-omni-spoken-podcast-ad-read": [
    "dur_sec",
    "hit_ctas",
    "req_ctas"
  ],
  "ops-omni-spoken-recipe-dictate": [
    "cook_min",
    "prep_min",
    "servings",
    "steps"
  ],
  "ops-omni-spoken-vendor-quote": [
    "dep_bps",
    "net_days",
    "quote_c"
  ],
  "ops-omni-spoken-wetlab-protocol": [
    "over_bps",
    "samples",
    "vol_ul"
  ],
  "ops-omni-support-call-wrapup": [
    "calls",
    "coded",
    "fup_due"
  ],
  "ops-omni-voicemail-callback-router": [
    "e164_ok",
    "msgs",
    "routed"
  ],
  "voicemail-triage-json": [
    "msgs",
    "sla_min",
    "urgent"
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
        "pod_edl": "ops-omni-podcast-edit-cut-cues",
        "meddpicc_qa": "ops-omni-sales-discovery-meddpicc",
        "print3d_log": "ops-omni-spoken-3dprint-settings",
        "book_notes": "ops-omni-spoken-book-club-notes",
        "bug_narr": "ops-omni-spoken-bug-narration",
    }

    def fn_render_pod_edl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rs = u.int_in(d["raw_sec"], 60, 36000)
        cs = u.int_in(d["cut_sec"], 0, 36000)
        cu = u.int_in(d["cues"], 0, 1000)
        if None in (rs, cs, cu) or cs >= rs:
            return u.inv(tid, "bad_input")
        final_sec = rs - cs
        trim_bps = u.div_he(cs * 10000, rs)
        avg_cut = u.div_he(cs, cu) if cu > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "final_sec": final_sec,
            "trim_bps": trim_bps,
            "avg_cut_sec": avg_cut,
        }

    def fn_render_meddpicc_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ec = u.int_in(d["evid_cnt"], 0, 8)
        qc = u.int_in(d["quote_cnt"], 0, 8)
        du = u.int_in(d["deal_usd"], 1000, 50000000)
        if None in (ec, qc, du) or qc > ec:
            return u.inv(tid, "bad_input")
        gaps = 8 - ec
        cov_bps = u.div_he(ec * 10000, 8)
        qualified = ec >= 6 and qc >= 4
        return {
            "task_id": tid,
            "status": "valid",
            "missing_pillars": gaps,
            "cov_bps": cov_bps,
            "deal_qualified": qualified,
            "deal_usd": du,
        }

    def fn_render_print3d_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        nz = u.int_in(d["nozzle_c"], 160, 320)
        bd = u.int_in(d["bed_c"], 20, 130)
        lu = u.int_in(d["layer_um"], 40, 400)
        rx = u.int_in(d["retract_x10"], 0, 100)
        if None in (nz, bd, lu, rx):
            return u.inv(tid, "bad_input")
        pla_range = 190 <= nz <= 225 and 45 <= bd <= 65
        fine_layer = lu <= 160
        direct_drv = rx <= 20
        return {
            "task_id": tid,
            "status": "valid",
            "delta_nozzle_bed_c": nz - bd,
            "pla_profile_ok": pla_range,
            "fine_layer": fine_layer,
            "direct_drive_retract": direct_drv,
        }

    def fn_render_book_notes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["transcript"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in s.split(";")]
        if len(segs) < 3 or not segs[0].startswith("book=") or not segs[1].startswith("ch="):
            return u.inv(tid, "bad_input")
        book = segs[0][5:].strip()
        ch_s = segs[1][3:].strip()
        if not book or len(book) > 80 or not u.digits(ch_s):
            return u.inv(tid, "bad_input")
        ch = int(ch_s)
        if not (1 <= ch <= 200):
            return u.inv(tid, "bad_input")
        quotes = []
        notes = []
        pages = set()
        paged_q = 0
        for seg in segs[2:]:
            if not seg:
                return u.inv(tid, "bad_input")
            pg = None
            if "|" in seg:
                p_part, body = seg.split("|", 1)
                p_part, body = p_part.strip(), body.strip()
                if not p_part.startswith("p=") or not u.digits(p_part[2:].strip()):
                    return u.inv(tid, "bad_input")
                pg = int(p_part[2:].strip())
                if not (1 <= pg <= 2000):
                    return u.inv(tid, "bad_input")
                pages.add(pg)
            else:
                body = seg
            if body.startswith("quote="):
                qt = body[6:].strip()
                if not qt:
                    return u.inv(tid, "bad_input")
                quotes.append((pg, qt))
                if pg is not None:
                    paged_q += 1
            elif body.startswith("note="):
                nt = body[5:].strip()
                if not nt:
                    return u.inv(tid, "bad_input")
                notes.append((pg, nt))
            else:
                return u.inv(tid, "bad_input")
        q_s = ", ".join((f"p.{p} '{q}'" if p is not None else f"'{q}'") for p, q in quotes) or "none"
        n_s = ", ".join((f"p.{p} {n}" if p is not None else n) for p, n in notes) or "none"
        return {
            "task_id": tid,
            "status": "valid",
            "chapter": ch,
            "quote_cnt": len(quotes),
            "unpaged_quotes": len(quotes) - paged_q,
            "page_count": len(pages),
            "md_note": f"# {book} (Ch.{ch}) | Quotes: {q_s} | Notes: {n_s}",
        }

    def fn_render_bug_narr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["narration"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        steps, exp_l, act_l = [], [], []
        times = []
        segs = [x.strip() for x in s.split(";")]
        if not (1 <= len(segs) <= 30):
            return u.inv(tid, "bad_input")
        prev_sec = -1
        for seg in segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            ts, tag, txt = cols[0].strip(), cols[1].strip(), cols[2].strip()
            if len(ts) != 5 or ts[2] != ":" or not u.digits(ts[0:2]) or not u.digits(ts[3:5]):
                return u.inv(tid, "bad_input")
            mm, ss = int(ts[0:2]), int(ts[3:5])
            if mm > 59 or ss > 59:
                return u.inv(tid, "bad_input")
            sec = mm * 60 + ss
            if sec < prev_sec:
                return u.inv(tid, "bad_input")
            prev_sec = sec
            times.append(sec)
            if tag not in ("STEP", "EXPECTED", "ACTUAL", "NOTE") or not txt:
                return u.inv(tid, "bad_input")
            if tag == "STEP":
                steps.append(txt)
            elif tag == "EXPECTED":
                exp_l.append(txt)
            elif tag == "ACTUAL":
                act_l.append(txt)
        dur = times[-1] - times[0]
        miss_sec = (0 if exp_l else 1) + (0 if act_l else 1)
        st_s = " / ".join(f"{i + 1}. {v}" for i, v in enumerate(steps)) or "none"
        ex_s = "; ".join(exp_l) or "none"
        ac_s = "; ".join(act_l) or "none"
        return {
            "task_id": tid,
            "status": "valid",
            "step_count": len(steps),
            "duration_sec": dur,
            "missing_sections": miss_sec,
            "triage_ready": len(steps) >= 2 and miss_sec == 0,
            "bug_md": f"## Steps: {st_s} | ## Expected: {ex_s} | ## Actual: {ac_s}",
        }

    RENDER_FNS = {
        "ops-omni-podcast-edit-cut-cues": fn_render_pod_edl,
        "ops-omni-sales-discovery-meddpicc": fn_render_meddpicc_qa,
        "ops-omni-spoken-3dprint-settings": fn_render_print3d_log,
        "ops-omni-spoken-book-club-notes": fn_render_book_notes,
        "ops-omni-spoken-bug-narration": fn_render_bug_narr,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "depo_noun": "ops-omni-spoken-depo-proper-noun",
        "host_adread": "ops-omni-spoken-podcast-ad-read",
        "recipe_dict": "ops-omni-spoken-recipe-dictate",
        "phone_quote": "ops-omni-spoken-vendor-quote",
        "wetlab_dict": "ops-omni-spoken-wetlab-protocol",
    }

    def fn_render_depo_noun(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mn = u.int_in(d["mentions"], 1, 50000)
        fx = u.int_in(d["fixed"], 0, 50000)
        am = u.int_in(d["ambig"], 0, 50000)
        if None in (mn, fx, am) or fx + am > mn:
            return u.inv(tid, "bad_input")
        kept = mn - fx - am
        fix_bps = u.div_he(fx * 10000, mn)
        return {
            "task_id": tid,
            "status": "valid",
            "unchanged_mentions": kept,
            "fixed_bps": fix_bps,
            "depo_clean": am == 0,
        }

    def fn_render_host_adread(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rc = u.int_in(d["req_ctas"], 1, 20)
        hc = u.int_in(d["hit_ctas"], 0, 20)
        ds = u.int_in(d["dur_sec"], 10, 300)
        if None in (rc, hc, ds) or hc > rc:
            return u.inv(tid, "bad_input")
        miss_cta = rc - hc
        cta_bps = u.div_he(hc * 10000, rc)
        pass_ad = miss_cta == 0 and ds >= 45
        return {
            "task_id": tid,
            "status": "valid",
            "missing_ctas": miss_cta,
            "cta_bps": cta_bps,
            "sponsor_pass": pass_ad,
        }

    def fn_render_recipe_dict(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        st = u.int_in(d["steps"], 1, 100)
        pm = u.int_in(d["prep_min"], 1, 600)
        cm = u.int_in(d["cook_min"], 0, 1440)
        sv = u.int_in(d["servings"], 1, 100)
        if None in (st, pm, cm, sv):
            return u.inv(tid, "bad_input")
        tot_min = pm + cm
        min_step = u.div_he(tot_min, st)
        active_bps = u.div_he(pm * 10000, tot_min)
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": tot_min,
            "min_per_step": min_step,
            "active_bps": active_bps,
            "servings": sv,
        }

    def fn_render_phone_quote(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        qc = u.int_in(d["quote_c"], 100, 100000000)
        db = u.int_in(d["dep_bps"], 0, 10000)
        nd = u.int_in(d["net_days"], 1, 180)
        if None in (qc, db, nd):
            return u.inv(tid, "bad_input")
        dep_c = u.div_he(qc * db, 10000)
        bal_c = qc - dep_c
        return {
            "task_id": tid,
            "status": "valid",
            "deposit_cents": dep_c,
            "balance_cents": bal_c,
            "net_days": nd,
            "has_deposit": dep_c > 0,
        }

    def fn_render_wetlab_dict(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sm = u.int_in(d["samples"], 1, 384)
        vl = u.int_in(d["vol_ul"], 1, 5000)
        ob = u.int_in(d["over_bps"], 0, 3000)
        if None in (sm, vl, ob):
            return u.inv(tid, "bad_input")
        net_ul = sm * vl
        mix_ul = u.div_he(net_ul * (10000 + ob), 10000)
        plates = (sm + 95) // 96
        return {
            "task_id": tid,
            "status": "valid",
            "net_ul": net_ul,
            "mastermix_ul": mix_ul,
            "plates_96": plates,
        }

    RENDER_FNS = {
        "ops-omni-spoken-depo-proper-noun": fn_render_depo_noun,
        "ops-omni-spoken-podcast-ad-read": fn_render_host_adread,
        "ops-omni-spoken-recipe-dictate": fn_render_recipe_dict,
        "ops-omni-spoken-vendor-quote": fn_render_phone_quote,
        "ops-omni-spoken-wetlab-protocol": fn_render_wetlab_dict,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "call_wrap": "ops-omni-support-call-wrapup",
        "vm_router": "ops-omni-voicemail-callback-router",
        "vm_triage": "voicemail-triage-json",
        "bet_payout": "onet-7200-record-collect-pay-off-bets",
        "sys_approve": "onet-972-review-approve-charts-programs-prior",
    }

    def fn_render_call_wrap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cl = u.int_in(d["calls"], 1, 50000)
        cd = u.int_in(d["coded"], 0, 50000)
        fu = u.int_in(d["fup_due"], 0, 50000)
        if None in (cl, cd, fu) or cd > cl or fu > cl:
            return u.inv(tid, "bad_input")
        uncoded = cl - cd
        code_bps = u.div_he(cd * 10000, cl)
        fup_bps = u.div_he(fu * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded_calls": uncoded,
            "coded_bps": code_bps,
            "followup_bps": fup_bps,
            "queue_clean": uncoded == 0,
        }

    def fn_render_vm_router(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ms = u.int_in(d["msgs"], 1, 10000)
        e1 = u.int_in(d["e164_ok"], 0, 10000)
        rt = u.int_in(d["routed"], 0, 10000)
        if None in (ms, e1, rt) or e1 > ms or rt > ms:
            return u.inv(tid, "bad_input")
        bad_num = ms - e1
        unrouted = ms - rt
        route_bps = u.div_he(rt * 10000, ms)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_callbacks": bad_num,
            "unrouted": unrouted,
            "routed_bps": route_bps,
            "batch_routed": bad_num == 0 and unrouted == 0,
        }

    def fn_render_vm_triage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ms = u.int_in(d["msgs"], 1, 10000)
        ur = u.int_in(d["urgent"], 0, 10000)
        sl = u.int_in(d["sla_min"], 5, 1440)
        if None in (ms, ur, sl) or ur > ms:
            return u.inv(tid, "bad_input")
        normal = ms - ur
        urg_bps = u.div_he(ur * 10000, ms)
        esc_min = u.div_he(sl, 4)
        return {
            "task_id": tid,
            "status": "valid",
            "normal_msgs": normal,
            "urgent_bps": urg_bps,
            "urgent_sla_min": esc_min,
            "has_urgent": ur > 0,
        }

    def fn_render_bet_payout(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hc = u.int_in(d["handle_c"], 100, 1000000000)
        pc = u.int_in(d["paid_c"], 0, 1000000000)
        tk = u.int_in(d["tickets"], 1, 500000)
        if None in (hc, pc, tk):
            return u.inv(tid, "bad_input")
        hold_c = hc - pc
        hold_bps = u.div_he(hold_c * 10000, hc)
        avg_bet = u.div_he(hc, tk)
        return {
            "task_id": tid,
            "status": "valid",
            "net_hold_cents": hold_c,
            "hold_bps": hold_bps,
            "avg_ticket_cents": avg_bet,
            "house_positive": hold_c >= 0,
        }

    def fn_render_sys_approve(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        md = u.int_in(d["modules"], 1, 5000)
        ap = u.int_in(d["approved"], 0, 5000)
        bk = u.int_in(d["blockers"], 0, 5000)
        if None in (md, ap, bk) or ap > md:
            return u.inv(tid, "bad_input")
        pending = md - ap
        app_bps = u.div_he(ap * 10000, md)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_modules": pending,
            "approved_bps": app_bps,
            "go_live_ok": pending == 0 and bk == 0,
        }

    RENDER_FNS = {
        "ops-omni-support-call-wrapup": fn_render_call_wrap,
        "ops-omni-voicemail-callback-router": fn_render_vm_router,
        "voicemail-triage-json": fn_render_vm_triage,
        "onet-7200-record-collect-pay-off-bets": fn_render_bet_payout,
        "onet-972-review-approve-charts-programs-prior": fn_render_sys_approve,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "tech_eval": "onet-973-evaluate-organization-technology-use-needs",
        "dp_feasib": "onet-979-evaluate-data-processing-proposals-assess",
        "ops_prog": "onet-980-prepare-review-operational-reports-project",
        "hr_stats": "onet-993-maintain-records-compile-statistical-reports",
        "stat_trend": "onet-994-analyze-statistical-data-reports-identify",
    }

    def fn_render_tech_eval(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        st = u.int_in(d["seats"], 1, 100000)
        ac = u.int_in(d["active"], 0, 100000)
        su = u.int_in(d["seat_usd"], 1, 10000)
        if None in (st, ac, su) or ac > st:
            return u.inv(tid, "bad_input")
        idle = st - ac
        util_bps = u.div_he(ac * 10000, st)
        waste_usd = idle * su
        return {
            "task_id": tid,
            "status": "valid",
            "idle_seats": idle,
            "util_bps": util_bps,
            "waste_usd": waste_usd,
            "rightsize": util_bps < 7500,
        }

    def fn_render_dp_feasib(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cs = u.int_in(d["cost_usd"], 100, 100000000)
        as_ = u.int_in(d["ann_save"], 1, 100000000)
        cm = u.int_in(d["cap_mo"], 1, 120)
        if None in (cs, as_, cm):
            return u.inv(tid, "bad_input")
        payback_mo = u.div_he(cs * 12, as_)
        net_3yr = as_ * 3 - cs
        feasible = payback_mo <= cm
        return {
            "task_id": tid,
            "status": "valid",
            "payback_months": payback_mo,
            "net_3yr_usd": net_3yr,
            "proposal_feasible": feasible,
        }

    def fn_render_ops_prog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ph = u.int_in(d["planned_h"], 1, 500000)
        eh = u.int_in(d["earned_h"], 0, 500000)
        ah = u.int_in(d["actual_h"], 1, 500000)
        if None in (ph, eh, ah):
            return u.inv(tid, "bad_input")
        spi_bps = u.div_he(eh * 10000, ph)
        cpi_bps = u.div_he(eh * 10000, ah)
        on_track = spi_bps >= 9500 and cpi_bps >= 9500
        return {
            "task_id": tid,
            "status": "valid",
            "spi_bps": spi_bps,
            "cpi_bps": cpi_bps,
            "on_track": on_track,
        }

    def fn_render_hr_stats(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sh = u.int_in(d["start_hc"], 1, 500000)
        hr = u.int_in(d["hires"], 0, 100000)
        ex = u.int_in(d["exits"], 0, 500000)
        if None in (sh, hr, ex) or ex > sh + hr:
            return u.inv(tid, "bad_input")
        end_hc = sh + hr - ex
        avg_hc = u.div_he(sh + end_hc, 2)
        turn_bps = u.div_he(ex * 10000, avg_hc) if avg_hc > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "end_headcount": end_hc,
            "net_change": hr - ex,
            "turnover_bps": turn_bps,
        }

    def fn_render_stat_trend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bv = u.int_in(d["base_val"], 1, 100000000)
        cv = u.int_in(d["curr_val"], 0, 100000000)
        ab = u.int_in(d["alert_bps"], 50, 5000)
        if None in (bv, cv, ab):
            return u.inv(tid, "bad_input")
        delta = cv - bv
        chg_bps = u.div_he(delta * 10000, bv)
        anomaly = abs(chg_bps) >= ab
        return {
            "task_id": tid,
            "status": "valid",
            "delta_val": delta,
            "change_bps": chg_bps,
            "anomaly_flag": anomaly,
        }

    RENDER_FNS = {
        "onet-973-evaluate-organization-technology-use-needs": fn_render_tech_eval,
        "onet-979-evaluate-data-processing-proposals-assess": fn_render_dp_feasib,
        "onet-980-prepare-review-operational-reports-project": fn_render_ops_prog,
        "onet-993-maintain-records-compile-statistical-reports": fn_render_hr_stats,
        "onet-994-analyze-statistical-data-reports-identify": fn_render_stat_trend,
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
