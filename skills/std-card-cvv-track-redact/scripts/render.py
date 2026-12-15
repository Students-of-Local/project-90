#!/usr/bin/env python3
"""Deterministic renderer for bounded synthetic Track-1/Track-2/CVV/PAN redaction (std-card-cvv-track-redact).

Reads a raw TASK / BEGIN_DOC / END_DOC envelope from --input (raw UTF-8 bytes) and emits
canonical compact RFC 8259 JSON. Pure stdlib; allowlist-clean.
Strictly scoped to tested synthetic log/JSON/CSV formats; no production PCI-DSS compliance claim.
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

TASKS = ("std-card-cvv-track-redact",)

class EnvelopeError(ValueError):
    pass


def _parse_envelope(raw: str) -> tuple[str, str]:
    lines = raw.splitlines(keepends=True)
    if (
        len(lines) < 3
        or not lines[0].startswith("TASK:")
        or lines[1].strip() != "BEGIN_DOC"
        or lines[-1].strip() != "END_DOC"
        or any(
            line.strip() in {"BEGIN_DOC", "END_DOC"}
            or (line.strip().startswith("TASK:") and line.strip()[len("TASK:") :].strip() in TASKS)
            for line in lines[2:-1]
        )
    ):
        raise EnvelopeError(
            "FIX: Return one block only. Start with TASK: <id>, then BEGIN_DOC, "
            "then the original input verbatim (including its first banner line). Finish with END_DOC on its own line and stop."
        )
    task_id = lines[0][len("TASK:") :].strip()
    if task_id not in TASKS:
        raise EnvelopeError("FIX: unknown TASK id; choose one exact id from: " + ", ".join(TASKS))
    body = "".join(lines[2:-1])
    if body.endswith("\r\n"):
        body = body[:-2]
    elif body.endswith("\n"):
        body = body[:-1]
    return task_id, body


def _luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0



# Bounded synthetic records
_T1_RE = re.compile(r"%B[0-9]{13,19}\^[^^\r\n?]*\^[0-9]{4}[^?\s\r\n]*\?", re.ASCII)
_T2_RE = re.compile(r";[0-9]{13,19}=[0-9]{4}[^?\s\r\n]*\?", re.ASCII)
_UNTERM_T_RE = re.compile(
    r"(?:%B[0-9]{13,19}\^[^^\r\n?]*\^[^\s\r\n?]*|%B[0-9]{13,19}\^[^\s\r\n?]*|;[0-9]{13,19}=[^\s\r\n?]*)",
    re.ASCII,
)
_CVV_KEY_RE = re.compile(r"(?<![A-Za-z0-9])(cvv2?|cvc2?|cid|security[ _-]?code)(?![A-Za-z0-9])", re.IGNORECASE | re.ASCII)
_CVV_RE = re.compile(
    r"""(?<![A-Za-z0-9])(cvv2?|cvc2?|cid|security[ _-]?code)((?:\\+["']|""|["'])?(?:\s*[:=]\s*|\s+)(?:(?:\\+["']|""|["'])[ \t]*)?)([0-9]{3,4})(?![0-9])""",
    re.IGNORECASE | re.ASCII,
)
_CVV_VAL_STR_RE = re.compile(r"^\s*[0-9]{3,4}\s*$", re.ASCII)
_DIGIT_RUN = re.compile(r"[0-9]+")
_CARD_GAP = re.compile(r"[\s-]+")
_CSV_CELL_RE = r'(?:[ \t]*"(?:[^"]|"")*"[ \t]*|[^",]*)'
_RFC4180_CSV_RE = re.compile(rf"^{_CSV_CELL_RE}(?:,{_CSV_CELL_RE})+$")
_SINGLE_CSV_RE = re.compile(r'^[ \t]*"(?:[^"]|"")*"[ \t]*$')
_MASK_PREFIX = "****-****-****-"
_MAX_JSON_DEPTH = 64
_MAX_JSON_INT_DIGITS = 4300


class _AmbiguousJsonError(ValueError):
    pass


def _has_surrogate(s: str) -> bool:
    return any(0xD800 <= ord(c) <= 0xDFFF for c in s)


def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise _AmbiguousJsonError("DUPLICATE_KEY")
        if _has_surrogate(k):
            raise _AmbiguousJsonError("UNPAIRED_SURROGATE")
        out[k] = v
    return out


def _safe_json_int(raw_i: str) -> int:
    digits = raw_i[1:] if raw_i.startswith("-") else raw_i
    if len(digits) > _MAX_JSON_INT_DIGITS:
        raise _AmbiguousJsonError("OVERSIZED_INT")
    return int(raw_i)


def _bad_json_const(c: str) -> Any:
    raise _AmbiguousJsonError(f"NONFINITE:{c}")


def _finite_json_float(s: str) -> float:
    v = float(s)
    if not math.isfinite(v):
        raise _AmbiguousJsonError("NONFINITE_FLOAT")
    return v


_STRICT_PCI_DECODER = json.JSONDecoder(
    object_pairs_hook=_no_dup_pairs,
    parse_constant=_bad_json_const,
    parse_float=_finite_json_float,
    parse_int=_safe_json_int,
)
_STR_LITERAL_DECODER = json.JSONDecoder()


def _scan_json_span(text: str, start: int, budget: list[int]) -> tuple[str, int]:
    """Bounded-depth scan for one JSON object/array span starting at start (no suffix copy)."""
    n = len(text)
    if start >= n or text[start] not in "{[":
        return "not_json", start
    opener = text[start]
    j = start + 1
    while j < n and text[j] in " \t\r\n":
        j += 1
    if j >= n:
        return "not_json", start
    if opener == "{" and text[j] not in '"}':
        return "not_json", start
    if opener == "[" and text[j] not in '"]{[tfnNI-0123456789':
        return "not_json", start

    depth = 0
    in_str = False
    esc = False
    for k in range(start, n):
        budget[0] -= 1
        if budget[0] < 0:
            return "ambiguous", start
        ch = text[k]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch in "{[":
                depth += 1
                if depth > _MAX_JSON_DEPTH:
                    return "ambiguous", start
            elif ch in "}]":
                depth -= 1
                if depth == 0:
                    return "ok", k + 1
                if depth < 0:
                    return "not_json", start
    return "not_json", start


def _decode_json_at(text: str, start: int, budget: list[int]) -> tuple[str, Any, int]:
    """Return ('ok', obj, end_idx), ('not_json', None, start), or ('ambiguous', None, start)."""
    span_st, _span_end = _scan_json_span(text, start, budget)
    if span_st != "ok":
        return span_st, None, start
    try:
        obj, end_idx = _STRICT_PCI_DECODER.raw_decode(text, start)
    except (_AmbiguousJsonError, RecursionError):
        return "ambiguous", None, start
    except json.JSONDecodeError:
        return "not_json", None, start
    except ValueError:
        return "ambiguous", None, start

    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, str):
            if _has_surrogate(cur):
                return "ambiguous", None, start
        elif isinstance(cur, dict):
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)
    return "ok", obj, end_idx


