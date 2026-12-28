"""Deterministic, read-only preprocessors for messy text and multimodal inputs.

Preprocessors run ONLY during distilled/hybrid inference (never bare/bare_schema) and
during `p90 audit-honesty`. They never receive `expected`, `ground_truth`, or real case IDs.
Their output (`facts`) is injected into the student prompt and, when `runtime_reads_input`
is true, into the runtime checker payload so `scripts/check.py` can verify grounding against
real pixel metrics and raw text anchors.
"""
from __future__ import annotations

from bisect import bisect_right
import hashlib
import json
import re
import sys
import time
import types
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from p90.schema import (
    BUILTIN_PREPROCESSORS,
    SUPPORTED_IMAGE_SUFFIXES,
    SkillSpec,
    resolve_eval_asset,
)


def _norm_const(c: Any) -> Any:
    if isinstance(c, types.CodeType):
        return _code_fingerprint(c)
    if isinstance(c, frozenset):
        return ("frozenset", tuple(sorted((_norm_const(x) for x in c), key=repr)))
    if isinstance(c, tuple):
        return ("tuple", tuple(_norm_const(x) for x in c))
    return (type(c).__name__, repr(c))


def _code_fingerprint(co: types.CodeType) -> tuple[Any, ...]:
    """Deterministic structural fingerprint of a compiled Python CodeType (module constants, regexes, classes, functions)."""
    consts = tuple(_norm_const(c) for c in co.co_consts)
    return (
        co.co_name,
        co.co_argcount,
        co.co_posonlyargcount,
        co.co_kwonlyargcount,
        co.co_flags,
        co.co_code,
        consts,
        co.co_names,
        co.co_varnames,
        co.co_freevars,
        co.co_cellvars,
    )


_PREPROCESS_SOURCE_PATH = Path(__file__).resolve()
LOADED_PREPROCESS_SHA256 = hashlib.sha256(_PREPROCESS_SOURCE_PATH.read_bytes()).hexdigest()
LOADED_PREPROCESS_CODE_FP = _code_fingerprint(sys._getframe(0).f_code)


def verify_loaded_module_matches_source(
    mod_name: str,
    src_path: Path,
    loaded_sha256: str,
    loaded_code_fp: tuple[Any, ...],
) -> str:
    """Verify the executing module-level CodeType matches the exact current source bytes on disk."""
    if not src_path.is_file():
        raise RuntimeError(f"Preprocessing source file missing: {src_path.name!r}")
    disk_bytes = src_path.read_bytes()
    disk_sha = hashlib.sha256(disk_bytes).hexdigest()
    if disk_sha != loaded_sha256:
        raise RuntimeError(
            f"{mod_name} source changed on disk after import; restart Python before evaluating."
        )
    fresh_code = compile(disk_bytes, str(src_path), "exec", dont_inherit=True, optimize=sys.flags.optimize)
    if _code_fingerprint(fresh_code) != loaded_code_fp:
        raise RuntimeError(
            f"Loaded bytecode for {mod_name} does not match current source on disk (stale .pyc); clear __pycache__ and restart."
        )
    return disk_sha


def verify_loaded_preprocess_matches_source() -> str:
    """Return verified SHA-256 of p90.preprocess only when executing module bytecode matches disk source."""
    return verify_loaded_module_matches_source(
        __name__,
        _PREPROCESS_SOURCE_PATH,
        LOADED_PREPROCESS_SHA256,
        LOADED_PREPROCESS_CODE_FP,
    )

# Regexes for deterministic anchor extraction (linear-time, ReDoS-safe, ASCII digits)
_HSPACE = r"[ \t\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]*"
_MONTH_RE = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December"
    r"|Sept\.?|Sep\.?|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Jun\.?|Jul\.?|Aug\.?|Oct\.?|Nov\.?|Dec\.?)"
)
_COUNTRY_DOLLAR_PREFIX = r"\b(?:USD|CAD|AUD|NZD|HKD|SGD|MXN|TWD|US|CA|AU|NZ|HK|SG|NT|MX|TW|A|C|S|R)"
_CURRENCY_SYM = rf"(?:(?:{_COUNTRY_DOLLAR_PREFIX})?\${_HSPACE}|€{_HSPACE}|£{_HSPACE}|\bUSD{_HSPACE}|\bEUR{_HSPACE}|\bGBP{_HSPACE}|\bRM{_HSPACE})"
_HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b", re.ASCII)
_CURRENCY_RE = re.compile(
    rf"(?:([-\u2212]){_HSPACE}{_CURRENCY_SYM}|(?<![\-\u2212]){_CURRENCY_SYM}(?:([-\u2212]){_HSPACE})?)(\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.(\d{{1,2}}))?(?![0-9A-Za-z%]|,\d|\.\d)",
    re.I | re.ASCII,
)
_CHAINED_SUB_DECIMAL_RE = re.compile(
    rf"{_HSPACE}([-\u2212]){_HSPACE}(\d{{1,3}}(?:,\d{{3}})+|\d+)\.(\d{{2}})(?![A-Za-z0-9%]|\.\d)",
    re.ASCII,
)
_TRAILING_UNIT_RE = re.compile(
    rf"{_HSPACE}(?:(?:dpi|ppi|px|mm|cm|in|inch|inches|pt|ft|m)\b|%(?=\s|$|[,.;:)\]}}]))",
    re.I | re.ASCII,
)
_HOSTNAME_FULL_RE = re.compile(
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\.(?:com|org|net|edu|gov|io|dev|app|coop|ai|us|uk|ca|eu|de|fr|jp|info|biz|co)",
    re.I | re.ASCII,
)
_DATE_RE = re.compile(
    rf"(?:(?<![0-9.])\d{{4}}([-/.])\d{{1,2}}\1\d{{1,2}}\b|(?<![0-9.])\d{{1,2}}([-/.])\d{{1,2}}\2\d{{2,4}}\b"
    rf"|\b\d{{1,2}}\s+{_MONTH_RE}\s+\d{{2,4}}\b"
    rf"|\b{_MONTH_RE}\s+\d{{1,2}},?\s+\d{{4}}\b)",
    re.I | re.ASCII,
)
_CELL_RANGE_RE = re.compile(
    rf"(?<![A-Za-z0-9_$])(\$?[A-Za-z]{{1,3}}\$?[1-9]\d{{0,6}}){_HSPACE}:{_HSPACE}(\$?[A-Za-z]{{1,3}}\$?[1-9]\d{{0,6}})(?![A-Za-z0-9_]|\.\d)",
    re.ASCII,
)
_ROW_RANGE_RE = re.compile(
    rf"(?<![A-Za-z0-9_$:])(\$?[1-9]\d{{0,6}}){_HSPACE}:{_HSPACE}(\$?[1-9]\d{{0,6}})(?![A-Za-z0-9_:]|\.\d)",
    re.ASCII,
)
_CELL_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_$])(\$?[A-Za-z]{1,3}\$?[1-9]\d{0,6})(?![A-Za-z0-9_]|\.\d)",
    re.ASCII,
)
_INVALID_CELL_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_$])(\$?[A-Za-z]{1,3}\$?0)(?![A-Za-z0-9_]|\.\d)",
    re.ASCII,
)
_CELL_PARTS_RE = re.compile(r"^(\$?)([A-Za-z]{1,3})(\$?)([0-9]+)$", re.ASCII)
_THOUSANDS_SUFFIX_RE = re.compile(r",\d{3}(?!\d)", re.ASCII)
_CURRENCY_CODE_CELL_RE = re.compile(r"^(?:USD|EUR|GBP|RM)\d", re.ASCII)
_NON_CELL_CURRENCY_PREFIXES = frozenset(
    {"US", "CA", "AU", "NZ", "HK", "SG", "NT", "MX", "TW", "USD", "CAD", "AUD", "NZD", "HKD", "SGD", "MXN", "TWD", "EUR", "GBP", "RM"}
)
_NON_CELL_SINGLE_CURRENCY_PREFIXES = frozenset({"A", "C", "S", "R"})
_NON_CELL_TWO_LETTER_WORDS = frozenset({"AT", "BY", "IN", "OF", "ON", "OR", "TO", "IS", "AS"})
_HSPACE_CHARS_SET = frozenset(" \t\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000")
_UNIT_NUM_RE = re.compile(
    rf"(?:([-\u2212]){_HSPACE}(\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.(\d+))?{_HSPACE}(?:(dpi|ppi|px|mm|cm|in|inch|inches|pt|ft|m)\b|(%)(?=\s|$|[,.;:)\]}}]))|"
    rf"(?<![A-Za-z0-9.,\-\u2212])(\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.(\d+))?{_HSPACE}(?:(dpi|ppi|px|mm|cm|in|inch|inches|pt|ft|m)\b|(%)(?=\s|$|[,.;:)\]}}])))",
    re.I | re.ASCII,
)


_CHAINED_SUB_PROSE_IN_RE = re.compile(rf"{_HSPACE}in{_HSPACE}[A-Za-z]{{2,}}\b", re.I | re.ASCII)


def _followed_by_unit(text: str, pos: int, *, in_currency_chain: bool = False) -> bool:
    """O(1)-allocation anchored check for optional horizontal whitespace followed by a supported measurement unit or '%'."""
    if _TRAILING_UNIT_RE.match(text, pos) is None:
        return False
    if in_currency_chain and _CHAINED_SUB_PROSE_IN_RE.match(text, pos) is not None:
        return False
    return True


def _is_valid_excel_col(col: str) -> bool:
    return len(col) <= 2 or (len(col) == 3 and col.upper() <= "XFD")


_FORMULA_OP_CHARS = frozenset("+-*/^&<>=:%")
_FORMULA_BODY_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_$:!.,(){}+-*/^&<>='%#@")


class _SpanIndex:
    """Sorted, merged disjoint intervals with O(log n) point and overlap lookup."""

    __slots__ = ("_starts", "_ends")

    def __init__(self, raw_spans: list[tuple[int, int]]) -> None:
        if not raw_spans:
            self._starts: list[int] = []
            self._ends: list[int] = []
            return
        ordered = sorted(raw_spans)
        starts = [ordered[0][0]]
        ends = [ordered[0][1]]
        for s, e in ordered[1:]:
            if s <= ends[-1]:
                if e > ends[-1]:
                    ends[-1] = e
            else:
                starts.append(s)
                ends.append(e)
        self._starts = starts
        self._ends = ends

    def __len__(self) -> int:
        return len(self._starts)

    def contains_point(self, pos: int) -> bool:
        idx = bisect_right(self._starts, pos) - 1
        return idx >= 0 and pos < self._ends[idx]

    def overlaps(self, start: int, end: int) -> bool:
        idx = bisect_right(self._starts, start) - 1
        if idx >= 0 and self._ends[idx] > start:
            return True
        nxt = idx + 1
        return nxt < len(self._starts) and self._starts[nxt] < end


def _precompute_quote_runs(text: str, start: int, end: int, quote_ch: str, *, allow_empty: bool) -> dict[int, int]:
    """O(line_len) map from each quote position to its Excel-escaped closing end, independent of preceding prose parity."""
    runs: list[tuple[int, int]] = []
    j = start
    while j < end:
        if text[j] == quote_ch:
            r0 = j
            while j < end and text[j] == quote_ch:
                j += 1
            runs.append((r0, j))
        else:
            j += 1
    out: dict[int, int] = {}
    next_odd_end: int | None = None
    for r0, r1 in reversed(runs):
        for pos in range(r0, r1):
            rem = r1 - (pos + 1)
            close_end = r1 if (rem & 1) == 1 else next_odd_end
            if close_end is not None and (allow_empty or close_end > pos + 2):
                out[pos] = close_end
        if ((r1 - r0) & 1) == 1:
            next_odd_end = r1
    return out


