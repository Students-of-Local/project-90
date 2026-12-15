#!/usr/bin/env python3
"""Independent two-layer checker for bounded synthetic Track-1/Track-2/CVV/PAN redaction (std-card-cvv-track-redact).

Layer 1 (runtime) reads ONLY case["input"] and the rendered JSON output, runs a standalone
post-redaction leak detector (never calling _clean_line), independently recomputes the exact
redaction result, and emits static rule-only FIX lines on failure.
Layer 2 (grade) runs Layer 1 and verifies canonical JSON equality against case["expected"].
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

_T1 = re.compile(r"%B[0-9]{13,19}\^[^^\r\n?]*\^[0-9]{4}[^?\s\r\n]*\?", re.ASCII)
_T2 = re.compile(r";[0-9]{13,19}=[0-9]{4}[^?\s\r\n]*\?", re.ASCII)
_UT = re.compile(
    r"(?:%B[0-9]{13,19}\^[^^\r\n?]*\^[^\s\r\n?]*|%B[0-9]{13,19}\^[^\s\r\n?]*|;[0-9]{13,19}=[^\s\r\n?]*)",
    re.ASCII,
)
_CVV_KEY = re.compile(r"(?<![A-Za-z0-9])(cvv2?|cvc2?|cid|security[ _-]?code)(?![A-Za-z0-9])", re.IGNORECASE | re.ASCII)
_CVV = re.compile(
    r"""(?<![A-Za-z0-9])(cvv2?|cvc2?|cid|security[ _-]?code)((?:\\+["']|""|["'])?(?:\s*[:=]\s*|\s+)(?:(?:\\+["']|""|["'])[ \t]*)?)([0-9]{3,4})(?![0-9])""",
    re.IGNORECASE | re.ASCII,
)
_CVV_DIGITS = re.compile(r"^\s*[0-9]{3,4}\s*$", re.ASCII)
_DIGIT_RUN = re.compile(r"[0-9]+")
_CARD_GAP = re.compile(r"[\s-]+")
_CSV_TOKEN = re.compile(r'(?:[ \t]*"((?:[^"]|"")*)"[ \t]*|([^",]*))(?=,|$)')
_CSV_ONE = re.compile(r'^[ \t]*"(?:[^"]|"")*"[ \t]*$')
_PAN_MASK = "****-****-****-"
# A long, separate numeric field can follow an already masked card.
# Leave short groups in place for the independent grouped-number check.
_MASKED_TOKEN_RX = re.compile(re.escape(_PAN_MASK) + r"[0-9]{4}(?=\s+[0-9]{9,})")
_RAW_TRACK_HINT_RX = re.compile(r"(?:%B[0-9]{13,19}\^|;[0-9]{13,19}=)", re.ASCII)
_PCI_MAX_DEPTH = 64
_PCI_MAX_INT_DIGITS = 4300


def _sloads(raw: str) -> Any:
    def _deny(tok: str) -> Any:
        raise ValueError(tok)

    def _nd(ps: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in ps:
            if k in d:
                raise ValueError(k)
            d[k] = v
        return d

    return json.loads(raw, parse_constant=_deny, object_pairs_hook=_nd)


def _cjson(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _luhn(s: str) -> bool:
    t = 0
    for i, c in enumerate(reversed(s)):
        d = int(c)
        if i % 2 == 1:
            d = d * 2 - (9 if d * 2 > 9 else 0)
        t += d
    return t % 10 == 0


def _detect(raw: str) -> str | None:
    for ln in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if ln.strip() and not ln.lstrip().startswith("#"):
            return "std-card-cvv-track-redact" if ln.strip() == "PCI_REDACT" else None
    return None


class _UnsafeJson(ValueError):
    pass


def _surrogate_present(s: str) -> bool:
    return any(0xD800 <= ord(c) <= 0xDFFF for c in s)


def _strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d or _surrogate_present(k):
            raise _UnsafeJson("dup_or_surrogate")
        d[k] = v
    return d


def _chk_int(raw_i: str) -> int:
    dig = raw_i[1:] if raw_i.startswith("-") else raw_i
    if len(dig) > _PCI_MAX_INT_DIGITS:
        raise _UnsafeJson("oversized_int")
    return int(raw_i)


def _chk_const(c: str) -> Any:
    raise _UnsafeJson(c)


def _chk_float(raw_f: str) -> float:
    v = float(raw_f)
    if not math.isfinite(v):
        raise _UnsafeJson("nonfinite")
    return v


_CHK_JSON_DEC = json.JSONDecoder(
    object_pairs_hook=_strict_pairs,
    parse_constant=_chk_const,
    parse_float=_chk_float,
    parse_int=_chk_int,
)
_CHK_STR_DEC = json.JSONDecoder()


def _bounded_span(s: str, start: int, budget: list[int]) -> tuple[str, int]:
    n = len(s)
    if start >= n or s[start] not in "{[":
        return "not_json", start
    op = s[start]
    j = start + 1
    while j < n and s[j] in " \t\r\n":
        j += 1
    if j >= n:
        return "not_json", start
    if op == "{" and s[j] not in '"}':
        return "not_json", start
    if op == "[" and s[j] not in '"]{[tfnNI-0123456789':
        return "not_json", start

    depth = 0
    in_q = False
    esc = False
    for k in range(start, n):
        budget[0] -= 1
        if budget[0] < 0:
            return "ambiguous", start
        ch = s[k]
        if in_q:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_q = False
        else:
            if ch == '"':
                in_q = True
            elif ch in "{[":
                depth += 1
                if depth > _PCI_MAX_DEPTH:
                    return "ambiguous", start
            elif ch in "}]":
                depth -= 1
                if depth == 0:
                    return "ok", k + 1
                if depth < 0:
                    return "not_json", start
    return "not_json", start


def _parse_json_at(s: str, start: int, budget: list[int]) -> tuple[str, Any, int]:
    st, _en = _bounded_span(s, start, budget)
    if st != "ok":
        return st, None, start
    try:
        obj, end_i = _CHK_JSON_DEC.raw_decode(s, start)
    except (_UnsafeJson, RecursionError):
        return "ambiguous", None, start
    except json.JSONDecodeError:
        return "not_json", None, start
    except ValueError:
        return "ambiguous", None, start

    stk = [obj]
    while stk:
        cur = stk.pop()
        if isinstance(cur, str):
            if _surrogate_present(cur):
                return "ambiguous", None, start
        elif isinstance(cur, dict):
            stk.extend(cur.values())
        elif isinstance(cur, list):
            stk.extend(cur)
    return "ok", obj, end_i


def _escaped_quoted_span(s: str, start: int) -> tuple[bool, int]:
    n = len(s)
    if start >= n or s[start] != '"':
        return False, start
    esc = False
    saw_bs = False
    for k in range(start + 1, n):
        ch = s[k]
        if esc:
            esc = False
        elif ch == "\\":
            saw_bs = True
            esc = True
        elif ch == '"':
            return saw_bs, k + 1
    return False, start


_CODE_PREFIX = re.compile(_CVV_KEY.pattern + r"""["']?(?:\s*[:=]\s*|\s+)\Z""", re.I | re.ASCII)


def _quoted_code(text: str) -> bool:
    value = text.strip()
    if len(value) >= 2 and value[0] in ('"', "'") and value[-1] == value[0]:
        value = value[1:-1]
    return _cvv_val(value)


def _hide_code(m: re.Match[str]) -> str:
    sep = m[2]
    tok = "[REDACTED_CVV]"
    if sep.rstrip().endswith(":"):
        if sep.startswith('\\"'):
            tok = '\\"' + tok + '\\"'
        elif sep.startswith('""'):
            tok = '""' + tok + '""'
        elif sep.startswith('"'):
            tok = '"' + tok + '"'
    return m[1] + sep + tok


def _hide_cards(line: str) -> tuple[str, int]:
    runs = list(_DIGIT_RUN.finditer(line))
    # Walk backwards from each end to find all possible starts.
    bounds = {}
    for j, end in enumerate(runs):
        value = ""
        for i in range(j, max(-1, j - 19), -1):
            if i < j and not _CARD_GAP.fullmatch(line, runs[i].end(), runs[i + 1].start()):
                break
            if len(runs[i][0]) + len(value) > 19:
                break
            value = runs[i][0] + value
            if len(value) >= 13 and _luhn(value):
                bounds[i] = (j, value[-4:])
    spans = []
    i = 0
    while i < len(runs):
        if i not in bounds:
            i += 1
            continue
        end, last = bounds[i]
        cursor = i + 1
        while cursor <= end and end + 1 not in bounds:
            if cursor in bounds and bounds[cursor][0] > end:
                end, last = bounds[cursor]
            cursor += 1
        spans.append((runs[i].start(), runs[end].end(), last))
        i = end + 1
    out, pos = [], 0
    for st, en, last in spans:
        out.extend((line[pos:st], _PAN_MASK + last))
        pos = en
    return "".join(out) + line[pos:], len(spans)


def _cvv_val(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return 100 <= v <= 9999
    return isinstance(v, str) and _CVV_DIGITS.fullmatch(v) is not None


def _clean_text(s: str, ct: dict[str, int], errs: list[str]) -> str:
    s, n1 = _T1.subn("[REDACTED_TRACK1]", s)
    ct["track1"] += n1
    s, n2 = _T2.subn("[REDACTED_TRACK2]", s)
    ct["track2"] += n2
    s, nu = _UT.subn("[REDACTED_UNTERMINATED_TRACK]", s)
    if nu:
        errs.append("UNTERMINATED_TRACK_SENTINEL")
    s, n4 = _hide_cards(s)
    ct["pan"] += n4
    s, n3 = _CVV.subn(_hide_code, s)
    ct["cvv"] += n3
    return s


def _code_field(key: str, value: Any, *, inherited: bool = False) -> bool:
    if type(value) is int and key.lower().endswith(("_count", "_ms")):
        return False
    return inherited or (_CVV_KEY.search(key) is not None)


def _clean_mixed(s: str, ct: dict[str, int], errs: list[str], *, depth: int = 0, inherited: bool = False) -> tuple[str, bool]:
    if depth > _PCI_MAX_DEPTH:
        raise _UnsafeJson("depth")
    if _surrogate_present(s):
        raise _UnsafeJson("surrogate")
    n = len(s)
    parts: list[str] = []
    pos = 0
    idx = 0
    changed = False
    # Share a scan limit across incomplete spans so the same suffix cannot be rescanned indefinitely.
    budget = [8 * n]
    while idx < n:
        ch = s[idx]
        if ch in "{[" and (idx == 0 or s[idx - 1] in "=: \t,;|('["):
            st, obj, end_i = _parse_json_at(s, idx, budget)
            if st == "ambiguous":
                raise _UnsafeJson("ambiguous")
            if st == "ok":
                if idx > pos:
                    seg = s[pos:idx]
                    rs = _clean_text(seg, ct, errs)
                    parts.append(rs)
                    if rs != seg:
                        changed = True
                ctx = inherited or _CODE_PREFIX.search(s, pos, idx) is not None
                ro, ch_o = _clean_json(obj, ct, errs, depth=depth, cvv_ctx=ctx)
                if ch_o:
                    parts.append(json.dumps(ro, ensure_ascii=False, allow_nan=False))
                    changed = True
                else:
                    parts.append(s[idx:end_i])
                pos = end_i
                idx = end_i
                continue
        elif ch == '"' and (idx == 0 or s[idx - 1] in "=: \t,;|('["):
            has_bs, _se = _escaped_quoted_span(s, idx)
            if has_bs:
                try:
                    dec, end_i = _CHK_STR_DEC.raw_decode(s, idx)
                except ValueError:
                    dec, end_i = None, idx
                if isinstance(dec, str):
                    if _surrogate_present(dec):
                        raise _UnsafeJson("surrogate")
                    if idx > pos:
                        seg = s[pos:idx]
                        rs = _clean_text(seg, ct, errs)
                        parts.append(rs)
                        if rs != seg:
                            changed = True
                    ctx = inherited or _CODE_PREFIX.search(s, pos, idx) is not None
                    if ctx and _quoted_code(dec):
                        ct["cvv"] += 1
                        ri, ch_i = "[REDACTED_CVV]", True
                    else:
                        ri, ch_i = _clean_mixed(dec, ct, errs, depth=depth + 1, inherited=ctx)
                    if ch_i:
                        parts.append(json.dumps(ri, ensure_ascii=False))
                        changed = True
                    else:
                        parts.append(s[idx:end_i])
                    pos = end_i
                    idx = end_i
                    continue
        idx += 1
    if pos < n:
        tail = s[pos:]
        rt = _clean_text(tail, ct, errs)
        parts.append(rt)
        if rt != tail:
            changed = True
    return "".join(parts), changed


def _clean_json(val: Any, ct: dict[str, int], errs: list[str], *, cvv_ctx: bool = False, depth: int = 0) -> tuple[Any, bool]:
    if depth >= _PCI_MAX_DEPTH and isinstance(val, (dict, list)):
        raise _UnsafeJson("depth")
    if isinstance(val, dict):
        ch_any = False
        res: dict[str, Any] = {}
        for k, v in val.items():
            is_c = _code_field(k, v, inherited=cvv_ctx)
            rk, _ = _clean_mixed(k, ct, errs, depth=depth + 1)
            if rk in res:
                raise _UnsafeJson("key collision after masking")
            if rk != k:
                ch_any = True
            if is_c and _cvv_val(v):
                res[rk] = "[REDACTED_CVV]"
                ct["cvv"] += 1
                ch_any = True
            else:
                nv, ch = _clean_json(v, ct, errs, cvv_ctx=is_c, depth=depth + 1)
                res[rk] = nv
                ch_any = ch_any or ch
        return res, ch_any
    if isinstance(val, list):
        ch_any = False
        res_l: list[Any] = []
        for it in val:
            if cvv_ctx and _cvv_val(it):
                res_l.append("[REDACTED_CVV]")
                ct["cvv"] += 1
                ch_any = True
            else:
                ni, ch = _clean_json(it, ct, errs, cvv_ctx=cvv_ctx, depth=depth + 1)
                res_l.append(ni)
                ch_any = ch_any or ch
        return res_l, ch_any
    if isinstance(val, int) and not isinstance(val, bool):
        if val >= 0:
            ds = str(val)
            if 13 <= len(ds) <= 19 and _luhn(ds):
                ct["pan"] += 1
                return _PAN_MASK + ds[-4:], True
        return val, False
    if isinstance(val, str):
        return _clean_mixed(val, ct, errs, depth=depth, inherited=cvv_ctx)
    return val, False


def _csv_record(line: str) -> list[str] | None:
    if '"' not in line or ',' not in line:
        return None
    stripped = line.lstrip()
    if stripped.startswith(('[', '{')):
        state, _, stop = _parse_json_at(stripped, 0, [8 * len(stripped)])
        if state == "ambiguous":
            raise _UnsafeJson("unsafe")
        if state == "ok" and not stripped[stop:].strip():
            return None
    fields = []
    pos = 0
    while True:
        match = _CSV_TOKEN.match(line, pos)
        if not match:
            return None
        quoted, raw = match.groups()
        fields.append(quoted.replace('""', '"') if quoted is not None else raw.lstrip(' '))
        pos = match.end()
        if pos == len(line):
            if any(len(field) > csv.field_size_limit() for field in fields):
                raise _UnsafeJson("csv")
            return fields if len(fields) > 1 else None
        pos += 1


def _clean_line(ln: str, ct: dict[str, int], errs: list[str]) -> str:
    if _surrogate_present(ln):
        raise _UnsafeJson("surrogate")
    st = ln.lstrip()
    if st.startswith('"') and _CSV_ONE.fullmatch(ln) and '""' in ln:
        try:
            cells = next(csv.reader([ln.strip()], strict=True))
        except (csv.Error, StopIteration) as exc:
            raise _UnsafeJson("csv") from exc
        if len(cells) == 1:
            rc, ch = _clean_mixed(cells[0], ct, errs)
            if ch:
                buf = io.StringIO()
                csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="").writerow([rc])
                return buf.getvalue()
            return ln
    cells = _csv_record(ln)
    if cells is not None:
        all_q = st.startswith('"') and ln.rstrip().endswith('"') and '","' in ln
        nc: list[str] = []
        ch_any = False
        for cell in cells:
            rc, ch = _clean_mixed(cell, ct, errs)
            nc.append(rc if ch else cell)
            ch_any = ch_any or ch
        if ch_any:
            buf = io.StringIO()
            csv.writer(buf, quoting=(csv.QUOTE_ALL if all_q else csv.QUOTE_MINIMAL), lineterminator="").writerow(nc)
            return buf.getvalue()
        return ln
    out, _ch = _clean_mixed(ln, ct, errs)
    return out


def _text_leaks_pci(text: str) -> bool:
    """Standalone conservative leak scanner for plain text (never calls _clean_line)."""
    if _surrogate_present(text):
        return True
    if _RAW_TRACK_HINT_RX.search(text):
        return True
    if _CVV.search(text):
        return True
    # A mask followed by further card groups cannot hide a partial match.
    neutral = _MASKED_TOKEN_RX.sub(" [MASKED_PAN] ", text)
    runs = list(_DIGIT_RUN.finditer(neutral))
    for i, first in enumerate(runs):
        en = first.end()
        digs = ""
        for j in range(i, min(i + 19, len(runs))):
            grp = runs[j]
            if j > i and not _CARD_GAP.fullmatch(neutral[en:grp.start()]):
                break
            if len(digs) + len(grp[0]) > 19:
                break
            digs += grp[0]
            en = grp.end()
            if len(digs) >= 13 and digs.isdigit() and _luhn(digs):
                return True
    return False


def _mixed_leaks_pci(text: str, *, depth: int = 0, inherited: bool = False) -> bool:
    if depth > _PCI_MAX_DEPTH or _surrogate_present(text):
        return True
    n = len(text)
    pos = 0
    idx = 0
    # Share a scan limit across incomplete spans so the same suffix cannot be rescanned indefinitely.
    budget = [8 * n]
    while idx < n:
        ch = text[idx]
        if ch in "{[" and (idx == 0 or text[idx - 1] in "=: \t,;|('["):
            st, obj, end_i = _parse_json_at(text, idx, budget)
            if st == "ambiguous":
                return True
            if st == "ok":
                if idx > pos and _text_leaks_pci(text[pos:idx]):
                    return True
                under = inherited or bool(_CODE_PREFIX.search(text, pos, idx))
                if _obj_leaks_pci(obj, depth=depth, under_cvv=under):
                    return True
                pos = end_i
                idx = end_i
                continue
        elif ch == '"' and (idx == 0 or text[idx - 1] in "=: \t,;|('["):
            has_bs, _se = _escaped_quoted_span(text, idx)
            if has_bs:
                try:
                    dec, end_i = _CHK_STR_DEC.raw_decode(text, idx)
                except ValueError:
                    dec, end_i = None, idx
                if isinstance(dec, str):
                    if _surrogate_present(dec):
                        return True
                    if idx > pos and _text_leaks_pci(text[pos:idx]):
                        return True
                    under = inherited or bool(_CODE_PREFIX.search(text, pos, idx))
                    if under and _quoted_code(dec):
                        return True
                    if _mixed_leaks_pci(dec, depth=depth + 1, inherited=under):
                        return True
                    pos = end_i
                    idx = end_i
                    continue
        idx += 1
    if pos < n and _text_leaks_pci(text[pos:]):
        return True
    return False


def _obj_leaks_pci(obj: Any, *, under_cvv: bool = False, depth: int = 0) -> bool:
    if depth >= _PCI_MAX_DEPTH and isinstance(obj, (dict, list)):
        return True
    if isinstance(obj, dict):
        for k, v in obj.items():
            if _mixed_leaks_pci(k, depth=depth + 1):
                return True
            is_c = _code_field(k, v, inherited=under_cvv)
            if is_c and _cvv_val(v):
                return True
            if _obj_leaks_pci(v, under_cvv=is_c, depth=depth + 1):
                return True
        return False
    if isinstance(obj, list):
        for it in obj:
            if under_cvv and _cvv_val(it):
                return True
            if _obj_leaks_pci(it, under_cvv=under_cvv, depth=depth + 1):
                return True
        return False
    if isinstance(obj, int) and not isinstance(obj, bool):
        return obj >= 0 and 13 <= len(str(obj)) <= 19 and _luhn(str(obj))
    if isinstance(obj, str):
        return _mixed_leaks_pci(obj, depth=depth, inherited=under_cvv)
    return False


def _pci_output_has_leak(lines: list[Any]) -> bool:
    """Independent post-redaction leak detector: never calls _clean_line."""
    for ln in lines:
        if not isinstance(ln, str) or _surrogate_present(ln):
            return True
        st = ln.lstrip()
        if st.startswith('"') and _CSV_ONE.fullmatch(ln) and '""' in ln:
            try:
                cells = next(csv.reader([ln.strip()], strict=True))
            except (csv.Error, StopIteration):
                return True
            if len(cells) == 1:
                if _mixed_leaks_pci(cells[0]):
                    return True
                continue
        try:
            cells = _csv_record(ln)
        except _UnsafeJson:
            return True
        if cells is not None:
            if any(_mixed_leaks_pci(cell) for cell in cells):
                return True
            continue
        if _mixed_leaks_pci(ln):
            return True
    return False


def _rc_pci(doc: str) -> dict[str, Any]:
    rl = doc.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    rl = [ln for ln in rl if ln.strip() and not ln.lstrip().startswith("#")]
    if not rl or rl[0].strip() != "PCI_REDACT":
        return {"task_id": "std-card-cvv-track-redact", "status": "needs_more_data", "redacted_lines": [], "errors": ["MISSING_PCI_HEADER"]}
    bd = rl[1:]
    if not bd:
        return {"task_id": "std-card-cvv-track-redact", "status": "needs_more_data", "redacted_lines": [], "errors": ["NO_PCI_LINES"]}
    ct = {"track1": 0, "track2": 0, "cvv": 0, "pan": 0}
    errors: list[str] = []
    try:
        ol = [_clean_line(ln, ct, errors) for ln in bd]
    except (_UnsafeJson, RecursionError):
        return {
            "task_id": "std-card-cvv-track-redact",
            "status": "invalid",
            "redacted_lines": [],
            "counts": {"track1": 0, "track2": 0, "cvv": 0, "pan": 0},
            "findings_total": 0,
            "errors": ["AMBIGUOUS_OR_UNSAFE_JSON"],
        }
    errs = sorted(set(errors))
    return {"task_id": "std-card-cvv-track-redact", "status": "invalid" if errs else "valid", "redacted_lines": ol, "counts": ct, "findings_total": sum(ct.values()), "errors": errs}



RECOMPUTE = {
    "std-card-cvv-track-redact": _rc_pci,
}


def check_runtime(case_input: str, output: str) -> list[str]:
    text = output.strip()
    if not text:
        return ["FIX: output must be a non-empty JSON payload."]
    try:
        actual = _sloads(text)
    except ValueError:
        return ["FIX: output must be RFC 8259 JSON without markdown fences."]
    if not isinstance(actual, dict):
        return ["FIX: output must be a top-level JSON mapping."]
    tid = actual.get("task_id")
    if not isinstance(tid, str) or tid not in RECOMPUTE:
        return ["FIX: choose exact task_id std-card-cvv-track-redact."]
    if not isinstance(case_input, str):
        return ["FIX: source artifact must be plain text."]
    detected = _detect(case_input)
    if detected is not None and detected != tid:
        return ["FIX: task_id does not match the input banner."]
    computed = RECOMPUTE[detected or tid](case_input)
    rlines = actual.get("redacted_lines")
    if not isinstance(rlines, list) or _pci_output_has_leak(rlines):
        return ["FIX: Return one block only. Copy EVERY line and character of the user input verbatim (including its first banner line) between BEGIN_DOC and END_DOC, then END_DOC and stop."]
    if _cjson(actual) != _cjson(computed):
        if actual.get("status") == "needs_more_data" and computed.get("status") != "needs_more_data":
            return ["FIX: keep the exact first banner line and ALL data lines verbatim between BEGIN_DOC and END_DOC, then stop."]
        return ["FIX: Return one block only. Copy EVERY line and character of the user input verbatim (including its first banner line) between BEGIN_DOC and END_DOC, then END_DOC and stop."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: expected payload missing or malformed."]
    if _cjson(_sloads(output.strip())) != _cjson(expected):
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