def _scan_escaped_str_at(text: str, start: int) -> tuple[bool, int]:
    """Check if text[start] starts a quoted string containing at least one backslash escape."""
    n = len(text)
    if start >= n or text[start] != '"':
        return False, start
    esc = False
    has_bs = False
    for k in range(start + 1, n):
        ch = text[k]
        if esc:
            esc = False
        elif ch == "\\":
            has_bs = True
            esc = True
        elif ch == '"':
            return has_bs, k + 1
    return False, start


_CODE_PREFIX = re.compile(_CVV_KEY_RE.pattern + r"""["']?(?:\s*[:=]\s*|\s+)\Z""", re.I | re.ASCII)


def _quoted_code(text: str) -> bool:
    value = text.strip()
    if len(value) >= 2 and value[0] in ('"', "'") and value[-1] == value[0]:
        value = value[1:-1]
    return _is_cvv_val(value)


def _hide_code(m: re.Match[str]) -> str:
    sep = m[2]
    token = "[REDACTED_CVV]"
    if sep.rstrip().endswith(":"):
        if sep.startswith('\\"'):
            token = '\\"' + token + '\\"'
        elif sep.startswith('""'):
            token = '""' + token + '""'
        elif sep.startswith('"'):
            token = '"' + token + '"'
    return m[1] + sep + token


