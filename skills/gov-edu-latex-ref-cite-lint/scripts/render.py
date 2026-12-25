#!/usr/bin/env python3
"""Deterministic renderer for gov-edu-latex-ref-cite-lint."""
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
    if type(raw) is not str or not raw or len(raw) > 2000:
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
  "gov-edu-latex-ref-cite-lint": "gov-edu-latex-ref-cite-lint",
  "gov-edu-latin-honors-residency": "gov-edu-latin-honors-residency",
  "gov-edu-lecture-lab-pairing-chk": "gov-edu-lecture-lab-pairing-chk",
  "gov-edu-lit-review-matrix-tie": "gov-edu-lit-review-matrix-tie",
  "gov-edu-major-minor-degree-audit": "gov-edu-major-minor-degree-audit",
  "gov-edu-syllabus-assignments-ics": "gov-edu-syllabus-assignments-ics",
  "gov-edu-syllabus-policy-extract": "gov-edu-syllabus-policy-extract",
  "gov-edu-ta-grader-hour-balance": "gov-edu-ta-grader-hour-balance",
  "gov-edu-term-pattern-session-ics": "gov-edu-term-pattern-session-ics",
  "gov-edu-thesis-word-budget-qa": "gov-edu-thesis-word-budget-qa",
  "gov-edu-transcript-repeat-gpa-tie": "gov-edu-transcript-repeat-gpa-tie",
  "gov-edu-transfer-articulation-map": "gov-edu-transfer-articulation-map",
  "gov-edu-tuition-discount-cohort": "gov-edu-tuition-discount-cohort",
  "gov-edu-tutor-center-slot-match": "gov-edu-tutor-center-slot-match",
  "gov-edu-vocab-iplus1-study-batch": "gov-edu-vocab-iplus1-study-batch",
  "study-plan-spaced-rep": "study-plan-spaced-rep"
}
REQ_FIELDS = {
  "gov-edu-latex-ref-cite-lint": [
    "tex",
    "bib"
  ],
  "gov-edu-latin-honors-residency": [
    "students"
  ],
  "gov-edu-lecture-lab-pairing-chk": [
    "links"
  ],
  "gov-edu-lit-review-matrix-tie": [
    "bib_keys"
  ],
  "gov-edu-major-minor-degree-audit": [
    "total",
    "upper",
    "res",
    "core",
    "core_req",
    "gpa"
  ],
  "gov-edu-syllabus-assignments-ics": [
    "c",
    "s",
    "e",
    "a"
  ],
  "gov-edu-syllabus-policy-extract": [
    "c",
    "m",
    "x",
    "l"
  ],
  "gov-edu-ta-grader-hour-balance": [
    "r",
    "s",
    "t"
  ],
  "gov-edu-term-pattern-session-ics": [
    "c",
    "s",
    "r",
    "p",
    "a",
    "z"
  ],
  "gov-edu-thesis-word-budget-qa": [
    "s",
    "g"
  ],
  "gov-edu-transcript-repeat-gpa-tie": [
    "term",
    "courses"
  ],
  "gov-edu-transfer-articulation-map": [
    "min_grade",
    "cap"
  ],
  "gov-edu-tuition-discount-cohort": [
    "term",
    "tuition_cents"
  ],
  "gov-edu-tutor-center-slot-match": [
    "date",
    "open_min",
    "close_min",
    "tutors",
    "requests"
  ],
  "gov-edu-vocab-iplus1-study-batch": [
    "text",
    "known",
    "n"
  ],
  "study-plan-spaced-rep": [
    "start_date",
    "exam_date",
    "topics",
    "daily_hours"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-edu-latex-ref-cite-lint": [
    "bib",
    "tex"
  ],
  "gov-edu-latin-honors-residency": [
    "min_credits",
    "students"
  ],
  "gov-edu-lecture-lab-pairing-chk": [
    "links",
    "rows",
    "rows_csv"
  ],
  "gov-edu-lit-review-matrix-tie": [
    "bib_keys",
    "matrix",
    "matrix_csv"
  ],
  "gov-edu-major-minor-degree-audit": [
    "core",
    "core_req",
    "gpa",
    "res",
    "total",
    "upper"
  ],
  "gov-edu-syllabus-assignments-ics": [
    "a",
    "b",
    "c",
    "e",
    "s"
  ],
  "gov-edu-syllabus-policy-extract": [
    "c",
    "l",
    "m",
    "x"
  ],
  "gov-edu-ta-grader-hour-balance": [
    "r",
    "s",
    "t"
  ],
  "gov-edu-term-pattern-session-ics": [
    "a",
    "c",
    "h",
    "p",
    "r",
    "s",
    "w",
    "z"
  ],
  "gov-edu-thesis-word-budget-qa": [
    "g",
    "s"
  ],
  "gov-edu-transcript-repeat-gpa-tie": [
    "courses",
    "term"
  ],
  "gov-edu-transfer-articulation-map": [
    "cap",
    "courses",
    "courses_csv",
    "min_grade"
  ],
  "gov-edu-tuition-discount-cohort": [
    "students",
    "students_csv",
    "term",
    "tuition_cents"
  ],
  "gov-edu-tutor-center-slot-match": [
    "close_min",
    "date",
    "open_min",
    "requests",
    "tutors"
  ],
  "gov-edu-vocab-iplus1-study-batch": [
    "known",
    "n",
    "text"
  ],
  "study-plan-spaced-rep": [
    "daily_hours",
    "exam_date",
    "start_date",
    "topics"
  ]
}.items()}
CSV_MODES = {
  "gov-edu-lecture-lab-pairing-chk": [
    "rows",
    "rows_csv"
  ],
  "gov-edu-lit-review-matrix-tie": [
    "matrix",
    "matrix_csv"
  ],
  "gov-edu-transfer-articulation-map": [
    "courses",
    "courses_csv"
  ],
  "gov-edu-tuition-discount-cohort": [
    "students",
    "students_csv"
  ]
}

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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_latex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        missing = []
        if "tex" not in d or d["tex"] is None:
            missing.append("tex")
        if "bib" not in d or d["bib"] is None:
            missing.append("bib")
        if missing:
            return u.need(tid, missing)
        tex = d["tex"]
        bib = d["bib"]
        if not isinstance(tex, str) or not isinstance(bib, str):
            return u.inv(tid, "bad_field")
        if len(tex) > 1000 or len(bib) > 1000:
            return u.inv(tid, "bad_field")
        labels = set()
        refs = []
        cites = []
        bibkeys = set()
        n = len(tex)
        i = 0
        while i < n:
            if tex[i] == "\\":
                if i + 1 < n and tex[i + 1] == "$":
                    i += 2
                    continue
                if tex.startswith("\\label{", i):
                    j = tex.find("}", i + 7)
                    if j < 0:
                        return u.inv(tid, "bad_field")
                    key = tex[i + 7:j].strip()
                    if key:
                        labels.add(key)
                    i = j + 1
                    continue
                if tex.startswith("\\ref{", i):
                    j = tex.find("}", i + 5)
                    if j < 0:
                        return u.inv(tid, "bad_field")
                    key = tex[i + 5:j].strip()
                    if key:
                        refs.append(key)
                    i = j + 1
                    continue
                if tex.startswith("\\eqref{", i):
                    j = tex.find("}", i + 7)
                    if j < 0:
                        return u.inv(tid, "bad_field")
                    key = tex[i + 7:j].strip()
                    if key:
                        refs.append(key)
                    i = j + 1
                    continue
                if tex.startswith("\\cite{", i):
                    j = tex.find("}", i + 6)
                    if j < 0:
                        return u.inv(tid, "bad_field")
                    for part in tex[i + 6:j].split(","):
                        key = part.strip()
                        if key:
                            cites.append(key)
                    i = j + 1
                    continue
                i += 1
                continue
            i += 1
        i = 0
        m = len(bib)
        while i < m:
            if bib[i] == "@":
                b = bib.find("{", i + 1)
                if b < 0:
                    break
                e = b + 1
                while e < m and bib[e] not in ",} \t\r\n":
                    e += 1
                key = bib[b + 1:e].strip()
                if key:
                    bibkeys.add(key)
                i = b + 1
                continue
            i += 1
        ok = True
        inline_open = False
        display_open = False
        i = 0
        while i < n:
            ch = tex[i]
            if ch == "\\":
                if i + 1 < n and tex[i + 1] == "$":
                    i += 2
                    continue
                i += 1
                continue
            if ch == "$":
                if i + 1 < n and tex[i + 1] == "$":
                    if display_open:
                        display_open = False
                    else:
                        if inline_open:
                            ok = False
                            break
                        display_open = True
                    i += 2
                    continue
                if inline_open:
                    inline_open = False
                else:
                    if display_open:
                        ok = False
                        break
                    inline_open = True
                i += 1
                continue
            i += 1
        if inline_open or display_open:
            ok = False
        stack = []
        i = 0
        while i < n:
            if tex[i] == "\\":
                if tex.startswith("\\begin{", i):
                    j = tex.find("}", i + 7)
                    if j < 0:
                        ok = False
                        break
                    env = tex[i + 7:j].strip()
                    if not env:
                        ok = False
                        break
                    stack.append(env)
                    i = j + 1
                    continue
                if tex.startswith("\\end{", i):
                    j = tex.find("}", i + 5)
                    if j < 0:
                        ok = False
                        break
                    env = tex[i + 5:j].strip()
                    if not stack or stack[-1] != env:
                        ok = False
                        break
                    stack.pop()
                    i = j + 1
                    continue
            i += 1
        if stack:
            ok = False
        undefined_refs = sorted(x for x in set(refs) if x not in labels)
        undefined_cites = sorted(x for x in set(cites) if x not in bibkeys)
        return {"task_id": tid, "status": "valid", "undefined_refs": undefined_refs,
                "undefined_cites": undefined_cites, "delimiters_ok": ok}

    def fn_render_honors(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        if "students" not in d or d["students"] is None:
            return u.need(tid, ["students"])
        students = d["students"]
        if not isinstance(students, list) or len(students) > 50:
            return u.inv(tid, "bad_field")
        min_cr = 60
        if "min_credits" in d and d["min_credits"] is not None:
            mc = u.int_in(d["min_credits"], 0, 300)
            if mc is None:
                return u.inv(tid, "bad_field")
            min_cr = mc
        recs = []
        for s in students:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_field")
            sid = u.int_in(s.get("id"), 1, 999999)
            gpa = u.int_in(s.get("gpa"), 0, 400)
            cr = u.int_in(s.get("credits"), 0, 400)
            if sid is None or gpa is None or cr is None:
                return u.inv(tid, "bad_field")
            recs.append((sid, gpa, cr))
        ids = [r[0] for r in recs]
        if len(set(ids)) != len(ids):
            return u.inv(tid, "bad_field")
        elig = [r for r in recs if r[2] >= min_cr]
        elig.sort(key=lambda x: (-x[1], x[0]))
        n = len(elig)
        top5 = u.div_he(n * 5, 100)
        top10 = u.div_he(n * 10, 100)
        top20 = u.div_he(n * 20, 100)
        awards = []
        for idx, rec in enumerate(elig, 1):
            sid, gpa, cr = rec
            award = None
            if gpa >= 390 or idx <= top5:
                award = "summa"
            elif gpa >= 370 or idx <= top10:
                award = "magna"
            elif gpa >= 350 or idx <= top20:
                award = "cum"
            if award is not None:
                awards.append({"id": sid, "award": award})
        awards.sort(key=lambda x: x["id"])
        return {"task_id": tid, "status": "valid", "eligible": awards}

    def fn_render_lecture(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        missing = []
        if "links" not in d or d["links"] is None:
            missing.append("links")
        has_json = isinstance(d.get("rows"), list)
        has_csv = isinstance(d.get("rows_csv"), str)
        if has_json and has_csv:
            return u.inv(tid, "bad_field")
        if not has_json and not has_csv:
            if ("rows" not in d or d["rows"] is None) and ("rows_csv" not in d or d["rows_csv"] is None):
                missing.append("rows")
            else:
                return u.inv(tid, "bad_field")
        if missing:
            return u.need(tid, missing)
        links = d["links"]
        if not isinstance(links, list) or len(links) > 50:
            return u.inv(tid, "bad_field")
        allowed = {}
        for it in links:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_field")
            lec = u.str_id(it.get("lecture"))
            lab = u.str_id(it.get("lab"))
            if lec is None or lab is None:
                return u.inv(tid, "bad_field")
            if lec not in allowed:
                allowed[lec] = set()
            allowed[lec].add(lab)
        recs = []
        if has_json and d.get("rows") is not None:
            rows = d["rows"]
            if len(rows) > 50:
                return u.inv(tid, "bad_field")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_field")
                sid = u.int_in(r.get("student"), 1, 999999)
                lec = u.str_id(r.get("lecture"))
                lab = u.str_id(r.get("lab"))
                act = r.get("active")
                if sid is None or lec is None or lab is None or type(act) is not bool:
                    return u.inv(tid, "bad_field")
                recs.append((sid, lec, lab, act))
        else:
            rows = u.parse_csv(d["rows_csv"], ("student", "lecture", "lab", "active"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_field")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_field")
                sid = u.csv_int(row[0], 1, 999999)
                lec = u.str_id(row[1])
                lab = u.str_id(row[2])
                act = u.csv_bool(row[3])
                if sid is None or lec is None or lab is None or act is None:
                    return u.inv(tid, "bad_field")
                recs.append((sid, lec, lab, act))
        paired = 0
        unpaired = []
        for sid, lec, lab, act in recs:
            if lec in allowed:
                if act and lab in allowed[lec]:
                    paired += 1
                else:
                    unpaired.append(sid)
        return {"task_id": tid, "status": "valid", "paired": paired, "unpaired": sorted(unpaired)}

    def fn_render_lit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        missing = []
        if "bib_keys" not in d or d["bib_keys"] is None:
            missing.append("bib_keys")
        has_json = isinstance(d.get("matrix"), list)
        has_csv = isinstance(d.get("matrix_csv"), str)
        if has_json and has_csv:
            return u.inv(tid, "bad_field")
        if not has_json and not has_csv:
            if ("matrix" not in d or d["matrix"] is None) and ("matrix_csv" not in d or d["matrix_csv"] is None):
                missing.append("matrix")
            else:
                return u.inv(tid, "bad_field")
        if missing:
            return u.need(tid, missing)
        bib_keys = d["bib_keys"]
        if not isinstance(bib_keys, list) or len(bib_keys) > 50:
            return u.inv(tid, "bad_field")
        keyset = set()
        for k in bib_keys:
            ks = u.str_id(k)
            if ks is None:
                return u.inv(tid, "bad_field")
            keyset.add(ks)
        designs = set()
        for x in ("rct", "cohort", "case_control", "meta_analysis", "cross_sectional"):
            designs.add(x)
        records = []
        if has_json and d.get("matrix") is not None:
            mat = d["matrix"]
            if len(mat) > 50:
                return u.inv(tid, "bad_field")
            for r in mat:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_field")
                key = u.str_id(r.get("key"))
                design = u.str_id(r.get("design"))
                nval = u.int_in(r.get("n"), 1, 1000000)
                if key is None or design is None or nval is None:
                    return u.inv(tid, "bad_field")
                if design not in designs or key not in keyset:
                    return u.inv(tid, "bad_field")
                records.append((key, design, nval))
        else:
            rows = u.parse_csv(d["matrix_csv"], ("key", "design", "n"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_field")
            for row in rows:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_field")
                key = u.str_id(row[0])
                design = u.str_id(row[1])
                nval = u.csv_int(row[2], 1, 1000000)
                if key is None or design is None or nval is None:
                    return u.inv(tid, "bad_field")
                if design not in designs or key not in keyset:
                    return u.inv(tid, "bad_field")
                records.append((key, design, nval))
        total_n = 0
        for rec in records:
            total_n += rec[2]
        return {"task_id": tid, "status": "valid", "rows": len(records), "n_total": total_n}

    def fn_render_degree(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("total", "upper", "res", "core", "core_req", "gpa")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        total = u.int_in(d["total"], 0, 400)
        upper = u.int_in(d["upper"], 0, 400)
        res = u.int_in(d["res"], 0, 400)
        core = u.int_in(d["core"], 0, 200)
        core_req = u.int_in(d["core_req"], 1, 200)
        gpa = u.int_in(d["gpa"], 0, 400)
        if total is None or upper is None or res is None or core is None or core_req is None or gpa is None:
            return u.inv(tid, "bad_field")
        c1 = total >= 120
        c2 = upper >= 40
        c3 = res >= 30
        c4 = core >= core_req
        c5 = gpa >= 200
        return {"task_id": tid, "status": "valid", "complete": bool(c1 and c2 and c3 and c4 and c5),
                "credit_ok": c1, "upper_ok": c2, "residency_ok": c3, "core_ok": c4, "gpa_ok": c5}

    RENDER_FNS = {
        "gov-edu-latex-ref-cite-lint": fn_render_latex,
        "gov-edu-latin-honors-residency": fn_render_honors,
        "gov-edu-lecture-lab-pairing-chk": fn_render_lecture,
        "gov-edu-lit-review-matrix-tie": fn_render_lit,
        "gov-edu-major-minor-degree-audit": fn_render_degree,
    }
    return RENDER_FNS


def _init_b1():
    def render_syllabus_assignments_ics(tid, d, u):
        import datetime
        import re
        req = ("c", "s", "e", "a")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = []
        for f in req:
            if f not in d or d[f] is None:
                miss.append(f)
            elif isinstance(d[f], str) and d[f].strip() == "":
                miss.append(f)
            elif isinstance(d[f], list) and len(d[f]) == 0:
                miss.append(f)
        if miss:
            return u.need(tid, sorted(miss))
        course = u.str_id(d.get("c"))
        if course is None:
            return u.inv(tid, "bad_course")
        sraw = d.get("s")
        eraw = d.get("e")
        if not isinstance(sraw, str) or not isinstance(eraw, str):
            return u.inv(tid, "bad_date")
        start = u.parse_date(sraw)
        end = u.parse_date(eraw)
        if start is None or end is None:
            return u.inv(tid, "bad_date")
        if end < start:
            return u.inv(tid, "bad_range")
        braw = d.get("b", "")
        if braw is None:
            braw = ""
        if not isinstance(braw, str):
            return u.inv(tid, "bad_break")
        breaks = set()
        if braw.strip() != "":
            for tok in braw.split(","):
                tok = tok.strip()
                if tok == "":
                    continue
                bd = u.parse_date(tok)
                if bd is None:
                    return u.inv(tid, "bad_break")
                breaks.add(bd)
        araw = d.get("a")
        if not isinstance(araw, list):
            return u.inv(tid, "bad_items")
        kinds = ("homework", "quiz", "lab", "midterm")
        parsed = []
        for it in araw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_item")
            n = u.str_id(it.get("n"))
            if n is None:
                return u.inv(tid, "bad_item")
            k = it.get("k")
            if not isinstance(k, str) or k not in kinds:
                return u.inv(tid, "bad_kind")
            dr = it.get("d")
            if not isinstance(dr, str):
                return u.inv(tid, "bad_due")
            if len(dr) != 19 or not dr.isascii():
                return u.inv(tid, "bad_due")
            if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$", dr) is None:
                return u.inv(tid, "bad_due")
            try:
                due = datetime.datetime.strptime(dr, "%Y-%m-%dT%H:%M:%S")
            except Exception:
                return u.inv(tid, "bad_due")
            if due.date() < start or due.date() > end:
                return u.inv(tid, "bad_due_range")
            parsed.append((due, n, k))
        parsed.sort(key=lambda x: (x[0], x[1], x[2]))
        included = []
        for due, n, k in parsed:
            if due.date() not in breaks:
                included.append((due, n, k))
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz//edu//EN", "CALSCALE:GREGORIAN"]
        events = []
        for i, (due, n, k) in enumerate(included):
            sn = n.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", " ").replace("\n", " ")
            dts = due.strftime("%Y%m%dT%H%M%S")
            dte = (due + datetime.timedelta(minutes=30)).strftime("%Y%m%dT%H%M%S")
            uid = course + "-" + str(i) + "-" + dts + "@edu"
            lines.extend(["BEGIN:VEVENT", "UID:" + uid, "DTSTAMP:" + dts + "Z", "DTSTART:" + dts, "DTEND:" + dte, "SUMMARY:" + sn, "END:VEVENT"])
            events.append({"title": n, "kind": k, "due": due.strftime("%Y-%m-%dT%H:%M:%S")})
        lines.append("END:VCALENDAR")
        ics = "\r\n".join(lines) + "\r\n"
        return {"task_id": tid, "status": "valid", "course": course, "events": events, "ics": ics}

    def render_syllabus_policy_extract(tid, d, u):
        req = ("c", "m", "x", "l")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = []
        for f in req:
            if f not in d or d[f] is None:
                miss.append(f)
            elif isinstance(d[f], str) and d[f].strip() == "":
                miss.append(f)
            elif isinstance(d[f], list) and len(d[f]) == 0:
                miss.append(f)
        if miss:
            return u.need(tid, sorted(miss))
        course = u.str_id(d.get("c"))
        if course is None:
            return u.inv(tid, "bad_course")
        mraw = d.get("m")
        if not isinstance(mraw, list):
            return u.inv(tid, "bad_comp")
        comps = []
        seen = set()
        total = 0
        for it in mraw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_comp")
            n = u.str_id(it.get("n"))
            if n is None:
                return u.inv(tid, "bad_comp")
            if n in seen:
                return u.inv(tid, "bad_comp")
            seen.add(n)
            w = u.int_in(it.get("w"), 1, 100)
            if w is None:
                return u.inv(tid, "bad_weight")
            total += w
            comps.append({"name": n, "weight": w})
        if total != 100:
            return u.inv(tid, "bad_sum")
        comps.sort(key=lambda z: z["name"])
        xraw = d.get("x")
        if not isinstance(xraw, list):
            return u.inv(tid, "bad_cut")
        cuts = []
        seen_g = set()
        for it in xraw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_cut")
            g = u.str_id(it.get("g"))
            if g is None:
                return u.inv(tid, "bad_cut")
            if g in seen_g:
                return u.inv(tid, "bad_cut")
            seen_g.add(g)
            lo = u.int_in(it.get("lo"), 0, 100)
            hi = u.int_in(it.get("hi"), 0, 100)
            if lo is None or hi is None:
                return u.inv(tid, "bad_cut")
            if lo >= hi:
                return u.inv(tid, "bad_cut")
            cuts.append({"g": g, "lo": lo, "hi": hi})
        cuts.sort(key=lambda z: z["lo"])
        if len(cuts) == 0:
            return u.inv(tid, "bad_cut")
        if cuts[0]["lo"] != 0 or cuts[-1]["hi"] != 100:
            return u.inv(tid, "bad_cut")
        for i in range(1, len(cuts)):
            if cuts[i - 1]["hi"] != cuts[i]["lo"]:
                return u.inv(tid, "bad_cut")
        late = d.get("l")
        if not isinstance(late, str):
            return u.inv(tid, "bad_late")
        cuts_out = [{"grade": c["g"], "lo": c["lo"], "hi": c["hi"]} for c in cuts]
        return {"task_id": tid, "status": "valid", "course": course, "components": comps, "cutoffs": cuts_out, "late_rule": late}

    def render_ta_grader_hour_balance(tid, d, u):
        req = ("r", "s", "t")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = []
        for f in req:
            if f not in d or d[f] is None:
                miss.append(f)
            elif isinstance(d[f], str) and d[f].strip() == "":
                miss.append(f)
            elif isinstance(d[f], list) and len(d[f]) == 0:
                miss.append(f)
        if miss:
            return u.need(tid, sorted(miss))
        ratio = u.int_in(d.get("r"), 1, 1000)
        if ratio is None:
            return u.inv(tid, "bad_ratio")
        sraw = d.get("s")
        if not isinstance(sraw, list):
            return u.inv(tid, "bad_section")
        secs = []
        seen_s = set()
        for it in sraw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_section")
            sid = u.str_id(it.get("id"))
            if sid is None:
                return u.inv(tid, "bad_section")
            if sid in seen_s:
                return u.inv(tid, "bad_section")
            seen_s.add(sid)
            n = u.int_in(it.get("n"), 1, 100000)
            if n is None:
                return u.inv(tid, "bad_section")
            need = (n + ratio - 1) // ratio
            secs.append({"id": sid, "students": n, "needed": need})
        traw = d.get("t")
        if not isinstance(traw, list):
            return u.inv(tid, "bad_ta")
        tas = []
        seen_t = set()
        for it in traw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_ta")
            tname = u.str_id(it.get("id"))
            if tname is None:
                return u.inv(tid, "bad_ta")
            if tname in seen_t:
                return u.inv(tid, "bad_ta")
            seen_t.add(tname)
            cap = u.int_in(it.get("cap"), 1, 1000)
            if cap is None:
                return u.inv(tid, "bad_ta")
            x = it.get("x", "")
            if x is None:
                x = ""
            if not isinstance(x, str):
                return u.inv(tid, "bad_ta")
            conflicts = set()
            if x.strip() != "":
                for tok in x.split(","):
                    tok = tok.strip()
                    if tok == "":
                        continue
                    if tok not in seen_s:
                        return u.inv(tid, "bad_conflict")
                    conflicts.add(tok)
            tas.append({"id": tname, "cap": cap, "load": 0, "conf": conflicts})
        secs_sorted = sorted(secs, key=lambda z: z["id"])
        tas_sorted = sorted(tas, key=lambda z: z["id"])
        assign = {}
        for s in secs_sorted:
            sid = s["id"]
            rem = s["needed"]
            while rem > 0:
                best = None
                for t in tas_sorted:
                    if sid in t["conf"]:
                        continue
                    if t["load"] >= t["cap"]:
                        continue
                    if best is None or t["load"] < best["load"] or (t["load"] == best["load"] and t["id"] < best["id"]):
                        best = t
                if best is None:
                    return u.inv(tid, "no_cover")
                best["load"] += 1
                key = (sid, best["id"])
                assign[key] = assign.get(key, 0) + 1
                rem -= 1
        assignments = []
        for key in sorted(assign.keys()):
            assignments.append({"section": key[0], "ta": key[1], "hours": assign[key]})
        loads_out = [{"ta": t["id"], "load": t["load"], "cap": t["cap"]} for t in tas_sorted]
        return {"task_id": tid, "status": "valid", "ratio": ratio, "sections": secs_sorted, "assignments": assignments, "loads": loads_out}

    def render_term_pattern_session_ics(tid, d, u):
        import datetime
        import re
        req = ("c", "s", "r", "p", "a", "z")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = []
        for f in req:
            if f not in d or d[f] is None:
                miss.append(f)
            elif isinstance(d[f], str) and d[f].strip() == "":
                miss.append(f)
            elif isinstance(d[f], list) and len(d[f]) == 0:
                miss.append(f)
        if miss:
            return u.need(tid, sorted(miss))
        course = u.str_id(d.get("c"))
        if course is None:
            return u.inv(tid, "bad_course")
        sraw = d.get("s")
        rraw = d.get("r")
        if not isinstance(sraw, str) or not isinstance(rraw, str):
            return u.inv(tid, "bad_date")
        start = u.parse_date(sraw)
        reading = u.parse_date(rraw)
        if start is None or reading is None:
            return u.inv(tid, "bad_date")
        if reading <= start or (reading - start).days > 14:
            return u.inv(tid, "bad_range")
        hraw = d.get("h", "")
        if hraw is None:
            hraw = ""
        if not isinstance(hraw, str):
            return u.inv(tid, "bad_holiday")
        holidays = set()
        if hraw.strip() != "":
            for tok in hraw.split(","):
                tok = tok.strip()
                if tok == "":
                    continue
                hd = u.parse_date(tok)
                if hd is None:
                    return u.inv(tid, "bad_holiday")
                holidays.add(hd)
        p = d.get("p")
        if not isinstance(p, str) or p == "":
            return u.inv(tid, "bad_pattern")
        daymap = {"M": 0, "T": 1, "W": 2, "R": 3, "F": 4, "S": 5, "U": 6}
        pchars = set()
        for ch in p:
            if ch not in daymap or ch in pchars:
                return u.inv(tid, "bad_pattern")
            pchars.add(ch)
        araw = d.get("a")
        zraw = d.get("z")
        if not isinstance(araw, str) or not isinstance(zraw, str):
            return u.inv(tid, "bad_time")
        if len(araw) != 5 or len(zraw) != 5 or not araw.isascii() or not zraw.isascii():
            return u.inv(tid, "bad_time")
        if re.match(r"^\d{2}:\d{2}$", araw) is None or re.match(r"^\d{2}:\d{2}$", zraw) is None:
            return u.inv(tid, "bad_time")
        try:
            st = datetime.datetime.strptime(araw, "%H:%M").time()
            en = datetime.datetime.strptime(zraw, "%H:%M").time()
        except Exception:
            return u.inv(tid, "bad_time")
        if st >= en:
            return u.inv(tid, "bad_time")
        wraw = d.get("w", "")
        if wraw is None:
            wraw = ""
        if not isinstance(wraw, str):
            return u.inv(tid, "bad_swap")
        swaps = {}
        if wraw.strip() != "":
            for tok in wraw.split(","):
                tok = tok.strip()
                if tok == "":
                    continue
                if tok.count(":") != 1:
                    return u.inv(tid, "bad_swap")
                ds, dc = tok.split(":", 1)
                if len(dc) != 1 or dc not in daymap:
                    return u.inv(tid, "bad_swap")
                sd = u.parse_date(ds)
                if sd is None:
                    return u.inv(tid, "bad_swap")
                if sd < start or sd >= reading:
                    return u.inv(tid, "bad_swap")
                if sd in swaps:
                    return u.inv(tid, "bad_swap")
                swaps[sd] = dc
        dts_time = araw.replace(":", "") + "00"
        dte_time = zraw.replace(":", "") + "00"
        invmap = {0: "M", 1: "T", 2: "W", 3: "R", 4: "F", 5: "S", 6: "U"}
        cur = start
        dates = []
        while cur < reading:
            if cur not in holidays:
                if cur in swaps:
                    take = swaps[cur] in pchars
                else:
                    take = invmap[cur.weekday()] in pchars
                if take:
                    dates.append(cur)
            cur = cur + datetime.timedelta(days=1)
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz//edu//EN", "CALSCALE:GREGORIAN"]
        sc = course.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", " ").replace("\n", " ")
        summary = sc + " class"
        for dd in dates:
            ymd = dd.strftime("%Y%m%d")
            uid = course + "-" + ymd + "@edu"
            lines.extend(["BEGIN:VEVENT", "UID:" + uid, "DTSTAMP:" + ymd + "T" + dts_time + "Z", "DTSTART:" + ymd + "T" + dts_time, "DTEND:" + ymd + "T" + dte_time, "SUMMARY:" + summary, "END:VEVENT"])
        lines.append("END:VCALENDAR")
        ics = "\r\n".join(lines) + "\r\n"
        date_out = [x.isoformat() for x in dates]
        return {"task_id": tid, "status": "valid", "course": course, "dates": date_out, "count": len(date_out), "ics": ics}

    def render_thesis_word_budget_qa(tid, d, u):
        import re
        req = ("s", "g")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = []
        for f in req:
            if f not in d or d[f] is None:
                miss.append(f)
            elif isinstance(d[f], str) and d[f].strip() == "":
                miss.append(f)
            elif isinstance(d[f], list) and len(d[f]) == 0:
                miss.append(f)
        if miss:
            return u.need(tid, sorted(miss))
        sraw = d.get("s")
        if not isinstance(sraw, list):
            return u.inv(tid, "bad_section")
        secmap = {}
        for it in sraw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_section")
            n = u.str_id(it.get("n"))
            if n is None:
                return u.inv(tid, "bad_section")
            if n in secmap:
                return u.inv(tid, "bad_section")
            txt = it.get("t")
            if not isinstance(txt, str):
                return u.inv(tid, "bad_text")
            secmap[n] = txt
        graw = d.get("g")
        if not isinstance(graw, list):
            return u.inv(tid, "bad_target")
        targets = []
        seen_g = set()
        for it in graw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_target")
            n = u.str_id(it.get("n"))
            if n is None:
                return u.inv(tid, "bad_target")
            if n in seen_g:
                return u.inv(tid, "bad_target")
            seen_g.add(n)
            if n not in secmap:
                return u.inv(tid, "bad_target")
            lo = u.int_in(it.get("lo"), 0, 1000000)
            hi = u.int_in(it.get("hi"), 0, 1000000)
            if lo is None or hi is None:
                return u.inv(tid, "bad_target")
            if lo > hi:
                return u.inv(tid, "bad_range")
            targets.append({"name": n, "min": lo, "max": hi})
        targets.sort(key=lambda z: z["name"])
        bib = {"bibliography", "references", "works cited"}
        wpat = re.compile(r"[A-Za-z0-9]+(?:['\-][A-Za-z0-9]+)*")
        out = []
        totw = 0
        totmin = 0
        totmax = 0
        for tg in targets:
            name = tg["name"]
            txt = secmap[name]
            if name.strip().lower() in bib:
                wc = 0
            else:
                parts = txt.split("```")
                cleaned = " ".join(parts[0::2])
                wc = len(wpat.findall(cleaned))
            lo = tg["min"]
            hi = tg["max"]
            if wc < lo:
                var = wc - lo
                stat = "below"
            elif wc > hi:
                var = wc - hi
                stat = "above"
            else:
                var = 0
                stat = "within"
            out.append({"name": name, "words": wc, "min": lo, "max": hi, "variance": var, "status": stat})
            totw += wc
            totmin += lo
            totmax += hi
        if totw < totmin:
            tvar = totw - totmin
            tstat = "below"
        elif totw > totmax:
            tvar = totw - totmax
            tstat = "above"
        else:
            tvar = 0
            tstat = "within"
        return {"task_id": tid, "status": "valid", "sections": out, "total": {"words": totw, "min": totmin, "max": totmax, "variance": tvar, "status": tstat}}

    RENDER_FNS = {
        "gov-edu-syllabus-assignments-ics": render_syllabus_assignments_ics,
        "gov-edu-syllabus-policy-extract": render_syllabus_policy_extract,
        "gov-edu-ta-grader-hour-balance": render_ta_grader_hour_balance,
        "gov-edu-term-pattern-session-ics": render_term_pattern_session_ics,
        "gov-edu-thesis-word-budget-qa": render_thesis_word_budget_qa,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_transcript(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        term = d.get("term")
        courses = d.get("courses")
        missing = []
        if term is None or (isinstance(term, str) and term == ""):
            missing.append("term")
        if courses is None or (isinstance(courses, list) and len(courses) == 0):
            missing.append("courses")
        if missing:
            return u.need(tid, missing)
        term_id = u.str_id(term, 40)
        if term_id is None or not isinstance(courses, list):
            return u.inv(tid, "bad_field")
        grades = {"A": 40, "A-": 37, "B+": 33, "B": 30, "B-": 27, "C+": 23, "C": 20, "C-": 17, "D+": 13, "D": 10, "D-": 7, "F": 0}
        chosen = {}
        order = []
        for item in courses:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_field")
            cid = u.str_id(item.get("course"), 20)
            cr = u.int_in(item.get("credits"), 0, 30)
            g = item.get("grade")
            rep = item.get("repeat", False)
            if cid is None or cr is None or not isinstance(g, str) or g not in grades or not isinstance(rep, bool):
                return u.inv(tid, "bad_field")
            key = cid.upper()
            gp = grades[g]
            if key not in chosen:
                chosen[key] = (gp, cr)
                order.append(key)
            elif gp >= chosen[key][0]:
                chosen[key] = (gp, cr)
        attempted = 0
        earned = 0
        qp10 = 0
        for key in order:
            gp, cr = chosen[key]
            attempted += cr
            qp10 += cr * gp
            if gp > 0:
                earned += cr
        g4 = u.div_he(qp10 * 1000, attempted) if attempted > 0 else 0
        gpa = str(g4 // 10000) + "." + str(g4 % 10000).zfill(4)
        return {"task_id": tid, "status": "valid", "term": term_id, "attempted_hours": attempted, "earned_hours": earned, "quality_points_x10": qp10, "gpa_4dec": gpa, "courses_counted": len(order)}

    def fn_render_transfer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        mg = d.get("min_grade")
        cap = d.get("cap")
        src_j = d.get("courses")
        src_c = d.get("courses_csv")
        missing = []
        if mg is None or (isinstance(mg, str) and mg == ""):
            missing.append("min_grade")
        if cap is None:
            missing.append("cap")
        if missing:
            return u.need(tid, missing)
        has_c = src_c is not None and not (isinstance(src_c, str) and src_c == "")
        has_j = src_j is not None and not (isinstance(src_j, list) and len(src_j) == 0)
        if not has_c and not has_j:
            return u.need(tid, ["courses"])
        if not isinstance(mg, str) or mg not in ("C", "C-"):
            return u.inv(tid, "bad_field")
        capv = u.int_in(cap, 0, 64)
        if capv is None:
            return u.inv(tid, "bad_field")
        grades = {"A": 40, "A-": 37, "B+": 33, "B": 30, "B-": 27, "C+": 23, "C": 20, "C-": 17, "D+": 13, "D": 10, "D-": 7, "F": 0}
        rows = []
        if has_c:
            if not isinstance(src_c, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(src_c, ("course", "credits", "grade", "equiv", "cc"), 50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_field")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 5 or not isinstance(r[0], str) or not isinstance(r[2], str) or not isinstance(r[3], str):
                    return u.inv(tid, "bad_field")
                cid = u.str_id(r[0].strip(), 20)
                cr = u.csv_int(r[1], 0, 30)
                g = r[2].strip()
                eq = u.str_id(r[3].strip(), 20)
                cc = u.csv_bool(r[4])
                if cid is None or cr is None or g not in grades or eq is None or cc is None:
                    return u.inv(tid, "bad_field")
                rows.append((cr, g, cc))
        else:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_field")
            for item in src_j:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_field")
                cid = u.str_id(item.get("course"), 20)
                cr = u.int_in(item.get("credits"), 0, 30)
                g = item.get("grade")
                eq = u.str_id(item.get("equiv"), 20)
                cc = item.get("cc", False)
                if cid is None or cr is None or not isinstance(g, str) or g not in grades or eq is None or not isinstance(cc, bool):
                    return u.inv(tid, "bad_field")
                rows.append((cr, g, cc))
        th = grades[mg]
        ac = 0
        ccsum = 0
        n = 0
        xg = 0
        xc = 0
        for cr, g, cc in rows:
            if grades[g] < th:
                xg += 1
                continue
            if cc:
                if ccsum + cr > capv:
                    xc += 1
                    continue
                ccsum += cr
            ac += cr
            n += 1
        return {"task_id": tid, "status": "valid", "min_grade": mg, "cap": capv, "accepted_courses": n, "accepted_credits": ac, "cc_credits": ccsum, "excluded_grade": xg, "excluded_cap": xc}

    def fn_render_tuition(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        term = d.get("term")
        tuition = d.get("tuition_cents")
        src_j = d.get("students")
        src_c = d.get("students_csv")
        missing = []
        if term is None or (isinstance(term, str) and term == ""):
            missing.append("term")
        if tuition is None:
            missing.append("tuition_cents")
        if missing:
            return u.need(tid, missing)
        has_c = src_c is not None and not (isinstance(src_c, str) and src_c == "")
        has_j = src_j is not None and not (isinstance(src_j, list) and len(src_j) == 0)
        if not has_c and not has_j:
            return u.need(tid, ["students"])
        term_id = u.str_id(term, 40)
        tuit = u.int_in(tuition, 0, 100000000)
        if term_id is None or tuit is None:
            return u.inv(tid, "bad_field")
        rows = []
        if has_c:
            if not isinstance(src_c, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(src_c, ("student", "grant_cents", "waiver_cents"), 50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_field")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 3 or not isinstance(r[0], str):
                    return u.inv(tid, "bad_field")
                sid = u.str_id(r[0].strip(), 40)
                g = u.csv_int(r[1], 0, 100000000)
                w = u.csv_int(r[2], 0, 100000000)
                if sid is None or g is None or w is None:
                    return u.inv(tid, "bad_field")
                rows.append((g, w))
        else:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_field")
            for item in src_j:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_field")
                sid = u.str_id(item.get("student"), 40)
                g = u.int_in(item.get("grant_cents"), 0, 100000000)
                w = u.int_in(item.get("waiver_cents"), 0, 100000000)
                if sid is None or g is None or w is None:
                    return u.inv(tid, "bad_field")
                rows.append((g, w))
        count = len(rows)
        gross = count * tuit
        grants = 0
        waivers = 0
        for g, w in rows:
            grants += g
            waivers += w
        aid = grants + waivers
        net = gross - aid
        bps = u.div_he(aid * 10000, gross) if gross > 0 else 0
        return {"task_id": tid, "status": "valid", "term": term_id, "students": count, "gross_tuition_cents": gross, "grant_cents": grants, "waiver_cents": waivers, "unfunded_aid_cents": aid, "discount_bps": bps, "net_tuition_cents": net}

    def fn_render_tutor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        date = d.get("date")
        open_min = d.get("open_min")
        close_min = d.get("close_min")
        tutors = d.get("tutors")
        requests = d.get("requests")
        missing = []
        if date is None or (isinstance(date, str) and date == ""):
            missing.append("date")
        if open_min is None:
            missing.append("open_min")
        if close_min is None:
            missing.append("close_min")
        if tutors is None or (isinstance(tutors, list) and len(tutors) == 0):
            missing.append("tutors")
        if requests is None or (isinstance(requests, list) and len(requests) == 0):
            missing.append("requests")
        if missing:
            return u.need(tid, missing)
        dt = u.parse_date(date)
        om = u.int_in(open_min, 0, 1440)
        cm = u.int_in(close_min, 0, 1440)
        if dt is None or om is None or cm is None or om >= cm:
            return u.inv(tid, "bad_field")
        if not isinstance(tutors, list) or not isinstance(requests, list):
            return u.inv(tid, "bad_field")
        tlist = []
        for item in tutors:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_field")
            tuid = u.str_id(item.get("id"), 20)
            ts = u.int_in(item.get("start"), 0, 1440)
            te = u.int_in(item.get("end"), 0, 1440)
            raw = item.get("subjects")
            subs = set()
            if isinstance(raw, str):
                for s in raw.split(","):
                    sn = u.str_id(s.strip(), 20)
                    if sn is None:
                        return u.inv(tid, "bad_field")
                    subs.add(sn.upper())
            elif isinstance(raw, list) and len(raw) > 0:
                for s in raw:
                    if not isinstance(s, str):
                        return u.inv(tid, "bad_field")
                    sn = u.str_id(s.strip(), 20)
                    if sn is None:
                        return u.inv(tid, "bad_field")
                    subs.add(sn.upper())
            else:
                return u.inv(tid, "bad_field")
            if tuid is None or ts is None or te is None or ts >= te or len(subs) == 0:
                return u.inv(tid, "bad_field")
            tlist.append((tuid, subs, ts, te))
        rlist = []
        for item in requests:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_field")
            sid = u.str_id(item.get("student"), 20)
            course = u.str_id(item.get("course"), 20)
            rs = u.int_in(item.get("start"), 0, 1440)
            re_ = u.int_in(item.get("end"), 0, 1440)
            if sid is None or course is None or rs is None or re_ is None or rs >= re_:
                return u.inv(tid, "bad_field")
            rlist.append((sid, course, rs, re_))
        t_assign = {}
        s_assign = {}
        sessions = []
        unassigned = 0
        for sid, course, rs, re_ in rlist:
            matched = None
            if rs >= om and re_ <= cm:
                for tuid, subs, ts, te in tlist:
                    if course.upper() not in subs or rs < ts or re_ > te:
                        continue
                    bad = False
                    for a, b in t_assign.get(tuid, []):
                        if rs < b and a < re_:
                            bad = True
                            break
                    if bad:
                        continue
                    for a, b in s_assign.get(sid, []):
                        if rs < b and a < re_:
                            bad = True
                            break
                    if bad:
                        continue
                    matched = tuid
                    break
            if matched is None:
                unassigned += 1
            else:
                t_assign.setdefault(matched, []).append((rs, re_))
                s_assign.setdefault(sid, []).append((rs, re_))
                sessions.append({"student": sid, "tutor": matched, "course": course, "start": rs, "end": re_})
        return {"task_id": tid, "status": "valid", "date": dt.isoformat(), "sessions": sessions, "assigned": len(sessions), "unassigned": unassigned}

    def fn_render_vocab(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        text = d.get("text")
        known = d.get("known")
        n = d.get("n")
        missing = []
        if text is None or (isinstance(text, str) and text == ""):
            missing.append("text")
        if known is None:
            missing.append("known")
        if n is None:
            missing.append("n")
        if missing:
            return u.need(tid, missing)
        if not isinstance(text, str) or not isinstance(known, list):
            return u.inv(tid, "bad_field")
        nv = u.int_in(n, 1, 100)
        if nv is None:
            return u.inv(tid, "bad_field")
        kset = set()
        for w in known:
            if not isinstance(w, str):
                return u.inv(tid, "bad_field")
            kw = u.str_id(w.strip(), 60)
            if kw is None:
                return u.inv(tid, "bad_field")
            kset.add(kw.lower())
        def lemma(w):
            if len(w) > 4 and w.endswith("ies"):
                return w[:-3] + "y"
            if len(w) > 4 and w.endswith("es"):
                return w[:-2]
            if len(w) > 4 and w.endswith("ing"):
                w = w[:-3]
                if len(w) > 2 and w[-1] == w[-2] and w[-1] not in "lsz":
                    w = w[:-1]
                return w
            if len(w) > 3 and w.endswith("ed"):
                w = w[:-2]
                if len(w) > 2 and w[-1] == w[-2] and w[-1] not in "lsz":
                    w = w[:-1]
                return w
            if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
                return w[:-1]
            return w
        counts = {}
        for tok in re.findall(r"[^\W\d_]+", text.lower(), re.UNICODE):
            lem = lemma(tok)
            if lem in kset:
                continue
            counts[lem] = counts.get(lem, 0) + 1
        ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        deck = []
        for i in range(min(nv, len(ranked))):
            deck.append({"lemma": ranked[i][0], "count": ranked[i][1]})
        return {"task_id": tid, "status": "valid", "deck": deck, "unknown_unique": len(counts), "requested": nv}

    RENDER_FNS = {
        "gov-edu-transcript-repeat-gpa-tie": fn_render_transcript,
        "gov-edu-transfer-articulation-map": fn_render_transfer,
        "gov-edu-tuition-discount-cohort": fn_render_tuition,
        "gov-edu-tutor-center-slot-match": fn_render_tutor,
        "gov-edu-vocab-iplus1-study-batch": fn_render_vocab,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_study_plan(tid, d, u):
        def inv(code):
            return u.inv(tid, code)

        if not isinstance(d, dict):
            return inv("bad_input")
        req = ("start_date", "exam_date", "topics", "daily_hours")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        allowed = {"start_date", "exam_date", "topics", "daily_hours"}
        for k in d:
            if k not in allowed:
                return inv("unknown_field")
        start = u.parse_date(d["start_date"])
        exam = u.parse_date(d["exam_date"])
        if start is None or exam is None:
            return inv("bad_date")
        if start >= exam:
            return inv("bad_date_range")
        raw_topics = d["topics"]
        if not isinstance(raw_topics, list) or len(raw_topics) < 1 or len(raw_topics) > 10:
            return inv("bad_topics")
        topics = []
        for item in raw_topics:
            if not isinstance(item, str):
                return inv("bad_topics")
            name = u.str_id(item, 40)
            if name is None:
                return inv("bad_topics")
            topics.append(name)
        seen = set()
        for name in topics:
            if name in seen:
                return inv("duplicate_topic")
            seen.add(name)
        dh = u.int_in(d["daily_hours"], 1, 12)
        if dh is None:
            return inv("bad_daily_hours")
        from datetime import timedelta
        offsets = (0, 1, 3, 7, 14)
        kinds = ("learn", "review_1d", "review_3d", "review_7d", "review_14d")
        loads = {}
        rows = []
        for topic in topics:
            cur = start
            placed = False
            steps = 0
            while cur + timedelta(days=14) < exam and steps < 2000:
                days = [cur + timedelta(days=o) for o in offsets]
                ok = True
                for day in days:
                    if loads.get(day, 0) + 1 > dh:
                        ok = False
                        break
                if ok:
                    for i in range(5):
                        day = days[i]
                        loads[day] = loads.get(day, 0) + 1
                        rows.append({"date": day.isoformat(), "topic": topic, "kind": kinds[i]})
                    placed = True
                    break
                cur = cur + timedelta(days=1)
                steps += 1
            if not placed:
                return inv("no_feasible_schedule")
        rows.sort(key=lambda r: (r["date"], r["topic"], r["kind"]))
        day_rows = [{"date": day.isoformat(), "hours": loads[day]} for day in sorted(loads)]
        return {
            "task_id": tid,
            "status": "valid",
            "schedule": rows,
            "days": day_rows,
            "total_hours": len(rows),
            "topic_count": len(topics),
        }

    RENDER_FNS = {
        "study-plan-spaced-rep": fn_render_study_plan,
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