def _precompute_formula_delimiters(text: str) -> tuple[dict[int, int], dict[int, int], dict[int, int]]:
    """Single O(n) pass mapping every line-local `"..."`, `'...'`, and balanced `[...]` to its end index."""
    dquote_end: dict[int, int] = {}
    squote_end: dict[int, int] = {}
    bracket_end: dict[int, int] = {}
    n = len(text)
    i = 0
    while i < n:
        line_end = i
        while line_end < n and text[line_end] not in ("\n", "\r"):
            line_end += 1
        dquote_end.update(_precompute_quote_runs(text, i, line_end, '"', allow_empty=True))
        squote_end.update(_precompute_quote_runs(text, i, line_end, "'", allow_empty=False))
        stack: list[int] = []
        j = i
        while j < line_end:
            cj = text[j]
            if cj == "[":
                stack.append(j)
            elif cj == "]" and stack:
                bracket_end[stack.pop()] = j + 1
            j += 1
        i = line_end + 1
    return dquote_end, squote_end, bracket_end


_PROSE_ASSIGN_CURRENCY_MATCH_RE = re.compile(
    rf"(?:[+\-\u2212]{_HSPACE})?{_CURRENCY_SYM}(?:[+\-\u2212]{_HSPACE})?(\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.(\d{{1,2}}))?(?![0-9A-Za-z_%\$:]|,\d|\.\d)",
    re.I | re.ASCII,
)
_CHAINED_SUB_MONEY_RE = re.compile(
    rf"{_HSPACE}([-\u2212]){_HSPACE}(?:({_CURRENCY_SYM})(\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.(\d{{1,2}}))?|(\d{{1,3}}(?:,\d{{3}})+|\d+)\.(\d{{2}}))(?![A-Za-z0-9_%\$:]|\.\d)",
    re.I | re.ASCII,
)
_FORMULA_CONTINUE_OPS = frozenset("+-*/^&<>=:#%")
_PROSE_RATE_UNIT_RE = re.compile(r"[A-Za-z]{1,12}(?![A-Za-z0-9_(\[!$])", re.ASCII)
_UPPER_FUNC_START_RE = re.compile(r"[A-Z][A-Z0-9_.]{0,31}\(", re.ASCII)
_DOLLAR_ROW_RANGE_RE = re.compile(
    rf"(?<![A-Za-z0-9_$:])(?:\$[1-9]\d{{0,6}}{_HSPACE}:{_HSPACE}\$?[1-9]\d{{0,6}}|[1-9]\d{{0,6}}{_HSPACE}:{_HSPACE}\$[1-9]\d{{0,6}})(?![A-Za-z0-9_:]|\.\d)",
    re.ASCII,
)
_ARITH_OP_RE = re.compile(r"[+\-*/^&<>]")
_FORMULA_INTRO_WORDS = frozenset(
    {
        "enter", "type", "write", "put", "use", "formula", "formulas", "cell", "cells",
        "try", "input", "insert", "paste", "copy", "see", "run", "with", "is", "was",
        "are", "be", "to", "in", "at", "for", "of", "from", "like", "as", "returns",
        "return", "gives", "give", "yields", "yield", "becomes", "become", "equals",
        "equal", "sets", "set", "evaluate", "evaluates", "compute", "computes",
        "calculate", "calculates",
    }
)


def _scan_formula_expr(
    text: str,
    j: int,
    n: int,
    dquote_end: dict[int, int],
    squote_end: dict[int, int],
    bracket_end: dict[int, int],
    local_strs: list[tuple[int, int]],
    local_structs: list[tuple[int, int]],
    *,
    last_nonspace: str = "=",
) -> int:
    """Shared O(n) spreadsheet expression tail scanner used for explicit '=' formulas and bare-call continuations."""
    depth = 0
    brace_depth = 0
    while j < n:
        cj = text[j]
        in_group = depth > 0 or brace_depth > 0
        if cj in ("\n", "\r") or (cj == ";" and not in_group):
            break
        if cj in ('"', "'", "["):
            nxt, tok_mark = _advance_formula_delim(
                text, j, n, dquote_end, squote_end, bracket_end, local_strs, local_structs
            )
            if nxt is None:
                break
            last_nonspace = tok_mark
            j = nxt
        elif cj == "(":
            depth += 1
            last_nonspace = cj
            j += 1
        elif cj == ")":
            if depth == 0:
                break
            depth -= 1
            last_nonspace = cj
            j += 1
        elif cj == "{":
            brace_depth += 1
            last_nonspace = cj
            j += 1
        elif cj == "}":
            if brace_depth == 0:
                break
            brace_depth -= 1
            last_nonspace = cj
            j += 1
        elif cj == "," and not in_group:
            break
        elif cj == ";" and in_group:
            last_nonspace = cj
            j += 1
        elif cj in _HSPACE_CHARS_SET:
            k = j
            while k < n and text[k] in _HSPACE_CHARS_SET:
                k += 1
            if k >= n or text[k] in ("\n", "\r") or (text[k] == ";" and not in_group):
                break
            if in_group or text[k] in _FORMULA_OP_CHARS or last_nonspace in _FORMULA_OP_CHARS or last_nonspace == ",":
                j = k
                continue
            break
        elif cj in _FORMULA_BODY_CHARS or cj.isalnum():
            last_nonspace = cj
            j += 1
        else:
            break
    return j


def _advance_formula_delim(
    text: str,
    j: int,
    limit: int,
    dquote_end: dict[int, int],
    squote_end: dict[int, int],
    bracket_end: dict[int, int],
    str_spans: list[tuple[int, int]],
    struct_spans: list[tuple[int, int]],
) -> tuple[int | None, str]:
    """Shared O(1) delimiter advancement for `"..."`, `'...'`, and `[...]` in explicit and bare formula scanners."""
    cj = text[j]
    if cj == '"':
        end = dquote_end.get(j)
        if end is None or end > limit:
            return None, ""
        str_spans.append((j, end))
        return end, '"'
    if cj == "'":
        end = squote_end.get(j)
        if end is None or end > limit:
            return None, ""
        return end, "'"
    if cj == "[":
        end = bracket_end.get(j)
        if end is None or end > limit:
            return None, ""
        struct_spans.append((j, end))
        return end, "]"
    return j, ""