def _hide_cards(line: str) -> tuple[str, int]:
    # Keep the longest candidate at every start, including overlapping starts.
    runs = list(_DIGIT_RUN.finditer(line))
    candidates: dict[int, tuple[int, str]] = {}
    for i, first in enumerate(runs):
        end = first.start()
        digits = ""
        for j in range(i, min(i + 19, len(runs))):
            group = runs[j]
            if j > i and not _CARD_GAP.fullmatch(line, end, group.start()):
                break
            if len(digits) + len(group[0]) > 19:
                break
            digits += group[0]
            end = group.end()
            if len(digits) >= 13 and _luhn_ok(digits):
                candidates[i] = (j + 1, digits[-4:])
    spans = []
    covered = 0
    for i, (stop, last) in candidates.items():
        if i < covered:
            # Adjacent complete cards take precedence over a crossing match.
            if stop <= covered or covered in candidates:
                continue
            spans[-1] = (spans[-1][0], runs[stop - 1].end(), last)
        else:
            spans.append((runs[i].start(), runs[stop - 1].end(), last))
        covered = stop
    chunks, pos = [], 0
    for start, end, last in spans:
        chunks.extend((line[pos:start], _MASK_PREFIX + last))
        pos = end
    return "".join(chunks) + line[pos:], len(spans)


