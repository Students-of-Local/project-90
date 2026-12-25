#!/usr/bin/env python3
"""Clean-room independent verifier for gov-edu-latex-ref-cite-lint."""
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
    def fn_check_latex(tid, d, u):
        import re as _re
        if type(d) is not dict:
            return u.inv(tid, "bad_field")
        lacking = [k for k in ("tex", "bib") if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        tex_src, bib_src = d["tex"], d["bib"]
        if type(tex_src) is not str or type(bib_src) is not str:
            return u.inv(tid, "bad_field")
        if len(tex_src) > 1000 or len(bib_src) > 1000:
            return u.inv(tid, "bad_field")
        defined_labels = set()
        used_refs = set()
        used_cites = set()
        pos = 0
        tlen = len(tex_src)
        while pos < tlen:
            if tex_src[pos] != "\\":
                pos += 1
                continue
            if pos + 1 < tlen and tex_src[pos + 1] == "$":
                pos += 2
                continue
            matched_cmd = None
            for cmd in ("\\label{", "\\eqref{", "\\ref{", "\\cite{"):
                if tex_src.startswith(cmd, pos):
                    matched_cmd = cmd
                    break
            if matched_cmd is None:
                pos += 1
                continue
            close_idx = tex_src.find("}", pos + len(matched_cmd))
            if close_idx < 0:
                return u.inv(tid, "bad_field")
            body = tex_src[pos + len(matched_cmd):close_idx]
            if matched_cmd == "\\label{":
                tok = body.strip()
                if tok:
                    defined_labels.add(tok)
            elif matched_cmd in ("\\ref{", "\\eqref{"):
                tok = body.strip()
                if tok:
                    used_refs.add(tok)
            else:
                for piece in body.split(","):
                    tok = piece.strip()
                    if tok:
                        used_cites.add(tok)
            pos = close_idx + 1
        bib_entries = set()
        for m in _re.finditer(r"@[^{]*\{([^,}\s]+)", bib_src):
            tok = m.group(1).strip()
            if tok:
                bib_entries.add(tok)
        math_state = None
        delims_ok = True
        idx = 0
        while idx < tlen:
            if tex_src[idx] == "\\":
                idx += 2 if (idx + 1 < tlen and tex_src[idx + 1] == "$") else 1
                continue
            if tex_src[idx] == "$":
                is_double = (idx + 1 < tlen and tex_src[idx + 1] == "$")
                kind = "display" if is_double else "inline"
                if math_state is None:
                    math_state = kind
                elif math_state == kind:
                    math_state = None
                else:
                    delims_ok = False
                    break
                idx += 2 if is_double else 1
                continue
            idx += 1
        if math_state is not None:
            delims_ok = False
        if delims_ok:
            env_stack = []
            idx = 0
            while idx < tlen:
                if tex_src[idx] == "\\":
                    if tex_src.startswith("\\begin{", idx):
                        end_i = tex_src.find("}", idx + 7)
                        if end_i < 0:
                            delims_ok = False
                            break
                        ename = tex_src[idx + 7:end_i].strip()
                        if not ename:
                            delims_ok = False
                            break
                        env_stack.append(ename)
                        idx = end_i + 1
                        continue
                    if tex_src.startswith("\\end{", idx):
                        end_i = tex_src.find("}", idx + 5)
                        if end_i < 0:
                            delims_ok = False
                            break
                        ename = tex_src[idx + 5:end_i].strip()
                        if not env_stack or env_stack[-1] != ename:
                            delims_ok = False
                            break
                        env_stack.pop()
                        idx = end_i + 1
                        continue
                idx += 1
            if env_stack:
                delims_ok = False
        return {
            "task_id": tid,
            "status": "valid",
            "undefined_refs": sorted(used_refs.difference(defined_labels)),
            "undefined_cites": sorted(used_cites.difference(bib_entries)),
            "delimiters_ok": delims_ok,
        }

    def fn_check_honors(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_field")
        if "students" not in d or d["students"] is None:
            return u.need(tid, ["students"])
        roster = d["students"]
        if type(roster) is not list or len(roster) > 50:
            return u.inv(tid, "bad_field")
        credit_floor = 60
        if "min_credits" in d and d["min_credits"] is not None:
            parsed_floor = u.int_in(d["min_credits"], 0, 300)
            if parsed_floor is None:
                return u.inv(tid, "bad_field")
            credit_floor = parsed_floor
        seen_ids = set()
        qualified = []
        for entry in roster:
            if type(entry) is not dict:
                return u.inv(tid, "bad_field")
            st_id = u.int_in(entry.get("id"), 1, 999999)
            st_gpa = u.int_in(entry.get("gpa"), 0, 400)
            st_cr = u.int_in(entry.get("credits"), 0, 400)
            if st_id is None or st_gpa is None or st_cr is None or st_id in seen_ids:
                return u.inv(tid, "bad_field")
            seen_ids.add(st_id)
            if st_cr >= credit_floor:
                qualified.append((st_gpa, st_id))
        qualified.sort(key=lambda pair: (-pair[0], pair[1]))
        count = len(qualified)
        cut_summa = u.div_he(count * 5, 100)
        cut_magna = u.div_he(count * 10, 100)
        cut_cum = u.div_he(count * 20, 100)
        honors_by_id = {}
        for rank, (st_gpa, st_id) in enumerate(qualified, start=1):
            if st_gpa >= 390 or rank <= cut_summa:
                honors_by_id[st_id] = "summa"
            elif st_gpa >= 370 or rank <= cut_magna:
                honors_by_id[st_id] = "magna"
            elif st_gpa >= 350 or rank <= cut_cum:
                honors_by_id[st_id] = "cum"
        return {
            "task_id": tid,
            "status": "valid",
            "eligible": [{"id": k, "award": honors_by_id[k]} for k in sorted(honors_by_id)],
        }

    def fn_check_lecture(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_field")
        lacking = []
        if "links" not in d or d["links"] is None:
            lacking.append("links")
        json_ok = type(d.get("rows")) is list
        csv_ok = type(d.get("rows_csv")) is str
        if json_ok and csv_ok:
            return u.inv(tid, "bad_field")
        if not json_ok and not csv_ok:
            if d.get("rows") is None and d.get("rows_csv") is None:
                lacking.append("rows")
            else:
                return u.inv(tid, "bad_field")
        if lacking:
            return u.need(tid, lacking)
        raw_links = d["links"]
        if type(raw_links) is not list or len(raw_links) > 50:
            return u.inv(tid, "bad_field")
        lec_to_labs = {}
        for pair in raw_links:
            if type(pair) is not dict:
                return u.inv(tid, "bad_field")
            lec_id = u.str_id(pair.get("lecture"))
            lab_id = u.str_id(pair.get("lab"))
            if lec_id is None or lab_id is None:
                return u.inv(tid, "bad_field")
            lec_to_labs.setdefault(lec_id, set()).add(lab_id)
        enrollments = []
        if json_ok:
            jrows = d["rows"]
            if len(jrows) > 50:
                return u.inv(tid, "bad_field")
            for item in jrows:
                if type(item) is not dict:
                    return u.inv(tid, "bad_field")
                st_id = u.int_in(item.get("student"), 1, 999999)
                lec_id = u.str_id(item.get("lecture"))
                lab_id = u.str_id(item.get("lab"))
                is_act = item.get("active")
                if st_id is None or lec_id is None or lab_id is None or type(is_act) is not bool:
                    return u.inv(tid, "bad_field")
                enrollments.append((st_id, lec_id, lab_id, is_act))
        else:
            parsed = u.parse_csv(d["rows_csv"], ("student", "lecture", "lab", "active"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_field")
            for cols in parsed:
                if type(cols) is not list or len(cols) != 4:
                    return u.inv(tid, "bad_field")
                st_id = u.csv_int(cols[0], 1, 999999)
                lec_id = u.str_id(cols[1])
                lab_id = u.str_id(cols[2])
                is_act = u.csv_bool(cols[3])
                if st_id is None or lec_id is None or lab_id is None or is_act is None:
                    return u.inv(tid, "bad_field")
                enrollments.append((st_id, lec_id, lab_id, is_act))
        paired_cnt = 0
        unpaired_ids = []
        for st_id, lec_id, lab_id, is_act in enrollments:
            labs = lec_to_labs.get(lec_id)
            if labs is None:
                continue
            if is_act and lab_id in labs:
                paired_cnt += 1
            else:
                unpaired_ids.append(st_id)
        return {
            "task_id": tid,
            "status": "valid",
            "paired": paired_cnt,
            "unpaired": sorted(unpaired_ids),
        }

    def fn_check_lit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_field")
        lacking = []
        if "bib_keys" not in d or d["bib_keys"] is None:
            lacking.append("bib_keys")
        json_ok = type(d.get("matrix")) is list
        csv_ok = type(d.get("matrix_csv")) is str
        if json_ok and csv_ok:
            return u.inv(tid, "bad_field")
        if not json_ok and not csv_ok:
            if d.get("matrix") is None and d.get("matrix_csv") is None:
                lacking.append("matrix")
            else:
                return u.inv(tid, "bad_field")
        if lacking:
            return u.need(tid, lacking)
        raw_keys = d["bib_keys"]
        if type(raw_keys) is not list or len(raw_keys) > 50:
            return u.inv(tid, "bad_field")
        valid_bib = set()
        for item in raw_keys:
            bkey = u.str_id(item)
            if bkey is None:
                return u.inv(tid, "bad_field")
            valid_bib.add(bkey)
        valid_designs = frozenset(("rct", "cohort", "case_control", "meta_analysis", "cross_sectional"))
        sample_sizes = []
        if json_ok:
            mat = d["matrix"]
            if len(mat) > 50:
                return u.inv(tid, "bad_field")
            for row in mat:
                if type(row) is not dict:
                    return u.inv(tid, "bad_field")
                bkey = u.str_id(row.get("key"))
                des = u.str_id(row.get("design"))
                sz = u.int_in(row.get("n"), 1, 1000000)
                if bkey is None or des is None or sz is None or bkey not in valid_bib or des not in valid_designs:
                    return u.inv(tid, "bad_field")
                sample_sizes.append(sz)
        else:
            parsed = u.parse_csv(d["matrix_csv"], ("key", "design", "n"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_field")
            for cols in parsed:
                if type(cols) is not list or len(cols) != 3:
                    return u.inv(tid, "bad_field")
                bkey = u.str_id(cols[0])
                des = u.str_id(cols[1])
                sz = u.csv_int(cols[2], 1, 1000000)
                if bkey is None or des is None or sz is None or bkey not in valid_bib or des not in valid_designs:
                    return u.inv(tid, "bad_field")
                sample_sizes.append(sz)
        return {
            "task_id": tid,
            "status": "valid",
            "rows": len(sample_sizes),
            "n_total": sum(sample_sizes),
        }

    def fn_check_degree(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_field")
        req_bounds = (
            ("total", 0, 400),
            ("upper", 0, 400),
            ("res", 0, 400),
            ("core", 0, 200),
            ("core_req", 1, 200),
            ("gpa", 0, 400),
        )
        lacking = [k for k, _, _ in req_bounds if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        vals = {}
        for k, lo, hi in req_bounds:
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals[k] = v
        credit_ok = vals["total"] >= 120
        upper_ok = vals["upper"] >= 40
        residency_ok = vals["res"] >= 30
        core_ok = vals["core"] >= vals["core_req"]
        gpa_ok = vals["gpa"] >= 200
        return {
            "task_id": tid,
            "status": "valid",
            "complete": all((credit_ok, upper_ok, residency_ok, core_ok, gpa_ok)),
            "credit_ok": credit_ok,
            "upper_ok": upper_ok,
            "residency_ok": residency_ok,
            "core_ok": core_ok,
            "gpa_ok": gpa_ok,
        }

    CHECK_FNS = {
        "gov-edu-latex-ref-cite-lint": fn_check_latex,
        "gov-edu-latin-honors-residency": fn_check_honors,
        "gov-edu-lecture-lab-pairing-chk": fn_check_lecture,
        "gov-edu-lit-review-matrix-tie": fn_check_lit,
        "gov-edu-major-minor-degree-audit": fn_check_degree,
    }
    return CHECK_FNS


def _init_b1():
    def check_syllabus_assignments_ics(tid, d, u):
        import datetime
        import re
        need_fields = ("c", "s", "e", "a")
        if not isinstance(d, dict):
            return u.need(tid, list(need_fields))
        absent = []
        for key in need_fields:
            if key not in d or d[key] is None:
                absent.append(key)
            elif isinstance(d[key], str) and d[key].strip() == "":
                absent.append(key)
            elif isinstance(d[key], list) and len(d[key]) == 0:
                absent.append(key)
        if absent:
            return u.need(tid, sorted(absent))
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

    def check_syllabus_policy_extract(tid, d, u):
        need_fields = ("c", "m", "x", "l")
        if not isinstance(d, dict):
            return u.need(tid, list(need_fields))
        absent = []
        for key in need_fields:
            if key not in d or d[key] is None:
                absent.append(key)
            elif isinstance(d[key], str) and d[key].strip() == "":
                absent.append(key)
            elif isinstance(d[key], list) and len(d[key]) == 0:
                absent.append(key)
        if absent:
            return u.need(tid, sorted(absent))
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

    def check_ta_grader_hour_balance(tid, d, u):
        need_fields = ("r", "s", "t")
        if not isinstance(d, dict):
            return u.need(tid, list(need_fields))
        absent = []
        for key in need_fields:
            if key not in d or d[key] is None:
                absent.append(key)
            elif isinstance(d[key], str) and d[key].strip() == "":
                absent.append(key)
            elif isinstance(d[key], list) and len(d[key]) == 0:
                absent.append(key)
        if absent:
            return u.need(tid, sorted(absent))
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

    def check_term_pattern_session_ics(tid, d, u):
        import datetime
        import re
        need_fields = ("c", "s", "r", "p", "a", "z")
        if not isinstance(d, dict):
            return u.need(tid, list(need_fields))
        absent = []
        for key in need_fields:
            if key not in d or d[key] is None:
                absent.append(key)
            elif isinstance(d[key], str) and d[key].strip() == "":
                absent.append(key)
            elif isinstance(d[key], list) and len(d[key]) == 0:
                absent.append(key)
        if absent:
            return u.need(tid, sorted(absent))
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

    def check_thesis_word_budget_qa(tid, d, u):
        import re
        need_fields = ("s", "g")
        if not isinstance(d, dict):
            return u.need(tid, list(need_fields))
        absent = []
        for key in need_fields:
            if key not in d or d[key] is None:
                absent.append(key)
            elif isinstance(d[key], str) and d[key].strip() == "":
                absent.append(key)
            elif isinstance(d[key], list) and len(d[key]) == 0:
                absent.append(key)
        if absent:
            return u.need(tid, sorted(absent))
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

    CHECK_FNS = {
        "gov-edu-syllabus-assignments-ics": check_syllabus_assignments_ics,
        "gov-edu-syllabus-policy-extract": check_syllabus_policy_extract,
        "gov-edu-ta-grader-hour-balance": check_ta_grader_hour_balance,
        "gov-edu-term-pattern-session-ics": check_term_pattern_session_ics,
        "gov-edu-thesis-word-budget-qa": check_thesis_word_budget_qa,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_transcript(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        term = d.get("term")
        courses = d.get("courses")
        need = []
        if term is None or (isinstance(term, str) and term == ""):
            need.append("term")
        if courses is None or (isinstance(courses, list) and len(courses) == 0):
            need.append("courses")
        if need:
            return u.need(tid, need)
        if not isinstance(courses, list):
            return u.inv(tid, "bad_field")
        term_id = u.str_id(term, 40)
        if term_id is None:
            return u.inv(tid, "bad_field")
        gmap = {"A": 40, "A-": 37, "B+": 33, "B": 30, "B-": 27, "C+": 23, "C": 20, "C-": 17, "D+": 13, "D": 10, "D-": 7, "F": 0}
        buckets = {}
        for idx, item in enumerate(courses):
            if not isinstance(item, dict):
                return u.inv(tid, "bad_field")
            cid = u.str_id(item.get("course"), 20)
            cr = u.int_in(item.get("credits"), 0, 30)
            g = item.get("grade")
            rep = item.get("repeat", False)
            if cid is None or cr is None or not isinstance(g, str) or g not in gmap or not isinstance(rep, bool):
                return u.inv(tid, "bad_field")
            buckets.setdefault(cid.upper(), []).append((gmap[g], idx, cr))
        attempted = 0
        earned = 0
        qp10 = 0
        for key in sorted(buckets):
            best = buckets[key][0]
            for cand in buckets[key][1:]:
                if (cand[0], cand[1]) > (best[0], best[1]):
                    best = cand
            gp, _, cr = best
            attempted += cr
            qp10 += cr * gp
            if gp > 0:
                earned += cr
        g4 = u.div_he(qp10 * 1000, attempted) if attempted > 0 else 0
        gpa = str(g4 // 10000) + "." + str(g4 % 10000).zfill(4)
        return {"task_id": tid, "status": "valid", "term": term_id, "attempted_hours": attempted, "earned_hours": earned, "quality_points_x10": qp10, "gpa_4dec": gpa, "courses_counted": len(buckets)}

    def fn_check_transfer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        mg = d.get("min_grade")
        cap = d.get("cap")
        src_j = d.get("courses")
        src_c = d.get("courses_csv")
        need = []
        if mg is None or (isinstance(mg, str) and mg == ""):
            need.append("min_grade")
        if cap is None:
            need.append("cap")
        if need:
            return u.need(tid, need)
        has_c = src_c is not None and not (isinstance(src_c, str) and src_c == "")
        has_j = src_j is not None and not (isinstance(src_j, list) and len(src_j) == 0)
        if not has_c and not has_j:
            return u.need(tid, ["courses"])
        if not isinstance(mg, str) or mg not in ("C", "C-"):
            return u.inv(tid, "bad_field")
        capv = u.int_in(cap, 0, 64)
        if capv is None:
            return u.inv(tid, "bad_field")
        gmap = {"A": 40, "A-": 37, "B+": 33, "B": 30, "B-": 27, "C+": 23, "C": 20, "C-": 17, "D+": 13, "D": 10, "D-": 7, "F": 0}
        rows = []
        if has_c:
            if not isinstance(src_c, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(src_c, ("course", "credits", "grade", "equiv", "cc"), 50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_field")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_field")
                if not isinstance(row[0], str) or not isinstance(row[2], str) or not isinstance(row[3], str):
                    return u.inv(tid, "bad_field")
                cr = u.csv_int(row[1], 0, 30)
                grade = row[2].strip()
                cc = u.csv_bool(row[4])
                if u.str_id(row[0].strip(), 20) is None or cr is None or grade not in gmap or u.str_id(row[3].strip(), 20) is None or cc is None:
                    return u.inv(tid, "bad_field")
                rows.append((cr, grade, cc))
        else:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_field")
            for item in src_j:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_field")
                cr = u.int_in(item.get("credits"), 0, 30)
                grade = item.get("grade")
                cc = item.get("cc", False)
                if u.str_id(item.get("course"), 20) is None or cr is None or not isinstance(grade, str) or grade not in gmap or u.str_id(item.get("equiv"), 20) is None or not isinstance(cc, bool):
                    return u.inv(tid, "bad_field")
                rows.append((cr, grade, cc))
        threshold = gmap[mg]
        accepted = 0
        cc_credits = 0
        accepted_credits = 0
        excluded_grade = 0
        excluded_cap = 0
        for cr, grade, cc in rows:
            if gmap[grade] < threshold:
                excluded_grade += 1
            elif cc and cc_credits + cr > capv:
                excluded_cap += 1
            else:
                if cc:
                    cc_credits += cr
                accepted += 1
                accepted_credits += cr
        return {"task_id": tid, "status": "valid", "min_grade": mg, "cap": capv, "accepted_courses": accepted, "accepted_credits": accepted_credits, "cc_credits": cc_credits, "excluded_grade": excluded_grade, "excluded_cap": excluded_cap}

    def fn_check_tuition(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        term = d.get("term")
        tuition = d.get("tuition_cents")
        src_j = d.get("students")
        src_c = d.get("students_csv")
        need = []
        if term is None or (isinstance(term, str) and term == ""):
            need.append("term")
        if tuition is None:
            need.append("tuition_cents")
        if need:
            return u.need(tid, need)
        has_c = src_c is not None and not (isinstance(src_c, str) and src_c == "")
        has_j = src_j is not None and not (isinstance(src_j, list) and len(src_j) == 0)
        if not has_c and not has_j:
            return u.need(tid, ["students"])
        term_id = u.str_id(term, 40)
        tuit = u.int_in(tuition, 0, 100000000)
        if term_id is None or tuit is None:
            return u.inv(tid, "bad_field")
        aid_rows = []
        grants = 0
        waivers = 0
        if has_c:
            if not isinstance(src_c, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(src_c, ("student", "grant_cents", "waiver_cents"), 50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_field")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 3 or not isinstance(row[0], str):
                    return u.inv(tid, "bad_field")
                if u.str_id(row[0].strip(), 40) is None:
                    return u.inv(tid, "bad_field")
                g = u.csv_int(row[1], 0, 100000000)
                w = u.csv_int(row[2], 0, 100000000)
                if g is None or w is None:
                    return u.inv(tid, "bad_field")
                grants += g
                waivers += w
                aid_rows.append(g + w)
        else:
            if not isinstance(src_j, list):
                return u.inv(tid, "bad_field")
            for item in src_j:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_field")
                if u.str_id(item.get("student"), 40) is None:
                    return u.inv(tid, "bad_field")
                g = u.int_in(item.get("grant_cents"), 0, 100000000)
                w = u.int_in(item.get("waiver_cents"), 0, 100000000)
                if g is None or w is None:
                    return u.inv(tid, "bad_field")
                grants += g
                waivers += w
                aid_rows.append(g + w)
        count = len(aid_rows)
        gross = count * tuit
        aid = sum(aid_rows)
        net = gross - aid
        bps = u.div_he(aid * 10000, gross) if gross > 0 else 0
        return {"task_id": tid, "status": "valid", "term": term_id, "students": count, "gross_tuition_cents": gross, "grant_cents": grants, "waiver_cents": waivers, "unfunded_aid_cents": aid, "discount_bps": bps, "net_tuition_cents": net}

    def fn_check_tutor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        date = d.get("date")
        open_min = d.get("open_min")
        close_min = d.get("close_min")
        tutors = d.get("tutors")
        requests = d.get("requests")
        need = []
        if date is None or (isinstance(date, str) and date == ""):
            need.append("date")
        if open_min is None:
            need.append("open_min")
        if close_min is None:
            need.append("close_min")
        if tutors is None or (isinstance(tutors, list) and len(tutors) == 0):
            need.append("tutors")
        if requests is None or (isinstance(requests, list) and len(requests) == 0):
            need.append("requests")
        if need:
            return u.need(tid, need)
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
                for part in raw.split(","):
                    sn = u.str_id(part.strip(), 20)
                    if sn is None:
                        return u.inv(tid, "bad_field")
                    subs.add(sn.upper())
            elif isinstance(raw, list) and len(raw) > 0:
                for part in raw:
                    if not isinstance(part, str):
                        return u.inv(tid, "bad_field")
                    sn = u.str_id(part.strip(), 20)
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
        booked_t = {}
        booked_s = {}
        sessions = []
        missed = 0
        for sid, course, rs, re_ in rlist:
            chosen = None
            if rs >= om and re_ <= cm:
                for tuid, subs, ts, te in tlist:
                    if course.upper() not in subs:
                        continue
                    if rs < ts or re_ > te:
                        continue
                    clash = False
                    for a, b in booked_t.get(tuid, []):
                        if rs < b and a < re_:
                            clash = True
                    for a, b in booked_s.get(sid, []):
                        if rs < b and a < re_:
                            clash = True
                    if clash:
                        continue
                    chosen = tuid
                    break
            if chosen is None:
                missed += 1
            else:
                booked_t.setdefault(chosen, []).append((rs, re_))
                booked_s.setdefault(sid, []).append((rs, re_))
                sessions.append({"student": sid, "tutor": chosen, "course": course, "start": rs, "end": re_})
        return {"task_id": tid, "status": "valid", "date": dt.isoformat(), "sessions": sessions, "assigned": len(sessions), "unassigned": missed}

    def fn_check_vocab(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        text = d.get("text")
        known = d.get("known")
        n = d.get("n")
        need = []
        if text is None or (isinstance(text, str) and text == ""):
            need.append("text")
        if known is None:
            need.append("known")
        if n is None:
            need.append("n")
        if need:
            return u.need(tid, need)
        if not isinstance(text, str) or not isinstance(known, list):
            return u.inv(tid, "bad_field")
        nv = u.int_in(n, 1, 100)
        if nv is None:
            return u.inv(tid, "bad_field")
        known_set = set()
        for word in known:
            if not isinstance(word, str):
                return u.inv(tid, "bad_field")
            clean = u.str_id(word.strip(), 60)
            if clean is None:
                return u.inv(tid, "bad_field")
            known_set.add(clean.lower())
        def stem(w):
            if len(w) > 4 and w.endswith("ies"):
                w = w[:-3] + "y"
            elif len(w) > 4 and w.endswith("es"):
                w = w[:-2]
            elif len(w) > 4 and w.endswith("ing"):
                w = w[:-3]
                if len(w) > 2 and w[-1] == w[-2] and w[-1] not in "lsz":
                    w = w[:-1]
            elif len(w) > 3 and w.endswith("ed"):
                w = w[:-2]
                if len(w) > 2 and w[-1] == w[-2] and w[-1] not in "lsz":
                    w = w[:-1]
            elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
                w = w[:-1]
            return w
        freq = {}
        for token in re.findall(r"[^\W\d_]+", text.lower(), re.UNICODE):
            st = stem(token)
            if st not in known_set:
                freq[st] = freq.get(st, 0) + 1
        items = list(freq.items())
        items.sort(key=lambda kv: (-kv[1], kv[0]))
        deck = []
        for i in range(nv):
            if i >= len(items):
                break
            deck.append({"lemma": items[i][0], "count": items[i][1]})
        return {"task_id": tid, "status": "valid", "deck": deck, "unknown_unique": len(freq), "requested": nv}

    CHECK_FNS = {
        "gov-edu-transcript-repeat-gpa-tie": fn_check_transcript,
        "gov-edu-transfer-articulation-map": fn_check_transfer,
        "gov-edu-tuition-discount-cohort": fn_check_tuition,
        "gov-edu-tutor-center-slot-match": fn_check_tutor,
        "gov-edu-vocab-iplus1-study-batch": fn_check_vocab,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_study_plan(tid, d, u):
        def fail(code):
            return u.inv(tid, code)

        if not isinstance(d, dict):
            return fail("bad_input")
        need_keys = ("start_date", "exam_date", "topics", "daily_hours")
        absent = sorted([k for k in need_keys if (k not in d) or (d[k] is None)])
        if absent:
            return u.need(tid, absent)
        ok_keys = {"start_date", "exam_date", "topics", "daily_hours"}
        for key in d:
            if key not in ok_keys:
                return fail("unknown_field")
        sd = u.parse_date(d["start_date"])
        ed = u.parse_date(d["exam_date"])
        if sd is None or ed is None:
            return fail("bad_date")
        if not (sd < ed):
            return fail("bad_date_range")
        tr = d["topics"]
        if type(tr) is not list:
            return fail("bad_topics")
        if len(tr) < 1 or len(tr) > 10:
            return fail("bad_topics")
        names = []
        idx = 0
        while idx < len(tr):
            val = tr[idx]
            if type(val) is not str:
                return fail("bad_topics")
            clean = u.str_id(val, 40)
            if clean is None:
                return fail("bad_topics")
            names.append(clean)
            idx += 1
        uniq = set()
        for name in names:
            if name in uniq:
                return fail("duplicate_topic")
            uniq.add(name)
        cap = u.int_in(d["daily_hours"], 1, 12)
        if cap is None:
            return fail("bad_daily_hours")
        from datetime import timedelta
        gaps = (0, 1, 3, 7, 14)
        labels = ("learn", "review_1d", "review_3d", "review_7d", "review_14d")
        used = {}
        entries = []
        for name in names:
            origin = sd
            done = False
            guard = 0
            while origin + timedelta(days=14) < ed and guard < 2000:
                dates = [origin + timedelta(days=g) for g in gaps]
                fits = True
                for dt in dates:
                    if used.get(dt, 0) + 1 > cap:
                        fits = False
                        break
                if fits:
                    pos = 0
                    while pos < 5:
                        dt = dates[pos]
                        used[dt] = used.get(dt, 0) + 1
                        entries.append({"date": dt.isoformat(), "topic": name, "kind": labels[pos]})
                        pos += 1
                    done = True
                    break
                origin = origin + timedelta(days=1)
                guard += 1
            if not done:
                return fail("no_feasible_schedule")
        entries.sort(key=lambda e: (e["date"], e["topic"], e["kind"]))
        per_day = [{"date": dt.isoformat(), "hours": used[dt]} for dt in sorted(used)]
        return {
            "task_id": tid,
            "status": "valid",
            "schedule": entries,
            "days": per_day,
            "total_hours": len(entries),
            "topic_count": len(names),
        }

    CHECK_FNS = {
        "study-plan-spaced-rep": fn_check_study_plan,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "LaTeX manuscript + .bib file to undefined \\ref/\\cite & math-delimiter audit": "gov-edu-latex-ref-cite-lint",
  "Senior class GPAs + residency rules to summa/magna/cum laude eligibility list": "gov-edu-latin-honors-residency",
  "Student enrollment CSV + lecture/lab linkage table to unpaired-section audit": "gov-edu-lecture-lab-pairing-chk",
  "Annotated paper summaries JSON + BibTeX keys to literature-matrix CSV parity": "gov-edu-lit-review-matrix-tie",
  "Completed transcript + degree catalog requirements to major/minor audit JSON": "gov-edu-major-minor-degree-audit",
  "Course syllabus schedule table + break dates to assignment & exam deadline .ics": "gov-edu-syllabus-assignments-ics",
  "Course syllabus text to weighted grade-breakdown, cutoff & late-policy JSON": "gov-edu-syllabus-policy-extract",
  "Course section headcounts + TA FTE contracts to balanced weekly grader hours": "gov-edu-ta-grader-hour-balance",
  "Semester start/end, holiday list & MWF/TR pattern to exact class-meeting .ics": "gov-edu-term-pattern-session-ics",
  "Thesis/dissertation section drafts + target outline limits to word-budget audit": "gov-edu-thesis-word-budget-qa",
  "Unofficial college transcript text to term/cumulative GPA & repeat-exclusion tie": "gov-edu-transcript-repeat-gpa-tie",
  "External college courses CSV + articulation matrix to equivalent degree credits": "gov-edu-transfer-articulation-map",
  "Incoming class tuition, merit grants & waivers CSV to discount rate & net rev": "gov-edu-tuition-discount-cohort",
  "Peer-tutor availability + student help requests to subject-matched session .ics": "gov-edu-tutor-center-slot-match",
  "Target-language corpus text + known-lemma list to i+1 unknown vocabulary batch": "gov-edu-vocab-iplus1-study-batch",
  "Exam date + topic list + daily hours to spaced-repetition schedule": "study-plan-spaced-rep"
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
