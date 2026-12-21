#!/usr/bin/env python3
"""Clean-room independent verifier for citation-normalize."""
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

    def fn_check_cit(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["refs_n"], 1, 5000)
        i = u.int_in(d["doi_ok"], 0, 5000)
        y = u.int_in(d["yr_ok"], 0, 5000)
        p = u.int_in(d["dup_n"], 0, 5000)
        if any(v is None for v in (r, i, y, p)) or i > r or y > r or p >= r:
            return u.inv(tid, "bad_input")
        net = r - p
        rate = rhe(i * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["uniq_refs"] = net
        res["doi_bps"] = rate
        res["clean_bib"] = (p == 0) and (y == r)
        return res

    def fn_check_flc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["secs_n"], 1, 500)
        c = u.int_in(d["cards_n"], 1, 10000)
        z = u.int_in(d["clz_n"], 0, 10000)
        m = u.int_in(d["min_crd"], 1, 10000)
        if any(v is None for v in (s, c, z, m)) or z > c:
            return u.inv(tid, "bad_input")
        per = rhe(c * 10, s)
        pct = rhe(z * 10000, c)
        out = {"task_id": tid, "status": "valid"}
        out["cards_x10"] = per
        out["cloze_bps"] = pct
        out["deck_ready"] = m <= c
        return out

    def fn_check_qti(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        pts = u.int_in(d["pts_per_q"], 1, 100)
        mpts = u.int_in(d["min_pts"], 1, 200000)
        txt = d["aiken_txt"]
        if pts is None or mpts is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        rows = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(rows) < 4:
            return u.inv(tid, "bad_input")
        pos = 0
        qn = cn = vn = 0
        while pos < len(rows):
            if rows[pos][:2] != "Q:" or len(rows[pos]) < 3:
                return u.inv(tid, "bad_input")
            pos += 1
            letters = set()
            k = 0
            while pos < len(rows) and rows[pos][:7] != "ANSWER=":
                s = rows[pos]
                if len(s) < 4 or s[1:3] != ". " or s[0] != chr(65 + k) or k >= 6:
                    return u.inv(tid, "bad_input")
                letters.add(s[0])
                k += 1
                pos += 1
            if pos >= len(rows) or k < 2:
                return u.inv(tid, "bad_input")
            ak = rows[pos][7:].strip()
            if len(ak) != 1 or not ("A" <= ak <= "Z"):
                return u.inv(tid, "bad_input")
            qn += 1
            if qn > 10:
                return u.inv(tid, "bad_input")
            cn += k
            if ak in letters:
                vn += 1
            pos += 1
        bk = qn - vn
        tp = vn * pts
        return {
            "task_id": tid,
            "status": "valid",
            "q_count": qn,
            "choice_total": cn,
            "valid_key_count": vn,
            "bad_key_count": bk,
            "total_pts": tp,
            "qti_items": vn,
            "pkg_ok": (bk == 0) and (tp >= mpts),
        }

    def fn_check_ank(tid, d, u):
        def scan_refs(s):
            got = set()
            for open_t, close_t in (("[sound:", "]"), ("<img src='", "'>")):
                pos = 0
                while True:
                    a = s.find(open_t, pos)
                    if a == -1:
                        break
                    b = s.find(close_t, a + len(open_t))
                    if b == -1:
                        return None
                    name = s[a + len(open_t):b].strip()
                    if not name:
                        return None
                    got.add(name)
                    pos = b + len(close_t)
            return got

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["deck_tsv"]
        med = d["media_files"]
        if type(txt) is not str or type(med) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt + med:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        lines = txt.strip().split("|")
        if len(lines) < 1 or len(lines) > 20:
            return u.inv(tid, "bad_input")
        ms = med.strip()
        have = set() if ms == "none" else {x.strip() for x in ms.split(",") if x.strip()}
        if ms != "none" and not have:
            return u.inv(tid, "bad_input")
        seen_f = set()
        df = ef = 0
        used = set()
        for ln in lines:
            c = ln.split("~")
            if len(c) != 3:
                return u.inv(tid, "bad_input")
            f0, b0 = c[0].strip(), c[1].strip()
            if not f0 or not b0:
                ef += 1
            else:
                lk = f0.lower()
                if lk in seen_f:
                    df += 1
                seen_f.add(lk)
            r1 = scan_refs(f0)
            r2 = scan_refs(b0)
            if r1 is None or r2 is None:
                return u.inv(tid, "bad_input")
            used.update(r1)
            used.update(r2)
        mm = len(used - have)
        om = len(have - used)
        return {
            "task_id": tid,
            "status": "valid",
            "note_count": len(lines),
            "dup_front_count": df,
            "empty_field_notes": ef,
            "missing_media": mm,
            "orphan_media": om,
            "lint_ok": (df + ef + mm + om) == 0,
        }

    def fn_check_bij(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["intxt_n"], 1, 5000)
        r = u.int_in(d["refs_n"], 1, 5000)
        m = u.int_in(d["match_n"], 0, 5000)
        g = u.int_in(d["max_gap"], 0, 5000)
        if any(v is None for v in (x, r, m, g)) or m > x or m > r:
            return u.inv(tid, "bad_input")
        gap = x + r - 2 * m
        hi = x if x >= r else r
        rate = rhe(m * 10000, hi)
        res = {"task_id": tid, "status": "valid"}
        res["unmatch_n"] = gap
        res["bij_bps"] = rate
        res["bij_ok"] = g >= gap
        return res

    CHECK_FNS = {
        "citation-normalize": fn_check_cit,
        "flashcards-from-notes": fn_check_flc,
        "gov-edu-aiken-gift-to-qti-xml": fn_check_qti,
        "gov-edu-anki-deck-integrity-lint": fn_check_ank,
        "gov-edu-apa-mla-intext-bijection": fn_check_bij,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ag_lnt": "gov-edu-autograder-manifest-lint",
        "ied_aud": "gov-edu-bayh-dole-iedison-audit",
        "bib_lnt": "gov-edu-bibtex-ris-syntax-lint",
        "brs_tie": "gov-edu-bursar-student-bill-tie",
        "cnv_aud": "gov-edu-canvas-qti-manifest-audit",
    }

    def fn_check_agl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        lim = u.int_in(d["cap_sec"], 1, 3600)
        txt = d["suite_yaml"]
        if lim is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        recs = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(recs) < 1 or len(recs) > 20:
            return u.inv(tid, "bad_input")
        ids = set()
        ws = ts = ms = hc = 0
        for rec in recs:
            f = {}
            for seg in rec.split(","):
                ep = seg.find("=")
                if ep <= 0 or ep == len(seg) - 1:
                    return u.inv(tid, "bad_input")
                fk, fv = seg[:ep], seg[ep + 1:]
                if fk in f:
                    return u.inv(tid, "bad_input")
                f[fk] = fv
            if len(f) != 4 or not {"id", "pts", "sec", "vis"}.issubset(f) or f["id"] in ids or f["vis"] not in {"pub", "hid"}:
                return u.inv(tid, "bad_input")
            ids.add(f["id"])
            p = u.csv_int(f["pts"], 1, 1000)
            s = u.csv_int(f["sec"], 1, 3600)
            if p is None or s is None:
                return u.inv(tid, "bad_input")
            ws += p
            ts += s
            if s > ms:
                ms = s
            if f["vis"] == "hid":
                hc += 1
        return {
            "task_id": tid,
            "status": "valid",
            "test_count": len(recs),
            "hidden_count": hc,
            "weight_sum": ws,
            "weight_diff": ws - 100,
            "total_sec": ts,
            "max_test_sec": ms,
            "sec_buf": lim - ts,
            "suite_ok": (ws == 100) and (ts <= lim) and (hc > 0),
        }

    def fn_check_ied(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["age_d"], 0, 5000)
        r = u.int_in(d["rpt_d"], 1, 365)
        e = u.int_in(d["ext_d"], 0, 365)
        p = u.int_in(d["pat_ok"], 0, 500)
        if any(v is None for v in (a, r, e, p)):
            return u.inv(tid, "bad_input")
        cap = e + r
        df = cap - a
        out = {"task_id": tid, "status": "valid"}
        out["lim_days"] = cap
        out["days_left"] = df
        out["overdue"] = a > cap
        return out

    def fn_check_bib(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["bib_txt"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.strip().split("|") if x.strip()]
        if len(items) < 1 or len(items) > 15:
            return u.inv(tid, "bad_input")
        allowed_t = {"article", "book", "inproceedings", "misc", "techreport"}
        keys = set()
        ub = dk = dok = dbad = yok = 0
        for it in items:
            if it[:1] != "@":
                return u.inv(tid, "bad_input")
            b0 = it.find("{")
            if b0 <= 1 or it[1:b0].lower() not in allowed_t:
                return u.inv(tid, "bad_input")
            c0 = it.find(",", b0 + 1)
            if c0 == -1:
                return u.inv(tid, "bad_input")
            ky = it[b0 + 1:c0].strip()
            if not ky or " " in ky:
                return u.inv(tid, "bad_input")
            if ky in keys:
                dk += 1
            keys.add(ky)
            lvl = 0
            ok_b = True
            for ch in it[b0:]:
                if ch == "{":
                    lvl += 1
                elif ch == "}":
                    lvl -= 1
                    if lvl < 0:
                        ok_b = False
                        break
            if not ok_b or lvl != 0:
                ub += 1
            dp = it.find("doi={")
            if dp >= 0:
                de = it.find("}", dp + 5)
                dval = it[dp + 5:de].strip() if de >= 0 else ""
                sl = dval.find("/")
                if dval[:3] == "10." and sl >= 7 and sl + 1 < len(dval):
                    dok += 1
                else:
                    dbad += 1
            yp = it.find("year={")
            if yp >= 0:
                ye = it.find("}", yp + 6)
                if ye >= 0 and u.csv_int(it[yp + 6:ye].strip(), 1900, 2100) is not None:
                    yok += 1
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(items),
            "unbalanced_count": ub,
            "dup_key_count": dk,
            "doi_valid_count": dok,
            "doi_bad_count": dbad,
            "year_ok_count": yok,
            "bib_pass": (ub + dk + dbad) == 0,
        }

    def fn_check_brs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tuit_c"], 0, 10**8)
        f = u.int_in(d["fees_c"], 0, 10**8)
        a = u.int_in(d["aid_c"], 0, 10**8)
        p = u.int_in(d["paid_c"], 0, 10**8)
        if any(v is None for v in (t, f, a, p)):
            return u.inv(tid, "bad_input")
        tot = f + t
        rem = tot - (a + p)
        out = {"task_id": tid, "status": "valid"}
        out["gross_c"] = tot
        out["bal_due_c"] = rem
        out["settled"] = rem <= 0
        return out

    def fn_check_cnv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        lim = u.int_in(d["max_broken"], 0, 100)
        txt = d["manifest_xml"]
        fls = d["files_csv"]
        if lim is None or type(txt) is not str or type(fls) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt + fls:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) > 800 or s[:4] != "<im>" or s[-5:] != "</im>":
            return u.inv(tid, "bad_input")
        have = {x.strip() for x in fls.strip().split(",") if x.strip()}
        if len(have) < 1 or len(have) > 40:
            return u.inv(tid, "bad_input")
        inner = s[4:-5].strip()
        if not inner:
            return u.inv(tid, "bad_input")
        i = 0
        ln = len(inner)
        ids = set()
        rlist = []
        while i < ln:
            while i < ln and inner[i] == " ":
                i += 1
            if i >= ln:
                break
            if inner[i:i + 5] != "<res ":
                return u.inv(tid, "bad_input")
            j = inner.find("/>", i + 5)
            if j == -1:
                return u.inv(tid, "bad_input")
            am = {}
            for part in inner[i + 5:j].strip().split():
                ep = part.find("=")
                if ep <= 0:
                    return u.inv(tid, "bad_input")
                k, v = part[:ep], part[ep + 1:]
                if len(v) < 3 or v[0] != "'" or v[-1] != "'" or k in am:
                    return u.inv(tid, "bad_input")
                am[k] = v[1:-1]
            if not {"id", "href"}.issubset(am) or not set(am).issubset({"id", "href", "img"}) or am["id"] in ids:
                return u.inv(tid, "bad_input")
            ids.add(am["id"])
            rlist.append(am["href"])
            if "img" in am:
                rlist.append(am["img"])
            if len(ids) > 20:
                return u.inv(tid, "bad_input")
            i = j + 2
        if not ids:
            return u.inv(tid, "bad_input")
        hit = sum(1 for x in rlist if x in have)
        miss_n = len(rlist) - hit
        extra = len(have - set(rlist))
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(ids),
            "ref_total": len(rlist),
            "refs_ok": hit,
            "broken_count": miss_n,
            "unused_files": extra,
            "imp_ok": miss_n <= lim,
        }

    CHECK_FNS = {
        "gov-edu-autograder-manifest-lint": fn_check_agl,
        "gov-edu-bayh-dole-iedison-audit": fn_check_ied,
        "gov-edu-bibtex-ris-syntax-lint": fn_check_bib,
        "gov-edu-bursar-student-bill-tie": fn_check_brs,
        "gov-edu-canvas-qti-manifest-audit": fn_check_cnv,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "cfr_clc": "gov-edu-core-facility-rate-calc",
        "crn_pck": "gov-edu-cornell-notes-review-pack",
        "dln_cap": "gov-edu-direct-loan-grade-caps",
        "end_rec": "gov-edu-endowment-spend-recipient",
        "enr_sta": "gov-edu-enrollment-verify-status",
    }

    def fn_check_cfr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["eqp_c"], 100, 10**9)
        s = u.int_in(d["svc_c"], 0, 10**8)
        h = u.int_in(d["hrs_yr"], 1, 20000)
        c = u.int_in(d["cap_hr"], 1, 10**7)
        if any(v is None for v in (e, s, h, c)):
            return u.inv(tid, "bad_input")
        tot = s + e
        per = rhe(tot, h)
        res = {"task_id": tid, "status": "valid"}
        res["ann_cost"] = tot
        res["hr_rate"] = per
        res["rate_ok"] = c >= per
        return res

    def fn_check_crn(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["words_n"], 10, 200000)
        c = u.int_in(d["cues_n"], 0, 5000)
        s = u.int_in(d["sum_w"], 1, 20000)
        m = u.int_in(d["min_cues"], 1, 5000)
        if any(v is None for v in (w, c, s, m)) or s > w:
            return u.inv(tid, "bad_input")
        pct = rhe(s * 10000, w)
        gap = m - c if m > c else 0
        out = {"task_id": tid, "status": "valid"}
        out["sum_bps"] = pct
        out["cue_gap"] = gap
        out["pack_ok"] = (c >= m) and (pct <= 2000)
        return out

    def fn_check_dln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        y = u.int_in(d["yr_cap"], 100, 100000)
        a = u.int_in(d["agg_cap"], 100, 300000)
        p = u.int_in(d["prior_d"], 0, 300000)
        r = u.int_in(d["req_d"], 1, 100000)
        if any(v is None for v in (y, a, p, r)) or y > a:
            return u.inv(tid, "bad_input")
        rem = a - p if a > p else 0
        lim = y if y <= rem else rem
        give = r if r <= lim else lim
        res = {"task_id": tid, "status": "valid"}
        res["elig_max"] = lim
        res["appr_d"] = give
        res["full_req"] = r <= lim
        return res

    def fn_check_end(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pool_c"], 100, 10**9)
        a = u.int_in(d["awd_c"], 100, 10**8)
        e = u.int_in(d["elig_n"], 0, 10000)
        r = u.int_in(d["rec_n"], 0, 10000)
        if any(v is None for v in (p, a, e, r)) or r > e:
            return u.inv(tid, "bad_input")
        use = a * r
        bal = p - use
        out = {"task_id": tid, "status": "valid"}
        out["spent_c"] = use
        out["left_c"] = bal
        out["funded_ok"] = use <= p
        return out

    def fn_check_enr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cred_n"], 0, 40)
        f = u.int_in(d["ft_min"], 6, 30)
        h = u.int_in(d["ht_min"], 3, 20)
        m = u.int_in(d["max_cr"], 12, 40)
        if any(v is None for v in (c, f, h, m)) or h >= f or f > m:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["load_bps"] = rate
        res["full_time"] = c >= f
        res["half_time"] = (h <= c) and (c < f)
        res["over_max"] = m < c
        return res

    CHECK_FNS = {
        "gov-edu-core-facility-rate-calc": fn_check_cfr,
        "gov-edu-cornell-notes-review-pack": fn_check_crn,
        "gov-edu-direct-loan-grade-caps": fn_check_dln,
        "gov-edu-endowment-spend-recipient": fn_check_end,
        "gov-edu-enrollment-verify-status": fn_check_enr,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "ged_dbl": "gov-edu-gened-doublecount-check",
        "hip_scn": "gov-edu-hipaa-18-safeharbor-scan",
        "pel_int": "gov-edu-pell-enrollment-intensity",
        "sub_dsp": "gov-edu-sub-teacher-cert-dispatch",
        "zot_dup": "gov-edu-zotero-doi-dedupe-map",
    }

    def fn_check_ged(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_cr"], 3, 120)
        e = u.int_in(d["earn_cr"], 0, 150)
        b = u.int_in(d["dbl_cr"], 0, 60)
        m = u.int_in(d["max_dbl"], 0, 60)
        if any(v is None for v in (r, e, b, m)) or b > e:
            return u.inv(tid, "bad_input")
        ov = b - m if b > m else 0
        cnt = e - ov
        res = {"task_id": tid, "status": "valid"}
        res["excess_cr"] = ov
        res["net_cr"] = cnt
        res["gened_ok"] = (cnt >= r) and (b <= m)
        return res

    def fn_check_hip(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cols_n"], 1, 2000)
        p = u.int_in(d["phi_n"], 0, 18)
        r = u.int_in(d["rows_n"], 1, 10**6)
        f = u.int_in(d["flag_r"], 0, 10**6)
        if any(v is None for v in (c, p, r, f)) or p > c or f > r:
            return u.inv(tid, "bad_input")
        pct = rhe(f * 10000, r)
        out = {"task_id": tid, "status": "valid"}
        out["flag_bps"] = pct
        out["clean_cols"] = c - p
        out["safe_harbor"] = (p == 0) and (f == 0)
        return out

    def fn_check_pel(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sched_c"], 100, 10**7)
        c = u.int_in(d["cred_n"], 0, 30)
        f = u.int_in(d["ft_cr"], 6, 24)
        m = u.int_in(d["min_cr"], 1, 12)
        if any(v is None for v in (s, c, f, m)) or m > f:
            return u.inv(tid, "bad_input")
        cap = c if c <= f else f
        rate = rhe(cap * 10000, f)
        pay = rhe(s * cap, f) if c >= m else 0
        res = {"task_id": tid, "status": "valid"}
        res["int_bps"] = rate
        res["award_c"] = pay
        res["pell_elig"] = m <= c
        return res

    def fn_check_sub(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["abs_n"], 1, 5000)
        f = u.int_in(d["fill_n"], 0, 5000)
        c = u.int_in(d["cert_n"], 0, 5000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (a, f, c, m)) or f > a or c > f:
            return u.inv(tid, "bad_input")
        rf = rhe(f * 10000, a)
        rc = rhe(c * 10000, a)
        out = {"task_id": tid, "status": "valid"}
        out["fill_bps"] = rf
        out["cert_bps"] = rc
        out["plan_ok"] = (rf >= m) and (f == a)
        return out

    def fn_check_zot(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["items_n"], 1, 50000)
        x = u.int_in(d["doi_d"], 0, 50000)
        y = u.int_in(d["ttl_d"], 0, 50000)
        k = u.int_in(d["keep_n"], 1, 50000)
        if any(v is None for v in (i, x, y, k)) or x + y + k != i:
            return u.inv(tid, "bad_input")
        sm = y + x
        rate = rhe(sm * 10000, i)
        res = {"task_id": tid, "status": "valid"}
        res["dup_tot"] = sm
        res["dup_bps"] = rate
        res["has_dups"] = sm != 0
        return res

    CHECK_FNS = {
        "gov-edu-gened-doublecount-check": fn_check_ged,
        "gov-edu-hipaa-18-safeharbor-scan": fn_check_hip,
        "gov-edu-pell-enrollment-intensity": fn_check_pel,
        "gov-edu-sub-teacher-cert-dispatch": fn_check_sub,
        "gov-edu-zotero-doi-dedupe-map": fn_check_zot,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Mixed reference list to consistent APA/IEEE JSON": "citation-normalize",
  "Lecture notes to Anki-ready TSV flashcards": "flashcards-from-notes",
  "Plain-text Aiken/GIFT MCQ bank to validated IMS QTI XML quiz package": "gov-edu-aiken-gift-to-qti-xml",
  "Anki TSV/JSON deck export to duplicate-front, empty-field & orphan-media lint": "gov-edu-anki-deck-integrity-lint",
  "Academic essay draft to in-text citation vs References list 1-to-1 bijection QA": "gov-edu-apa-mla-intext-bijection",
  "Coding lab autograder YAML/JSON suite to point-weight sum & timeout-cap lint": "gov-edu-autograder-manifest-lint",
  "University invention disclosure + grant metadata to Bayh-Dole iEdison deadline": "gov-edu-bayh-dole-iedison-audit",
  "Academic BibTeX / RIS bibliography file to brace-balance, DOI & dup-key lint": "gov-edu-bibtex-ris-syntax-lint",
  "Student tuition, lab-fee, meal-plan, housing & aid lines to bursar balance due": "gov-edu-bursar-student-bill-tie",
  "Canvas quiz export imsmanifest.xml + HTML items to broken-asset & ref audit": "gov-edu-canvas-qti-manifest-audit",
  "University core-lab equipment cost, service contract & usage hrs to hourly rate": "gov-edu-core-facility-rate-calc",
  "Raw lecture transcript/notes to structured Cornell cue-questions & summary JSON": "gov-edu-cornell-notes-review-pack",
  "Student grade level, dependency status & prior NSLDS balance to loan limit JSON": "gov-edu-direct-loan-grade-caps",
  "Endowed scholarship payout balances + restricted donor rules to recipient match": "gov-edu-endowment-spend-recipient",
  "Student enrolled credit hours + career level to full/half-time status table": "gov-edu-enrollment-verify-status",
  "Student completed courses + Gen-Ed distribution rules to no-double-count audit": "gov-edu-gened-doublecount-check",
  "Research dataset schema & sample rows to HIPAA Safe Harbor 18-identifier scan": "gov-edu-hipaa-18-safeharbor-scan",
  "Pell scheduled award + enrolled credits (1-12+) to exact enrollment intensity %": "gov-edu-pell-enrollment-intensity",
  "K-12 teacher absence log + substitute roster to credential-matched daily plan": "gov-edu-sub-teacher-cert-dispatch",
  "Zotero/Mendeley CSL-JSON library export to DOI/ISBN/title duplicate merge map": "gov-edu-zotero-doi-dedupe-map"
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