def _is_cvv_val(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return 100 <= v <= 9999
    if isinstance(v, str):
        return _CVV_VAL_STR_RE.fullmatch(v) is not None
    return False


def _redact_plain(text: str, counts: dict[str, int], errors: list[str]) -> str:
    s, n1 = _T1_RE.subn("[REDACTED_TRACK1]", text)
    counts["track1"] += n1
    s, n2 = _T2_RE.subn("[REDACTED_TRACK2]", s)
    counts["track2"] += n2
    s, nu = _UNTERM_T_RE.subn("[REDACTED_UNTERMINATED_TRACK]", s)
    if nu:
        errors.append("UNTERMINATED_TRACK_SENTINEL")
    s, n4 = _hide_cards(s)
    counts["pan"] += n4
    s, n3 = _CVV_RE.subn(_hide_code, s)
    counts["cvv"] += n3
    return s


def _redact_embedded(text: str, counts: dict[str, int], errors: list[str], *, depth: int = 0, inherited: bool = False) -> tuple[str, bool]:
    """Linear-time redaction over mixed plain text, embedded JSON spans (with tails), and escaped JSON strings."""
    if depth > _MAX_JSON_DEPTH:
        raise _AmbiguousJsonError("NESTING_LIMIT")
    if _has_surrogate(text):
        raise _AmbiguousJsonError("UNPAIRED_SURROGATE")
    n = len(text)
    out: list[str] = []
    pos = 0
    idx = 0
    changed_any = False
    # Share a scan limit across incomplete spans so the same suffix cannot be rescanned indefinitely.
    budget = [8 * n]
    while idx < n:
        ch = text[idx]
        if ch in "{[" and (idx == 0 or text[idx - 1] in "=: \t,;|('["):
            st, obj, end_idx = _decode_json_at(text, idx, budget)
            if st == "ambiguous":
                raise _AmbiguousJsonError("AMBIGUOUS_JSON")
            if st == "ok":
                if idx > pos:
                    seg = text[pos:idx]
                    red_seg = _redact_plain(seg, counts, errors)
                    out.append(red_seg)
                    if red_seg != seg:
                        changed_any = True
                under_code = inherited or bool(_CODE_PREFIX.search(text, pos, idx))
                red_obj, ch_obj = _redact_json_obj(obj, counts, errors, depth=depth, in_cvv_key=under_code)
                if ch_obj:
                    out.append(json.dumps(red_obj, ensure_ascii=False, allow_nan=False))
                    changed_any = True
                else:
                    out.append(text[idx:end_idx])
                pos = end_idx
                idx = end_idx
                continue
        elif ch == '"' and (idx == 0 or text[idx - 1] in "=: \t,;|('["):
            has_bs, str_end = _scan_escaped_str_at(text, idx)
            if has_bs:
                try:
                    decoded, end_idx = _STR_LITERAL_DECODER.raw_decode(text, idx)
                except ValueError:
                    decoded = None
                    end_idx = idx
                if isinstance(decoded, str):
                    if _has_surrogate(decoded):
                        raise _AmbiguousJsonError("UNPAIRED_SURROGATE")
                    if idx > pos:
                        seg = text[pos:idx]
                        red_seg = _redact_plain(seg, counts, errors)
                        out.append(red_seg)
                        if red_seg != seg:
                            changed_any = True
                    under_code = inherited or bool(_CODE_PREFIX.search(text, pos, idx))
                    if under_code and _quoted_code(decoded):
                        red_inner, ch_in = "[REDACTED_CVV]", True
                        counts["cvv"] += 1
                    else:
                        red_inner, ch_in = _redact_embedded(decoded, counts, errors, depth=depth + 1, inherited=under_code)
                    if ch_in:
                        out.append(json.dumps(red_inner, ensure_ascii=False))
                        changed_any = True
                    else:
                        out.append(text[idx:end_idx])
                    pos = end_idx
                    idx = end_idx
                    continue
        idx += 1
    if pos < n:
        tail = text[pos:]
        red_tail = _redact_plain(tail, counts, errors)
        out.append(red_tail)
        if red_tail != tail:
            changed_any = True
    return "".join(out), changed_any


def _redact_json_obj(
    obj: Any,
    counts: dict[str, int],
    errors: list[str],
    *,
    in_cvv_key: bool = False,
    depth: int = 0,
) -> tuple[Any, bool]:
    if depth >= _MAX_JSON_DEPTH and isinstance(obj, (dict, list)):
        raise _AmbiguousJsonError("NESTING_LIMIT")
    if isinstance(obj, dict):
        changed = False
        out: dict[str, Any] = {}
        for k, v in obj.items():
            # Preserve integer telemetry counters and millisecond durations.
            metric = type(v) is int and k.lower().endswith(("_count", "_ms"))
            is_cvv = not metric and (in_cvv_key or _CVV_KEY_RE.search(k) is not None)
            red_k, _ = _redact_embedded(k, counts, errors, depth=depth + 1)
            if red_k in out:
                raise _AmbiguousJsonError("REDACTED_KEY_COLLISION")
            if red_k != k:
                changed = True
            if is_cvv and _is_cvv_val(v):
                out[red_k] = "[REDACTED_CVV]"
                counts["cvv"] += 1
                changed = True
            else:
                nv, ch = _redact_json_obj(v, counts, errors, in_cvv_key=is_cvv, depth=depth + 1)
                out[red_k] = nv
                changed = changed or ch
        return out, changed
    if isinstance(obj, list):
        changed = False
        out_l: list[Any] = []
        for item in obj:
            if in_cvv_key and _is_cvv_val(item):
                out_l.append("[REDACTED_CVV]")
                counts["cvv"] += 1
                changed = True
            else:
                ni, ch = _redact_json_obj(item, counts, errors, in_cvv_key=in_cvv_key, depth=depth + 1)
                out_l.append(ni)
                changed = changed or ch
        return out_l, changed
    if isinstance(obj, int) and not isinstance(obj, bool):
        if obj >= 0:
            ds = str(obj)
            if 13 <= len(ds) <= 19 and _luhn_ok(ds):
                counts["pan"] += 1
                return _MASK_PREFIX + ds[-4:], True
        return obj, False
    if isinstance(obj, str):
        return _redact_embedded(obj, counts, errors, depth=depth, inherited=in_cvv_key)
    return obj, False


def _csv_cells(line: str) -> list[str] | None:
    """Recognize whole CSV records, excluding complete JSON containers."""
    if '"' not in line or ',' not in line or not _RFC4180_CSV_RE.fullmatch(line):
        return None
    raw = line.lstrip()
    if raw.startswith(('[', '{')):
        kind, _, end = _decode_json_at(raw, 0, [8 * len(raw)])
        if kind == "ambiguous":
            raise _AmbiguousJsonError("AMBIGUOUS_JSON")
        if kind == "ok" and not raw[end:].strip():
            return None
    # Strip padding only outside quotes. Doubled quotes and internal spaces are data.
    normalized = re.sub(r'(^|,)[ \t]*("(?:[^"]|"")*")[ \t]*(?=,|$)', r'\1\2', line)
    try:
        return next(csv.reader([normalized], strict=True, skipinitialspace=True))
    except (csv.Error, StopIteration) as exc:
        raise _AmbiguousJsonError("CSV_PARSE") from exc


def _redact_line(ln: str, counts: dict[str, int], errors: list[str]) -> str:
    if _has_surrogate(ln):
        raise _AmbiguousJsonError("UNPAIRED_SURROGATE")
    stripped = ln.lstrip()
    # 1. Single-cell quoted RFC 4180 CSV line (e.g. "{""cvv"":""768""}" or "cvv=""768""")
    if stripped.startswith('"') and _SINGLE_CSV_RE.fullmatch(ln) and '""' in ln:
        try:
            cells = next(csv.reader([ln.strip()], strict=True))
        except (csv.Error, StopIteration) as exc:
            raise _AmbiguousJsonError("CSV_PARSE") from exc
        if len(cells) == 1:
            red_cell, ch = _redact_embedded(cells[0], counts, errors)
            if ch:
                buf = io.StringIO()
                csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="").writerow([red_cell])
                return buf.getvalue()
            return ln
    # 2. Multi-cell RFC 4180 CSV row with quoted cells (including optional spaces around quoted cells)
    cells = _csv_cells(ln)
    if cells is not None:
        all_quoted = stripped.startswith('"') and ln.rstrip().endswith('"') and '","' in ln
        new_cells: list[str] = []
        changed = False
        for cell in cells:
            red_cell, ch = _redact_embedded(cell, counts, errors)
            new_cells.append(red_cell if ch else cell)
            changed = changed or ch
        if changed:
            buf = io.StringIO()
            csv.writer(buf, quoting=(csv.QUOTE_ALL if all_quoted else csv.QUOTE_MINIMAL), lineterminator="").writerow(new_cells)
            return buf.getvalue()
        return ln
    # 3. Pure JSON, prefixed/suffixed embedded JSON, escaped JSON string literals, and plain text
    red_ln, _ch = _redact_embedded(ln, counts, errors)
    return red_ln