def _formula_spans(text: str) -> tuple[_SpanIndex, _SpanIndex, _SpanIndex, _SpanIndex]:
    """Find O(n) spans of spreadsheet formulas, quoted strings, structured bracket refs, and prose currency assignments."""
    n = len(text)
    dquote_end, squote_end, bracket_end = _precompute_formula_delimiters(text)
    spans: list[tuple[int, int]] = []
    str_spans: list[tuple[int, int]] = []
    struct_spans: list[tuple[int, int]] = []
    prose_curr_spans: list[tuple[int, int]] = []
    cur_line_end = 0
    i = 0
    while i < n:
        if i >= cur_line_end:
            cur_line_end = i
            while cur_line_end < n and text[cur_line_end] not in ("\n", "\r"):
                cur_line_end += 1
        ch = text[i]
        force_formula = False
        rhs_start = i + 1
        if ch == "=":
            # Distinguish prose currency assignments (`TOTAL=A$50`, `TOTAL = US$50/month`, `TOTAL=US$100-42.50 in USD`)
            # from spreadsheet formulas (`TOTAL=US$50+B1`, `TOTAL=B4+US$50`, `TOTAL=$1:$3`, `TOTAL =A$50#`, `In B4 enter =A$50`).
            p_prev = i - 1
            while p_prev >= 0 and text[p_prev] in _HSPACE_CHARS_SET:
                p_prev -= 1
            preceded_by_label = p_prev >= 0 and (text[p_prev].isalnum() or text[p_prev] == "_")
            if preceded_by_label:
                w0 = p_prev
                while w0 > 0 and (text[w0 - 1].isalnum() or text[w0 - 1] == "_"):
                    w0 -= 1
                prev_word = text[w0 : p_prev + 1]
                k_rhs = i + 1
                while k_rhs < n and text[k_rhs] in _HSPACE_CHARS_SET:
                    k_rhs += 1
                cm = _PROSE_ASSIGN_CURRENCY_MATCH_RE.match(text, k_rhs)
                if cm is not None:
                    money_end = cm.end()
                    stopped_at_unit = False
                    while (csub := _CHAINED_SUB_MONEY_RE.match(text, money_end)) is not None:
                        has_sym = csub.group(2) is not None
                        if not has_sym and _followed_by_unit(text, csub.end(), in_currency_chain=True):
                            stopped_at_unit = True
                            break
                        money_end = csub.end()
                    k_after = money_end
                    while k_after < n and text[k_after] in _HSPACE_CHARS_SET:
                        k_after += 1
                    if not stopped_at_unit and k_after < n and text[k_after] in ("-", "\u2212"):
                        um = _UNIT_NUM_RE.match(text, k_after)
                        if um is not None:
                            k_u = um.end()
                            while k_u < n and text[k_u] in _HSPACE_CHARS_SET:
                                k_u += 1
                            if k_u >= n or text[k_u] not in "+-*/^&<>=":
                                stopped_at_unit = True
                    is_formula_cont = False
                    if not stopped_at_unit and k_after < n:
                        op_ch = text[k_after]
                        if op_ch in ("#", ":"):
                            is_formula_cont = True
                        elif op_ch == "%":
                            k_pct = k_after + 1
                            while k_pct < n and text[k_pct] in _HSPACE_CHARS_SET:
                                k_pct += 1
                            if k_pct < n and text[k_pct] in "+-*/^&<>=":
                                is_formula_cont = True
                        elif op_ch in "+-*/^&<>=":
                            k_op = k_after + 1
                            if op_ch in "<>" and k_op < n and text[k_op] in "=>":
                                k_op += 1
                            while k_op < n and text[k_op] in _HSPACE_CHARS_SET:
                                k_op += 1
                            if k_op < n:
                                if op_ch == "=" and _PROSE_ASSIGN_CURRENCY_MATCH_RE.match(text, k_op) is not None:
                                    is_formula_cont = False
                                elif op_ch == "/" and _PROSE_RATE_UNIT_RE.match(text, k_op) is not None:
                                    is_formula_cont = False
                                elif text[k_op] in "$('\"{@+-_[" or text[k_op].isalnum():
                                    is_formula_cont = True
                    space_before_eq = i > 0 and text[i - 1] in _HSPACE_CHARS_SET
                    attached_after_eq = (
                        i + 1 < n
                        and text[i + 1] not in _HSPACE_CHARS_SET
                        and text[i + 1] not in ("\n", "\r")
                    )
                    if is_formula_cont:
                        force_formula = True
                        rhs_start = k_rhs
                    elif space_before_eq and attached_after_eq and prev_word.lower() in _FORMULA_INTRO_WORDS:
                        force_formula = True
                        rhs_start = i + 1
                    else:
                        prose_curr_spans.append((cm.start(), money_end))
                        i = money_end
                        continue
                elif k_rhs < n and text[k_rhs] not in ("\n", "\r"):
                    # Scan-then-classify non-currency labeled RHS once in O(n): recognize spreadsheet expressions
                    # (`TOTAL=-B4+US$50`, `TOTAL=2*B4+US$50`, `TOTAL=Table1[Sales]+US$50`, `TOTAL=$1:$3`) while
                    # leaving prose timestamps/values (`Start=12:30 PM`, `End = 14:45`, `status = ok`) untouched.
                    cand_strs: list[tuple[int, int]] = []
                    cand_structs: list[tuple[int, int]] = []
                    cand_end = _scan_formula_expr(
                        text,
                        k_rhs,
                        n,
                        dquote_end,
                        squote_end,
                        bracket_end,
                        cand_strs,
                        cand_structs,
                        last_nonspace="=",
                    )
                    expr = text[k_rhs:cand_end]
                    is_sheet_rhs = bool(
                        cand_structs
                        or _UPPER_FUNC_START_RE.search(expr)
                        or _SHEET_QUAL_RE.search(expr)
                        or _CELL_RANGE_RE.search(expr)
                        or _DOLLAR_ROW_RANGE_RE.search(expr)
                        or any(c in expr for c in ("(", "{", "#", "@"))
                        or (_ARITH_OP_RE.search(expr) is not None and _CELL_REF_RE.search(expr) is not None)
                    )
                    if is_sheet_rhs and cand_end > i + 1:
                        spans.append((i, cand_end))
                        str_spans.extend(cand_strs)
                        struct_spans.extend(cand_structs)
                        i = max(cand_end, i + 1)
                        continue
                    i = max(cand_end, i + 1)
                    continue

        # Leading '=' starts a spreadsheet formula when forced by continuation/intro prose, or when not attached
        # to a preceding label (`TOTAL=`) and immediately followed by a non-whitespace formula token.
        if force_formula or (
            ch == "="
            and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_"))
            and (i + 1 < n and text[i + 1] not in _HSPACE_CHARS_SET and text[i + 1] not in ("\n", "\r"))
        ):
            start = i
            local_strs: list[tuple[int, int]] = []
            local_structs: list[tuple[int, int]] = []
            j = _scan_formula_expr(
                text,
                rhs_start if force_formula else (i + 1),
                n,
                dquote_end,
                squote_end,
                bracket_end,
                local_strs,
                local_structs,
                last_nonspace="=",
            )
            if j > start + 1:
                spans.append((start, j))
                str_spans.extend(local_strs)
                struct_spans.extend(local_structs)
            i = max(j, i + 1)
            continue
        if ch == "[" and i > 0 and (text[i - 1].isalnum() or text[i - 1] == "_"):
            # Standalone table-qualified structured reference like Table1[Budget $50] or Table1[Sheet1]
            end_b = bracket_end.get(i)
            if end_b is not None:
                struct_spans.append((i, end_b))
                i = end_b
                continue
        if ch == "(" and i > 0 and (text[i - 1].isalnum() or text[i - 1] == "_"):
            # Bare uppercase spreadsheet function call like SUM(A$1:B$12) or SUM(B4)+AAA$12
            k = i - 1
            while k >= 0 and (text[k].isalnum() or text[k] in ("_", ".")):
                k -= 1
            fn_name = text[k + 1 : i]
            if fn_name and fn_name[0].isalpha() and fn_name.isupper() and len(fn_name) <= 32:
                line_end = cur_line_end
                open_stack: list[int | None] = [k + 1]
                inner_closed: list[tuple[int, int]] = []
                local_strs = []
                local_structs = []
                j = i + 1
                aborted_delim = False
                while j < line_end and open_stack:
                    cj = text[j]
                    if cj in ('"', "'", "["):
                        nxt, _tok_mark = _advance_formula_delim(
                            text, j, line_end, dquote_end, squote_end, bracket_end, local_strs, local_structs
                        )
                        if nxt is None:
                            aborted_delim = True
                            break
                        j = nxt
                        continue
                    if cj == "(":
                        inner_fn: int | None = None
                        if j > i + 1 and (text[j - 1].isalnum() or text[j - 1] == "_"):
                            m_k = j - 1
                            while m_k > i and (text[m_k].isalnum() or text[m_k] in ("_", ".")):
                                m_k -= 1
                            cand = text[m_k + 1 : j]
                            if cand and cand[0].isalpha() and cand.isupper() and len(cand) <= 32:
                                inner_fn = m_k + 1
                        open_stack.append(inner_fn)
                    elif cj == ")":
                        fn_start = open_stack.pop()
                        if not open_stack:
                            j += 1
                            break
                        if fn_start is not None:
                            inner_closed.append((fn_start, j + 1))
                    j += 1
                if not open_stack:
                    # Extend bare call across trailing formula arithmetic/spill operators (e.g. SUM(B4)+AAA$12)
                    k_cont = j
                    while k_cont < line_end and text[k_cont] in _HSPACE_CHARS_SET:
                        k_cont += 1
                    if k_cont < line_end and text[k_cont] in _FORMULA_CONTINUE_OPS:
                        j = _scan_formula_expr(
                            text,
                            k_cont,
                            n,
                            dquote_end,
                            squote_end,
                            bracket_end,
                            local_strs,
                            local_structs,
                            last_nonspace=")",
                        )
                    spans.append((k + 1, j))
                    str_spans.extend(local_strs)
                    struct_spans.extend(local_structs)
                    i = j
                    continue
                if inner_closed:
                    inner_idx = _SpanIndex(inner_closed)
                    spans.extend(inner_closed)
                    for s0, s1 in local_strs:
                        if inner_idx.overlaps(s0, s1):
                            str_spans.append((s0, s1))
                    for s0, s1 in local_structs:
                        if inner_idx.overlaps(s0, s1):
                            struct_spans.append((s0, s1))
                i = (j + 1) if aborted_delim else max(j, i + 1)
                continue
        i += 1
    return _SpanIndex(spans), _SpanIndex(str_spans), _SpanIndex(struct_spans), _SpanIndex(prose_curr_spans)


def _accept_cell_ref(
    text: str,
    ms: int,
    me: int,
    token: str,
    *,
    formula_idx: _SpanIndex,
    exclude_idx: _SpanIndex,
    range_idx: _SpanIndex | None = None,
    in_range_pair: bool = False,
    allow_zero_row: bool = False,
) -> bool:
    """Unified validator for A1/$A1/A$1/$A$1 spreadsheet references across ranges, cell_refs, and currency exclusion."""
    if exclude_idx.overlaps(ms, me):
        return False
    next_ch = text[me] if me < len(text) else ""
    if next_ch == "(":
        return False
    m = _CELL_PARTS_RE.fullmatch(token)
    if not m:
        return False
    col_abs, col, row_abs, row_s = m.group(1), m.group(2), m.group(3), m.group(4)
    if not _is_valid_excel_col(col):
        return False
    row_num = int(row_s)
    if allow_zero_row:
        if row_num != 0:
            return False
    elif row_num < 1 or row_num > 1_048_576:
        return False

    prev_ch = text[ms - 1] if ms > 0 else ""
    sheet_qualified = prev_ch == "!"
    in_range = in_range_pair or (range_idx is not None and range_idx.overlaps(ms, me))
    in_formula = formula_idx.contains_point(ms)
    in_spreadsheet = sheet_qualified or in_range or in_formula

    if not in_spreadsheet:
        if not col.isupper():
            return False
        if row_abs and _THOUSANDS_SUFFIX_RE.match(text, me):
            return False

    if col_abs and row_abs:
        return True
    if row_abs:
        if in_spreadsheet:
            return True
        if col in _NON_CELL_SINGLE_CURRENCY_PREFIXES:
            p = ms - 1
            while p >= 0 and text[p] in _HSPACE_CHARS_SET:
                p -= 1
            if p >= 0 and text[p] in ("-", "\u2212", ":"):
                return False
        return len(col) <= 2 and col not in _NON_CELL_CURRENCY_PREFIXES and col not in _NON_CELL_TWO_LETTER_WORDS
    if sheet_qualified:
        return True
    if not in_spreadsheet and token in _NON_CELL_PREFIXES:
        return False
    if not in_spreadsheet and not col_abs and _CURRENCY_CODE_CELL_RE.match(token.upper()):
        return False
    return True


_SHEET_QUAL_RE = re.compile(
    rf"(?:'((?:[^'\n\r]|''){{1,64}})'|(?<![\w.])([^\W\d][\w.]{{0,30}})){_HSPACE}!(?=\$?(?:[A-Za-z]|[1-9]\d{{0,6}}{_HSPACE}:{_HSPACE}\$?[1-9]))"
)
_BARE_SHEET_RE = re.compile(r"\b(Sheet\d+|Tab\d+)\b", re.ASCII)
_NON_CELL_PREFIXES = frozenset({"Q1", "Q2", "Q3", "Q4", "H1", "H2", "P0", "P1", "P2", "P3", "V1", "V2", "V3"})


def _extract_sheet_qualifiers(
    text: str,
    formula_str_idx: _SpanIndex,
    struct_ref_idx: _SpanIndex | None = None,
) -> tuple[list[str], list[tuple[int, int]]]:
    """Extract quoted (`'Q1 Sales'!B4`, with `''` escapes) and unquoted (`Q1!B4`) sheet qualifiers and their spans."""
    sheet_names: list[str] = []
    seen: set[str] = set()
    qual_spans: list[tuple[int, int]] = []
    for m in _SHEET_QUAL_RE.finditer(text):
        if formula_str_idx.overlaps(m.start(), m.end()) or (
            struct_ref_idx is not None and struct_ref_idx.overlaps(m.start(), m.end())
        ):
            continue
        qual_spans.append((m.start(), m.end()))
        if m.group(1) is not None:
            name = m.group(1).replace("''", "'")
        else:
            name = m.group(2)
        if name and name not in seen and len(sheet_names) < 10:
            seen.add(name)
            sheet_names.append(name)
    qual_idx = _SpanIndex(qual_spans)
    for m in _BARE_SHEET_RE.finditer(text):
        if (
            formula_str_idx.overlaps(m.start(), m.end())
            or qual_idx.overlaps(m.start(), m.end())
            or (struct_ref_idx is not None and struct_ref_idx.overlaps(m.start(), m.end()))
        ):
            continue
        name = m.group(1)
        if name not in seen and len(sheet_names) < 10:
            seen.add(name)
            sheet_names.append(name)
    return sheet_names, qual_spans


@dataclass(frozen=True)
class PreprocessResult:
    facts: dict[str, Any] = field(default_factory=dict)
    prompt_block: str = ""
    enhanced_images: tuple[Path, ...] = ()
    staged_images: tuple[Path, ...] = ()
    latency_ms: float = 0.0


_MAX_CASE_IMAGES = 16


def _resolve_case_images(spec: SkillSpec, case: dict[str, Any]) -> list[Path]:
    raw_images = case.get("images") or ()
    if len(raw_images) > _MAX_CASE_IMAGES:
        raise RuntimeError(f"Case lists {len(raw_images)} images, exceeding max {_MAX_CASE_IMAGES} per case.")
    paths: list[Path] = []
    for rel in raw_images:
        paths.append(
            resolve_eval_asset(spec.skill_dir, rel, "images", SUPPORTED_IMAGE_SUFFIXES, require_exists=True)
        )
    return paths


_MAX_PNG_FILE_BYTES = 25 * 1024 * 1024
_MAX_PNG_PIXELS = 25_000_000
_MAX_IMAGE_DIM = 16_384
_MAX_PROMPT_FACTS_CHARS = 6000


_ALLOWED_PIL_FORMATS = ("PNG", "JPEG", "WEBP")
_SHARP_GRID_CAP = 256
_THUMB_GRID_SIZE = 64


