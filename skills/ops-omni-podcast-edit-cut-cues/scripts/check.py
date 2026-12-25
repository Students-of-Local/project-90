#!/usr/bin/env python3
"""Clean-room independent verifier for ops-omni-podcast-edit-cut-cues."""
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

    def fn_check_pod_edl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot_s = u.int_in(d["raw_sec"], 60, 36000)
        cut_s = u.int_in(d["cut_sec"], 0, 36000)
        cue_n = u.int_in(d["cues"], 0, 1000)
        if any(v is None for v in (tot_s, cut_s, cue_n)) or cut_s >= tot_s:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        out_s = tot_s - cut_s
        tbps = rhe(cut_s * 10000, tot_s)
        mean_c = rhe(cut_s, cue_n) if cue_n > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "final_sec": out_s,
            "trim_bps": tbps,
            "avg_cut_sec": mean_c,
        }

    def fn_check_meddpicc_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        evd_n = u.int_in(d["evid_cnt"], 0, 8)
        qte_n = u.int_in(d["quote_cnt"], 0, 8)
        val_u = u.int_in(d["deal_usd"], 1000, 50000000)
        if any(v is None for v in (evd_n, qte_n, val_u)) or qte_n > evd_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        rem = 8 - evd_n
        cbps = rhe(evd_n * 10000, 8)
        ok_q = (evd_n >= 6) and (qte_n >= 4)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_pillars": rem,
            "cov_bps": cbps,
            "deal_qualified": ok_q,
            "deal_usd": val_u,
        }

    def fn_check_print3d_log(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        hot_c = u.int_in(d["nozzle_c"], 160, 320)
        bed_t = u.int_in(d["bed_c"], 20, 130)
        lyr_u = u.int_in(d["layer_um"], 40, 400)
        ret_x = u.int_in(d["retract_x10"], 0, 100)
        if any(v is None for v in (hot_c, bed_t, lyr_u, ret_x)):
            return u.inv(tid, "bad_input")
        diff = hot_c - bed_t
        is_pla = (190 <= hot_c <= 225) and (45 <= bed_t <= 65)
        is_fine = lyr_u <= 160
        is_dd = ret_x <= 20
        return {
            "task_id": tid,
            "status": "valid",
            "delta_nozzle_bed_c": diff,
            "pla_profile_ok": is_pla,
            "fine_layer": is_fine,
            "direct_drive_retract": is_dd,
        }

    def fn_check_book_notes(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["transcript"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        st = txt.strip()
        if len(st) < 1 or len(st) > 2000:
            return u.inv(tid, "bad_input")
        for ch in st:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        parts = [p.strip() for p in st.split(";")]
        if len(parts) < 3 or not parts[0].startswith("book=") or not parts[1].startswith("ch="):
            return u.inv(tid, "bad_input")
        title = parts[0][5:].strip()
        ch_tok = parts[1][3:].strip()
        if not title or len(title) > 80 or not u.digits(ch_tok):
            return u.inv(tid, "bad_input")
        ch_no = int(ch_tok)
        if ch_no < 1 or ch_no > 200:
            return u.inv(tid, "bad_input")
        q_items, n_items = [], []
        pg_set = set()
        unpaged = 0
        for item in parts[2:]:
            if not item:
                return u.inv(tid, "bad_input")
            p_num = None
            if "|" in item:
                idx = item.find("|")
                left, right = item[:idx].strip(), item[idx + 1:].strip()
                if not left.startswith("p="):
                    return u.inv(tid, "bad_input")
                p_tok = left[2:].strip()
                if not u.digits(p_tok):
                    return u.inv(tid, "bad_input")
                p_num = int(p_tok)
                if p_num < 1 or p_num > 2000:
                    return u.inv(tid, "bad_input")
                pg_set.add(p_num)
            else:
                right = item
            if right.startswith("quote="):
                val = right[6:].strip()
                if not val:
                    return u.inv(tid, "bad_input")
                q_items.append((p_num, val))
                if p_num is None:
                    unpaged += 1
            elif right.startswith("note="):
                val = right[5:].strip()
                if not val:
                    return u.inv(tid, "bad_input")
                n_items.append((p_num, val))
            else:
                return u.inv(tid, "bad_input")
        q_fmt = ", ".join((f"p.{p} '{v}'" if p is not None else f"'{v}'") for p, v in q_items) if q_items else "none"
        n_fmt = ", ".join((f"p.{p} {v}" if p is not None else v) for p, v in n_items) if n_items else "none"
        return {
            "task_id": tid,
            "status": "valid",
            "chapter": ch_no,
            "quote_cnt": len(q_items),
            "unpaged_quotes": unpaged,
            "page_count": len(pg_set),
            "md_note": f"# {title} (Ch.{ch_no}) | Quotes: {q_fmt} | Notes: {n_fmt}",
        }

    def fn_check_bug_narr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = d["narration"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        body = raw.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        items = [p.strip() for p in body.split(";")]
        if len(items) < 1 or len(items) > 30:
            return u.inv(tid, "bad_input")
        s_list, e_list, a_list = [], [], []
        first_s = None
        last_s = -1
        for item in items:
            if not item:
                return u.inv(tid, "bad_input")
            bits = item.split("|")
            if len(bits) != 3:
                return u.inv(tid, "bad_input")
            t_tok, kind, msg = bits[0].strip(), bits[1].strip(), bits[2].strip()
            if len(t_tok) != 5 or t_tok[2] != ":" or not (u.digits(t_tok[:2]) and u.digits(t_tok[3:])):
                return u.inv(tid, "bad_input")
            m_v, s_v = int(t_tok[:2]), int(t_tok[3:])
            if m_v >= 60 or s_v >= 60:
                return u.inv(tid, "bad_input")
            cur_s = m_v * 60 + s_v
            if cur_s < last_s:
                return u.inv(tid, "bad_input")
            if first_s is None:
                first_s = cur_s
            last_s = cur_s
            if not msg or kind not in ("STEP", "EXPECTED", "ACTUAL", "NOTE"):
                return u.inv(tid, "bad_input")
            if kind == "STEP":
                s_list.append(msg)
            elif kind == "EXPECTED":
                e_list.append(msg)
            elif kind == "ACTUAL":
                a_list.append(msg)
        m_sec = (1 if not e_list else 0) + (1 if not a_list else 0)
        s_txt = " / ".join(f"{idx}. {val}" for idx, val in enumerate(s_list, 1)) if s_list else "none"
        e_txt = "; ".join(e_list) if e_list else "none"
        a_txt = "; ".join(a_list) if a_list else "none"
        return {
            "task_id": tid,
            "status": "valid",
            "step_count": len(s_list),
            "duration_sec": last_s - first_s,
            "missing_sections": m_sec,
            "triage_ready": (len(s_list) >= 2) and (m_sec == 0),
            "bug_md": f"## Steps: {s_txt} | ## Expected: {e_txt} | ## Actual: {a_txt}",
        }

    CHECK_FNS = {
        "ops-omni-podcast-edit-cut-cues": fn_check_pod_edl,
        "ops-omni-sales-discovery-meddpicc": fn_check_meddpicc_qa,
        "ops-omni-spoken-3dprint-settings": fn_check_print3d_log,
        "ops-omni-spoken-book-club-notes": fn_check_book_notes,
        "ops-omni-spoken-bug-narration": fn_check_bug_narr,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "depo_noun": "ops-omni-spoken-depo-proper-noun",
        "host_adread": "ops-omni-spoken-podcast-ad-read",
        "recipe_dict": "ops-omni-spoken-recipe-dictate",
        "phone_quote": "ops-omni-spoken-vendor-quote",
        "wetlab_dict": "ops-omni-spoken-wetlab-protocol",
    }

    def fn_check_depo_noun(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mnt_n = u.int_in(d["mentions"], 1, 50000)
        fix_n = u.int_in(d["fixed"], 0, 50000)
        amb_n = u.int_in(d["ambig"], 0, 50000)
        if any(v is None for v in (mnt_n, fix_n, amb_n)) or (fix_n + amb_n) > mnt_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        same = mnt_n - (fix_n + amb_n)
        fbps = rhe(fix_n * 10000, mnt_n)
        return {
            "task_id": tid,
            "status": "valid",
            "unchanged_mentions": same,
            "fixed_bps": fbps,
            "depo_clean": amb_n == 0,
        }

    def fn_check_host_adread(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        req_n = u.int_in(d["req_ctas"], 1, 20)
        hit_n = u.int_in(d["hit_ctas"], 0, 20)
        sec_n = u.int_in(d["dur_sec"], 10, 300)
        if any(v is None for v in (req_n, hit_n, sec_n)) or hit_n > req_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        gap = req_n - hit_n
        cbps = rhe(hit_n * 10000, req_n)
        ok_a = (gap == 0) and (sec_n >= 45)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_ctas": gap,
            "cta_bps": cbps,
            "sponsor_pass": ok_a,
        }

    def fn_check_recipe_dict(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        stp_n = u.int_in(d["steps"], 1, 100)
        prp_m = u.int_in(d["prep_min"], 1, 600)
        cok_m = u.int_in(d["cook_min"], 0, 1440)
        srv_n = u.int_in(d["servings"], 1, 100)
        if any(v is None for v in (stp_n, prp_m, cok_m, srv_n)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        all_m = prp_m + cok_m
        mps = rhe(all_m, stp_n)
        abps = rhe(prp_m * 10000, all_m)
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": all_m,
            "min_per_step": mps,
            "active_bps": abps,
            "servings": srv_n,
        }

    def fn_check_phone_quote(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot_c = u.int_in(d["quote_c"], 100, 100000000)
        dep_b = u.int_in(d["dep_bps"], 0, 10000)
        due_d = u.int_in(d["net_days"], 1, 180)
        if any(v is None for v in (tot_c, dep_b, due_d)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        up = rhe(tot_c * dep_b, 10000)
        rem = tot_c - up
        return {
            "task_id": tid,
            "status": "valid",
            "deposit_cents": up,
            "balance_cents": rem,
            "net_days": due_d,
            "has_deposit": up >= 1,
        }

    def fn_check_wetlab_dict(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        smp_n = u.int_in(d["samples"], 1, 384)
        ul_v = u.int_in(d["vol_ul"], 1, 5000)
        ovr_b = u.int_in(d["over_bps"], 0, 3000)
        if any(v is None for v in (smp_n, ul_v, ovr_b)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        base = smp_n * ul_v
        tot = rhe(base * (10000 + ovr_b), 10000)
        q, r = divmod(smp_n, 96)
        pl = q + (1 if r else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "net_ul": base,
            "mastermix_ul": tot,
            "plates_96": pl,
        }

    CHECK_FNS = {
        "ops-omni-spoken-depo-proper-noun": fn_check_depo_noun,
        "ops-omni-spoken-podcast-ad-read": fn_check_host_adread,
        "ops-omni-spoken-recipe-dictate": fn_check_recipe_dict,
        "ops-omni-spoken-vendor-quote": fn_check_phone_quote,
        "ops-omni-spoken-wetlab-protocol": fn_check_wetlab_dict,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "call_wrap": "ops-omni-support-call-wrapup",
        "vm_router": "ops-omni-voicemail-callback-router",
        "vm_triage": "voicemail-triage-json",
        "bet_payout": "onet-7200-record-collect-pay-off-bets",
        "sys_approve": "onet-972-review-approve-charts-programs-prior",
    }

    def fn_check_call_wrap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cal_n = u.int_in(d["calls"], 1, 50000)
        cod_n = u.int_in(d["coded"], 0, 50000)
        fup_n = u.int_in(d["fup_due"], 0, 50000)
        if any(v is None for v in (cal_n, cod_n, fup_n)) or cod_n > cal_n or fup_n > cal_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        left = cal_n - cod_n
        cbps = rhe(cod_n * 10000, cal_n)
        fbps = rhe(fup_n * 10000, cal_n)
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded_calls": left,
            "coded_bps": cbps,
            "followup_bps": fbps,
            "queue_clean": left == 0,
        }

    def fn_check_vm_router(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        msg_n = u.int_in(d["msgs"], 1, 10000)
        num_n = u.int_in(d["e164_ok"], 0, 10000)
        rtd_n = u.int_in(d["routed"], 0, 10000)
        if any(v is None for v in (msg_n, num_n, rtd_n)) or num_n > msg_n or rtd_n > msg_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        bn = msg_n - num_n
        ur = msg_n - rtd_n
        rbps = rhe(rtd_n * 10000, msg_n)
        ok_r = (bn == 0) and (ur == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_callbacks": bn,
            "unrouted": ur,
            "routed_bps": rbps,
            "batch_routed": ok_r,
        }

    def fn_check_vm_triage(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        msg_n = u.int_in(d["msgs"], 1, 10000)
        urg_n = u.int_in(d["urgent"], 0, 10000)
        sla_m = u.int_in(d["sla_min"], 5, 1440)
        if any(v is None for v in (msg_n, urg_n, sla_m)) or urg_n > msg_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        std = msg_n - urg_n
        ubps = rhe(urg_n * 10000, msg_n)
        em = rhe(sla_m, 4)
        return {
            "task_id": tid,
            "status": "valid",
            "normal_msgs": std,
            "urgent_bps": ubps,
            "urgent_sla_min": em,
            "has_urgent": urg_n >= 1,
        }

    def fn_check_bet_payout(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        hnd_c = u.int_in(d["handle_c"], 100, 1000000000)
        pay_c = u.int_in(d["paid_c"], 0, 1000000000)
        tkt_n = u.int_in(d["tickets"], 1, 500000)
        if any(v is None for v in (hnd_c, pay_c, tkt_n)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        net = hnd_c - pay_c
        hbps = rhe(net * 10000, hnd_c)
        avg = rhe(hnd_c, tkt_n)
        return {
            "task_id": tid,
            "status": "valid",
            "net_hold_cents": net,
            "hold_bps": hbps,
            "avg_ticket_cents": avg,
            "house_positive": net >= 0,
        }

    def fn_check_sys_approve(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mod_n = u.int_in(d["modules"], 1, 5000)
        app_n = u.int_in(d["approved"], 0, 5000)
        blk_n = u.int_in(d["blockers"], 0, 5000)
        if any(v is None for v in (mod_n, app_n, blk_n)) or app_n > mod_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        rem = mod_n - app_n
        abps = rhe(app_n * 10000, mod_n)
        ok_go = (rem == 0) and (blk_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_modules": rem,
            "approved_bps": abps,
            "go_live_ok": ok_go,
        }

    CHECK_FNS = {
        "ops-omni-support-call-wrapup": fn_check_call_wrap,
        "ops-omni-voicemail-callback-router": fn_check_vm_router,
        "voicemail-triage-json": fn_check_vm_triage,
        "onet-7200-record-collect-pay-off-bets": fn_check_bet_payout,
        "onet-972-review-approve-charts-programs-prior": fn_check_sys_approve,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "tech_eval": "onet-973-evaluate-organization-technology-use-needs",
        "dp_feasib": "onet-979-evaluate-data-processing-proposals-assess",
        "ops_prog": "onet-980-prepare-review-operational-reports-project",
        "hr_stats": "onet-993-maintain-records-compile-statistical-reports",
        "stat_trend": "onet-994-analyze-statistical-data-reports-identify",
    }

    def fn_check_tech_eval(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        set_n = u.int_in(d["seats"], 1, 100000)
        act_n = u.int_in(d["active"], 0, 100000)
        px_u = u.int_in(d["seat_usd"], 1, 10000)
        if any(v is None for v in (set_n, act_n, px_u)) or act_n > set_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        unused = set_n - act_n
        ubps = rhe(act_n * 10000, set_n)
        save_u = unused * px_u
        return {
            "task_id": tid,
            "status": "valid",
            "idle_seats": unused,
            "util_bps": ubps,
            "waste_usd": save_u,
            "rightsize": ubps < 7500,
        }

    def fn_check_dp_feasib(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cst_u = u.int_in(d["cost_usd"], 100, 100000000)
        sav_u = u.int_in(d["ann_save"], 1, 100000000)
        lim_m = u.int_in(d["cap_mo"], 1, 120)
        if any(v is None for v in (cst_u, sav_u, lim_m)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        pb = rhe(cst_u * 12, sav_u)
        n3 = (3 * sav_u) - cst_u
        ok_f = pb <= lim_m
        return {
            "task_id": tid,
            "status": "valid",
            "payback_months": pb,
            "net_3yr_usd": n3,
            "proposal_feasible": ok_f,
        }

    def fn_check_ops_prog(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pln_h = u.int_in(d["planned_h"], 1, 500000)
        ern_h = u.int_in(d["earned_h"], 0, 500000)
        act_h = u.int_in(d["actual_h"], 1, 500000)
        if any(v is None for v in (pln_h, ern_h, act_h)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        spi = rhe(ern_h * 10000, pln_h)
        cpi = rhe(ern_h * 10000, act_h)
        ok_p = (spi >= 9500) and (cpi >= 9500)
        return {
            "task_id": tid,
            "status": "valid",
            "spi_bps": spi,
            "cpi_bps": cpi,
            "on_track": ok_p,
        }

    def fn_check_hr_stats(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        beg_n = u.int_in(d["start_hc"], 1, 500000)
        hir_n = u.int_in(d["hires"], 0, 100000)
        ext_n = u.int_in(d["exits"], 0, 500000)
        if any(v is None for v in (beg_n, hir_n, ext_n)) or ext_n > (beg_n + hir_n):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        fin = (beg_n + hir_n) - ext_n
        net = hir_n - ext_n
        mid = rhe(beg_n + fin, 2)
        tbps = rhe(ext_n * 10000, mid) if mid > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "end_headcount": fin,
            "net_change": net,
            "turnover_bps": tbps,
        }

    def fn_check_stat_trend(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        old_v = u.int_in(d["base_val"], 1, 100000000)
        new_v = u.int_in(d["curr_val"], 0, 100000000)
        thr_b = u.int_in(d["alert_bps"], 50, 5000)
        if any(v is None for v in (old_v, new_v, thr_b)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        diff = new_v - old_v
        cbps = rhe(diff * 10000, old_v)
        mag = -cbps if cbps < 0 else cbps
        is_an = mag >= thr_b
        return {
            "task_id": tid,
            "status": "valid",
            "delta_val": diff,
            "change_bps": cbps,
            "anomaly_flag": is_an,
        }

    CHECK_FNS = {
        "onet-973-evaluate-organization-technology-use-needs": fn_check_tech_eval,
        "onet-979-evaluate-data-processing-proposals-assess": fn_check_dp_feasib,
        "onet-980-prepare-review-operational-reports-project": fn_check_ops_prog,
        "onet-993-maintain-records-compile-statistical-reports": fn_check_hr_stats,
        "onet-994-analyze-statistical-data-reports-identify": fn_check_stat_trend,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Record, collect, or pay off bets, issuing receipts as necessary": "onet-7200-record-collect-pay-off-bets",
  "Review and approve all systems charts and programs prior to their implementation": "onet-972-review-approve-charts-programs-prior",
  "Evaluate the organization's technology use and needs and recommend improvements": "onet-973-evaluate-organization-technology-use-needs",
  "Evaluate data processing proposals to assess project feasibility and requirements": "onet-979-evaluate-data-processing-proposals-assess",
  "Prepare and review operational reports or project progress reports": "onet-980-prepare-review-operational-reports-project",
  "Maintain records and compile statistical reports concerning personnel-related data such as hires, transfers": "onet-993-maintain-records-compile-statistical-reports",
  "Analyze statistical data and reports": "onet-994-analyze-statistical-data-reports-identify",
  "Podcast raw ASR with retake cues ('scratch that') to EDL cut timestamps": "ops-omni-podcast-edit-cut-cues",
  "Sales discovery call transcript to quote-grounded qualification JSON": "ops-omni-sales-discovery-meddpicc",
  "Spoken 3D-print tuning memo to temp, layer mm & retraction log JSON": "ops-omni-spoken-3dprint-settings",
  "Spoken chapter reflection transcript to Markdown note with page/quote ref": "ops-omni-spoken-book-club-notes",
  "Screen-cast bug narration transcript to Steps/Expected/Actual Markdown": "ops-omni-spoken-bug-narration",
  "Panel/legal ASR transcript vs participant glossary to proper-noun fix": "ops-omni-spoken-depo-proper-noun",
  "Recorded host-read ad ASR vs sponsor copy sheet to required-CTA audit": "ops-omni-spoken-podcast-ad-read",
  "Spoken family recipe dictation to timed step sequence & metric JSON": "ops-omni-spoken-recipe-dictate",
  "Vendor phone call recap transcript to quote cents, deposit & due JSON": "ops-omni-spoken-vendor-quote",
  "Hands-free lab bench dictation to sample ID, uL volume & timer JSON": "ops-omni-spoken-wetlab-protocol",
  "Support call ASR transcript + taxonomy to wrap-up code & follow-up JSON": "ops-omni-support-call-wrapup",
  "Shared office voicemail ASR batch to department queue & E.164 callback": "ops-omni-voicemail-callback-router",
  "Voicemail WAV to caller, callback number & urgency JSON (LFM3-Omni-2B)": "voicemail-triage-json"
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