def _render_pci_redact(doc: str) -> dict[str, Any]:
    raw_lines = doc.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    raw_lines = [ln for ln in raw_lines if ln.strip() and not ln.lstrip().startswith("#")]
    if not raw_lines or raw_lines[0].strip() != "PCI_REDACT":
        return {"task_id": "std-card-cvv-track-redact", "status": "needs_more_data", "redacted_lines": [], "errors": ["MISSING_PCI_HEADER"]}
    body = raw_lines[1:]
    if not body:
        return {"task_id": "std-card-cvv-track-redact", "status": "needs_more_data", "redacted_lines": [], "errors": ["NO_PCI_LINES"]}
    counts = {"track1": 0, "track2": 0, "cvv": 0, "pan": 0}
    errors: list[str] = []
    try:
        out_lines = [_redact_line(ln, counts, errors) for ln in body]
    except (_AmbiguousJsonError, RecursionError):
        return {
            "task_id": "std-card-cvv-track-redact",
            "status": "invalid",
            "redacted_lines": [],
            "counts": {"track1": 0, "track2": 0, "cvv": 0, "pan": 0},
            "findings_total": 0,
            "errors": ["AMBIGUOUS_OR_UNSAFE_JSON"],
        }
    total = sum(counts.values())
    errs = sorted(set(errors))
    return {"task_id": "std-card-cvv-track-redact", "status": "invalid" if errs else "valid", "redacted_lines": out_lines, "counts": counts, "findings_total": total, "errors": errs}



DISPATCH = {
    "std-card-cvv-track-redact": _render_pci_redact,
}


def render(raw: str) -> str:
    task_id, doc = _parse_envelope(raw)
    result = DISPATCH[task_id](doc)
    return json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_bytes().decode("utf-8")
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except EnvelopeError as exc:
        sys.stdout.write(str(exc) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
