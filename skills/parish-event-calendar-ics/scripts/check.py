#!/usr/bin/env python3
"""Clean-room independent verifier for parish-event-calendar-ics."""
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
  "onet-9791-compile-reports-charts-graphs-describe": "onet-9791-compile-reports-charts-graphs-describe",
  "onet-9796-select-statistical-tests-analyzing-data": "onet-9796-select-statistical-tests-analyzing-data",
  "onet-9797-organize-paperwork-survey-forms-reports": "onet-9797-organize-paperwork-survey-forms-reports",
  "onet-9798-code-data-prior-computer-entry": "onet-9798-code-data-prior-computer-entry",
  "ops-board-packet-agenda-timing": "ops-board-packet-agenda-timing",
  "ops-home-moving-utility-cutoff": "ops-home-moving-utility-cutoff",
  "ops-latex-bib-unused-prune": "ops-latex-bib-unused-prune",
  "ops-latex-crossref-label-audit": "ops-latex-crossref-label-audit",
  "ops-latex-table-siunitx-align": "ops-latex-table-siunitx-align",
  "ops-markdown-table-col-align": "ops-markdown-table-col-align",
  "ops-spreadsheet-vba-macro-scan": "ops-spreadsheet-vba-macro-scan",
  "ops-xlsx-data-validation-enum": "ops-xlsx-data-validation-enum",
  "ops-xlsx-formula-ref-audit": "ops-xlsx-formula-ref-audit",
  "ops-xlsx-named-range-map": "ops-xlsx-named-range-map",
  "ops-xlsx-sumif-criteria-lint": "ops-xlsx-sumif-criteria-lint",
  "parish-event-calendar-ics": "parish-event-calendar-ics",
  "pdf-bookmarks-toc-spec": "pdf-bookmarks-toc-spec",
  "pdf-form-field-mapping": "pdf-form-field-mapping",
  "volunteer-roster-clearance": "volunteer-roster-clearance",
  "word-doc-acronym-check": "word-doc-acronym-check"
}
REQ_FIELDS = {
  "onet-9791-compile-reports-charts-graphs-describe": [
    "charts_n",
    "tables_n",
    "notes_n"
  ],
  "onet-9796-select-statistical-tests-analyzing-data": [
    "sample_n",
    "groups_k",
    "alpha_bps"
  ],
  "onet-9797-organize-paperwork-survey-forms-reports": [
    "forms_n",
    "filed_n",
    "boxes_n"
  ],
  "onet-9798-code-data-prior-computer-entry": [
    "items_n",
    "coded_n",
    "ambig_n"
  ],
  "ops-board-packet-agenda-timing": [
    "start_min",
    "dur_min",
    "cap_min"
  ],
  "ops-home-moving-utility-cutoff": [
    "utils_raw"
  ],
  "ops-latex-bib-unused-prune": [
    "tex_raw",
    "bib_raw"
  ],
  "ops-latex-crossref-label-audit": [
    "tex_raw"
  ],
  "ops-latex-table-siunitx-align": [
    "tab_raw"
  ],
  "ops-markdown-table-col-align": [
    "tbl_raw"
  ],
  "ops-spreadsheet-vba-macro-scan": [
    "vba_raw"
  ],
  "ops-xlsx-data-validation-enum": [
    "cells_n",
    "in_enum",
    "blanks_n"
  ],
  "ops-xlsx-formula-ref-audit": [
    "formulas",
    "ref_faults",
    "volatile_n"
  ],
  "ops-xlsx-named-range-map": [
    "names_raw",
    "sheets_raw"
  ],
  "ops-xlsx-sumif-criteria-lint": [
    "funcs_n",
    "shape_bad",
    "type_bad"
  ],
  "parish-event-calendar-ics": [
    "bulletin_raw"
  ],
  "pdf-bookmarks-toc-spec": [
    "heads_n",
    "max_pg",
    "oob_pg"
  ],
  "pdf-form-field-mapping": [
    "acro_n",
    "mapped_n",
    "unmapped_u"
  ],
  "volunteer-roster-clearance": [
    "vols_n",
    "cleared_n",
    "expired_n"
  ],
  "word-doc-acronym-check": [
    "acros_n",
    "expanded_n",
    "dup_defs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-9791-compile-reports-charts-graphs-describe": [
    "charts_n",
    "notes_n",
    "tables_n"
  ],
  "onet-9796-select-statistical-tests-analyzing-data": [
    "alpha_bps",
    "groups_k",
    "sample_n"
  ],
  "onet-9797-organize-paperwork-survey-forms-reports": [
    "boxes_n",
    "filed_n",
    "forms_n"
  ],
  "onet-9798-code-data-prior-computer-entry": [
    "ambig_n",
    "coded_n",
    "items_n"
  ],
  "ops-board-packet-agenda-timing": [
    "cap_min",
    "dur_min",
    "start_min"
  ],
  "ops-home-moving-utility-cutoff": [
    "utils_raw"
  ],
  "ops-latex-bib-unused-prune": [
    "bib_raw",
    "tex_raw"
  ],
  "ops-latex-crossref-label-audit": [
    "tex_raw"
  ],
  "ops-latex-table-siunitx-align": [
    "tab_raw"
  ],
  "ops-markdown-table-col-align": [
    "tbl_raw"
  ],
  "ops-spreadsheet-vba-macro-scan": [
    "vba_raw"
  ],
  "ops-xlsx-data-validation-enum": [
    "blanks_n",
    "cells_n",
    "in_enum"
  ],
  "ops-xlsx-formula-ref-audit": [
    "formulas",
    "ref_faults",
    "volatile_n"
  ],
  "ops-xlsx-named-range-map": [
    "names_raw",
    "sheets_raw"
  ],
  "ops-xlsx-sumif-criteria-lint": [
    "funcs_n",
    "shape_bad",
    "type_bad"
  ],
  "parish-event-calendar-ics": [
    "bulletin_raw"
  ],
  "pdf-bookmarks-toc-spec": [
    "heads_n",
    "max_pg",
    "oob_pg"
  ],
  "pdf-form-field-mapping": [
    "acro_n",
    "mapped_n",
    "unmapped_u"
  ],
  "volunteer-roster-clearance": [
    "cleared_n",
    "expired_n",
    "vols_n"
  ],
  "word-doc-acronym-check": [
    "acros_n",
    "dup_defs",
    "expanded_n"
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
        "cal_ev": "parish-event-calendar-ics",
        "vol_cl": "volunteer-roster-clearance",
        "cmp_rp": "onet-9791-compile-reports-charts-graphs-describe",
        "stt_sl": "onet-9796-select-statistical-tests-analyzing-data",
        "srv_fm": "onet-9797-organize-paperwork-survey-forms-reports",
    }

    def fn_check_ce(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["bulletin_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")

        def _mins(v):
            if len(v) != 4 or not u.digits(v):
                return None
            h, m = int(v[0:2]), int(v[2:4])
            if h > 23 or m > 59:
                return None
            return 60 * h + m

        seen = set()
        ne = 0
        mins = 0
        fdt = ""
        issues = set()
        for blk in txt.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in s.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if set(mp) != {"date", "start", "end", "uid", "sum"} or u.parse_date(mp["date"]) is None:
                return u.inv(tid, "bad_input")
            a = _mins(mp["start"])
            b = _mins(mp["end"])
            if a is None or b is None:
                return u.inv(tid, "bad_input")
            ne += 1
            if mp["uid"] in seen:
                issues.add("duplicate_uid")
            seen.add(mp["uid"])
            if b <= a:
                issues.add("reversed_event_time")
            else:
                mins += b - a
            if not fdt:
                fdt = mp["date"].replace("-", "") + "T" + mp["start"] + "00"
        if ne == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "vevent_count": ne,
            "total_minutes": mins,
            "first_dtstart": fdt,
            "ics_header": "BEGIN:VCALENDAR",
            "findings": out_f,
            "feed_ok": not out_f,
        }

    def fn_check_vc(tid, d, u):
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
        v = u.int_in(d["vols_n"], 1, 5000)
        c = u.int_in(d["cleared_n"], 0, 5000)
        e = u.int_in(d["expired_n"], 0, 5000)
        if any(x is None for x in (v, c, e)) or c > v or e > v:
            return u.inv(tid, "bad_input")
        rem = v - c
        bps = rhe(c * 10000, v)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": rem,
            "clear_bps": bps,
            "roster_ok": not (rem > 0 or e > 0),
        }

    def fn_check_cr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["charts_n"], 0, 500)
        t = u.int_in(d["tables_n"], 0, 500)
        n = u.int_in(d["notes_n"], 0, 1000)
        if any(x is None for x in (c, t, n)):
            return u.inv(tid, "bad_input")
        vis = c + t
        return {
            "task_id": tid,
            "status": "valid",
            "visuals_n": vis,
            "pack_size": vis + n,
            "well_noted": not (n < vis),
        }

    def fn_check_ss(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["sample_n"], 2, 100000)
        k = u.int_in(d["groups_k"], 1, 100)
        a = u.int_in(d["alpha_bps"], 10, 2000)
        if any(x is None for x in (n, k, a)) or k >= n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "df_val": n - k,
            "large_n": not (n < 30),
            "strict_alpha": not (a > 500),
        }

    def fn_check_sf(tid, d, u):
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
        f = u.int_in(d["forms_n"], 1, 50000)
        l = u.int_in(d["filed_n"], 0, 50000)
        b = u.int_in(d["boxes_n"], 1, 1000)
        if any(x is None for x in (f, l, b)) or l > f:
            return u.inv(tid, "bad_input")
        rem = f - l
        avg = rhe(l, b)
        return {
            "task_id": tid,
            "status": "valid",
            "unfiled_n": rem,
            "per_box": avg,
            "all_filed": not (rem > 0),
        }

    CHECK_FNS = {
        "parish-event-calendar-ics": fn_check_ce,
        "volunteer-roster-clearance": fn_check_vc,
        "onet-9791-compile-reports-charts-graphs-describe": fn_check_cr,
        "onet-9796-select-statistical-tests-analyzing-data": fn_check_ss,
        "onet-9797-organize-paperwork-survey-forms-reports": fn_check_sf,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "cod_dt": "onet-9798-code-data-prior-computer-entry",
        "brd_tm": "ops-board-packet-agenda-timing",
        "bib_pr": "ops-latex-bib-unused-prune",
        "tex_rf": "ops-latex-crossref-label-audit",
        "siu_al": "ops-latex-table-siunitx-align",
    }

    def fn_check_cd(tid, d, u):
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
        n = u.int_in(d["items_n"], 1, 50000)
        c = u.int_in(d["coded_n"], 0, 50000)
        a = u.int_in(d["ambig_n"], 0, 50000)
        if any(x is None for x in (n, c, a)) or c > n or a > n:
            return u.inv(tid, "bad_input")
        gap = n - c
        bps = rhe(c * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded_n": gap,
            "coded_bps": bps,
            "entry_ready": not (gap > 0 or a > 0),
        }

    def fn_check_bt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["start_min"], 0, 1439)
        m = u.int_in(d["dur_min"], 5, 720)
        c = u.int_in(d["cap_min"], 10, 720)
        if any(x is None for x in (s, m, c)):
            return u.inv(tid, "bad_input")
        over = max(0, m - c)
        return {
            "task_id": tid,
            "status": "valid",
            "end_min": s + m,
            "over_min": over,
            "on_time": not (m > c),
        }

    def fn_check_bp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ttxt = u.str_id(d["tex_raw"], 220)
        btxt = u.str_id(d["bib_raw"], 220)
        if ttxt is None or btxt is None:
            return u.inv(tid, "bad_input")
        cset = set()
        for tag in ("\\cite{", "\\citep{", "\\citet{", "\\autocite{"):
            i = 0
            while True:
                j = ttxt.find(tag, i)
                if j == -1:
                    break
                e = ttxt.find("}", j + len(tag))
                if e == -1:
                    return u.inv(tid, "bad_input")
                for x in ttxt[j + len(tag):e].split(","):
                    if x.strip():
                        cset.add(x.strip())
                i = e + 1
        bset = set()
        for seg in btxt.split("|"):
            s = seg.strip()
            op = s.find("{")
            cl = s.find("}", op + 1) if op > 1 else -1
            if not s.startswith("@") or op <= 1 or cl <= op + 1:
                return u.inv(tid, "bad_input")
            key = s[op + 1:cl].split(",")[0].strip()
            if not key:
                return u.inv(tid, "bad_input")
            bset.add(key)
        if not bset:
            return u.inv(tid, "bad_input")
        kp = sorted(k for k in bset if k in cset)
        pr = [k for k in bset if k not in cset]
        op_c = sorted(k for k in cset if k not in bset)
        return {
            "task_id": tid,
            "status": "valid",
            "bib_count": len(bset),
            "cited_count": len(kp),
            "pruned_count": len(pr),
            "orphan_cites": op_c,
            "kept_keys": kp,
            "bib_clean": (len(pr) == 0) and (len(op_c) == 0),
        }

    def fn_check_tr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["tex_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        all_l = []
        i = 0
        while True:
            j = txt.find("\\label{", i)
            if j == -1:
                break
            e = txt.find("}", j + 7)
            if e == -1 or not txt[j + 7:e].strip():
                return u.inv(tid, "bad_input")
            all_l.append(txt[j + 7:e].strip())
            i = e + 1
        rset = set()
        for tag in ("\\ref{", "\\eqref{", "\\pageref{"):
            i = 0
            while True:
                j = txt.find(tag, i)
                if j == -1:
                    break
                e = txt.find("}", j + len(tag))
                if e == -1 or not txt[j + len(tag):e].strip():
                    return u.inv(tid, "bad_input")
                rset.add(txt[j + len(tag):e].strip())
                i = e + 1
        if not all_l and not rset:
            return u.inv(tid, "bad_input")
        lset = set(all_l)
        dset = sorted(x for x in lset if all_l.count(x) > 1)
        ud = sorted(r for r in rset if r not in lset)
        op = sorted(l for l in lset if l not in rset)
        return {
            "task_id": tid,
            "status": "valid",
            "label_count": len(all_l),
            "ref_count": len(rset),
            "undefined_refs": ud,
            "orphan_labels": op,
            "duplicate_labels": dset,
            "tex_clean": (len(ud) + len(op) + len(dset)) == 0,
        }

    def fn_check_sa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["tab_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")

        def _np(s):
            v = s.strip()
            if not v:
                return None
            if v[0] in ("+", "-"):
                v = v[1:]
            if not v:
                return None
            dot = v.find(".")
            if dot >= 0:
                p1, p2 = v[:dot], v[dot + 1:]
                return (len(p1), len(p2)) if u.digits(p1) and u.digits(p2) else None
            return (len(v), 0) if u.digits(v) else None

        grid = []
        for chunk in txt.split("|"):
            s = chunk.strip()
            if s.endswith("\\\\"):
                s = s[:-2].strip()
            if not s:
                return u.inv(tid, "bad_input")
            grid.append([c.strip() for c in s.split("&")])
        if not grid:
            return u.inv(tid, "bad_input")
        w = len(grid[0])
        if any(len(r) != w for r in grid):
            return u.inv(tid, "bad_input")
        out_s = []
        nc = 0
        mdec = 0
        for j in range(w):
            vals = [_np(r[j]) for r in grid]
            if all(x is not None for x in vals):
                nc += 1
                hi_i = max(x[0] for x in vals)
                hi_f = max(x[1] for x in vals)
                mdec = max(mdec, hi_f)
                if hi_f > 0:
                    out_s.append("S[table-format=" + str(hi_i) + "." + str(hi_f) + "]")
                else:
                    out_s.append("S[table-format=" + str(hi_i) + "]")
            else:
                out_s.append("l")
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": len(grid),
            "col_count": w,
            "num_cols": nc,
            "max_dec": mdec,
            "col_spec": " ".join(out_s),
            "align_ok": nc >= 1,
        }

    CHECK_FNS = {
        "onet-9798-code-data-prior-computer-entry": fn_check_cd,
        "ops-board-packet-agenda-timing": fn_check_bt,
        "ops-latex-bib-unused-prune": fn_check_bp,
        "ops-latex-crossref-label-audit": fn_check_tr,
        "ops-latex-table-siunitx-align": fn_check_sa,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "md_tbl": "ops-markdown-table-col-align",
        "vba_sc": "ops-spreadsheet-vba-macro-scan",
        "xls_en": "ops-xlsx-data-validation-enum",
        "xls_rf": "ops-xlsx-formula-ref-audit",
        "xls_nm": "ops-xlsx-named-range-map",
    }

    def fn_check_mt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["tbl_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in txt.split(";") if x.strip()]
        if len(segs) < 3:
            return u.inv(tid, "bad_input")
        parsed = []
        for s in segs:
            if "|" not in s:
                return u.inv(tid, "bad_input")
            c = [p.strip() for p in s.strip("|").split("|")]
            if not c:
                return u.inv(tid, "bad_input")
            parsed.append(c)
        nc = len(parsed[0])
        if len(parsed[1]) != nc:
            return u.inv(tid, "bad_input")
        for cell in parsed[1]:
            if "-" not in cell or any(ch not in "-:" for ch in cell):
                return u.inv(tid, "bad_input")
        rag = 0
        w = [max(3, len(x)) for x in parsed[0]]
        for row in parsed[2:]:
            if len(row) != nc:
                rag += 1
            for j in range(min(nc, len(row))):
                w[j] = max(w[j], len(row[j]))
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": len(parsed) - 2,
            "col_count": nc,
            "ragged_count": rag,
            "col_widths": w,
            "aligned_ok": rag == 0,
        }

    def fn_check_vs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["vba_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        np = 0
        issues = set()
        for r in rows:
            lo = r.lower()
            if any(lo.startswith(p) for p in ("sub ", "function ", "private sub ", "public sub ")):
                np += 1
            if any(k in lo for k in ("shell(", "wscript.shell", "powershell")):
                issues.add("shell_exec")
            if any(k in lo for k in ("c:\\", "d:\\", "\\\\srv\\")):
                issues.add("hardcoded_path")
            if any(k in lo for k in ("auto_open", "workbook_open", "document_open")):
                issues.add("auto_open_hook")
            if lo.startswith("kill ") or " kill " in lo:
                issues.add("file_delete_kill")
        if np == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "proc_count": np,
            "line_count": len(rows),
            "findings": out_f,
            "macro_safe": not out_f,
        }

    def fn_check_xe(tid, d, u):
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
        c = u.int_in(d["cells_n"], 1, 100000)
        i = u.int_in(d["in_enum"], 0, 100000)
        b = u.int_in(d["blanks_n"], 0, 100000)
        if any(x is None for x in (c, i, b)) or i > c or b > c:
            return u.inv(tid, "bad_input")
        bad = c - i
        bps = rhe(i * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "out_enum": bad,
            "valid_bps": bps,
            "enum_clean": not (bad > 0 or b > 0),
        }

    def fn_check_xr(tid, d, u):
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
        f = u.int_in(d["formulas"], 1, 100000)
        r = u.int_in(d["ref_faults"], 0, 100000)
        v = u.int_in(d["volatile_n"], 0, 100000)
        if any(x is None for x in (f, r, v)) or r > f or v > f:
            return u.inv(tid, "bad_input")
        bps = rhe(v * 10000, f)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_f": f - r,
            "vol_bps": bps,
            "sheet_clean": not (r > 0 or v > 0),
        }

    def fn_check_xn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ntxt = u.str_id(d["names_raw"], 220)
        stxt = u.str_id(d["sheets_raw"], 220)
        if ntxt is None or stxt is None:
            return u.inv(tid, "bad_input")
        smap = {}
        for seg in stxt.split("|"):
            eq = seg.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            sn, dm = seg[:eq].strip(), seg[eq + 1:].strip()
            xp = dm.find("x")
            if not sn or xp <= 0:
                return u.inv(tid, "bad_input")
            a, b = dm[:xp], dm[xp + 1:]
            if not (u.digits(a) and u.digits(b)):
                return u.inv(tid, "bad_input")
            smap[sn] = (int(a), int(b))
        if not smap:
            return u.inv(tid, "bad_input")

        def _rc(c):
            s = c.replace("$", "").strip().upper()
            k = 0
            while k < len(s) and s[k].isalpha():
                k += 1
            if k == 0 or k == len(s) or not u.digits(s[k:]):
                return None
            col = 0
            for ch in s[:k]:
                if not ("A" <= ch <= "Z"):
                    return None
                col = col * 26 + (ord(ch) - 64)
            row = int(s[k:])
            return (row, col) if row > 0 and col > 0 else None

        nn = 0
        nb = 0
        no = 0
        issues = set()
        for blk in ntxt.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in s.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if set(mp) != {"name", "ref"} or "!" not in mp["ref"]:
                return u.inv(tid, "bad_input")
            nn += 1
            bang = mp["ref"].find("!")
            sh, rg = mp["ref"][:bang], mp["ref"][bang + 1:]
            if "#REF" in mp["ref"]:
                nb += 1
                issues.add("broken_ref")
                continue
            if sh not in smap:
                nb += 1
                issues.add("missing_sheet")
                continue
            mr, mc = smap[sh]
            pts = rg.split(":")
            if len(pts) not in (1, 2):
                return u.inv(tid, "bad_input")
            hit_o = False
            for p in pts:
                pos = _rc(p)
                if pos is None:
                    return u.inv(tid, "bad_input")
                if pos[0] > mr or pos[1] > mc:
                    hit_o = True
            if hit_o:
                no += 1
                issues.add("out_of_bounds")
        if nn == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "name_count": nn,
            "broken_count": nb,
            "oob_count": no,
            "findings": out_f,
            "names_ok": not out_f,
        }

    CHECK_FNS = {
        "ops-markdown-table-col-align": fn_check_mt,
        "ops-spreadsheet-vba-macro-scan": fn_check_vs,
        "ops-xlsx-data-validation-enum": fn_check_xe,
        "ops-xlsx-formula-ref-audit": fn_check_xr,
        "ops-xlsx-named-range-map": fn_check_xn,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "sum_if": "ops-xlsx-sumif-criteria-lint",
        "pdf_bm": "pdf-bookmarks-toc-spec",
        "pdf_fm": "pdf-form-field-mapping",
        "doc_ac": "word-doc-acronym-check",
        "mov_ut": "ops-home-moving-utility-cutoff",
    }

    def fn_check_si(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["funcs_n"], 1, 50000)
        s = u.int_in(d["shape_bad"], 0, 50000)
        t = u.int_in(d["type_bad"], 0, 50000)
        if any(x is None for x in (f, s, t)) or (s + t) > f:
            return u.inv(tid, "bad_input")
        bad = s + t
        return {
            "task_id": tid,
            "status": "valid",
            "ok_funcs": f - bad,
            "lint_ok": not (bad > 0),
        }

    def fn_check_pb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["heads_n"], 1, 5000)
        m = u.int_in(d["max_pg"], 1, 50000)
        o = u.int_in(d["oob_pg"], 0, 5000)
        if any(x is None for x in (h, m, o)) or o > h:
            return u.inv(tid, "bad_input")
        ok = False
        if o == 0 and h > 1:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bm": h - o,
            "toc_ok": ok,
        }

    def fn_check_pf(tid, d, u):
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
        a = u.int_in(d["acro_n"], 1, 5000)
        m = u.int_in(d["mapped_n"], 0, 5000)
        k = u.int_in(d["unmapped_u"], 0, 5000)
        if any(x is None for x in (a, m, k)) or m > a:
            return u.inv(tid, "bad_input")
        rem = a - m
        bps = rhe(m * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "blank_acro": rem,
            "map_bps": bps,
            "fill_ready": not (rem > 0 or k > 0),
        }

    def fn_check_da(tid, d, u):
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
        a = u.int_in(d["acros_n"], 1, 5000)
        e = u.int_in(d["expanded_n"], 0, 5000)
        p = u.int_in(d["dup_defs"], 0, 5000)
        if any(x is None for x in (a, e, p)) or e > a:
            return u.inv(tid, "bad_input")
        gap = a - e
        bps = rhe(e * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "unexp_n": gap,
            "exp_bps": bps,
            "acros_ok": not (gap > 0 or p > 0),
        }

    def fn_check_mu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["utils_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        nu = 0
        glist = []
        lo = None
        sm = 0
        for blk in txt.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in s.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if set(mp) != {"util", "old_off", "new_on"}:
                return u.inv(tid, "bad_input")
            t1 = u.parse_date(mp["old_off"])
            t2 = u.parse_date(mp["new_on"])
            if t1 is None or t2 is None:
                return u.inv(tid, "bad_input")
            df = (t1 - t2).days
            nu += 1
            sm += df
            lo = df if lo is None else min(lo, df)
            if df < 0:
                glist.append(mp["util"])
        if nu == 0:
            return u.inv(tid, "bad_input")
        glist.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "util_count": nu,
            "ics_events": 2 * nu,
            "min_overlap_days": lo,
            "total_overlap_days": sm,
            "gap_utils": glist,
            "zero_gap": (not glist) and (lo >= 1),
        }

    CHECK_FNS = {
        "ops-xlsx-sumif-criteria-lint": fn_check_si,
        "pdf-bookmarks-toc-spec": fn_check_pb,
        "pdf-form-field-mapping": fn_check_pf,
        "word-doc-acronym-check": fn_check_da,
        "ops-home-moving-utility-cutoff": fn_check_mu,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Compile reports, charts, or graphs that describe and interpret findings of analyses": "onet-9791-compile-reports-charts-graphs-describe",
  "Select statistical tests for analyzing data": "onet-9796-select-statistical-tests-analyzing-data",
  "Organize paperwork, such as survey forms or reports, for distribution or analysis": "onet-9797-organize-paperwork-survey-forms-reports",
  "Code data prior to computer entry, using lists of codes": "onet-9798-code-data-prior-computer-entry",
  "Board agenda items + minute budgets + start time to exact timed schedule": "ops-board-packet-agenda-timing",
  "Old & new home utility transfer dates to zero-gap overlap .ics checklist": "ops-home-moving-utility-cutoff",
  "LaTeX .aux/.tex citations + master .bib to cited-only BibTeX & orphans": "ops-latex-bib-unused-prune",
  "Multi-file LaTeX manuscript to undefined ref/cite & orphan label list": "ops-latex-crossref-label-audit",
  "Numeric LaTeX tabular text to decimal-aligned siunitx S-column spec": "ops-latex-table-siunitx-align",
  "Ragged Markdown pipe tables to padded, column-aligned GitHub tables": "ops-markdown-table-col-align",
  "Extracted Excel VBA macro text to unsafe Shell, hardcoded path & dead audit": "ops-spreadsheet-vba-macro-scan",
  "Excel data-validation dropdown rules vs sheet cells to out-of-enum audit": "ops-xlsx-data-validation-enum",
  "Workbook formula dump to #REF!/#NAME? errors & volatile-function audit": "ops-xlsx-formula-ref-audit",
  "Workbook DefinedNames XML + sheet bounds to broken & out-of-bounds audit": "ops-xlsx-named-range-map",
  "Workbook SUMIF/COUNTIFS formulas to mismatched range-shape & type lint": "ops-xlsx-sumif-criteria-lint",
  "Monthly parish/community bulletin text to verified RFC 5545 .ics feed": "parish-event-calendar-ics",
  "Heading & page-number list to valid pdftk/qpdf PDF bookmark metadata": "pdf-bookmarks-toc-spec",
  "AcroForm field-name list + user JSON to validated FDF/XFDF fill payload": "pdf-form-field-mapping",
  "Volunteer shifts + background-check dates to compliant duty roster": "volunteer-roster-clearance",
  "Report text to first-use acronym expansion & consistency audit JSON": "word-doc-acronym-check"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