def _stdlib_image_dimensions(path: Path) -> tuple[int, int] | None:
    """Pure-stdlib bounded header dimension reader for permitted PNG, JPEG, and WEBP formats."""
    import struct

    with path.open("rb") as fh:
        head = fh.read(65536)
    if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
        w, h = struct.unpack(">II", head[16:24])
        return (w, h) if w > 0 and h > 0 else None
    if len(head) >= 30 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        chunk = head[12:16]
        if chunk == b"VP8X" and len(head) >= 30:
            w = 1 + int.from_bytes(head[24:27], "little")
            h = 1 + int.from_bytes(head[27:30], "little")
            return (w, h)
        if chunk == b"VP8 " and len(head) >= 30 and head[23:26] == b"\x9d\x01\x2a":
            w, h = struct.unpack("<HH", head[26:30])
            return (w & 0x3FFF, h & 0x3FFF)
        if chunk == b"VP8L" and len(head) >= 25 and head[20] == 0x2F:
            bits = int.from_bytes(head[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    if len(head) >= 4 and head[:2] == b"\xff\xd8":
        i = 2
        n = len(head)
        while i + 9 < n:
            if head[i] != 0xFF:
                i += 1
                continue
            while i < n and head[i] == 0xFF:
                i += 1
            if i >= n:
                break
            marker = head[i]
            i += 1
            if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
                continue
            if i + 2 > n:
                break
            seg_len = struct.unpack(">H", head[i : i + 2])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                if i + 7 <= n:
                    h, w = struct.unpack(">HH", head[i + 3 : i + 7])
                    return (w, h) if w > 0 and h > 0 else None
                break
            i += max(2, seg_len)
    return None


def _assert_png_chunks_valid(path: Path) -> tuple[int, int, bool]:
    """Bounded streaming PNG chunk and full-chunk CRC32 validator; returns (bit_depth, color_type, has_trns)."""
    import struct
    import zlib

    with path.open("rb") as fh:
        sig = fh.read(8)
        if sig != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError(f"Invalid PNG signature in {path.name!r}.")
        saw_ihdr = False
        saw_plte = False
        plte_entries = 0
        saw_idat = False
        saw_iend = False
        has_trns = False
        ihdr_bit_depth = 0
        ihdr_color_type = 0
        total_read = 8
        while True:
            hdr = fh.read(8)
            if len(hdr) != 8:
                raise RuntimeError(f"Truncated PNG chunk header in {path.name!r}.")
            total_read += 8
            length, ctype = struct.unpack(">I4s", hdr)
            if length > _MAX_PNG_FILE_BYTES or total_read + length + 4 > _MAX_PNG_FILE_BYTES:
                raise RuntimeError(f"PNG chunk length exceeds safe limit in {path.name!r}.")
            chunk = fh.read(length)
            crc_raw = fh.read(4)
            if len(chunk) != length or len(crc_raw) != 4:
                raise RuntimeError(f"Truncated PNG chunk {ctype!r} in {path.name!r}.")
            total_read += length + 4
            crc_expected = struct.unpack(">I", crc_raw)[0]
            if (zlib.crc32(ctype + chunk) & 0xFFFFFFFF) != crc_expected:
                raise RuntimeError(f"Corrupt PNG CRC32 in chunk {ctype.decode('latin1', 'replace')!r} of {path.name!r}.")
            if ctype == b"IHDR":
                if saw_ihdr or length != 13:
                    raise RuntimeError(f"Invalid PNG IHDR chunk in {path.name!r}.")
                saw_ihdr = True
                w, h, ihdr_bit_depth, ihdr_color_type, comp_m, filt_m, _interlace = struct.unpack(">IIBBBBB", chunk)
                if comp_m != 0 or filt_m != 0:
                    raise RuntimeError(f"Unsupported PNG compression/filter method in {path.name!r}.")
                if w <= 0 or h <= 0 or w > _MAX_IMAGE_DIM or h > _MAX_IMAGE_DIM or w * h > _MAX_PNG_PIXELS:
                    raise RuntimeError(
                        f"Image {path.name!r} dimensions {w}x{h} exceed {_MAX_IMAGE_DIM} side / {_MAX_PNG_PIXELS} pixel limits."
                    )
            elif ctype == b"PLTE":
                if not saw_ihdr or saw_plte or saw_idat or length == 0 or (length % 3) != 0 or length > 768:
                    raise RuntimeError(f"Invalid PNG PLTE chunk in {path.name!r}.")
                saw_plte = True
                plte_entries = length // 3
            elif ctype == b"tRNS":
                if not saw_ihdr or saw_idat or has_trns:
                    raise RuntimeError(f"Invalid PNG tRNS chunk placement or duplicate in {path.name!r}.")
                if ihdr_color_type == 0:
                    if length != 2:
                        raise RuntimeError(f"Invalid PNG grayscale tRNS chunk length {length} in {path.name!r}.")
                elif ihdr_color_type == 2:
                    if length != 6:
                        raise RuntimeError(f"Invalid PNG truecolor tRNS chunk length {length} in {path.name!r}.")
                elif ihdr_color_type == 3:
                    if not saw_plte or length == 0 or length > plte_entries or length > 256:
                        raise RuntimeError(f"Invalid PNG indexed tRNS chunk length {length} in {path.name!r}.")
                else:
                    raise RuntimeError(f"PNG tRNS chunk forbidden for color type {ihdr_color_type} in {path.name!r}.")
                has_trns = True
            elif ctype == b"IDAT":
                if not saw_ihdr:
                    raise RuntimeError(f"PNG IDAT before IHDR in {path.name!r}.")
                saw_idat = True
            elif ctype == b"IEND":
                if length != 0:
                    raise RuntimeError(f"Non-empty PNG IEND chunk in {path.name!r}.")
                saw_iend = True
                break
        if not saw_ihdr or not saw_idat or not saw_iend:
            raise RuntimeError(f"Incomplete PNG chunk stream in {path.name!r}.")
    return ihdr_bit_depth, ihdr_color_type, has_trns


def _assert_image_bounds_with_meta(path: Path) -> tuple[int, int, tuple[int, int, bool] | None]:
    """Enforce permitted image format, file-size, PNG chunk/CRC, side-length, and pixel-count caps before ANY decoder runs."""
    size_bytes = path.stat().st_size
    if size_bytes > _MAX_PNG_FILE_BYTES:
        raise RuntimeError(f"Image {path.name!r} exceeds {_MAX_PNG_FILE_BYTES} byte limit ({size_bytes} bytes).")
    with path.open("rb") as fh:
        magic = fh.read(12)
    is_png = magic[:8] == b"\x89PNG\r\n\x1a\n"
    is_jpeg = magic[:2] == b"\xff\xd8"
    is_webp = len(magic) >= 12 and magic[:4] == b"RIFF" and magic[8:12] == b"WEBP"
    if not (is_png or is_jpeg or is_webp):
        raise RuntimeError(f"Image {path.name!r} is not a permitted PNG, JPEG, or WEBP file.")
    png_meta: tuple[int, int, bool] | None = _assert_png_chunks_valid(path) if is_png else None
    dims = _stdlib_image_dimensions(path)
    if dims is None:
        try:
            from PIL import Image
            with Image.open(path, formats=_ALLOWED_PIL_FORMATS) as raw:
                dims = raw.size
        except Exception as exc:
            raise RuntimeError(f"Could not verify image dimensions for {path.name!r}.") from exc
    w, h = dims
    if w <= 0 or h <= 0 or w > _MAX_IMAGE_DIM or h > _MAX_IMAGE_DIM or w * h > _MAX_PNG_PIXELS:
        raise RuntimeError(
            f"Image {path.name!r} dimensions {w}x{h} exceed {_MAX_IMAGE_DIM} side / {_MAX_PNG_PIXELS} pixel limits."
        )
    return w, h, png_meta


def _assert_image_bounds(path: Path) -> tuple[int, int]:
    """Enforce permitted image format, file-size, PNG chunk/CRC, side-length, and pixel-count caps before ANY decoder runs."""
    w, h, _ = _assert_image_bounds_with_meta(path)
    return w, h


def _decode_16bit_rgb_trns_png(path: Path) -> Any:
    """Decode non-interlaced or Adam7-interlaced 16-bit truecolor PNG with tRNS at full 16-bit precision."""
    import struct
    import zlib
    from PIL import Image, ImageOps

    raw = path.read_bytes()
    pos = 8
    w = h = interlace = 0
    trns_rgb16: tuple[int, int, int] | None = None
    idat = bytearray()
    while pos + 8 <= len(raw):
        length, ctype = struct.unpack(">I4s", raw[pos : pos + 8])
        chunk = raw[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, _bd, _ct, _cm, _fm, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"tRNS" and length == 6:
            trns_rgb16 = struct.unpack(">HHH", chunk)
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if interlace not in (0, 1):
        raise RuntimeError(f"Unsupported PNG interlace method {interlace} in {path.name!r}.")
    bpp = 6
    passes = (
        [(0, 0, 1, 1)]
        if interlace == 0
        else [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    )
    dobj = zlib.decompressobj()
    buf = bytearray()
    feed = memoryview(idat)
    feed_pos = 0
    out_rgb = bytearray(w * h * 3)

    def _fill_buf(need: int) -> None:
        nonlocal feed_pos
        try:
            while len(buf) < need:
                if dobj.unconsumed_tail:
                    chunk_out = dobj.decompress(dobj.unconsumed_tail, max(need - len(buf), 65536))
                elif feed_pos < len(feed) and not dobj.eof:
                    nxt = min(len(feed), feed_pos + 65536)
                    chunk_out = dobj.decompress(feed[feed_pos:nxt], max(need - len(buf), 65536))
                    feed_pos = nxt
                else:
                    chunk_out = dobj.flush()
                    if not chunk_out:
                        break
                buf.extend(chunk_out)
        except zlib.error as exc:
            raise RuntimeError(f"Corrupt PNG IDAT stream in {path.name!r}.") from exc

    for x0, y0, xstep, ystep in passes:
        pw = (w - x0 + xstep - 1) // xstep
        ph = (h - y0 + ystep - 1) // ystep
        if pw <= 0 or ph <= 0:
            continue
        stride = pw * bpp
        row_bytes = stride + 1
        prev = bytearray(stride)
        for py in range(ph):
            _fill_buf(row_bytes)
            if len(buf) < row_bytes:
                raise RuntimeError(f"Truncated IDAT stream in 16-bit truecolor PNG {path.name!r}.")
            ftype = buf[0]
            line = bytearray(buf[1:row_bytes])
            del buf[:row_bytes]
            if ftype == 1:
                for i in range(bpp, stride):
                    line[i] = (line[i] + line[i - bpp]) & 0xFF
            elif ftype == 2:
                for i in range(stride):
                    line[i] = (line[i] + prev[i]) & 0xFF
            elif ftype == 3:
                for i in range(stride):
                    a = line[i - bpp] if i >= bpp else 0
                    line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
            elif ftype == 4:
                for i in range(stride):
                    a = line[i - bpp] if i >= bpp else 0
                    b = prev[i]
                    c = prev[i - bpp] if i >= bpp else 0
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                    line[i] = (line[i] + pr) & 0xFF
            elif ftype != 0:
                raise RuntimeError(f"Invalid PNG filter type {ftype} in {path.name!r}.")
            prev = line
            dst_y = y0 + py * ystep
            row_base = dst_y * w * 3
            for px in range(pw):
                off = px * 6
                r16, g16, b16 = struct.unpack_from(">HHH", line, off)
                dst_off = row_base + (x0 + px * xstep) * 3
                if trns_rgb16 is not None and (r16, g16, b16) == trns_rgb16:
                    out_rgb[dst_off] = 255
                    out_rgb[dst_off + 1] = 255
                    out_rgb[dst_off + 2] = 255
                else:
                    out_rgb[dst_off] = r16 >> 8
                    out_rgb[dst_off + 1] = g16 >> 8
                    out_rgb[dst_off + 2] = b16 >> 8
    try:
        if not dobj.eof:
            tail = dobj.decompress(dobj.unconsumed_tail + bytes(feed[feed_pos:]), 1)
            feed_pos = len(feed)
            if tail:
                raise RuntimeError(f"Unexpected trailing IDAT data in {path.name!r}.")
    except zlib.error as exc:
        raise RuntimeError(f"Corrupt PNG IDAT stream in {path.name!r}.") from exc
    if not dobj.eof or dobj.unconsumed_tail or dobj.unused_data or feed_pos < len(feed) or buf:
        raise RuntimeError(f"Unexpected trailing IDAT data in {path.name!r}.")
    img_rgb = Image.frombytes("RGB", (w, h), bytes(out_rgb))
    with Image.open(path, formats=("PNG",)) as raw_im:
        exif_bytes = raw_im.info.get("exif")
        if exif_bytes:
            img_rgb.info["exif"] = exif_bytes
            img_rgb = ImageOps.exif_transpose(img_rgb)
    return img_rgb


def _scale_16bit_gray_bounded(img: Any, trns_int: int | None) -> Any:
    """Scale 16-bit grayscale image to 8-bit L in bounded row strips without materializing 25M Python ints."""
    import array
    import sys
    from PIL import Image

    w, h = img.size
    out_l = Image.new("L", (w, h))
    strip_h = max(1, 500_000 // max(w, 1))
    try:
        import numpy as np
    except ImportError:
        np = None
    mode = img.mode
    for y0 in range(0, h, strip_h):
        y1 = min(h, y0 + strip_h)
        strip = img.crop((0, y0, w, y1))
        if np is not None:
            arr = np.asarray(strip, dtype=np.int32)
            scaled = np.clip((arr + 128) // 257, 0, 255).astype(np.uint8)
            if trns_int is not None:
                scaled[arr == trns_int] = 255
            raw_l = scaled.tobytes()
        else:
            if mode == "I;16" or mode == "I;16L":
                vals = array.array("H")
                vals.frombytes(strip.tobytes())
                if sys.byteorder == "big":
                    vals.byteswap()
            elif mode == "I;16B":
                vals = array.array("H")
                vals.frombytes(strip.tobytes())
                if sys.byteorder == "little":
                    vals.byteswap()
            else:
                strip_i = strip.convert("I")
                vals = array.array("i")
                vals.frombytes(strip_i.tobytes())
            raw_l = bytes(
                255 if (trns_int is not None and p == trns_int) else (0 if p <= 0 else (255 if p >= 65535 else (p + 128) // 257))
                for p in vals
            )
        out_l.paste(Image.frombytes("L", strip.size, raw_l), (0, y0))
    return out_l


def _open_bounded_rgb(path: Path) -> Any:
    """Open a permitted image via Pillow after enforcing shared bounds without mutating global Image.MAX_IMAGE_PIXELS."""
    from PIL import Image, ImageOps

    _w, _h, png_meta = _assert_image_bounds_with_meta(path)
    if png_meta is not None:
        bd, ct, has_trns = png_meta
        if bd == 16 and ct == 2 and has_trns:
            return _decode_16bit_rgb_trns_png(path)
    try:
        with Image.open(path, formats=_ALLOWED_PIL_FORMATS) as raw:
            w, h = raw.size
            if w <= 0 or h <= 0 or w > _MAX_IMAGE_DIM or h > _MAX_IMAGE_DIM or w * h > _MAX_PNG_PIXELS:
                raise RuntimeError(
                    f"Image {path.name!r} dimensions {w}x{h} exceed {_MAX_IMAGE_DIM} side / {_MAX_PNG_PIXELS} pixel limits."
                )
            img = ImageOps.exif_transpose(raw)
            if img.mode.startswith("I;16") or img.mode == "I":
                trns = img.info.get("transparency")
                trns_int = trns if isinstance(trns, int) else None
                img = _scale_16bit_gray_bounded(img, trns_int)
            # Pillow expands 2-bit/4-bit grayscale samples to 8-bit L while leaving tRNS in native sample units
            if png_meta is not None and png_meta[1] == 0 and png_meta[0] in (2, 4) and "transparency" in img.info:
                trns_raw = img.info.get("transparency")
                max_val = (1 << png_meta[0]) - 1
                if isinstance(trns_raw, int) and 0 <= trns_raw <= max_val:
                    img.info["transparency"] = trns_raw * (255 // max_val)
                else:
                    img.info.pop("transparency", None)
            if img.mode in ("RGBA", "LA", "PA") or ("transparency" in img.info):
                rgba = img.convert("RGBA")
                bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                return Image.alpha_composite(bg, rgba).convert("RGB")
            return img.convert("RGB")
    except Image.DecompressionBombError as exc:
        raise RuntimeError(f"Image {path.name!r} exceeds safe pixel limit.") from exc


def _exact_sharpness_from_int_grid(s_bins_10k: list[list[int]], s_cnts: list[list[int]]) -> tuple[float, bool]:
    """Compute exact sharpness and exact (sharpness < 0.8) predicate from integer luma_10k grid sums."""
    import math

    sh = len(s_bins_10k)
    sw = len(s_bins_10k[0]) if sh > 0 else 0
    if sh < 3 or sw < 3:
        return 0.0, True
    unique_cnts = {max(s_cnts[r][c], 1) for r in range(sh) for c in range(sw)}
    lcm_cnt = math.lcm(*unique_cnts)
    scaled = [
        [s_bins_10k[r][c] * (lcm_cnt // max(s_cnts[r][c], 1)) for c in range(sw)]
        for r in range(sh)
    ]
    lap_sum_int = 0
    lap_n = (sh - 2) * (sw - 2)
    for r in range(1, sh - 1):
        row_m1 = scaled[r - 1]
        row_0 = scaled[r]
        row_p1 = scaled[r + 1]
        for c in range(1, sw - 1):
            lap_sum_int += abs(-4 * row_0[c] + row_m1[c] + row_p1[c] + row_0[c - 1] + row_0[c + 1])
    lap_denom = lap_n * 10000 * lcm_cnt
    sharpness = lap_sum_int / lap_denom
    # Exact check for sharpness < 0.8 (4/5) without binary64 rounding drift
    sharp_below_thresh = (5 * lap_sum_int) < (4 * lap_denom)
    return sharpness, sharp_below_thresh


def _numpy_image_stats_blocked(arr_u8: Any) -> tuple[int, int, int, int, float, float, float, bool, float, float, Any]:
    """Bounded-memory row-block image statistics and canonical integer grids with exact thresholds."""
    import numpy as np

    h, w, _ = arr_u8.shape
    total_px = w * h
    sh = min(h, _SHARP_GRID_CAP)
    sw = min(w, _SHARP_GRID_CAP)
    th = min(h, _THUMB_GRID_SIZE)
    tw = min(w, _THUMB_GRID_SIZE)

    sum_luma_10k = 0
    sum_sq_10k = 0
    dark_n = 0
    bright_n = 0

    s_bins_10k = np.zeros((sh, sw), dtype=np.int64)
    s_cnts = np.zeros((sh, sw), dtype=np.int64)
    s_min_10k = np.full((sh, sw), 2_550_001, dtype=np.int64)
    s_max_10k = np.full((sh, sw), -1, dtype=np.int64)
    t_bins_10k = np.zeros((th, tw), dtype=np.int64)
    t_cnts = np.zeros((th, tw), dtype=np.int64)

    sx_edges = [(c * w) // sw for c in range(sw + 1)]
    tx_edges = [(c * w) // tw for c in range(tw + 1)]
    sy_ends = np.array([((r + 1) * h) // sh for r in range(sh)], dtype=np.int64)
    ty_ends = np.array([((r + 1) * h) // th for r in range(th)], dtype=np.int64)
    sx_starts = np.array(sx_edges[:-1], dtype=np.int64)
    tx_starts = np.array(tx_edges[:-1], dtype=np.int64)
    sx_widths = np.diff(np.array(sx_edges, dtype=np.int64))
    tx_widths = np.diff(np.array(tx_edges, dtype=np.int64))

    # Process <= ~500k pixels per chunk (width <= _MAX_IMAGE_DIM = 16,384 guarantees >= 30 rows per chunk)
    rows_per_blk = max(1, 500_000 // max(w, 1))
    for y0 in range(0, h, rows_per_blk):
        y1 = min(h, y0 + rows_per_blk)
        blk_u8 = arr_u8[y0:y1]
        y_idx = np.arange(y0, y1, dtype=np.int64)
        blk_sy = np.searchsorted(sy_ends, y_idx, side="right")
        blk_ty = np.searchsorted(ty_ends, y_idx, side="right")
        l10 = (
            2126 * blk_u8[:, :, 0].astype(np.int32)
            + 7152 * blk_u8[:, :, 1].astype(np.int32)
            + 722 * blk_u8[:, :, 2].astype(np.int32)
        )
        l64 = l10.astype(np.int64)
        sum_luma_10k += int(np.sum(l64, dtype=np.int64))
        sum_sq_10k += int(np.sum(l64 * l64, dtype=np.int64))
        dark_n += int(np.count_nonzero(l10 < 100000))
        bright_n += int(np.count_nonzero(l10 > 2450000))
        s_cols = l64 if sw == w else np.add.reduceat(l64, sx_starts, axis=1)
        s_min_cols = l64 if sw == w else np.minimum.reduceat(l64, sx_starts, axis=1)
        s_max_cols = l64 if sw == w else np.maximum.reduceat(l64, sx_starts, axis=1)
        t_cols = l64 if tw == w else np.add.reduceat(l64, tx_starts, axis=1)
        np.add.at(s_bins_10k, blk_sy, s_cols)
        np.add.at(s_cnts, blk_sy, sx_widths)
        np.minimum.at(s_min_10k, blk_sy, s_min_cols)
        np.maximum.at(s_max_10k, blk_sy, s_max_cols)
        np.add.at(t_bins_10k, blk_ty, t_cols)
        np.add.at(t_cnts, blk_ty, tx_widths)

    sharpness, sharp_below = _exact_sharpness_from_int_grid(s_bins_10k.tolist(), s_cnts.tolist())
    within_bin_span_sum = int(np.sum(np.maximum(0, s_max_10k - s_min_10k), dtype=np.int64))
    within_bin_denom = sh * sw * 10000
    if within_bin_span_sum > 0:
        sharpness = max(sharpness, round(within_bin_span_sum / within_bin_denom, 2))
        if 5 * within_bin_span_sum >= 4 * within_bin_denom:
            sharp_below = False

    var_num = max(0, total_px * sum_sq_10k - sum_luma_10k * sum_luma_10k)
    mean_luma = sum_luma_10k / (total_px * 10000.0)
    std_luma = (var_num / ((total_px * 10000.0) ** 2)) ** 0.5
    dark_clip = (dark_n / total_px) * 100.0
    bright_clip = (bright_n / total_px) * 100.0
    return w, h, sum_luma_10k, var_num, mean_luma, std_luma, sharpness, sharp_below, dark_clip, bright_clip, (t_bins_10k.tolist(), t_cnts.tolist())


def _pure_python_png_stats(path: Path) -> tuple[int, int, int, int, float, float, float, bool, float, float, tuple[list[list[int]], list[list[int]]]] | None:
    """Stdlib-only bounded PNG decoder with exact integer luma accumulation and canonical box-averaged grids."""
    import struct
    import zlib

    if path.stat().st_size > _MAX_PNG_FILE_BYTES:
        return None
    raw = path.read_bytes()
    if len(raw) < 33 or raw[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    w = h = bit_depth = color_type = 0
    interlace = 0
    saw_ihdr = False
    saw_plte = False
    saw_trns = False
    saw_idat = False
    saw_iend = False
    idat = bytearray()
    palette: list[tuple[int, int, int]] = []
    trns_palette: list[int] | None = None
    trns_gray: int | None = None
    trns_rgb: tuple[int, int, int] | None = None
    while pos + 8 <= len(raw):
        length, ctype = struct.unpack(">I4s", raw[pos : pos + 8])
        if pos + 12 + length > len(raw):
            return None
        chunk = raw[pos + 8 : pos + 8 + length]
        crc_expected = struct.unpack(">I", raw[pos + 8 + length : pos + 12 + length])[0]
        if (zlib.crc32(ctype + chunk) & 0xFFFFFFFF) != crc_expected:
            return None
        pos += 12 + length
        if ctype == b"IHDR":
            if saw_ihdr or len(chunk) != 13:
                return None
            saw_ihdr = True
            w, h, bit_depth, color_type, comp_m, filt_m, interlace = struct.unpack(">IIBBBBB", chunk)
            if (
                w <= 0
                or h <= 0
                or w > _MAX_IMAGE_DIM
                or h > _MAX_IMAGE_DIM
                or w * h > _MAX_PNG_PIXELS
                or comp_m != 0
                or filt_m != 0
                or interlace not in (0, 1)
                or bit_depth not in (8, 16)
                or color_type not in (0, 2, 3, 4, 6)
                or (bit_depth == 16 and color_type == 3)
            ):
                return None
        elif ctype == b"eXIf":
            # Fail closed on EXIF-bearing PNGs without Pillow so orientation cannot diverge from exif_transpose.
            return None
        elif ctype in (b"tEXt", b"zTXt", b"iTXt"):
            kw = chunk.split(b"\x00", 1)[0].lower()
            if b"exif" in kw:
                return None
        elif ctype == b"PLTE":
            if not saw_ihdr or saw_plte or length == 0 or (length % 3) != 0 or length > 768:
                return None
            saw_plte = True
            for i in range(0, length, 3):
                palette.append((chunk[i], chunk[i + 1], chunk[i + 2]))
        elif ctype == b"tRNS":
            if not saw_ihdr or saw_idat or saw_trns:
                return None
            if color_type == 3:
                if not saw_plte or length == 0 or length > len(palette) or length > 256:
                    return None
                trns_palette = list(chunk)
            elif color_type == 0:
                if len(chunk) != 2:
                    return None
                trns_gray = struct.unpack(">H", chunk)[0]
            elif color_type == 2:
                if len(chunk) != 6:
                    return None
                trns_rgb = struct.unpack(">HHH", chunk)
            else:
                return None
            saw_trns = True
        elif ctype == b"IDAT":
            if not saw_ihdr:
                return None
            saw_idat = True
            idat.extend(chunk)
        elif ctype == b"IEND":
            if length != 0:
                return None
            saw_iend = True
            break
    if not saw_ihdr or not saw_iend:
        return None
    if color_type == 3 and not palette:
        return None
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type] * (2 if bit_depth == 16 else 1)
    passes = (
        [(0, 0, 1, 1)]
        if interlace == 0
        else [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    )
    expected_len = 0
    pass_dims: list[tuple[int, int, int, int, int, int]] = []
    for x0, y0, xstep, ystep in passes:
        pw = (w - x0 + xstep - 1) // xstep
        ph = (h - y0 + ystep - 1) // ystep
        if pw > 0 and ph > 0:
            pass_dims.append((x0, y0, xstep, ystep, pw, ph))
            expected_len += ph * (pw * bpp + 1)
    try:
        dobj = zlib.decompressobj()
        decomp = dobj.decompress(bytes(idat), expected_len + 1)
        if not dobj.eof or dobj.unconsumed_tail or dobj.unused_data or len(decomp) != expected_len:
            return None
    except zlib.error:
        return None

    sh = min(h, _SHARP_GRID_CAP)
    sw = min(w, _SHARP_GRID_CAP)
    th = min(h, _THUMB_GRID_SIZE)
    tw = min(w, _THUMB_GRID_SIZE)
    s_bins_10k = [[0] * sw for _ in range(sh)]
    s_cnts = [[0] * sw for _ in range(sh)]
    s_min_10k = [[2_550_001] * sw for _ in range(sh)]
    s_max_10k = [[-1] * sw for _ in range(sh)]
    t_bins_10k = [[0] * tw for _ in range(th)]
    t_cnts = [[0] * tw for _ in range(th)]

    def _build_bin_map(dim: int, bins: int) -> list[int]:
        ends = [((idx + 1) * dim) // bins for idx in range(bins)]
        bmap = [0] * dim
        bi = 0
        for coord in range(dim):
            while bi + 1 < bins and coord >= ends[bi]:
                bi += 1
            bmap[coord] = bi
        return bmap

    sy_map = _build_bin_map(h, sh)
    ty_map = _build_bin_map(h, th)
    sx_map = _build_bin_map(w, sw)
    tx_map = _build_bin_map(w, tw)

    sum_luma_10k = 0
    sum_sq_10k = 0
    dark_n = 0
    bright_n = 0
    total_px = w * h
    off = 0
    for x0, y0, xstep, ystep, pw, ph in pass_dims:
        stride = pw * bpp
        prev = bytearray(stride)
        for py in range(ph):
            ftype = decomp[off]
            if ftype > 4:
                return None
            line = bytearray(decomp[off + 1 : off + 1 + stride])
            off += stride + 1
            if ftype == 1:
                for i in range(bpp, stride):
                    line[i] = (line[i] + line[i - bpp]) & 0xFF
            elif ftype == 2:
                for i in range(stride):
                    line[i] = (line[i] + prev[i]) & 0xFF
            elif ftype == 3:
                for i in range(stride):
                    a = line[i - bpp] if i >= bpp else 0
                    line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
            elif ftype == 4:
                for i in range(stride):
                    a = line[i - bpp] if i >= bpp else 0
                    b = prev[i]
                    c = prev[i - bpp] if i >= bpp else 0
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                    line[i] = (line[i] + pr) & 0xFF
            prev = line
            dst_y = y0 + py * ystep
            sy_i = sy_map[dst_y]
            s_row = s_bins_10k[sy_i]
            sc_row = s_cnts[sy_i]
            smin_row = s_min_10k[sy_i]
            smax_row = s_max_10k[sy_i]
            t_row = t_bins_10k[ty_map[dst_y]]
            tc_row = t_cnts[ty_map[dst_y]]
            for px in range(pw):
                dst_x = x0 + px * xstep
                sc = sx_map[dst_x]
                tc = tx_map[dst_x]
                idx = px * bpp
                if bit_depth == 16:
                    if color_type == 0:
                        g16 = (line[idx] << 8) | line[idx + 1]
                        g_val = 255 if (trns_gray is not None and g16 == trns_gray) else (g16 + 128) // 257
                        luma_10k = g_val * 10000
                    elif color_type == 4:
                        g_raw, av = line[idx], line[idx + 2]
                        g_val = (g_raw * av + 255 * (255 - av) + 127) // 255
                        luma_10k = g_val * 10000
                    elif color_type == 6:
                        rv, gv, bv, av = line[idx], line[idx + 2], line[idx + 4], line[idx + 6]
                        rv = (rv * av + 255 * (255 - av) + 127) // 255
                        gv = (gv * av + 255 * (255 - av) + 127) // 255
                        bv = (bv * av + 255 * (255 - av) + 127) // 255
                        luma_10k = 2126 * rv + 7152 * gv + 722 * bv
                    else:
                        r16 = (line[idx] << 8) | line[idx + 1]
                        g16 = (line[idx + 2] << 8) | line[idx + 3]
                        b16 = (line[idx + 4] << 8) | line[idx + 5]
                        if trns_rgb is not None and (r16, g16, b16) == trns_rgb:
                            rv = gv = bv = 255
                        else:
                            rv, gv, bv = r16 >> 8, g16 >> 8, b16 >> 8
                        luma_10k = 2126 * rv + 7152 * gv + 722 * bv
                elif color_type == 0:
                    g_val = 255 if (trns_gray is not None and line[idx] == trns_gray) else line[idx]
                    luma_10k = g_val * 10000
                elif color_type == 4:
                    g_raw, av = line[idx], line[idx + 1]
                    g_val = (g_raw * av + 255 * (255 - av) + 127) // 255
                    luma_10k = g_val * 10000
                elif color_type == 3 and palette:
                    pidx = line[idx]
                    if pidx >= len(palette):
                        return None
                    rv, gv, bv = palette[pidx]
                    if trns_palette is not None and pidx < len(trns_palette):
                        av = trns_palette[pidx]
                        rv = (rv * av + 255 * (255 - av) + 127) // 255
                        gv = (gv * av + 255 * (255 - av) + 127) // 255
                        bv = (bv * av + 255 * (255 - av) + 127) // 255
                    luma_10k = 2126 * rv + 7152 * gv + 722 * bv
                elif color_type == 6:
                    rv, gv, bv, av = line[idx], line[idx + 1], line[idx + 2], line[idx + 3]
                    rv = (rv * av + 255 * (255 - av) + 127) // 255
                    gv = (gv * av + 255 * (255 - av) + 127) // 255
                    bv = (bv * av + 255 * (255 - av) + 127) // 255
                    luma_10k = 2126 * rv + 7152 * gv + 722 * bv
                else:
                    rv, gv, bv = line[idx], line[idx + 1], line[idx + 2]
                    if trns_rgb is not None and (rv, gv, bv) == trns_rgb:
                        rv = gv = bv = 255
                    luma_10k = 2126 * rv + 7152 * gv + 722 * bv
                sum_luma_10k += luma_10k
                sum_sq_10k += luma_10k * luma_10k
                if luma_10k < 100000:
                    dark_n += 1
                if luma_10k > 2450000:
                    bright_n += 1
                s_row[sc] += luma_10k
                sc_row[sc] += 1
                if luma_10k < smin_row[sc]:
                    smin_row[sc] = luma_10k
                if luma_10k > smax_row[sc]:
                    smax_row[sc] = luma_10k
                t_row[tc] += luma_10k
                tc_row[tc] += 1

    mean_luma = sum_luma_10k / (total_px * 10000.0)
    var_num = max(0, total_px * sum_sq_10k - sum_luma_10k * sum_luma_10k)
    std_luma = (var_num / ((total_px * 10000.0) ** 2)) ** 0.5
    dark_clip = (dark_n / total_px) * 100.0
    bright_clip = (bright_n / total_px) * 100.0

    sharpness, sharp_below = _exact_sharpness_from_int_grid(s_bins_10k, s_cnts)
    within_bin_span_sum = 0
    for r in range(sh):
        rmin = s_min_10k[r]
        rmax = s_max_10k[r]
        for c in range(sw):
            diff_b = rmax[c] - rmin[c]
            if diff_b > 0:
                within_bin_span_sum += diff_b
    within_bin_denom = sh * sw * 10000
    if within_bin_span_sum > 0:
        sharpness = max(sharpness, round(within_bin_span_sum / within_bin_denom, 2))
        if 5 * within_bin_span_sum >= 4 * within_bin_denom:
            sharp_below = False
    return w, h, sum_luma_10k, var_num, mean_luma, std_luma, sharpness, sharp_below, dark_clip, bright_clip, (t_bins_10k, t_cnts)


def _exact_frame_diff(
    g1: tuple[list[list[int]], list[list[int]]],
    g2: tuple[list[list[int]], list[list[int]]],
) -> float | None:
    """Compute canonical 64x64 mean absolute frame difference using exact integer cross-multiplication."""
    import math

    b1, c1 = g1
    b2, c2 = g2
    h1, w1 = len(b1), (len(b1[0]) if b1 else 0)
    h2, w2 = len(b2), (len(b2[0]) if b2 else 0)
    if h1 <= 0 or w1 <= 0 or h2 <= 0 or w2 <= 0:
        return None
    unique_c = {max(c1[r][c], 1) for r in range(h1) for c in range(w1)} | {max(c2[r][c], 1) for r in range(h2) for c in range(w2)}
    lcm_c = math.lcm(*unique_c)
    s1 = [[b1[r][c] * (lcm_c // max(c1[r][c], 1)) for c in range(w1)] for r in range(h1)]
    s2 = [[b2[r][c] * (lcm_c // max(c2[r][c], 1)) for c in range(w2)] for r in range(h2)]
    total_num = 0
    for r in range(_THUMB_GRID_SIZE):
        r1 = (r * h1) // _THUMB_GRID_SIZE
        r2 = (r * h2) // _THUMB_GRID_SIZE
        row1 = s1[r1]
        row2 = s2[r2]
        for c in range(_THUMB_GRID_SIZE):
            total_num += abs(row2[(c * w2) // _THUMB_GRID_SIZE] - row1[(c * w1) // _THUMB_GRID_SIZE])
    total_denom = _THUMB_GRID_SIZE * _THUMB_GRID_SIZE * 10000 * lcm_c
    return round(total_num / total_denom, 2)


def _extract_image_stats(image_paths: list[Path]) -> dict[str, Any]:
    if not image_paths:
        return {"available": True, "count": 0, "images": [], "all_images_valid": True}
    has_pil = True
    try:
        import numpy as np
        from PIL import Image, ImageOps  # noqa: F401
    except ImportError:
        has_pil = False

    items: list[dict[str, Any]] = []
    thumb_grids: list[tuple[list[list[int]], list[list[int]]]] = []
    for idx, path in enumerate(image_paths, start=1):
        if has_pil:
            rgb = _open_bounded_rgb(path)
            arr_u8 = np.asarray(rgb, dtype=np.uint8)
            w, h, sum_luma_10k, var_num, mean_luma, std_luma, sharpness, sharp_below, dark_clip, bright_clip, tgrid = _numpy_image_stats_blocked(arr_u8)
            thumb_grids.append(tgrid)
        else:
            parsed = _pure_python_png_stats(path)
            if parsed is None:
                raise RuntimeError(
                    f"image_stats requires Pillow and NumPy to decode {path.name!r} (only 8-bit/16-bit PNGs without EXIF work without Pillow)."
                )
            w, h, sum_luma_10k, var_num, mean_luma, std_luma, sharpness, sharp_below, dark_clip, bright_clip, tgrid = parsed
            thumb_grids.append(tgrid)

        total_px = w * h
        ratio = w / h if h > 0 else 1.0
        if 0.90 <= ratio <= 1.10:
            orientation = "square"
        elif w > h:
            orientation = "landscape"
        else:
            orientation = "portrait"
        tone = "dark" if sum_luma_10k < 128 * 10000 * total_px else "light"
        # Exact integer comparisons for std_luma < 4.5 (81/4) and sharpness < 0.8 (4/5)
        is_blank = bool(4 * var_num < 81 * (total_px * 10000) ** 2 or sharp_below)
        items.append(
            {
                "index": idx,
                "width": w,
                "height": h,
                "aspect_ratio": round(ratio, 4),
                "orientation": orientation,
                "mean_luma": round(mean_luma, 2),
                "std_luma": round(std_luma, 2),
                "tone": tone,
                "sharpness": round(sharpness, 2),
                "dark_clip_pct": round(dark_clip, 2),
                "bright_clip_pct": round(bright_clip, 2),
                "is_unreadable_blank": is_blank,
            }
        )

    out: dict[str, Any] = {
        "available": True,
        "count": len(items),
        "images": items,
        "all_images_valid": all(not item["is_unreadable_blank"] for item in items),
    }
    if len(thumb_grids) >= 2:
        diffs = []
        for i in range(1, len(thumb_grids)):
            d = _exact_frame_diff(thumb_grids[i - 1], thumb_grids[i])
            if d is not None:
                diffs.append(d)
        if diffs:
            out["frame_diffs"] = diffs
            out["mean_frame_diff"] = round(sum(diffs) / len(diffs), 2)
    return out


def _enhance_images(image_paths: list[Path], staging_dir: Path | None) -> list[Path]:
    if not image_paths:
        return []
    if staging_dir is None:
        raise ValueError("image_enhance requires staging_dir when images are present.")
    try:
        import numpy as np
        from PIL import Image, ImageFilter, ImageOps
    except ImportError as exc:
        raise RuntimeError("image_enhance requires Pillow and NumPy to be installed.") from exc

    import tempfile

    staging_dir.mkdir(parents=True, exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix="enhanced-", dir=str(staging_dir)))
    enhanced: list[Path] = []
    for idx, path in enumerate(image_paths, start=1):
        rgb = _open_bounded_rgb(path)
        w, h = rgb.size
        if max(w, h) > 1600:
            scale = 1600.0 / max(w, h)
            rgb = rgb.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.Resampling.LANCZOS)
        arr_u8 = np.asarray(rgb, dtype=np.uint8)
        ew, eh, _sum_l, e_var_num, *_rest = _numpy_image_stats_blocked(arr_u8)
        if 4 * e_var_num >= 81 * (ew * eh * 10000) ** 2:
            rgb = ImageOps.autocontrast(rgb, cutoff=1)
            rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=3))
        dest = out_dir / f"enhanced_{idx}.png"
        rgb.save(dest, format="PNG")
        enhanced.append(dest)
    return enhanced


def extract_text_anchors(input_text: str) -> dict[str, Any]:
    """Deterministically extract structured anchors from messy raw text with unified span precedence and O(n log n) lookups."""
    # 1. Hex colors (highest token precedence so #ABC123 / #F12 never fabricate spreadsheet cell refs)
    hex_colors: list[str] = []
    seen_hex: set[str] = set()
    hex_spans: list[tuple[int, int]] = []
    for m in _HEX_COLOR_RE.finditer(input_text):
        hex_spans.append((m.start(), m.end()))
        if len(hex_colors) < 20:
            c = m.group(0).upper()
            if c not in seen_hex:
                seen_hex.add(c)
                hex_colors.append(c)
    hex_idx = _SpanIndex(hex_spans)

    # 2. Unified spreadsheet formula, sheet qualifier, range, and cell-reference extraction (runs BEFORE currency)
    formula_idx, formula_str_idx, struct_ref_idx, prose_curr_idx = _formula_spans(input_text)
    sheet_names, sheet_qual_spans = _extract_sheet_qualifiers(input_text, formula_str_idx, struct_ref_idx)
    sheet_qual_idx = _SpanIndex(sheet_qual_spans)
    exclude_cell_idx = _SpanIndex(
        hex_spans
        + sheet_qual_spans
        + list(zip(formula_str_idx._starts, formula_str_idx._ends))
        + list(zip(struct_ref_idx._starts, struct_ref_idx._ends))
        + list(zip(prose_curr_idx._starts, prose_curr_idx._ends))
    )

    accepted_ranges: list[tuple[int, int, str]] = []
    for m in _CELL_RANGE_RE.finditer(input_text):
        left_tok, right_tok = m.group(1), m.group(2)
        if _accept_cell_ref(
            input_text,
            m.start(1),
            m.end(1),
            left_tok,
            formula_idx=formula_idx,
            exclude_idx=exclude_cell_idx,
            in_range_pair=True,
        ) and _accept_cell_ref(
            input_text,
            m.start(2),
            m.end(2),
            right_tok,
            formula_idx=formula_idx,
            exclude_idx=exclude_cell_idx,
            in_range_pair=True,
        ):
            accepted_ranges.append((m.start(), m.end(), f"{left_tok}:{right_tok}"))
    for m in _ROW_RANGE_RE.finditer(input_text):
        ms, me = m.start(), m.end()
        if exclude_cell_idx.overlaps(ms, me):
            continue
        in_sheet_ctx = formula_idx.contains_point(ms) or (ms > 0 and input_text[ms - 1] == "!")
        if not in_sheet_ctx:
            continue
        l_row = int(m.group(1).lstrip("$"))
        r_row = int(m.group(2).lstrip("$"))
        if 1 <= l_row <= 1_048_576 and 1 <= r_row <= 1_048_576:
            accepted_ranges.append((ms, me, f"{m.group(1)}:{m.group(2)}"))
    accepted_ranges.sort(key=lambda item: (item[0], item[1]))
    ranges: list[str] = []
    seen_ranges: set[str] = set()
    range_spans: list[tuple[int, int]] = []
    for rs, re_pos, r_str in accepted_ranges:
        range_spans.append((rs, re_pos))
        if len(ranges) < 20 and r_str not in seen_ranges:
            seen_ranges.add(r_str)
            ranges.append(r_str)
    range_idx = _SpanIndex(range_spans)

    cell_refs: list[str] = []
    seen_refs: set[str] = set()
    cell_ref_spans: list[tuple[int, int]] = list(range_spans)
    for m in _CELL_REF_RE.finditer(input_text):
        ref = m.group(1)
        if _accept_cell_ref(
            input_text,
            m.start(1),
            m.end(1),
            ref,
            formula_idx=formula_idx,
            exclude_idx=exclude_cell_idx,
            range_idx=range_idx,
        ):
            cell_ref_spans.append((m.start(1), m.end(1)))
            if len(cell_refs) < 30 and ref not in seen_refs:
                seen_refs.add(ref)
                cell_refs.append(ref)

    invalid_cell_refs: list[str] = []
    seen_inv: set[str] = set()
    for m in _INVALID_CELL_REF_RE.finditer(input_text):
        ref = m.group(1)
        if _accept_cell_ref(
            input_text,
            m.start(1),
            m.end(1),
            ref,
            formula_idx=formula_idx,
            exclude_idx=exclude_cell_idx,
            range_idx=range_idx,
            allow_zero_row=True,
        ):
            cell_ref_spans.append((m.start(1), m.end(1)))
            if len(invalid_cell_refs) < 10 and ref not in seen_inv:
                seen_inv.add(ref)
                invalid_cell_refs.append(ref)
    cell_ref_idx = _SpanIndex(cell_ref_spans)

    # 3. Monetary amounts (excluding spreadsheet refs, sheet qualifiers, structured column headers, and formula string literals)
    amounts: list[dict[str, Any]] = []
    seen_amt: set[tuple[str, int]] = set()
    currency_spans: list[tuple[int, int]] = []
    for m in _CURRENCY_RE.finditer(input_text):
        if (
            cell_ref_idx.overlaps(m.start(), m.end())
            or sheet_qual_idx.overlaps(m.start(), m.end())
            or struct_ref_idx.overlaps(m.start(), m.end())
            or formula_str_idx.overlaps(m.start(), m.end())
        ):
            continue
        sign = -1 if (m.group(1) or m.group(2)) else 1
        digits = m.group(3).replace(",", "")
        if len(digits) > 15:
            continue
        span_start, span_end = m.start(), m.end()
        if len(amounts) < 20:
            whole = int(digits)
            frac = m.group(4)
            if frac is None:
                cents = sign * (whole * 100)
            elif len(frac) == 1:
                cents = sign * (whole * 100 + int(frac) * 10)
            else:
                cents = sign * (whole * 100 + int(frac))
            key = (m.group(0).strip(), cents)
            if key not in seen_amt:
                seen_amt.add(key)
                amounts.append({"raw": key[0], "cents": cents})
        pos_sub = m.end()
        while (cm := _CHAINED_SUB_DECIMAL_RE.match(input_text, pos_sub)) is not None:
            if _followed_by_unit(input_text, cm.end(), in_currency_chain=True):
                break
            c_digits = cm.group(2).replace(",", "")
            if len(c_digits) <= 15:
                span_end = cm.end()
                if len(amounts) < 20:
                    c_cents = -(int(c_digits) * 100 + int(cm.group(3)))
                    c_key = (cm.group(0).strip(), c_cents)
                    if c_key not in seen_amt:
                        seen_amt.add(c_key)
                        amounts.append({"raw": c_key[0], "cents": c_cents})
            pos_sub = cm.end()
        currency_spans.append((span_start, span_end))
    currency_idx = _SpanIndex(currency_spans)

    dates: list[str] = []
    seen_dates: set[str] = set()
    date_spans: list[tuple[int, int]] = []
    for m in _DATE_RE.finditer(input_text):
        date_spans.append((m.start(), m.end()))
        if len(dates) < 20:
            d = m.group(0).strip()
            if d not in seen_dates:
                seen_dates.add(d)
                dates.append(d)
    date_idx = _SpanIndex(date_spans)

    # 4. Unit measurements (excluding monetary amounts, spreadsheet refs, sheet qualifiers, structured headers, formula strings, or dates)
    unit_nums: list[dict[str, Any]] = []
    for m in _UNIT_NUM_RE.finditer(input_text):
        ms, me = m.start(), m.end()
        if (
            currency_idx.overlaps(ms, me)
            or cell_ref_idx.overlaps(ms, me)
            or sheet_qual_idx.overlaps(ms, me)
            or struct_ref_idx.overlaps(ms, me)
            or formula_str_idx.overlaps(ms, me)
            or date_idx.overlaps(ms, me)
        ):
            continue
        if m.group(1) is not None:
            whole_u = m.group(2).replace(",", "")
            frac_u = m.group(3)
            unit = (m.group(4) or m.group(5) or "").lower()
            # Keep minus sign unless attached directly to a non-currency number (e.g. range "10-12 px")
            attached_to_non_currency_num = (
                unit != "%"
                and ms > 0
                and input_text[ms - 1] in "0123456789."
                and not currency_idx.contains_point(ms - 1)
            )
            sign_u = "" if attached_to_non_currency_num else "-"
        else:
            sign_u = ""
            whole_u = m.group(6).replace(",", "")
            frac_u = m.group(7)
            unit = (m.group(8) or m.group(9) or "").lower()
        val_u = f"{sign_u}{whole_u}.{frac_u}" if frac_u is not None else f"{sign_u}{whole_u}"
        unit_nums.append({"value": val_u, "unit": unit})
        if len(unit_nums) >= 20:
            break

    import urllib.parse

    hostnames: list[str] = []
    seen_hosts: set[str] = set()
    for raw_tok in input_text.split():
        tok = raw_tok.strip("()[]{}<>\"'`,;:!?")
        if not tok:
            continue
        low_tok = tok.lower()
        cand_host: str | None = None
        if low_tok.startswith(("http://", "https://")):
            if "\\" in tok:
                continue
            try:
                parsed_u = urllib.parse.urlsplit(tok.rstrip(".,;:!?)]}"))
                cand_host = (parsed_u.hostname or "").rstrip(".").lower()
            except ValueError:
                cand_host = None
        elif "@" not in tok and "/" not in tok:
            cand_host = tok.rstrip(".").lower()
        if cand_host and _HOSTNAME_FULL_RE.fullmatch(cand_host) and cand_host not in seen_hosts:
            seen_hosts.add(cand_host)
            hostnames.append(cand_host)
            if len(hostnames) >= 15:
                break

    return {
        "hex_colors": hex_colors,
        "amounts": amounts,
        "dates": dates,
        "ranges": ranges,
        "cell_refs": cell_refs,
        "invalid_cell_refs": invalid_cell_refs,
        "sheet_names": sheet_names,
        "unit_numbers": unit_nums,
        "hostnames": hostnames,
    }


def _budget_facts_and_prompt(facts: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Produce one budgeted facts dict and its exact prompt block so student and checker see identical facts."""
    facts_prefix = "[PREPROCESSED FACTS]\n"
    facts_budget = _MAX_PROMPT_FACTS_CHARS - (len(facts_prefix) if facts else 0)

    budgeted_facts: dict[str, Any] = facts
    assembled = ""
    if facts:
        if facts_budget <= 2:
            raise RuntimeError(
                f"Combined preprocessed prompt block exceeds {_MAX_PROMPT_FACTS_CHARS}-character budget."
            )
        compact = json.dumps(facts, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        if len(compact) > facts_budget:
            raise RuntimeError(
                f"Combined preprocessed prompt block exceeds {_MAX_PROMPT_FACTS_CHARS}-character budget."
            )
        assembled = f"{facts_prefix}{compact}"
    if len(assembled) > _MAX_PROMPT_FACTS_CHARS:
        raise RuntimeError(
            f"Combined preprocessed prompt block exceeds {_MAX_PROMPT_FACTS_CHARS}-character budget ({len(assembled)} chars)."
        )
    return budgeted_facts, assembled


def _format_prompt_block(facts: dict[str, Any]) -> str:
    return _budget_facts_and_prompt(facts)[1]


def _extract_input_anchors(raw: Any) -> dict[str, Any]:
    """Extract text anchors from plain or structured inputs without fabricating anchors across field boundaries."""
    if isinstance(raw, str):
        return extract_text_anchors(raw)
    leaf_texts: list[str] = []
    stack: list[tuple[Any, int]] = [(raw, 0)]
    while stack:
        cur, depth = stack.pop()
        if depth > 64:
            continue
        if isinstance(cur, str):
            if cur:
                leaf_texts.append(cur)
        elif isinstance(cur, bool):
            continue
        elif isinstance(cur, (int, float)):
            leaf_texts.append(str(cur))
        elif isinstance(cur, dict):
            for k, v in reversed(list(cur.items())):
                stack.append((v, depth + 1))
                if isinstance(k, str) and k:
                    stack.append((k, depth + 1))
        elif isinstance(cur, (list, tuple)):
            for item in reversed(cur):
                stack.append((item, depth + 1))

    caps = {
        "hex_colors": 20,
        "amounts": 20,
        "dates": 20,
        "ranges": 20,
        "cell_refs": 30,
        "invalid_cell_refs": 10,
        "sheet_names": 10,
        "unit_numbers": 20,
        "hostnames": 15,
    }
    merged: dict[str, list[Any]] = {k: [] for k in caps}
    seen: dict[str, set[Any]] = {k: set() for k in caps if k != "unit_numbers"}
    for leaf in leaf_texts:
        part = extract_text_anchors(leaf)
        for key, cap in caps.items():
            if len(merged[key]) >= cap:
                continue
            for item in part[key]:
                if len(merged[key]) >= cap:
                    break
                if key == "unit_numbers":
                    merged[key].append(item)
                elif key == "amounts":
                    akey = (item["raw"], item["cents"])
                    if akey not in seen[key]:
                        seen[key].add(akey)
                        merged[key].append(item)
                else:
                    if item not in seen[key]:
                        seen[key].add(item)
                        merged[key].append(item)
    return merged


def _validate_override_images(override_images: Sequence[Path]) -> list[Path]:
    resolved: list[Path] = []
    if len(override_images) > _MAX_CASE_IMAGES:
        raise RuntimeError(f"Case has {len(override_images)} override images; max allowed is {_MAX_CASE_IMAGES}.")
    for raw_p in override_images:
        p = Path(raw_p)
        if p.is_symlink() or not p.is_file():
            raise RuntimeError(f"Override image {p.name!r} must be an existing non-symlink regular file.")
        if p.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
            raise RuntimeError(f"Override image {p.name!r} has unsupported suffix {p.suffix!r}.")
        resolved.append(p)
    return resolved


def run_case_preprocess(
    spec: SkillSpec,
    case: dict[str, Any],
    *,
    staging_dir: Path | None = None,
    override_images: Sequence[Path] | None = None,
) -> PreprocessResult:
    """Run declared built-in deterministic preprocessors for one case.

    Never reads `expected`, `ground_truth`, or real case IDs.
    """
    effective_raw_images = override_images if override_images is not None else (case.get("images") or ())
    if len(effective_raw_images) > _MAX_CASE_IMAGES:
        kind = "override images" if override_images is not None else "images"
        raise RuntimeError(
            f"Case has {len(effective_raw_images)} {kind}; max allowed is {_MAX_CASE_IMAGES}."
        )
    if not spec.preprocessors:
        return PreprocessResult()

    t0 = time.perf_counter()
    facts: dict[str, Any] = {}
    enhanced_images: list[Path] = []
    uses_images = any(p in {"image_stats", "image_enhance"} for p in spec.preprocessors)
    staged_images: list[Path] = []
    if uses_images:
        if override_images is not None:
            image_paths = _validate_override_images(override_images)
        elif case.get("images"):
            image_paths = _resolve_case_images(spec, case)
        else:
            image_paths = []
        if image_paths and staging_dir is not None:
            import tempfile

            staging_dir.mkdir(parents=True, exist_ok=True)
            snap_dir = Path(tempfile.mkdtemp(prefix="snap-", dir=str(staging_dir)))
            for idx_s, src_p in enumerate(image_paths):
                # Read bytes once into an immutable per-trial snapshot before validating bounds so
                # image_stats, image_enhance, and message encoding always observe identical bytes.
                raw_size = src_p.stat().st_size
                if raw_size > _MAX_PNG_FILE_BYTES:
                    raise RuntimeError(
                        f"Image {src_p.name!r} exceeds {_MAX_PNG_FILE_BYTES} byte limit ({raw_size} bytes)."
                    )
                snap_p = snap_dir / f"src_{idx_s}{src_p.suffix.lower()}"
                snap_p.write_bytes(src_p.read_bytes())
                _assert_image_bounds(snap_p)
                staged_images.append(snap_p)
            active_images = list(staged_images)
        else:
            for p in image_paths:
                _assert_image_bounds(p)
            active_images = list(image_paths)
    else:
        active_images = []
    images_source = "original"
    raw_input = case.get("input", "")

    for name in spec.preprocessors:
        if name not in BUILTIN_PREPROCESSORS:
            raise ValueError(f"{spec.skill_dir.name}: unknown built-in preprocessor {name!r}")
        if name == "image_stats":
            stats = _extract_image_stats(active_images)
            stats["image_source"] = images_source
            facts["image_stats"] = stats
        elif name == "image_enhance":
            enhanced_images = _enhance_images(active_images, staging_dir)
            if enhanced_images:
                active_images = list(enhanced_images)
                images_source = "enhanced"
            facts["image_enhance"] = {"enhanced_count": len(enhanced_images)}
        elif name == "text_extract":
            facts["text_extract"] = _extract_input_anchors(raw_input)

    budgeted_facts, prompt_block = _budget_facts_and_prompt(facts)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return PreprocessResult(
        facts=budgeted_facts,
        prompt_block=prompt_block,
        enhanced_images=tuple(enhanced_images),
        staged_images=tuple(staged_images),
        latency_ms=latency_ms,
    )
