#!/usr/bin/env python3
"""Independent two-layer checker for the 10-task real-world data-standards suite.

Layer 1 (runtime) reads ONLY case["input"] (raw standard document) and the rendered JSON
output. It independently detects the format, parses and computes the exact domain result,
and verifies every field without peeking at expected or leaking expected values in FIX lines.

Layer 2 (grade) runs Layer 1 and verifies exact equality against case["expected"].
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TASK_IDS = (
    "std-lcov-coverage-rollup",
    "std-logfmt-kv-parse",
    "std-loinc-mod10-check-digit",
    "std-lcc-callnumber-shelf-sort",
    "std-lccn-permalinks-normalize",
    "std-license-header-copyright-audit",
    "std-log-rotation-archive-manifest",
    "std-latex-aux-bbl-cite-extract",
    "std-legislation-statute-cite-extract",
    "std-letter-of-credit-mt700-extract",
)


def _pct(num: int, den: int) -> str:
    if den <= 0:
        return "0.00"
    val = (Decimal(num) * Decimal(100) / Decimal(den)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{val:.2f}"


def _detect(doc: str) -> str | None:
    lines = [ln.strip() for ln in doc.splitlines() if ln.strip()]
    if not lines:
        return None
    first = lines[0]
    if first == "LOINC_CODES":
        return "std-loinc-mod10-check-digit"
    if first == "LCC_CALL_NUMBERS":
        return "std-lcc-callnumber-shelf-sort"
    if first == "LCCN_IDS":
        return "std-lccn-permalinks-normalize"
    if first.startswith("ALLOWED_SPDX:"):
        return "std-license-header-copyright-audit"
    if first.startswith("AS_OF:"):
        return "std-log-rotation-archive-manifest"
    if first.startswith("% TEX") or first.startswith("% BIB"):
        return "std-latex-aux-bbl-cite-extract"
    if first == "MEMO" or first.startswith("MEMO:"):
        return "std-legislation-statute-cite-extract"
    if first.startswith("TN:") or first.startswith("SF:") or any(ln == "end_of_record" for ln in lines):
        return "std-lcov-coverage-rollup"
    if any(re.match(r"^:(20|31D|32B|39A|43P|43T|44E|44F|45A|46A):", ln) for ln in lines):
        return "std-letter-of-credit-mt700-extract"
    if any("=" in ln for ln in lines):
        return "std-logfmt-kv-parse"
    return None


def _recompute_lcov(doc: str) -> dict:
    files, pre_mismatches = [], []
    cur = None
    for ln in [x.strip() for x in doc.splitlines() if x.strip()]:
        if ln.startswith("SF:"):
            if cur is not None:
                files.append(cur)
                pre_mismatches.append({"file": cur["sf"], "field": "EOR", "reported": 0, "actual": 1})
            cur = {"sf": ln[3:].strip(), "da": {}, "lf": None, "lh": None, "brf": 0, "brh": 0}
        elif ln.startswith("DA:") and cur is not None:
            parts = ln[3:].split(",")
            if len(parts) >= 2:
                try:
                    cur["da"][int(parts[0].strip())] = cur["da"].get(int(parts[0].strip()), 0) + int(parts[1].strip())
                except ValueError:
                    pass
        elif ln.startswith("LF:") and cur is not None:
            cur["lf"] = int(ln[3:].strip())
        elif ln.startswith("LH:") and cur is not None:
            cur["lh"] = int(ln[3:].strip())
        elif ln.startswith("BRF:") and cur is not None:
            cur["brf"] = int(ln[4:].strip())
        elif ln.startswith("BRH:") and cur is not None:
            cur["brh"] = int(ln[4:].strip())
        elif ln == "end_of_record" and cur is not None:
            files.append(cur)
            cur = None
    if cur is not None:
        files.append(cur)
        pre_mismatches.append({"file": cur["sf"], "field": "EOR", "reported": 0, "actual": 1})
    if not files:
        return {"task_id": "std-lcov-coverage-rollup", "status": "needs_more_data", "files": [], "mismatches": [], "total_lf": 0, "total_lh": 0, "line_pct": "0.00", "total_brf": 0, "total_brh": 0, "branch_pct": "0.00"}
    out_files, mismatches = [], list(pre_mismatches)
    tot_lf = tot_lh = tot_brf = tot_brh = 0
    for f in files:
        da_lf = len(f["da"])
        da_lh = sum(1 for v in f["da"].values() if v > 0)
        if f["lf"] is not None and f["lf"] != da_lf:
            mismatches.append({"file": f["sf"], "field": "LF", "reported": f["lf"], "actual": da_lf})
        if f["lh"] is not None and f["lh"] != da_lh:
            mismatches.append({"file": f["sf"], "field": "LH", "reported": f["lh"], "actual": da_lh})
        if f["brf"] < 0 or f["brh"] < 0 or f["brh"] > f["brf"]:
            mismatches.append({"file": f["sf"], "field": "BRH", "reported": f["brh"], "actual": f["brf"]})
        tot_lf += da_lf
        tot_lh += da_lh
        tot_brf += f["brf"]
        tot_brh += f["brh"]
        out_files.append({"file": f["sf"], "lf": da_lf, "lh": da_lh, "line_pct": _pct(da_lh, da_lf), "brf": f["brf"], "brh": f["brh"], "branch_pct": _pct(f["brh"], f["brf"])})
    mismatches.sort(key=lambda m: (m["file"], m["field"]))
    return {"task_id": "std-lcov-coverage-rollup", "status": "mismatch" if mismatches else "ok", "files": out_files, "mismatches": mismatches, "total_lf": tot_lf, "total_lh": tot_lh, "line_pct": _pct(tot_lh, tot_lf), "total_brf": tot_brf, "total_brh": tot_brh, "branch_pct": _pct(tot_brh, tot_brf)}


def _infer_lf(raw: str, quoted: bool):
    if quoted:
        return raw
    if raw == "true":
        return True
    if raw == "false":
        return False
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    if re.fullmatch(r"-?\d+\.\d+", raw):
        return float(raw)
    return raw


def _parse_lf_line(line: str):
    i, n, out = 0, len(line), {}
    while i < n:
        while i < n and line[i] in " \t":
            i += 1
        if i >= n:
            break
        ks = i
        while i < n and line[i] not in "= \t\"":
            i += 1
        key = line[ks:i]
        if not key:
            return None, "BAD_KEY"
        if i >= n or line[i] in " \t":
            out[key] = True
            continue
        if line[i] != "=":
            return None, "BAD_SYNTAX"
        i += 1
        if i < n and line[i] == '"':
            i += 1
            buf, closed = [], False
            while i < n:
                ch = line[i]
                if ch == "\\" and i + 1 < n:
                    nxt = line[i + 1]
                    buf.append("\n" if nxt == "n" else ("\t" if nxt == "t" else nxt))
                    i += 2
                    continue
                if ch == '"':
                    closed = True
                    i += 1
                    break
                buf.append(ch)
                i += 1
            if not closed:
                return None, "UNTERMINATED_QUOTE"
            out[key] = _infer_lf("".join(buf), True)
        else:
            vs = i
            while i < n and line[i] not in " \t":
                if line[i] == '"':
                    return None, "UNQUOTED_QUOTE"
                i += 1
            out[key] = _infer_lf(line[vs:i], False)
    return out, None


def _recompute_logfmt(doc: str) -> dict:
    raw_lines = doc.splitlines()
    if not any(ln.strip() for ln in raw_lines):
        return {"task_id": "std-logfmt-kv-parse", "status": "needs_more_data", "line_count": 0, "records": [], "errors": []}
    records, errors = [], []
    for idx, ln in enumerate(raw_lines, start=1):
        if not ln.strip():
            continue
        rec, err = _parse_lf_line(ln)
        if err:
            errors.append({"line": idx, "code": err})
        else:
            records.append(rec)
    return {"task_id": "std-logfmt-kv-parse", "status": "invalid" if errors else "ok", "line_count": len(raw_lines), "records": records, "errors": errors}


def _recompute_loinc(doc: str) -> dict:
    lines = [ln.strip() for ln in doc.splitlines() if ln.strip()]
    if lines and lines[0] == "LOINC_CODES":
        lines = lines[1:]
    if not lines:
        return {"task_id": "std-loinc-mod10-check-digit", "status": "needs_more_data", "valid": [], "invalid": []}
    valid, invalid = [], []
    for code in lines:
        m = re.fullmatch(r"(\d{1,6})-(\d)", code)
        if not m:
            invalid.append({"code": code, "reason": "BAD_FORMAT"})
            continue
        prefix, chk = m.group(1), int(m.group(2))
        if prefix.startswith("0"):
            invalid.append({"code": code, "reason": "LEADING_ZERO"})
            continue
        odd_d, even_d = prefix[-1::-2], prefix[-2::-2]
        s = sum(int(c) for c in str(int(odd_d) * 2)) + sum(int(c) for c in even_d)
        exp = (10 - (s % 10)) % 10
        if chk == exp:
            valid.append(code)
        else:
            invalid.append({"code": code, "reason": "BAD_CHECK_DIGIT", "expected_digit": exp})
    return {"task_id": "std-loinc-mod10-check-digit", "status": "invalid" if invalid else "valid", "valid": valid, "invalid": invalid}


_LCC_RE = re.compile(r"^([A-Z]{1,3})\s*(\d{1,4})(?:\.(\d+))?(?:\s*\.([A-Z])(\d+))(?:\s*\.?([A-Z])(\d+))?(?:\s+(\d{4}[a-z]?))?$")


def _recompute_lcc(doc: str) -> dict:
    lines = [ln.strip() for ln in doc.splitlines() if ln.strip()]
    if lines and lines[0] == "LCC_CALL_NUMBERS":
        lines = lines[1:]
    if not lines:
        return {"task_id": "std-lcc-callnumber-shelf-sort", "status": "needs_more_data", "sorted": [], "invalid": []}
    parsed, invalid = [], []
    for item in lines:
        m = _LCC_RE.fullmatch(item)
        if not m:
            invalid.append(item)
            continue
        cls, num, dec, c1l, c1d, c2l, c2d, yr = m.groups()
        key = (cls, Decimal(f"{int(num)}.{dec or '0'}"), c1l, Decimal(f"0.{c1d}"), c2l or "", Decimal(f"0.{c2d}") if c2d else Decimal("0"), yr or "", item)
        parsed.append((key, item))
    parsed.sort(key=lambda pair: pair[0])
    return {"task_id": "std-lcc-callnumber-shelf-sort", "status": "invalid" if invalid else "ok", "sorted": [x for _, x in parsed], "invalid": invalid}


def _recompute_lccn(doc: str) -> dict:
    lines = [ln.strip() for ln in doc.splitlines() if ln.strip()]
    if lines and lines[0] == "LCCN_IDS":
        lines = lines[1:]
    if not lines:
        return {"task_id": "std-lccn-permalinks-normalize", "status": "needs_more_data", "normalized": [], "invalid": []}
    normalized, invalid = [], []
    for raw in lines:
        s = re.sub(r"\s+", "", raw.strip().split("/", 1)[0])
        canon = None
        if "-" in s:
            parts = s.split("-")
            if len(parts) == 2 and parts[1].isdigit() and len(parts[1]) <= 6:
                s = parts[0] + parts[1].zfill(6)
            else:
                s = ""
        m1 = re.fullmatch(r"([a-z]{0,3})(\d{2})(\d{6})", s)
        m2 = re.fullmatch(r"([a-z]{0,2})(\d{4})(\d{6})", s)
        if m1:
            canon = "".join(m1.groups())
        elif m2:
            canon = "".join(m2.groups())
        if canon is None:
            invalid.append(raw)
        else:
            normalized.append({"raw": raw, "canonical": canon, "uri": f"info:lccn/{canon}"})
    return {"task_id": "std-lccn-permalinks-normalize", "status": "invalid" if invalid else "ok", "normalized": normalized, "invalid": invalid}


def _recompute_spdx(doc: str) -> dict:
    allowed, files, cur_path, cur_lines = set(), [], None, []
    for ln in doc.splitlines():
        s = ln.strip()
        if s.startswith("ALLOWED_SPDX:"):
            allowed = {t.strip() for t in s.split(":", 1)[1].split(",") if t.strip()}
            continue
        m = re.fullmatch(r"===\s*(.+?)\s*===", s)
        if m:
            if cur_path is not None:
                files.append((cur_path, cur_lines))
            cur_path, cur_lines = m.group(1), []
        elif cur_path is not None:
            cur_lines.append(ln)
    if cur_path is not None:
        files.append((cur_path, cur_lines))
    if not files or not allowed:
        return {"task_id": "std-license-header-copyright-audit", "status": "needs_more_data", "files": [], "compliant": 0, "noncompliant": 0}
    out, compliant = [], 0
    for path, hlines in files:
        text = "\n".join(hlines)
        errs = set()
        raw_tags = [
            re.sub(r"\s*\*/\s*$", "", m.group(1).strip()).strip()
            for m in re.finditer(r"SPDX-License-Identifier:\s*([^\r\n]+)", text)
        ]
        spdx_id = raw_tags[0] if raw_tags else None
        if not raw_tags:
            errs.add("MISSING_SPDX")
        else:
            if len(raw_tags) > 1:
                errs.add("DUPLICATE_SPDX")
            for expr in raw_tags:
                cleaned = expr.replace("(", " ").replace(")", " ").strip()
                tokens = [t.strip() for t in re.split(r"\s+(?:AND|OR|WITH)\s+", cleaned, flags=re.IGNORECASE) if t.strip()]
                if not tokens or any(tok not in allowed for tok in tokens):
                    errs.add("DISALLOWED_SPDX")
        m_copy = re.search(r"Copyright\s+(?:\(c\)\s+)?(\d{4})(?:\s*-\s*(\d{4}))?", text, re.IGNORECASE)
        if not m_copy:
            errs.add("MISSING_COPYRIGHT")
        else:
            y1 = int(m_copy.group(1))
            y2 = int(m_copy.group(2)) if m_copy.group(2) else y1
            if y1 < 1970 or y2 > 2100 or y2 < y1:
                errs.add("INVALID_YEAR_RANGE")
        if not errs:
            compliant += 1
        out.append({"path": path, "spdx": spdx_id, "errors": sorted(errs)})
    noncompliant = len(out) - compliant
    return {"task_id": "std-license-header-copyright-audit", "status": "noncompliant" if noncompliant else "compliant", "files": out, "compliant": compliant, "noncompliant": noncompliant}


def _recompute_logrotate(doc: str) -> dict:
    as_of, retention_days, filenames = None, None, []
    for raw in doc.splitlines():
        s = raw.strip()
        if not s:
            continue
        if s.startswith("AS_OF:"):
            as_of = datetime.date.fromisoformat(s.split(":", 1)[1].strip())
        elif s.startswith("RETENTION_DAYS:"):
            retention_days = int(s.split(":", 1)[1].strip())
        else:
            filenames.append(s)
    if as_of is None or retention_days is None or not filenames:
        return {"task_id": "std-log-rotation-archive-manifest", "status": "needs_more_data", "missing_sequences": [], "uncompressed_rotated": [], "prune": [], "keep": []}
    if retention_days < 0:
        return {"task_id": "std-log-rotation-archive-manifest", "status": "invalid", "missing_sequences": [], "uncompressed_rotated": [], "prune": [], "keep": []}
    seq_by_base: dict[str, set[int]] = {}
    uncompressed, prune, keep = [], [], []
    cutoff = as_of - datetime.timedelta(days=retention_days)
    for fn in filenames:
        m_num = re.fullmatch(r"(.+\.log)\.(\d+)(\.gz)?", fn)
        m_date = re.fullmatch(r"(.+)-(\d{4}-\d{2}-\d{2})\.log(\.gz)?", fn)
        if m_num:
            num = int(m_num.group(2))
            if num <= 0 or num > 10000:
                return {"task_id": "std-log-rotation-archive-manifest", "status": "invalid", "missing_sequences": [], "uncompressed_rotated": [], "prune": [], "keep": []}
            seq_by_base.setdefault(m_num.group(1), set()).add(num)
            if not m_num.group(3):
                uncompressed.append(fn)
            keep.append(fn)
        elif m_date:
            if not m_date.group(3):
                uncompressed.append(fn)
            (prune if datetime.date.fromisoformat(m_date.group(2)) < cutoff else keep).append(fn)
        else:
            keep.append(fn)
    missing_seqs = [f"{b}.{n}" for b, nums in sorted(seq_by_base.items()) for n in range(1, max(nums) + 1) if n not in nums]
    uncompressed.sort()
    prune.sort()
    keep.sort()
    return {"task_id": "std-log-rotation-archive-manifest", "status": "action_required" if (missing_seqs or uncompressed or prune) else "clean", "missing_sequences": missing_seqs, "uncompressed_rotated": uncompressed, "prune": prune, "keep": keep}


def _recompute_latex(doc: str) -> dict:
    tex_lines, bib_lines, section = [], [], None
    for ln in doc.splitlines():
        s = ln.strip()
        if s == "% TEX":
            section = "tex"
        elif s == "% BIB":
            section = "bib"
        elif section == "tex":
            tex_lines.append(ln)
        elif section == "bib":
            bib_lines.append(ln)
    tex_text = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in tex_lines).strip()
    bib_text = "\n".join(bib_lines).strip()
    if not tex_text or not bib_text:
        return {"task_id": "std-latex-aux-bbl-cite-extract", "status": "needs_more_data", "cited": [], "missing": [], "uncited": [], "duplicates": []}
    cited_set = {k.strip() for m in re.finditer(r"\\(?:cite|parencite|textcite|citep|citet)(?:\[[^\]]*\])*\{([^}]+)\}", tex_text) for k in m.group(1).split(",") if k.strip()}
    seen, dups = set(), set()
    for m in re.finditer(r"@\w+\s*\{\s*([^,\s]+)\s*,", bib_text):
        key = m.group(1).strip()
        if key in seen:
            dups.add(key)
        seen.add(key)
    missing, uncited, duplicates = sorted(cited_set - seen), sorted(seen - cited_set), sorted(dups)
    return {"task_id": "std-latex-aux-bbl-cite-extract", "status": "issues" if (missing or uncited or duplicates) else "clean", "cited": sorted(cited_set), "missing": missing, "uncited": uncited, "duplicates": duplicates}


_CITE_PATS = (
    ("USC", re.compile(r"\b(\d+)\s+U\.?\s*S\.?\s*C\.?\s*(?:§+|Sec\.?)\s*([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*(?:\([0-9A-Za-z]+\))*)")),
    ("CFR", re.compile(r"\b(\d+)\s+C\.?\s*F\.?\s*R\.?\s*(?:(?:§+|Part)\s*)?([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*(?:\([0-9A-Za-z]+\))*)")),
    ("PUB_L", re.compile(r"\bPub\.?\s*L\.?\s*(?:No\.?\s*)?(\d+-\d+)\b")),
    ("FED_REG", re.compile(r"\b(\d+)\s+Fed\.?\s*Reg\.?\s*(\d+(?:,\d{3})*)\b")),
)


def _recompute_statute(doc: str) -> dict:
    lines = doc.splitlines()
    body = "\n".join(lines[1:]) if (lines and lines[0].strip() in {"MEMO", "MEMO:"}) else doc
    if not body.strip():
        return {"task_id": "std-legislation-statute-cite-extract", "status": "needs_more_data", "citations": [], "count": 0}
    found = []
    for kind, pat in _CITE_PATS:
        for m in pat.finditer(body):
            norm = (f"{m.group(1)} U.S.C. § {m.group(2)}" if kind == "USC" else f"{m.group(1)} C.F.R. § {m.group(2)}" if kind == "CFR" else f"Pub. L. {m.group(1)}" if kind == "PUB_L" else f"{m.group(1)} Fed. Reg. {m.group(2)}")
            found.append({"kind": kind, "start": m.start(), "end": m.end(), "raw": m.group(0), "normalized": norm})
    found.sort(key=lambda c: (c["start"], c["end"], c["kind"]))
    return {"task_id": "std-legislation-statute-cite-extract", "status": "ok", "citations": found, "count": len(found)}


def _recompute_mt700(doc: str) -> dict:
    fields: dict[str, list[str]] = {}
    dup_tags: set[str] = set()
    single_tags = {"20", "31D", "32B", "39A", "43P", "43T", "44E", "44F"}
    cur_tag = None
    for raw in doc.splitlines():
        m = re.match(r"^:(\d{2}[A-Z]?):(.*)$", raw.strip())
        if m:
            cur_tag = m.group(1)
            if cur_tag in fields and cur_tag in single_tags:
                dup_tags.add(cur_tag)
            fields[cur_tag] = [m.group(2).strip()]
        elif cur_tag is not None and raw.strip():
            fields[cur_tag].append(raw.strip())
    missing_req = [t for t in ("20", "31D", "32B") if t not in fields or not fields[t][0]]
    if missing_req:
        return {"task_id": "std-letter-of-credit-mt700-extract", "status": "needs_more_data", "missing_fields": missing_req}
    errors = []
    if dup_tags:
        errors.append("DUPLICATE_TAG")
    m31 = re.fullmatch(r"(\d{2})(\d{2})(\d{2})(.+)", fields["31D"][0])
    expiry_date = expiry_place = None
    if not m31:
        errors.append("INVALID_31D")
    else:
        try:
            expiry_date = datetime.date(2000 + int(m31.group(1)), int(m31.group(2)), int(m31.group(3))).isoformat()
            expiry_place = m31.group(4).strip()
        except ValueError:
            errors.append("INVALID_31D_DATE")
    m32 = re.fullmatch(r"([A-Z]{3})(\d+),(\d{2})", fields["32B"][0])
    currency = amount_cents = None
    if not m32:
        errors.append("INVALID_32B")
    else:
        currency, amount_cents = m32.group(1), int(m32.group(2)) * 100 + int(m32.group(3))
    tol_plus = tol_minus = 0
    if "39A" in fields and fields["39A"][0]:
        m39 = re.fullmatch(r"(\d{1,2})/(\d{1,2})", fields["39A"][0])
        if not m39:
            errors.append("INVALID_39A")
        else:
            tol_plus, tol_minus = int(m39.group(1)), int(m39.group(2))
            if tol_plus > 99 or tol_minus > 99:
                errors.append("INVALID_39A_RANGE")
    return {
        "task_id": "std-letter-of-credit-mt700-extract",
        "status": "invalid" if errors else "ok",
        "lc_ref": fields["20"][0],
        "expiry_date": expiry_date,
        "expiry_place": expiry_place,
        "currency": currency,
        "amount_cents": amount_cents,
        "tolerance_plus_pct": tol_plus,
        "tolerance_minus_pct": tol_minus,
        "partial_shipments": fields.get("43P", [""])[0].upper() if "43P" in fields else "",
        "transshipment": fields.get("43T", [""])[0].upper() if "43T" in fields else "",
        "port_loading": fields.get("44E", [""])[0] if "44E" in fields else "",
        "port_discharge": fields.get("44F", [""])[0] if "44F" in fields else "",
        "goods": " ".join(x for x in fields.get("45A", []) if x),
        "documents": [x.lstrip("+").strip() for x in fields.get("46A", []) if x.strip()],
        "errors": sorted(errors),
    }


RECOMPUTERS = {
    "std-lcov-coverage-rollup": _recompute_lcov,
    "std-logfmt-kv-parse": _recompute_logfmt,
    "std-loinc-mod10-check-digit": _recompute_loinc,
    "std-lcc-callnumber-shelf-sort": _recompute_lcc,
    "std-lccn-permalinks-normalize": _recompute_lccn,
    "std-license-header-copyright-audit": _recompute_spdx,
    "std-log-rotation-archive-manifest": _recompute_logrotate,
    "std-latex-aux-bbl-cite-extract": _recompute_latex,
    "std-legislation-statute-cite-extract": _recompute_statute,
    "std-letter-of-credit-mt700-extract": _recompute_mt700,
}


def check_runtime(case_input: str, output: str) -> list[str]:
    text = output.strip()
    if not text:
        return ["FIX: output must be a non-empty JSON object."]
    try:
        actual = json.loads(text)
    except json.JSONDecodeError:
        return ["FIX: output must be valid compact JSON with no markdown fences."]
    if not isinstance(actual, dict):
        return ["FIX: output must be a JSON object."]
    tid = actual.get("task_id")
    if tid not in RECOMPUTERS:
        return ["FIX: choose one exact task_id from the format table."]
    if not isinstance(case_input, str):
        return ["FIX: source artifact must be raw text."]
    detected = _detect(case_input)
    if detected is not None and detected != tid:
        return ["FIX: task_id does not match the input document format; re-check the format table."]
    computed = RECOMPUTERS[detected or tid](case_input)
    if json.dumps(actual, sort_keys=True, ensure_ascii=False, separators=(",", ":")) != json.dumps(computed, sort_keys=True, ensure_ascii=False, separators=(",", ":")):
        return ["FIX: copy the raw document verbatim between BEGIN_DOC and END_DOC without editing any line, quote, backslash, or punctuation."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: expected payload missing or malformed."]
    if json.dumps(json.loads(output.strip()), sort_keys=True, ensure_ascii=False, separators=(",", ":")) != json.dumps(expected, sort_keys=True, ensure_ascii=False, separators=(",", ":")):
        return ["FAIL: rendered output does not match expected domain result."]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if not phase:
        sys.stdout.write("FIX: specify runtime or grade phase.\n")
        return 1
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input", ""), output) if phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            sys.stdout.write(line + "\n")
        return 1
    sys.stdout.write("PASS\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
