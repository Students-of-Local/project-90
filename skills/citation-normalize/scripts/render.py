#!/usr/bin/env python3
"""Deterministic renderer for citation-normalize."""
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
  "citation-normalize": "citation-normalize",
  "flashcards-from-notes": "flashcards-from-notes",
  "gov-edu-aiken-gift-to-qti-xml": "gov-edu-aiken-gift-to-qti-xml",
  "gov-edu-anki-deck-integrity-lint": "gov-edu-anki-deck-integrity-lint",
  "gov-edu-apa-mla-intext-bijection": "gov-edu-apa-mla-intext-bijection",
  "gov-edu-autograder-manifest-lint": "gov-edu-autograder-manifest-lint",
  "gov-edu-bayh-dole-iedison-audit": "gov-edu-bayh-dole-iedison-audit",
  "gov-edu-bibtex-ris-syntax-lint": "gov-edu-bibtex-ris-syntax-lint",
  "gov-edu-bursar-student-bill-tie": "gov-edu-bursar-student-bill-tie",
  "gov-edu-canvas-qti-manifest-audit": "gov-edu-canvas-qti-manifest-audit",
  "gov-edu-core-facility-rate-calc": "gov-edu-core-facility-rate-calc",
  "gov-edu-cornell-notes-review-pack": "gov-edu-cornell-notes-review-pack",
  "gov-edu-direct-loan-grade-caps": "gov-edu-direct-loan-grade-caps",
  "gov-edu-endowment-spend-recipient": "gov-edu-endowment-spend-recipient",
  "gov-edu-enrollment-verify-status": "gov-edu-enrollment-verify-status",
  "gov-edu-gened-doublecount-check": "gov-edu-gened-doublecount-check",
  "gov-edu-hipaa-18-safeharbor-scan": "gov-edu-hipaa-18-safeharbor-scan",
  "gov-edu-pell-enrollment-intensity": "gov-edu-pell-enrollment-intensity",
  "gov-edu-sub-teacher-cert-dispatch": "gov-edu-sub-teacher-cert-dispatch",
  "gov-edu-zotero-doi-dedupe-map": "gov-edu-zotero-doi-dedupe-map"
}
REQ_FIELDS = {
  "citation-normalize": [
    "refs_n",
    "doi_ok",
    "yr_ok",
    "dup_n"
  ],
  "flashcards-from-notes": [
    "secs_n",
    "cards_n",
    "clz_n",
    "min_crd"
  ],
  "gov-edu-aiken-gift-to-qti-xml": [
    "aiken_txt",
    "pts_per_q",
    "min_pts"
  ],
  "gov-edu-anki-deck-integrity-lint": [
    "deck_tsv",
    "media_files"
  ],
  "gov-edu-apa-mla-intext-bijection": [
    "intxt_n",
    "refs_n",
    "match_n",
    "max_gap"
  ],
  "gov-edu-autograder-manifest-lint": [
    "suite_yaml",
    "cap_sec"
  ],
  "gov-edu-bayh-dole-iedison-audit": [
    "age_d",
    "rpt_d",
    "ext_d",
    "pat_ok"
  ],
  "gov-edu-bibtex-ris-syntax-lint": [
    "bib_txt"
  ],
  "gov-edu-bursar-student-bill-tie": [
    "tuit_c",
    "fees_c",
    "aid_c",
    "paid_c"
  ],
  "gov-edu-canvas-qti-manifest-audit": [
    "manifest_xml",
    "files_csv",
    "max_broken"
  ],
  "gov-edu-core-facility-rate-calc": [
    "eqp_c",
    "svc_c",
    "hrs_yr",
    "cap_hr"
  ],
  "gov-edu-cornell-notes-review-pack": [
    "words_n",
    "cues_n",
    "sum_w",
    "min_cues"
  ],
  "gov-edu-direct-loan-grade-caps": [
    "yr_cap",
    "agg_cap",
    "prior_d",
    "req_d"
  ],
  "gov-edu-endowment-spend-recipient": [
    "pool_c",
    "awd_c",
    "elig_n",
    "rec_n"
  ],
  "gov-edu-enrollment-verify-status": [
    "cred_n",
    "ft_min",
    "ht_min",
    "max_cr"
  ],
  "gov-edu-gened-doublecount-check": [
    "req_cr",
    "earn_cr",
    "dbl_cr",
    "max_dbl"
  ],
  "gov-edu-hipaa-18-safeharbor-scan": [
    "cols_n",
    "phi_n",
    "rows_n",
    "flag_r"
  ],
  "gov-edu-pell-enrollment-intensity": [
    "sched_c",
    "cred_n",
    "ft_cr",
    "min_cr"
  ],
  "gov-edu-sub-teacher-cert-dispatch": [
    "abs_n",
    "fill_n",
    "cert_n",
    "min_bps"
  ],
  "gov-edu-zotero-doi-dedupe-map": [
    "items_n",
    "doi_d",
    "ttl_d",
    "keep_n"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "citation-normalize": [
    "doi_ok",
    "dup_n",
    "refs_n",
    "yr_ok"
  ],
  "flashcards-from-notes": [
    "cards_n",
    "clz_n",
    "min_crd",
    "secs_n"
  ],
  "gov-edu-aiken-gift-to-qti-xml": [
    "aiken_txt",
    "min_pts",
    "pts_per_q"
  ],
  "gov-edu-anki-deck-integrity-lint": [
    "deck_tsv",
    "media_files"
  ],
  "gov-edu-apa-mla-intext-bijection": [
    "intxt_n",
    "match_n",
    "max_gap",
    "refs_n"
  ],
  "gov-edu-autograder-manifest-lint": [
    "cap_sec",
    "suite_yaml"
  ],
  "gov-edu-bayh-dole-iedison-audit": [
    "age_d",
    "ext_d",
    "pat_ok",
    "rpt_d"
  ],
  "gov-edu-bibtex-ris-syntax-lint": [
    "bib_txt"
  ],
  "gov-edu-bursar-student-bill-tie": [
    "aid_c",
    "fees_c",
    "paid_c",
    "tuit_c"
  ],
  "gov-edu-canvas-qti-manifest-audit": [
    "files_csv",
    "manifest_xml",
    "max_broken"
  ],
  "gov-edu-core-facility-rate-calc": [
    "cap_hr",
    "eqp_c",
    "hrs_yr",
    "svc_c"
  ],
  "gov-edu-cornell-notes-review-pack": [
    "cues_n",
    "min_cues",
    "sum_w",
    "words_n"
  ],
  "gov-edu-direct-loan-grade-caps": [
    "agg_cap",
    "prior_d",
    "req_d",
    "yr_cap"
  ],
  "gov-edu-endowment-spend-recipient": [
    "awd_c",
    "elig_n",
    "pool_c",
    "rec_n"
  ],
  "gov-edu-enrollment-verify-status": [
    "cred_n",
    "ft_min",
    "ht_min",
    "max_cr"
  ],
  "gov-edu-gened-doublecount-check": [
    "dbl_cr",
    "earn_cr",
    "max_dbl",
    "req_cr"
  ],
  "gov-edu-hipaa-18-safeharbor-scan": [
    "cols_n",
    "flag_r",
    "phi_n",
    "rows_n"
  ],
  "gov-edu-pell-enrollment-intensity": [
    "cred_n",
    "ft_cr",
    "min_cr",
    "sched_c"
  ],
  "gov-edu-sub-teacher-cert-dispatch": [
    "abs_n",
    "cert_n",
    "fill_n",
    "min_bps"
  ],
  "gov-edu-zotero-doi-dedupe-map": [
    "doi_d",
    "items_n",
    "keep_n",
    "ttl_d"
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
        "cit_nrm": "citation-normalize",
        "flc_nts": "flashcards-from-notes",
        "qti_mcq": "gov-edu-aiken-gift-to-qti-xml",
        "ank_lnt": "gov-edu-anki-deck-integrity-lint",
        "bij_cit": "gov-edu-apa-mla-intext-bijection",
    }

    def fn_render_cit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rf = u.int_in(d["refs_n"], 1, 5000)
        di = u.int_in(d["doi_ok"], 0, 5000)
        yr = u.int_in(d["yr_ok"], 0, 5000)
        dp = u.int_in(d["dup_n"], 0, 5000)
        if None in (rf, di, yr, dp) or di > rf or yr > rf or dp >= rf:
            return u.inv(tid, "bad_input")
        uniq = rf - dp
        dbps = u.div_he(di * 10000, rf)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_refs": uniq,
            "doi_bps": dbps,
            "clean_bib": dp == 0 and yr == rf,
        }

    def fn_render_flc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["secs_n"], 1, 500)
        cd = u.int_in(d["cards_n"], 1, 10000)
        cl = u.int_in(d["clz_n"], 0, 10000)
        mc = u.int_in(d["min_crd"], 1, 10000)
        if None in (sc, cd, cl, mc) or cl > cd:
            return u.inv(tid, "bad_input")
        avg = u.div_he(cd * 10, sc)
        cbps = u.div_he(cl * 10000, cd)
        return {
            "task_id": tid,
            "status": "valid",
            "cards_x10": avg,
            "cloze_bps": cbps,
            "deck_ready": cd >= mc,
        }

    def fn_render_qti(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["aiken_txt"]
        pq = u.int_in(d["pts_per_q"], 1, 100)
        mp = u.int_in(d["min_pts"], 1, 200000)
        if None in (pq, mp) or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.strip().split("|") if ln.strip()]
        if len(lines) < 4:
            return u.inv(tid, "bad_input")
        i = 0
        q_cnt = ch_tot = ok_k = 0
        while i < len(lines):
            if not lines[i].startswith("Q:") or len(lines[i]) <= 2:
                return u.inv(tid, "bad_input")
            i += 1
            opts = []
            while i < len(lines) and not lines[i].startswith("ANSWER="):
                ln = lines[i]
                if len(ln) < 4 or ln[1:3] != ". " or not ("A" <= ln[0] <= "F"):
                    return u.inv(tid, "bad_input")
                exp_ch = chr(65 + len(opts))
                if ln[0] != exp_ch:
                    return u.inv(tid, "bad_input")
                opts.append(ln[0])
                i += 1
            if i >= len(lines) or not (2 <= len(opts) <= 6):
                return u.inv(tid, "bad_input")
            ans = lines[i][7:].strip()
            if len(ans) != 1 or not ("A" <= ans <= "Z"):
                return u.inv(tid, "bad_input")
            q_cnt += 1
            if q_cnt > 10:
                return u.inv(tid, "bad_input")
            ch_tot += len(opts)
            if ans in opts:
                ok_k += 1
            i += 1
        bad_k = q_cnt - ok_k
        tot_p = ok_k * pq
        return {
            "task_id": tid,
            "status": "valid",
            "q_count": q_cnt,
            "choice_total": ch_tot,
            "valid_key_count": ok_k,
            "bad_key_count": bad_k,
            "total_pts": tot_p,
            "qti_items": ok_k,
            "pkg_ok": bad_k == 0 and tot_p >= mp,
        }

    def fn_render_ank(tid, d, u):
        def extract_media(txt):
            out = set()
            i = 0
            while True:
                p = txt.find("[sound:", i)
                if p == -1:
                    break
                q = txt.find("]", p + 7)
                if q == -1:
                    return None
                fn = txt[p + 7:q].strip()
                if not fn:
                    return None
                out.add(fn)
                i = q + 1
            i = 0
            while True:
                p = txt.find("<img src='", i)
                if p == -1:
                    break
                q = txt.find("'>", p + 10)
                if q == -1:
                    return None
                fn = txt[p + 10:q].strip()
                if not fn:
                    return None
                out.add(fn)
                i = q + 2
            return out

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["deck_tsv"]
        mf = d["media_files"]
        if type(raw) is not str or type(mf) is not str or not raw.isascii() or not mf.isascii():
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw + mf):
            return u.inv(tid, "bad_input")
        rows = raw.strip().split("|")
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        mset = set() if mf.strip() == "none" else {x.strip() for x in mf.strip().split(",") if x.strip()}
        if mf.strip() != "none" and not mset:
            return u.inv(tid, "bad_input")
        fronts = set()
        dups = empties = 0
        refs = set()
        for row in rows:
            cols = row.split("~")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            fr, bk = cols[0].strip(), cols[1].strip()
            if not fr or not bk:
                empties += 1
            else:
                key = fr.lower()
                if key in fronts:
                    dups += 1
                fronts.add(key)
            m1 = extract_media(fr)
            m2 = extract_media(bk)
            if m1 is None or m2 is None:
                return u.inv(tid, "bad_input")
            refs |= m1 | m2
        miss_m = len(refs - mset)
        orph_m = len(mset - refs)
        return {
            "task_id": tid,
            "status": "valid",
            "note_count": len(rows),
            "dup_front_count": dups,
            "empty_field_notes": empties,
            "missing_media": miss_m,
            "orphan_media": orph_m,
            "lint_ok": dups == 0 and empties == 0 and miss_m == 0 and orph_m == 0,
        }

    def fn_render_bij(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ix = u.int_in(d["intxt_n"], 1, 5000)
        rf = u.int_in(d["refs_n"], 1, 5000)
        mt = u.int_in(d["match_n"], 0, 5000)
        mg = u.int_in(d["max_gap"], 0, 5000)
        if None in (ix, rf, mt, mg) or mt > ix or mt > rf:
            return u.inv(tid, "bad_input")
        orph = (ix - mt) + (rf - mt)
        bbps = u.div_he(mt * 10000, max(ix, rf))
        return {
            "task_id": tid,
            "status": "valid",
            "unmatch_n": orph,
            "bij_bps": bbps,
            "bij_ok": orph <= mg,
        }

    RENDER_FNS = {
        "citation-normalize": fn_render_cit,
        "flashcards-from-notes": fn_render_flc,
        "gov-edu-aiken-gift-to-qti-xml": fn_render_qti,
        "gov-edu-anki-deck-integrity-lint": fn_render_ank,
        "gov-edu-apa-mla-intext-bijection": fn_render_bij,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ag_lnt": "gov-edu-autograder-manifest-lint",
        "ied_aud": "gov-edu-bayh-dole-iedison-audit",
        "bib_lnt": "gov-edu-bibtex-ris-syntax-lint",
        "brs_tie": "gov-edu-bursar-student-bill-tie",
        "cnv_aud": "gov-edu-canvas-qti-manifest-audit",
    }

    def fn_render_agl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["suite_yaml"]
        cap = u.int_in(d["cap_sec"], 1, 3600)
        if cap is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.strip().split("|") if r.strip()]
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        seen = set()
        wsum = tsum = mx_s = hid = 0
        for row in rows:
            kv = {}
            for tok in row.split(","):
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if not ak or not av or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av
            if set(kv.keys()) != {"id", "pts", "sec", "vis"} or kv["id"] in seen or kv["vis"] not in ("pub", "hid"):
                return u.inv(tid, "bad_input")
            seen.add(kv["id"])
            pt = u.csv_int(kv["pts"], 1, 1000)
            sc = u.csv_int(kv["sec"], 1, 3600)
            if pt is None or sc is None:
                return u.inv(tid, "bad_input")
            wsum += pt
            tsum += sc
            if sc > mx_s:
                mx_s = sc
            if kv["vis"] == "hid":
                hid += 1
        return {
            "task_id": tid,
            "status": "valid",
            "test_count": len(rows),
            "hidden_count": hid,
            "weight_sum": wsum,
            "weight_diff": wsum - 100,
            "total_sec": tsum,
            "max_test_sec": mx_s,
            "sec_buf": cap - tsum,
            "suite_ok": wsum == 100 and tsum <= cap and hid >= 1,
        }

    def fn_render_ied(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ag = u.int_in(d["age_d"], 0, 5000)
        rp = u.int_in(d["rpt_d"], 1, 365)
        ex = u.int_in(d["ext_d"], 0, 365)
        po = u.int_in(d["pat_ok"], 0, 500)
        if None in (ag, rp, ex, po):
            return u.inv(tid, "bad_input")
        lim = rp + ex
        rem = lim - ag
        return {
            "task_id": tid,
            "status": "valid",
            "lim_days": lim,
            "days_left": rem,
            "overdue": rem < 0,
        }

    def fn_render_bib(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["bib_txt"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        ents = [e.strip() for e in raw.strip().split("|") if e.strip()]
        if not (1 <= len(ents) <= 15):
            return u.inv(tid, "bad_input")
        etypes = ("article", "book", "inproceedings", "misc", "techreport")
        seen_k = set()
        unbal = dups = doi_ok = doi_bad = yr_ok = 0
        for ent in ents:
            if not ent.startswith("@") or "{" not in ent:
                return u.inv(tid, "bad_input")
            lb = ent.find("{")
            et = ent[1:lb].lower()
            if et not in etypes:
                return u.inv(tid, "bad_input")
            cm = ent.find(",", lb + 1)
            if cm == -1:
                return u.inv(tid, "bad_input")
            ckey = ent[lb + 1:cm].strip()
            if not ckey or " " in ckey:
                return u.inv(tid, "bad_input")
            if ckey in seen_k:
                dups += 1
            seen_k.add(ckey)
            dp = 0
            bal = True
            for ch in ent[lb:]:
                if ch == "{":
                    dp += 1
                elif ch == "}":
                    dp -= 1
                    if dp < 0:
                        bal = False
                        break
            if dp != 0 or not bal:
                unbal += 1
            di = ent.find("doi={")
            if di != -1:
                dj = ent.find("}", di + 5)
                dv = ent[di + 5:dj].strip() if dj != -1 else ""
                if dv.startswith("10.") and "/" in dv and len(dv.split("/", 1)[0]) >= 7 and dv.split("/", 1)[1]:
                    doi_ok += 1
                else:
                    doi_bad += 1
            yi = ent.find("year={")
            if yi != -1:
                yj = ent.find("}", yi + 6)
                yv = u.csv_int(ent[yi + 6:yj].strip(), 1900, 2100) if yj != -1 else None
                if yv is not None:
                    yr_ok += 1
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(ents),
            "unbalanced_count": unbal,
            "dup_key_count": dups,
            "doi_valid_count": doi_ok,
            "doi_bad_count": doi_bad,
            "year_ok_count": yr_ok,
            "bib_pass": unbal == 0 and dups == 0 and doi_bad == 0,
        }

    def fn_render_brs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tu = u.int_in(d["tuit_c"], 0, 10**8)
        fe = u.int_in(d["fees_c"], 0, 10**8)
        ai = u.int_in(d["aid_c"], 0, 10**8)
        pd = u.int_in(d["paid_c"], 0, 10**8)
        if None in (tu, fe, ai, pd):
            return u.inv(tid, "bad_input")
        chg = tu + fe
        bal = chg - ai - pd
        return {
            "task_id": tid,
            "status": "valid",
            "gross_c": chg,
            "bal_due_c": bal,
            "settled": bal <= 0,
        }

    def fn_render_cnv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["manifest_xml"]
        fcsv = d["files_csv"]
        mb = u.int_in(d["max_broken"], 0, 100)
        if mb is None or type(raw) is not str or type(fcsv) is not str or not raw.isascii() or not fcsv.isascii():
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw + fcsv):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (len(s) <= 800 and s.startswith("<im>") and s.endswith("</im>")):
            return u.inv(tid, "bad_input")
        fset = {x.strip() for x in fcsv.strip().split(",") if x.strip()}
        if not fset or len(fset) > 40:
            return u.inv(tid, "bad_input")
        body = s[4:-5].strip()
        if not body:
            return u.inv(tid, "bad_input")
        pos = 0
        seen_id = set()
        refs = []
        while pos < len(body):
            while pos < len(body) and body[pos] == " ":
                pos += 1
            if pos >= len(body):
                break
            if not body.startswith("<res ", pos):
                return u.inv(tid, "bad_input")
            end = body.find("/>", pos + 5)
            if end == -1:
                return u.inv(tid, "bad_input")
            kv = {}
            for tok in body[pos + 5:end].strip().split():
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if len(av) < 3 or av[0] != "'" or av[-1] != "'" or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av[1:-1]
            if not {"id", "href"}.issubset(kv.keys()) or not set(kv.keys()).issubset({"id", "href", "img"}) or kv["id"] in seen_id:
                return u.inv(tid, "bad_input")
            seen_id.add(kv["id"])
            refs.append(kv["href"])
            if "img" in kv:
                refs.append(kv["img"])
            if len(seen_id) > 20:
                return u.inv(tid, "bad_input")
            pos = end + 2
        if not seen_id:
            return u.inv(tid, "bad_input")
        ok_r = sum(1 for r in refs if r in fset)
        brk = len(refs) - ok_r
        unused = len(fset - set(refs))
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(seen_id),
            "ref_total": len(refs),
            "refs_ok": ok_r,
            "broken_count": brk,
            "unused_files": unused,
            "imp_ok": brk <= mb,
        }

    RENDER_FNS = {
        "gov-edu-autograder-manifest-lint": fn_render_agl,
        "gov-edu-bayh-dole-iedison-audit": fn_render_ied,
        "gov-edu-bibtex-ris-syntax-lint": fn_render_bib,
        "gov-edu-bursar-student-bill-tie": fn_render_brs,
        "gov-edu-canvas-qti-manifest-audit": fn_render_cnv,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "cfr_clc": "gov-edu-core-facility-rate-calc",
        "crn_pck": "gov-edu-cornell-notes-review-pack",
        "dln_cap": "gov-edu-direct-loan-grade-caps",
        "end_rec": "gov-edu-endowment-spend-recipient",
        "enr_sta": "gov-edu-enrollment-verify-status",
    }

    def fn_render_cfr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eq = u.int_in(d["eqp_c"], 100, 10**9)
        sv = u.int_in(d["svc_c"], 0, 10**8)
        hr = u.int_in(d["hrs_yr"], 1, 20000)
        cp = u.int_in(d["cap_hr"], 1, 10**7)
        if None in (eq, sv, hr, cp):
            return u.inv(tid, "bad_input")
        ann = eq + sv
        rt = u.div_he(ann, hr)
        return {
            "task_id": tid,
            "status": "valid",
            "ann_cost": ann,
            "hr_rate": rt,
            "rate_ok": rt <= cp,
        }

    def fn_render_crn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wd = u.int_in(d["words_n"], 10, 200000)
        cu = u.int_in(d["cues_n"], 0, 5000)
        sw = u.int_in(d["sum_w"], 1, 20000)
        mc = u.int_in(d["min_cues"], 1, 5000)
        if None in (wd, cu, sw, mc) or sw > wd:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sw * 10000, wd)
        return {
            "task_id": tid,
            "status": "valid",
            "sum_bps": sbps,
            "cue_gap": max(0, mc - cu),
            "pack_ok": cu >= mc and sbps <= 2000,
        }

    def fn_render_dln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        yc = u.int_in(d["yr_cap"], 100, 100000)
        ac = u.int_in(d["agg_cap"], 100, 300000)
        pr = u.int_in(d["prior_d"], 0, 300000)
        rq = u.int_in(d["req_d"], 1, 100000)
        if None in (yc, ac, pr, rq) or yc > ac:
            return u.inv(tid, "bad_input")
        room = max(0, ac - pr)
        elig = min(yc, room)
        appr = min(rq, elig)
        return {
            "task_id": tid,
            "status": "valid",
            "elig_max": elig,
            "appr_d": appr,
            "full_req": appr == rq,
        }

    def fn_render_end(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = u.int_in(d["pool_c"], 100, 10**9)
        aw = u.int_in(d["awd_c"], 100, 10**8)
        el = u.int_in(d["elig_n"], 0, 10000)
        rc = u.int_in(d["rec_n"], 0, 10000)
        if None in (pl, aw, el, rc) or rc > el:
            return u.inv(tid, "bad_input")
        tot = rc * aw
        rem = pl - tot
        return {
            "task_id": tid,
            "status": "valid",
            "spent_c": tot,
            "left_c": rem,
            "funded_ok": rem >= 0,
        }

    def fn_render_enr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["cred_n"], 0, 40)
        ft = u.int_in(d["ft_min"], 6, 30)
        ht = u.int_in(d["ht_min"], 3, 20)
        mx = u.int_in(d["max_cr"], 12, 40)
        if None in (cr, ft, ht, mx) or ht >= ft or ft > mx:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(cr * 10000, ft)
        return {
            "task_id": tid,
            "status": "valid",
            "load_bps": lbps,
            "full_time": cr >= ft,
            "half_time": cr >= ht and cr < ft,
            "over_max": cr > mx,
        }

    RENDER_FNS = {
        "gov-edu-core-facility-rate-calc": fn_render_cfr,
        "gov-edu-cornell-notes-review-pack": fn_render_crn,
        "gov-edu-direct-loan-grade-caps": fn_render_dln,
        "gov-edu-endowment-spend-recipient": fn_render_end,
        "gov-edu-enrollment-verify-status": fn_render_enr,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "ged_dbl": "gov-edu-gened-doublecount-check",
        "hip_scn": "gov-edu-hipaa-18-safeharbor-scan",
        "pel_int": "gov-edu-pell-enrollment-intensity",
        "sub_dsp": "gov-edu-sub-teacher-cert-dispatch",
        "zot_dup": "gov-edu-zotero-doi-dedupe-map",
    }

    def fn_render_ged(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_cr"], 3, 120)
        er = u.int_in(d["earn_cr"], 0, 150)
        db = u.int_in(d["dbl_cr"], 0, 60)
        md = u.int_in(d["max_dbl"], 0, 60)
        if None in (rq, er, db, md) or db > er:
            return u.inv(tid, "bad_input")
        ex = max(0, db - md)
        net = er - ex
        return {
            "task_id": tid,
            "status": "valid",
            "excess_cr": ex,
            "net_cr": net,
            "gened_ok": net >= rq and ex == 0,
        }

    def fn_render_hip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["cols_n"], 1, 2000)
        ph = u.int_in(d["phi_n"], 0, 18)
        rw = u.int_in(d["rows_n"], 1, 10**6)
        fr = u.int_in(d["flag_r"], 0, 10**6)
        if None in (cl, ph, rw, fr) or ph > cl or fr > rw:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fr * 10000, rw)
        return {
            "task_id": tid,
            "status": "valid",
            "flag_bps": fbps,
            "clean_cols": cl - ph,
            "safe_harbor": ph == 0 and fr == 0,
        }

    def fn_render_pel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sched_c"], 100, 10**7)
        cr = u.int_in(d["cred_n"], 0, 30)
        ft = u.int_in(d["ft_cr"], 6, 24)
        mn = u.int_in(d["min_cr"], 1, 12)
        if None in (sc, cr, ft, mn) or mn > ft:
            return u.inv(tid, "bad_input")
        eff = min(cr, ft)
        ibps = u.div_he(eff * 10000, ft)
        awd = u.div_he(sc * eff, ft) if cr >= mn else 0
        return {
            "task_id": tid,
            "status": "valid",
            "int_bps": ibps,
            "award_c": awd,
            "pell_elig": cr >= mn,
        }

    def fn_render_sub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ab = u.int_in(d["abs_n"], 1, 5000)
        fl = u.int_in(d["fill_n"], 0, 5000)
        ct = u.int_in(d["cert_n"], 0, 5000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (ab, fl, ct, mb) or fl > ab or ct > fl:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fl * 10000, ab)
        cbps = u.div_he(ct * 10000, ab)
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": fbps,
            "cert_bps": cbps,
            "plan_ok": fbps >= mb and ab == fl,
        }

    def fn_render_zot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items_n"], 1, 50000)
        dd = u.int_in(d["doi_d"], 0, 50000)
        td = u.int_in(d["ttl_d"], 0, 50000)
        kp = u.int_in(d["keep_n"], 1, 50000)
        if None in (it, dd, td, kp) or dd + td + kp != it:
            return u.inv(tid, "bad_input")
        dups = dd + td
        dbps = u.div_he(dups * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "dup_tot": dups,
            "dup_bps": dbps,
            "has_dups": dups > 0,
        }

    RENDER_FNS = {
        "gov-edu-gened-doublecount-check": fn_render_ged,
        "gov-edu-hipaa-18-safeharbor-scan": fn_render_hip,
        "gov-edu-pell-enrollment-intensity": fn_render_pel,
        "gov-edu-sub-teacher-cert-dispatch": fn_render_sub,
        "gov-edu-zotero-doi-dedupe-map": fn_render_zot,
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
