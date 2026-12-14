#!/usr/bin/env python3
"""Render a raw real-world standards document card into deterministic structured JSON.

Supports 10 original Project 90 data-standards tasks on genuine raw input artifacts:
  1. std-lcov-coverage-rollup
  2. std-logfmt-kv-parse
  3. std-loinc-mod10-check-digit
  4. std-lcc-callnumber-shelf-sort
  5. std-lccn-permalinks-normalize
  6. std-license-header-copyright-audit
  7. std-log-rotation-archive-manifest
  8. std-latex-aux-bbl-cite-extract
  9. std-legislation-statute-cite-extract
 10. std-letter-of-credit-mt700-extract

Input (--input): plain-text envelope:
  TASK: <task_id>
  BEGIN_DOC
  <exact raw artifact>
  END_DOC
Output (stdout): compact canonical JSON (sort_keys=True), or rule-only FIX line with exit 1.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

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


class CardError(ValueError):
    """Envelope or routing error carrying a static FIX line."""


def _pct(num: int, den: int) -> str:
    if den <= 0:
        return "0.00"
    val = (Decimal(num) * Decimal(100) / Decimal(den)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{val:.2f}"


def detect_task_from_doc(doc: str) -> str | None:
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


def _extract_envelope(raw: str) -> tuple[str, str]:
    normalized = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    task_id = None
    begin_idx = None
    end_idx = None
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if task_id is None and stripped.startswith("TASK:"):
            task_id = stripped.split(":", 1)[1].strip()
        elif stripped == "BEGIN_DOC" and begin_idx is None:
            begin_idx = idx
        elif stripped == "END_DOC" and begin_idx is not None:
            end_idx = idx
            break
    if not task_id or begin_idx is None or end_idx is None:
        raise CardError("FIX: output TASK: <task_id>, then BEGIN_DOC, then the exact raw input, then END_DOC.")
    if task_id not in TASK_IDS:
        raise CardError("FIX: set TASK to one of the ten exact task_id values from the table.")
    doc = "\n".join(lines[begin_idx + 1 : end_idx])
    detected = detect_task_from_doc(doc)
    if detected is not None and detected != task_id:
        raise CardError(f"FIX: document format matches {detected}; set TASK to {detected}.")
    return task_id, doc


# ---------------------------------------------------------------------------
# 1. std-lcov-coverage-rollup
# ---------------------------------------------------------------------------
def solve_lcov(doc: str) -> dict:
    lines = [ln.strip() for ln in doc.splitlines() if ln.strip()]
    files = []
    pre_mismatches = []
    cur = None
    for ln in lines:
        if ln.startswith("SF:"):
            if cur is not None:
                files.append(cur)
                pre_mismatches.append({"file": cur["sf"], "field": "EOR", "reported": 0, "actual": 1})
            cur = {"sf": ln[3:].strip(), "da": {}, "lf": None, "lh": None, "brf": 0, "brh": 0}
        elif ln.startswith("DA:") and cur is not None:
            parts = ln[3:].split(",")
            if len(parts) >= 2:
                try:
                    line_no = int(parts[0].strip())
                    hits = int(parts[1].strip())
                    cur["da"][line_no] = cur["da"].get(line_no, 0) + hits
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

    out_files = []
    mismatches = list(pre_mismatches)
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
        out_files.append({
            "file": f["sf"],
            "lf": da_lf,
            "lh": da_lh,
            "line_pct": _pct(da_lh, da_lf),
            "brf": f["brf"],
            "brh": f["brh"],
            "branch_pct": _pct(f["brh"], f["brf"]),
        })
    mismatches.sort(key=lambda m: (m["file"], m["field"]))
    return {
        "task_id": "std-lcov-coverage-rollup",
        "status": "mismatch" if mismatches else "ok",
        "files": out_files,
        "mismatches": mismatches,
        "total_lf": tot_lf,
        "total_lh": tot_lh,
        "line_pct": _pct(tot_lh, tot_lf),
        "total_brf": tot_brf,
        "total_brh": tot_brh,
        "branch_pct": _pct(tot_brh, tot_brf),
    }


# ---------------------------------------------------------------------------
# 2. std-logfmt-kv-parse
# ---------------------------------------------------------------------------
def _infer_logfmt_val(raw: str, quoted: bool):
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


def _parse_logfmt_line(line: str) -> tuple[dict | None, str | None]:
    i = 0
    n = len(line)
    out: dict = {}
    while i < n:
        while i < n and line[i] in " \t":
            i += 1
        if i >= n:
            break
        k_start = i
        while i < n and line[i] not in "= \t\"":
            i += 1
        key = line[k_start:i]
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
            buf = []
            closed = False
            while i < n:
                ch = line[i]
                if ch == "\\" and i + 1 < n:
                    nxt = line[i + 1]
                    if nxt == "n":
                        buf.append("\n")
                    elif nxt == "t":
                        buf.append("\t")
                    else:
                        buf.append(nxt)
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
            out[key] = _infer_logfmt_val("".join(buf), True)
        else:
            v_start = i
            while i < n and line[i] not in " \t":
                if line[i] == '"':
                    return None, "UNQUOTED_QUOTE"
                i += 1
            out[key] = _infer_logfmt_val(line[v_start:i], False)
    return out, None


def solve_logfmt(doc: str) -> dict:
    raw_lines = doc.splitlines()
    if not any(ln.strip() for ln in raw_lines):
        return {"task_id": "std-logfmt-kv-parse", "status": "needs_more_data", "line_count": 0, "records": [], "errors": []}
    records = []
    errors = []
    for idx, ln in enumerate(raw_lines, start=1):
        if not ln.strip():
            continue
        rec, err = _parse_logfmt_line(ln)
        if err:
            errors.append({"line": idx, "code": err})
        else:
            records.append(rec)
    return {
        "task_id": "std-logfmt-kv-parse",
        "status": "invalid" if errors else "ok",
        "line_count": len(raw_lines),
        "records": records,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# 3. std-loinc-mod10-check-digit
# ---------------------------------------------------------------------------
def _loinc_check_digit(prefix: str) -> int:
    # Regenstrief LOINC Mod-10 algorithm (Luhn variant on reversed digits)
    odd_digits = prefix[-1::-2]
    even_digits = prefix[-2::-2]
    doubled = int(odd_digits) * 2
    s = sum(int(c) for c in str(doubled)) + sum(int(c) for c in even_digits)
    return (10 - (s % 10)) % 10


def solve_loinc(doc: str) -> dict:
    lines = [ln.strip() for ln in doc.splitlines() if ln.strip()]
    if lines and lines[0] == "LOINC_CODES":
        lines = lines[1:]
    if not lines:
        return {"task_id": "std-loinc-mod10-check-digit", "status": "needs_more_data", "valid": [], "invalid": []}
    valid = []
    invalid = []
    for code in lines:
        m = re.fullmatch(r"(\d{1,6})-(\d)", code)
        if not m:
            invalid.append({"code": code, "reason": "BAD_FORMAT"})
            continue
        prefix, chk = m.group(1), int(m.group(2))
        if prefix.startswith("0"):
            invalid.append({"code": code, "reason": "LEADING_ZERO"})
            continue
        exp = _loinc_check_digit(prefix)
        if chk == exp:
            valid.append(code)
        else:
            invalid.append({"code": code, "reason": "BAD_CHECK_DIGIT", "expected_digit": exp})
    return {
        "task_id": "std-loinc-mod10-check-digit",
        "status": "invalid" if invalid else "valid",
        "valid": valid,
        "invalid": invalid,
    }


# ---------------------------------------------------------------------------
# 4. std-lcc-callnumber-shelf-sort
# ---------------------------------------------------------------------------
_LCC_RE = re.compile(
    r"^([A-Z]{1,3})\s*(\d{1,4})(?:\.(\d+))?"
    r"(?:\s*\.([A-Z])(\d+))"
    r"(?:\s*\.?([A-Z])(\d+))?"
    r"(?:\s+(\d{4}[a-z]?))?$"
)


def _lcc_key(raw: str):
    m = _LCC_RE.fullmatch(raw.strip())
    if not m:
        return None
    cls, num, dec, c1l, c1d, c2l, c2d, yr = m.groups()
    class_val = Decimal(f"{int(num)}.{dec or '0'}")
    c1_val = Decimal(f"0.{c1d}")
    c2_letter = c2l or ""
    c2_val = Decimal(f"0.{c2d}") if c2d else Decimal("0")
    year_str = yr or ""
    return (cls, class_val, c1l, c1_val, c2_letter, c2_val, year_str, raw.strip())


def solve_lcc(doc: str) -> dict:
    lines = [ln.strip() for ln in doc.splitlines() if ln.strip()]
    if lines and lines[0] == "LCC_CALL_NUMBERS":
        lines = lines[1:]
    if not lines:
        return {"task_id": "std-lcc-callnumber-shelf-sort", "status": "needs_more_data", "sorted": [], "invalid": []}
    parsed = []
    invalid = []
    for item in lines:
        key = _lcc_key(item)
        if key is None:
            invalid.append(item)
        else:
            parsed.append((key, item))
    parsed.sort(key=lambda pair: pair[0])
    return {
        "task_id": "std-lcc-callnumber-shelf-sort",
        "status": "invalid" if invalid else "ok",
        "sorted": [item for _, item in parsed],
        "invalid": invalid,
    }


# ---------------------------------------------------------------------------
# 5. std-lccn-permalinks-normalize
# ---------------------------------------------------------------------------
def _normalize_lccn(raw: str) -> str | None:
    s = raw.strip().split("/", 1)[0]
    s = re.sub(r"\s+", "", s)
    if "-" in s:
        parts = s.split("-")
        if len(parts) != 2 or not parts[1].isdigit() or len(parts[1]) > 6:
            return None
        s = parts[0] + parts[1].zfill(6)
    m_hist = re.fullmatch(r"([a-z]{0,3})(\d{2})(\d{6})", s)
    if m_hist:
        return f"{m_hist.group(1)}{m_hist.group(2)}{m_hist.group(3)}"
    m_mod = re.fullmatch(r"([a-z]{0,2})(\d{4})(\d{6})", s)
    if m_mod:
        return f"{m_mod.group(1)}{m_mod.group(2)}{m_mod.group(3)}"
    return None


def solve_lccn(doc: str) -> dict:
    lines = [ln.strip() for ln in doc.splitlines() if ln.strip()]
    if lines and lines[0] == "LCCN_IDS":
        lines = lines[1:]
    if not lines:
        return {"task_id": "std-lccn-permalinks-normalize", "status": "needs_more_data", "normalized": [], "invalid": []}
    normalized = []
    invalid = []
    for raw in lines:
        canon = _normalize_lccn(raw)
        if canon is None:
            invalid.append(raw)
        else:
            normalized.append({"raw": raw, "canonical": canon, "uri": f"info:lccn/{canon}"})
    return {
        "task_id": "std-lccn-permalinks-normalize",
        "status": "invalid" if invalid else "ok",
        "normalized": normalized,
        "invalid": invalid,
    }


# ---------------------------------------------------------------------------
# 6. std-license-header-copyright-audit
# ---------------------------------------------------------------------------
def solve_spdx(doc: str) -> dict:
    lines = doc.splitlines()
    allowed: set[str] = set()
    files: list[tuple[str, list[str]]] = []
    cur_path = None
    cur_lines: list[str] = []
    for ln in lines:
        s = ln.strip()
        if s.startswith("ALLOWED_SPDX:"):
            allowed = {tok.strip() for tok in s.split(":", 1)[1].split(",") if tok.strip()}
            continue
        m = re.fullmatch(r"===\s*(.+?)\s*===", s)
        if m:
            if cur_path is not None:
                files.append((cur_path, cur_lines))
            cur_path = m.group(1)
            cur_lines = []
        elif cur_path is not None:
            cur_lines.append(ln)
    if cur_path is not None:
        files.append((cur_path, cur_lines))
    if not files or not allowed:
        return {"task_id": "std-license-header-copyright-audit", "status": "needs_more_data", "files": [], "compliant": 0, "noncompliant": 0}

    out = []
    compliant = 0
    for path, header_lines in files:
        text = "\n".join(header_lines)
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
    return {
        "task_id": "std-license-header-copyright-audit",
        "status": "noncompliant" if noncompliant else "compliant",
        "files": out,
        "compliant": compliant,
        "noncompliant": noncompliant,
    }


# ---------------------------------------------------------------------------
# 7. std-log-rotation-archive-manifest
# ---------------------------------------------------------------------------
def solve_logrotate(doc: str) -> dict:
    as_of = None
    retention_days = None
    filenames = []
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
    uncompressed = []
    prune = []
    keep = []
    cutoff = as_of - datetime.timedelta(days=retention_days)
    for fn in filenames:
        m_num = re.fullmatch(r"(.+\.log)\.(\d+)(\.gz)?", fn)
        m_date = re.fullmatch(r"(.+)-(\d{4}-\d{2}-\d{2})\.log(\.gz)?", fn)
        if m_num:
            base, num, gz = m_num.group(1), int(m_num.group(2)), m_num.group(3)
            if num <= 0 or num > 10000:
                return {"task_id": "std-log-rotation-archive-manifest", "status": "invalid", "missing_sequences": [], "uncompressed_rotated": [], "prune": [], "keep": []}
            seq_by_base.setdefault(base, set()).add(num)
            if not gz:
                uncompressed.append(fn)
            keep.append(fn)
        elif m_date:
            fdate = datetime.date.fromisoformat(m_date.group(2))
            if not m_date.group(3):
                uncompressed.append(fn)
            if fdate < cutoff:
                prune.append(fn)
            else:
                keep.append(fn)
        else:
            keep.append(fn)

    missing_seqs = []
    for base, nums in sorted(seq_by_base.items()):
        hi = max(nums)
        for n in range(1, hi + 1):
            if n not in nums:
                missing_seqs.append(f"{base}.{n}")
    uncompressed.sort()
    prune.sort()
    keep.sort()
    has_issues = bool(missing_seqs or uncompressed or prune)
    return {
        "task_id": "std-log-rotation-archive-manifest",
        "status": "action_required" if has_issues else "clean",
        "missing_sequences": missing_seqs,
        "uncompressed_rotated": uncompressed,
        "prune": prune,
        "keep": keep,
    }


# ---------------------------------------------------------------------------
# 8. std-latex-aux-bbl-cite-extract
# ---------------------------------------------------------------------------
def solve_latex(doc: str) -> dict:
    tex_lines = []
    bib_lines = []
    section = None
    for ln in doc.splitlines():
        s = ln.strip()
        if s == "% TEX":
            section = "tex"
            continue
        if s == "% BIB":
            section = "bib"
            continue
        if section == "tex":
            tex_lines.append(ln)
        elif section == "bib":
            bib_lines.append(ln)
    tex_text = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in tex_lines).strip()
    bib_text = "\n".join(bib_lines).strip()
    if not tex_text or not bib_text:
        return {"task_id": "std-latex-aux-bbl-cite-extract", "status": "needs_more_data", "cited": [], "missing": [], "uncited": [], "duplicates": []}

    cited_set: set[str] = set()
    for m in re.finditer(r"\\(?:cite|parencite|textcite|citep|citet)(?:\[[^\]]*\])*\{([^}]+)\}", tex_text):
        for k in m.group(1).split(","):
            key = k.strip()
            if key:
                cited_set.add(key)

    seen: set[str] = set()
    dups: set[str] = set()
    for m in re.finditer(r"@\w+\s*\{\s*([^,\s]+)\s*,", bib_text):
        key = m.group(1).strip()
        if key in seen:
            dups.add(key)
        seen.add(key)

    missing = sorted(cited_set - seen)
    uncited = sorted(seen - cited_set)
    duplicates = sorted(dups)
    return {
        "task_id": "std-latex-aux-bbl-cite-extract",
        "status": "issues" if (missing or uncited or duplicates) else "clean",
        "cited": sorted(cited_set),
        "missing": missing,
        "uncited": uncited,
        "duplicates": duplicates,
    }


# ---------------------------------------------------------------------------
# 9. std-legislation-statute-cite-extract
# ---------------------------------------------------------------------------
_CITE_PATTERNS = (
    ("USC", re.compile(r"\b(\d+)\s+U\.?\s*S\.?\s*C\.?\s*(?:§+|Sec\.?)\s*([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*(?:\([0-9A-Za-z]+\))*)")),
    ("CFR", re.compile(r"\b(\d+)\s+C\.?\s*F\.?\s*R\.?\s*(?:(?:§+|Part)\s*)?([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*(?:\([0-9A-Za-z]+\))*)")),
    ("PUB_L", re.compile(r"\bPub\.?\s*L\.?\s*(?:No\.?\s*)?(\d+-\d+)\b")),
    ("FED_REG", re.compile(r"\b(\d+)\s+Fed\.?\s*Reg\.?\s*(\d+(?:,\d{3})*)\b")),
)


def solve_statute_cite(doc: str) -> dict:
    lines = doc.splitlines()
    if lines and lines[0].strip() in {"MEMO", "MEMO:"}:
        body = "\n".join(lines[1:])
    else:
        body = doc
    if not body.strip():
        return {"task_id": "std-legislation-statute-cite-extract", "status": "needs_more_data", "citations": [], "count": 0}

    found = []
    for kind, pat in _CITE_PATTERNS:
        for m in pat.finditer(body):
            if kind == "USC":
                norm = f"{m.group(1)} U.S.C. § {m.group(2)}"
            elif kind == "CFR":
                norm = f"{m.group(1)} C.F.R. § {m.group(2)}"
            elif kind == "PUB_L":
                norm = f"Pub. L. {m.group(1)}"
            else:
                norm = f"{m.group(1)} Fed. Reg. {m.group(2)}"
            found.append({
                "kind": kind,
                "start": m.start(),
                "end": m.end(),
                "raw": m.group(0),
                "normalized": norm,
            })
    found.sort(key=lambda c: (c["start"], c["end"], c["kind"]))
    return {
        "task_id": "std-legislation-statute-cite-extract",
        "status": "ok",
        "citations": found,
        "count": len(found),
    }


# ---------------------------------------------------------------------------
# 10. std-letter-of-credit-mt700-extract
# ---------------------------------------------------------------------------
def solve_mt700(doc: str) -> dict:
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
    lc_ref = fields["20"][0]
    m31 = re.fullmatch(r"(\d{2})(\d{2})(\d{2})(.+)", fields["31D"][0])
    expiry_date = None
    expiry_place = None
    if not m31:
        errors.append("INVALID_31D")
    else:
        try:
            expiry_date = datetime.date(2000 + int(m31.group(1)), int(m31.group(2)), int(m31.group(3))).isoformat()
            expiry_place = m31.group(4).strip()
        except ValueError:
            errors.append("INVALID_31D_DATE")

    m32 = re.fullmatch(r"([A-Z]{3})(\d+),(\d{2})", fields["32B"][0])
    currency = None
    amount_cents = None
    if not m32:
        errors.append("INVALID_32B")
    else:
        currency = m32.group(1)
        amount_cents = int(m32.group(2)) * 100 + int(m32.group(3))

    tol_plus = 0
    tol_minus = 0
    if "39A" in fields and fields["39A"][0]:
        m39 = re.fullmatch(r"(\d{1,2})/(\d{1,2})", fields["39A"][0])
        if not m39:
            errors.append("INVALID_39A")
        else:
            tol_plus, tol_minus = int(m39.group(1)), int(m39.group(2))
            if tol_plus > 99 or tol_minus > 99:
                errors.append("INVALID_39A_RANGE")

    partial = fields.get("43P", [""])[0].upper() if "43P" in fields else ""
    transship = fields.get("43T", [""])[0].upper() if "43T" in fields else ""
    port_load = fields.get("44E", [""])[0] if "44E" in fields else ""
    port_disch = fields.get("44F", [""])[0] if "44F" in fields else ""
    goods = " ".join(x for x in fields.get("45A", []) if x)
    docs = [x.lstrip("+").strip() for x in fields.get("46A", []) if x.strip()]
    return {
        "task_id": "std-letter-of-credit-mt700-extract",
        "status": "invalid" if errors else "ok",
        "lc_ref": lc_ref,
        "expiry_date": expiry_date,
        "expiry_place": expiry_place,
        "currency": currency,
        "amount_cents": amount_cents,
        "tolerance_plus_pct": tol_plus,
        "tolerance_minus_pct": tol_minus,
        "partial_shipments": partial,
        "transshipment": transship,
        "port_loading": port_load,
        "port_discharge": port_disch,
        "goods": goods,
        "documents": docs,
        "errors": sorted(errors),
    }


SOLVERS = {
    "std-lcov-coverage-rollup": solve_lcov,
    "std-logfmt-kv-parse": solve_logfmt,
    "std-loinc-mod10-check-digit": solve_loinc,
    "std-lcc-callnumber-shelf-sort": solve_lcc,
    "std-lccn-permalinks-normalize": solve_lccn,
    "std-license-header-copyright-audit": solve_spdx,
    "std-log-rotation-archive-manifest": solve_logrotate,
    "std-latex-aux-bbl-cite-extract": solve_latex,
    "std-legislation-statute-cite-extract": solve_statute_cite,
    "std-letter-of-credit-mt700-extract": solve_mt700,
}


def render(raw: str) -> str:
    task_id, doc = _extract_envelope(raw)
    result = SOLVERS[task_id](doc)
    return json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except CardError as exc:
        sys.stdout.write(str(exc) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
