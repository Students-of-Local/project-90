#!/usr/bin/env python3
"""Deterministic renderer for parish-event-calendar-ics."""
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

    def fn_render_ce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["bulletin_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _hm(s):
            if len(s) != 4 or not u.digits(s):
                return None
            hh, mm = int(s[:2]), int(s[2:])
            return hh * 60 + mm if hh < 24 and mm < 60 else None

        uids = set()
        ecnt = 0
        tot_min = 0
        first_dt = ""
        finds = set()
        for rec in raw.split("|"):
            s = rec.strip()
            if not s:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in s.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"date", "start", "end", "uid", "sum"}:
                return u.inv(tid, "bad_input")
            if u.parse_date(kv["date"]) is None:
                return u.inv(tid, "bad_input")
            m1 = _hm(kv["start"])
            m2 = _hm(kv["end"])
            if m1 is None or m2 is None:
                return u.inv(tid, "bad_input")
            ecnt += 1
            if kv["uid"] in uids:
                finds.add("duplicate_uid")
            uids.add(kv["uid"])
            if m2 <= m1:
                finds.add("reversed_event_time")
            else:
                tot_min += m2 - m1
            if not first_dt:
                first_dt = kv["date"].replace("-", "") + "T" + kv["start"] + "00"
        if ecnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "vevent_count": ecnt,
            "total_minutes": tot_min,
            "first_dtstart": first_dt,
            "ics_header": "BEGIN:VCALENDAR",
            "findings": flist,
            "feed_ok": len(flist) == 0,
        }

    def fn_render_vc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vl = u.int_in(d["vols_n"], 1, 5000)
        cl = u.int_in(d["cleared_n"], 0, 5000)
        ex = u.int_in(d["expired_n"], 0, 5000)
        if None in (vl, cl, ex) or cl > vl or ex > vl:
            return u.inv(tid, "bad_input")
        pn = vl - cl
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": pn,
            "clear_bps": u.div_he(cl * 10000, vl),
            "roster_ok": pn == 0 and ex == 0,
        }

    def fn_render_cr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["charts_n"], 0, 500)
        tb = u.int_in(d["tables_n"], 0, 500)
        nt = u.int_in(d["notes_n"], 0, 1000)
        if None in (ch, tb, nt):
            return u.inv(tid, "bad_input")
        vs = ch + tb
        return {
            "task_id": tid,
            "status": "valid",
            "visuals_n": vs,
            "pack_size": vs + nt,
            "well_noted": nt >= vs,
        }

    def fn_render_ss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["sample_n"], 2, 100000)
        gk = u.int_in(d["groups_k"], 1, 100)
        ab = u.int_in(d["alpha_bps"], 10, 2000)
        if None in (sn, gk, ab) or gk >= sn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "df_val": sn - gk,
            "large_n": sn >= 30,
            "strict_alpha": ab <= 500,
        }

    def fn_render_sf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fm = u.int_in(d["forms_n"], 1, 50000)
        fl = u.int_in(d["filed_n"], 0, 50000)
        bx = u.int_in(d["boxes_n"], 1, 1000)
        if None in (fm, fl, bx) or fl > fm:
            return u.inv(tid, "bad_input")
        uf = fm - fl
        return {
            "task_id": tid,
            "status": "valid",
            "unfiled_n": uf,
            "per_box": u.div_he(fl, bx),
            "all_filed": uf == 0,
        }

    RENDER_FNS = {
        "parish-event-calendar-ics": fn_render_ce,
        "volunteer-roster-clearance": fn_render_vc,
        "onet-9791-compile-reports-charts-graphs-describe": fn_render_cr,
        "onet-9796-select-statistical-tests-analyzing-data": fn_render_ss,
        "onet-9797-organize-paperwork-survey-forms-reports": fn_render_sf,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "cod_dt": "onet-9798-code-data-prior-computer-entry",
        "brd_tm": "ops-board-packet-agenda-timing",
        "bib_pr": "ops-latex-bib-unused-prune",
        "tex_rf": "ops-latex-crossref-label-audit",
        "siu_al": "ops-latex-table-siunitx-align",
    }

    def fn_render_cd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items_n"], 1, 50000)
        cd = u.int_in(d["coded_n"], 0, 50000)
        am = u.int_in(d["ambig_n"], 0, 50000)
        if None in (it, cd, am) or cd > it or am > it:
            return u.inv(tid, "bad_input")
        uc = it - cd
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded_n": uc,
            "coded_bps": u.div_he(cd * 10000, it),
            "entry_ready": uc == 0 and am == 0,
        }

    def fn_render_bt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["start_min"], 0, 1439)
        dm = u.int_in(d["dur_min"], 5, 720)
        cm = u.int_in(d["cap_min"], 10, 720)
        if None in (sm, dm, cm):
            return u.inv(tid, "bad_input")
        ov = dm - cm if dm > cm else 0
        return {
            "task_id": tid,
            "status": "valid",
            "end_min": sm + dm,
            "over_min": ov,
            "on_time": ov == 0,
        }

    def fn_render_bp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        traw = u.str_id(d["tex_raw"], 220)
        braw = u.str_id(d["bib_raw"], 220)
        if traw is None or braw is None:
            return u.inv(tid, "bad_input")
        cited = set()
        for cmd in ("\\cite{", "\\citep{", "\\citet{", "\\autocite{"):
            pos = 0
            while True:
                idx = traw.find(cmd, pos)
                if idx < 0:
                    break
                rb = traw.find("}", idx + len(cmd))
                if rb < 0:
                    return u.inv(tid, "bad_input")
                for k in traw[idx + len(cmd):rb].split(","):
                    k = k.strip()
                    if k:
                        cited.add(k)
                pos = rb + 1
        bib_keys = set()
        for ent in braw.split("|"):
            s = ent.strip()
            lb = s.find("{")
            rb = s.find("}", lb + 1) if lb > 1 else -1
            if not s.startswith("@") or lb <= 1 or rb <= lb + 1:
                return u.inv(tid, "bad_input")
            k = s[lb + 1:rb].split(",", 1)[0].strip()
            if not k:
                return u.inv(tid, "bad_input")
            bib_keys.add(k)
        if not bib_keys:
            return u.inv(tid, "bad_input")
        kept = sorted(cited & bib_keys)
        pruned = sorted(bib_keys - cited)
        orphans = sorted(cited - bib_keys)
        return {
            "task_id": tid,
            "status": "valid",
            "bib_count": len(bib_keys),
            "cited_count": len(kept),
            "pruned_count": len(pruned),
            "orphan_cites": orphans,
            "kept_keys": kept,
            "bib_clean": len(pruned) == 0 and len(orphans) == 0,
        }

    def fn_render_tr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["tex_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lbls = []
        pos = 0
        while True:
            idx = raw.find("\\label{", pos)
            if idx < 0:
                break
            rb = raw.find("}", idx + 7)
            if rb < 0:
                return u.inv(tid, "bad_input")
            lv = raw[idx + 7:rb].strip()
            if not lv:
                return u.inv(tid, "bad_input")
            lbls.append(lv)
            pos = rb + 1
        refs = set()
        for cmd in ("\\ref{", "\\eqref{", "\\pageref{"):
            pos = 0
            while True:
                idx = raw.find(cmd, pos)
                if idx < 0:
                    break
                rb = raw.find("}", idx + len(cmd))
                if rb < 0:
                    return u.inv(tid, "bad_input")
                rv = raw[idx + len(cmd):rb].strip()
                if not rv:
                    return u.inv(tid, "bad_input")
                refs.add(rv)
                pos = rb + 1
        if not lbls and not refs:
            return u.inv(tid, "bad_input")
        seen = set()
        dups = set()
        for lv in lbls:
            if lv in seen:
                dups.add(lv)
            seen.add(lv)
        undef = sorted(refs - seen)
        orph = sorted(seen - refs)
        dlist = sorted(dups)
        return {
            "task_id": tid,
            "status": "valid",
            "label_count": len(lbls),
            "ref_count": len(refs),
            "undefined_refs": undef,
            "orphan_labels": orph,
            "duplicate_labels": dlist,
            "tex_clean": not undef and not orph and not dlist,
        }

    def fn_render_sa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["tab_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _num_parts(cell):
            s = cell.strip()
            if not s:
                return None
            if s[0] in "+-":
                s = s[1:]
            if not s:
                return None
            if "." in s:
                a, b = s.split(".", 1)
                if not u.digits(a) or not u.digits(b):
                    return None
                return len(a), len(b)
            return (len(s), 0) if u.digits(s) else None

        rows = []
        for seg in raw.split("|"):
            ln = seg.strip()
            if ln.endswith("\\\\"):
                ln = ln[:-2].strip()
            if not ln:
                return u.inv(tid, "bad_input")
            cells = [c.strip() for c in ln.split("&")]
            if not cells:
                return u.inv(tid, "bad_input")
            rows.append(cells)
        if not rows:
            return u.inv(tid, "bad_input")
        ncols = len(rows[0])
        if any(len(r) != ncols for r in rows):
            return u.inv(tid, "bad_input")
        specs = []
        num_c = 0
        max_d = 0
        for ci in range(ncols):
            parsed = [_num_parts(r[ci]) for r in rows]
            if all(p is not None for p in parsed):
                num_c += 1
                mi = max(p[0] for p in parsed)
                md = max(p[1] for p in parsed)
                if md > max_d:
                    max_d = md
                specs.append(f"S[table-format={mi}.{md}]" if md > 0 else f"S[table-format={mi}]")
            else:
                specs.append("l")
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": len(rows),
            "col_count": ncols,
            "num_cols": num_c,
            "max_dec": max_d,
            "col_spec": " ".join(specs),
            "align_ok": num_c > 0,
        }

    RENDER_FNS = {
        "onet-9798-code-data-prior-computer-entry": fn_render_cd,
        "ops-board-packet-agenda-timing": fn_render_bt,
        "ops-latex-bib-unused-prune": fn_render_bp,
        "ops-latex-crossref-label-audit": fn_render_tr,
        "ops-latex-table-siunitx-align": fn_render_sa,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "md_tbl": "ops-markdown-table-col-align",
        "vba_sc": "ops-spreadsheet-vba-macro-scan",
        "xls_en": "ops-xlsx-data-validation-enum",
        "xls_rf": "ops-xlsx-formula-ref-audit",
        "xls_nm": "ops-xlsx-named-range-map",
    }

    def fn_render_mt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["tbl_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split(";") if ln.strip()]
        if len(lines) < 3:
            return u.inv(tid, "bad_input")
        rows = []
        for ln in lines:
            if "|" not in ln:
                return u.inv(tid, "bad_input")
            inner = ln.strip("|")
            cells = [c.strip() for c in inner.split("|")]
            if not cells:
                return u.inv(tid, "bad_input")
            rows.append(cells)
        hdr_n = len(rows[0])
        sep_row = rows[1]
        if len(sep_row) != hdr_n or any(not set(c).issubset({"-", ":"}) or "-" not in c for c in sep_row):
            return u.inv(tid, "bad_input")
        ragged = 0
        widths = [max(3, len(c)) for c in rows[0]]
        for r in rows[2:]:
            if len(r) != hdr_n:
                ragged += 1
            for i in range(min(hdr_n, len(r))):
                if len(r[i]) > widths[i]:
                    widths[i] = len(r[i])
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": len(rows) - 2,
            "col_count": hdr_n,
            "ragged_count": ragged,
            "col_widths": widths,
            "aligned_ok": ragged == 0,
        }

    def fn_render_vs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["vba_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        procs = 0
        finds = set()
        for ln in lines:
            lo = ln.lower()
            if lo.startswith("sub ") or lo.startswith("function ") or lo.startswith("private sub ") or lo.startswith("public sub "):
                procs += 1
            if "shell(" in lo or "wscript.shell" in lo or "powershell" in lo:
                finds.add("shell_exec")
            if "c:\\" in lo or "d:\\" in lo or "\\\\srv\\" in lo:
                finds.add("hardcoded_path")
            if "auto_open" in lo or "workbook_open" in lo or "document_open" in lo:
                finds.add("auto_open_hook")
            if lo.startswith("kill ") or " kill " in lo:
                finds.add("file_delete_kill")
        if procs == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "proc_count": procs,
            "line_count": len(lines),
            "findings": flist,
            "macro_safe": len(flist) == 0,
        }

    def fn_render_xe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["cells_n"], 1, 100000)
        ie = u.int_in(d["in_enum"], 0, 100000)
        bl = u.int_in(d["blanks_n"], 0, 100000)
        if None in (cn, ie, bl) or ie > cn or bl > cn:
            return u.inv(tid, "bad_input")
        oe = cn - ie
        return {
            "task_id": tid,
            "status": "valid",
            "out_enum": oe,
            "valid_bps": u.div_he(ie * 10000, cn),
            "enum_clean": oe == 0 and bl == 0,
        }

    def fn_render_xr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fm = u.int_in(d["formulas"], 1, 100000)
        rf = u.int_in(d["ref_faults"], 0, 100000)
        vl = u.int_in(d["volatile_n"], 0, 100000)
        if None in (fm, rf, vl) or rf > fm or vl > fm:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_f": fm - rf,
            "vol_bps": u.div_he(vl * 10000, fm),
            "sheet_clean": rf == 0 and vl == 0,
        }

    def fn_render_xn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nraw = u.str_id(d["names_raw"], 220)
        sraw = u.str_id(d["sheets_raw"], 220)
        if nraw is None or sraw is None:
            return u.inv(tid, "bad_input")
        sheets = {}
        for rec in sraw.split("|"):
            s = rec.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            sn, dims = s[:eq].strip(), s[eq + 1:].strip()
            xp = dims.find("x")
            if not sn or xp <= 0:
                return u.inv(tid, "bad_input")
            rp, cp = dims[:xp], dims[xp + 1:]
            if not u.digits(rp) or not u.digits(cp):
                return u.inv(tid, "bad_input")
            sheets[sn] = (int(rp), int(cp))
        if not sheets:
            return u.inv(tid, "bad_input")

        def _cell_rc(tok):
            t = tok.replace("$", "").strip().upper()
            i = 0
            while i < len(t) and "A" <= t[i] <= "Z":
                i += 1
            if i == 0 or i == len(t) or not u.digits(t[i:]):
                return None
            col = 0
            for ch in t[:i]:
                col = col * 26 + (ord(ch) - 64)
            row = int(t[i:])
            return (row, col) if row >= 1 and col >= 1 else None

        ncnt = 0
        brk = 0
        oob = 0
        finds = set()
        for rec in nraw.split("|"):
            s = rec.strip()
            if not s:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in s.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"name", "ref"} or "!" not in kv["ref"]:
                return u.inv(tid, "bad_input")
            ncnt += 1
            sh, rng = kv["ref"].split("!", 1)
            if "#REF!" in kv["ref"] or "#REF" in rng:
                brk += 1
                finds.add("broken_ref")
                continue
            if sh not in sheets:
                brk += 1
                finds.add("missing_sheet")
                continue
            mr, mc = sheets[sh]
            ends = rng.split(":")
            if len(ends) not in (1, 2):
                return u.inv(tid, "bad_input")
            bad_oob = False
            for tok in ends:
                rc = _cell_rc(tok)
                if rc is None:
                    return u.inv(tid, "bad_input")
                if rc[0] > mr or rc[1] > mc:
                    bad_oob = True
            if bad_oob:
                oob += 1
                finds.add("out_of_bounds")
        if ncnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "name_count": ncnt,
            "broken_count": brk,
            "oob_count": oob,
            "findings": flist,
            "names_ok": len(flist) == 0,
        }

    RENDER_FNS = {
        "ops-markdown-table-col-align": fn_render_mt,
        "ops-spreadsheet-vba-macro-scan": fn_render_vs,
        "ops-xlsx-data-validation-enum": fn_render_xe,
        "ops-xlsx-formula-ref-audit": fn_render_xr,
        "ops-xlsx-named-range-map": fn_render_xn,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "sum_if": "ops-xlsx-sumif-criteria-lint",
        "pdf_bm": "pdf-bookmarks-toc-spec",
        "pdf_fm": "pdf-form-field-mapping",
        "doc_ac": "word-doc-acronym-check",
        "mov_ut": "ops-home-moving-utility-cutoff",
    }

    def fn_render_si(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["funcs_n"], 1, 50000)
        sb = u.int_in(d["shape_bad"], 0, 50000)
        tb = u.int_in(d["type_bad"], 0, 50000)
        if None in (fn, sb, tb) or (sb + tb) > fn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "ok_funcs": fn - sb - tb,
            "lint_ok": sb == 0 and tb == 0,
        }

    def fn_render_pb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hn = u.int_in(d["heads_n"], 1, 5000)
        mp = u.int_in(d["max_pg"], 1, 50000)
        ob = u.int_in(d["oob_pg"], 0, 5000)
        if None in (hn, mp, ob) or ob > hn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bm": hn - ob,
            "toc_ok": ob == 0 and hn >= 2,
        }

    def fn_render_pf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["acro_n"], 1, 5000)
        mp = u.int_in(d["mapped_n"], 0, 5000)
        uu = u.int_in(d["unmapped_u"], 0, 5000)
        if None in (ac, mp, uu) or mp > ac:
            return u.inv(tid, "bad_input")
        bl = ac - mp
        return {
            "task_id": tid,
            "status": "valid",
            "blank_acro": bl,
            "map_bps": u.div_he(mp * 10000, ac),
            "fill_ready": bl == 0 and uu == 0,
        }

    def fn_render_da(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["acros_n"], 1, 5000)
        ex = u.int_in(d["expanded_n"], 0, 5000)
        dp = u.int_in(d["dup_defs"], 0, 5000)
        if None in (ac, ex, dp) or ex > ac:
            return u.inv(tid, "bad_input")
        un = ac - ex
        return {
            "task_id": tid,
            "status": "valid",
            "unexp_n": un,
            "exp_bps": u.div_he(ex * 10000, ac),
            "acros_ok": un == 0 and dp == 0,
        }

    def fn_render_mu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["utils_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        ucnt = 0
        gaps = []
        min_ov = None
        tot_ov = 0
        for rec in raw.split("|"):
            s = rec.strip()
            if not s:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in s.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"util", "old_off", "new_on"}:
                return u.inv(tid, "bad_input")
            d_off = u.parse_date(kv["old_off"])
            d_on = u.parse_date(kv["new_on"])
            if d_off is None or d_on is None:
                return u.inv(tid, "bad_input")
            ov = (d_off - d_on).days
            ucnt += 1
            tot_ov += ov
            if min_ov is None or ov < min_ov:
                min_ov = ov
            if ov < 0:
                gaps.append(kv["util"])
        if ucnt == 0:
            return u.inv(tid, "bad_input")
        gaps.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "util_count": ucnt,
            "ics_events": ucnt * 2,
            "min_overlap_days": min_ov,
            "total_overlap_days": tot_ov,
            "gap_utils": gaps,
            "zero_gap": len(gaps) == 0 and min_ov >= 1,
        }

    RENDER_FNS = {
        "ops-xlsx-sumif-criteria-lint": fn_render_si,
        "pdf-bookmarks-toc-spec": fn_render_pb,
        "pdf-form-field-mapping": fn_render_pf,
        "word-doc-acronym-check": fn_render_da,
        "ops-home-moving-utility-cutoff": fn_render_mu,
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
