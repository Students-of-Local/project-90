#!/usr/bin/env python3
"""Clean-room independent verifier for std-duckdb-csv-sniff-override."""
from __future__ import annotations

import argparse
from collections import deque
from datetime import date
import json
import math
from pathlib import Path
import re
from typing import Any

_SQL_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
_ISO_DATE_RE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
_BIGINT_CELL_RE = re.compile(r"-?(?:0|[1-9][0-9]{0,17})")
_CSV_INT_RE = re.compile(r"-?[0-9]+")
_SOUNDEX_RE = re.compile(r"[A-Z][0-9]{3}")
_DEL_STMT_RE = re.compile(
    r"^DELETE FROM ([A-Za-z_][A-Za-z0-9_]{0,63}) "
    r"WHERE ([A-Za-z_][A-Za-z0-9_]{0,63}) >= ([0-9]+) "
    r"AND ([A-Za-z_][A-Za-z0-9_]{0,63}) <= ([0-9]+) "
    r"AND ([A-Za-z_][A-Za-z0-9_]{0,63}) < '([0-9]{4}-[0-9]{2}-[0-9]{2})';$"
)

KEY_TO_TASK: dict[str, str] = {
    "std-duckdb-csv-sniff-override": "std-duckdb-csv-sniff-override",
    "std-duckdb-iceberg-delta-query": "std-duckdb-iceberg-delta-query",
    "std-entity-blocking-key-gen": "std-entity-blocking-key-gen",
    "std-entity-survivorship-rules": "std-entity-survivorship-rules",
    "std-entity-transitive-closure": "std-entity-transitive-closure",
    "std-soda-checks-yaml-gen": "std-soda-checks-yaml-gen",
    "std-spark-sql-skew-join-rewrite": "std-spark-sql-skew-join-rewrite",
    "std-spearman-pearson-corr-matrix": "std-spearman-pearson-corr-matrix",
    "std-sql-asof-point-in-time-join": "std-sql-asof-point-in-time-join",
    "std-sql-batch-chunk-delete-sql": "std-sql-batch-chunk-delete-sql",
}

REQ_FIELDS: dict[str, list[str]] = {
    "std-duckdb-csv-sniff-override": ["columns"],
    "std-duckdb-iceberg-delta-query": ["path", "filters"],
    "std-entity-blocking-key-gen": ["records"],
    "std-entity-survivorship-rules": ["records", "rules"],
    "std-entity-transitive-closure": ["records", "pairs"],
    "std-soda-checks-yaml-gen": [
        "table", "min_rows", "max_rows", "key_col", "ts_col", "max_age_hours", "columns",
    ],
    "std-spark-sql-skew-join-rewrite": [
        "left_table", "right_table", "join_key", "salt_col", "buckets", "hot_keys",
    ],
    "std-spearman-pearson-corr-matrix": ["columns", "data_json"],
    "std-sql-asof-point-in-time-join": [
        "trades_table", "quotes_table", "symbol_col", "trade_ts_col", "quote_ts_col",
    ],
    "std-sql-batch-chunk-delete-sql": [
        "table", "id_col", "ts_col", "cutoff", "min_id", "max_id", "chunk_size",
    ],
}

ALLOWED_FIELDS: dict[str, set[str]] = {
    "std-duckdb-csv-sniff-override": {"columns", "path", "rows", "rows_csv"},
    "std-duckdb-iceberg-delta-query": {"filters", "partition_col", "path"},
    "std-entity-blocking-key-gen": {"records"},
    "std-entity-survivorship-rules": {"records", "rules"},
    "std-entity-transitive-closure": {"pairs", "records"},
    "std-soda-checks-yaml-gen": {
        "columns", "key_col", "max_age_hours", "max_rows", "min_rows", "table", "ts_col",
    },
    "std-spark-sql-skew-join-rewrite": {
        "buckets", "hot_keys", "join_key", "left_table", "right_table", "salt_col",
    },
    "std-spearman-pearson-corr-matrix": {"columns", "data_csv", "data_json"},
    "std-sql-asof-point-in-time-join": {
        "quote_ts_col", "quotes_table", "symbol_col", "trade_ts_col", "trades_table",
    },
    "std-sql-batch-chunk-delete-sql": {
        "chunk_size", "cutoff", "id_col", "max_id", "min_id", "table", "ts_col",
    },
}

CSV_MODES: dict[str, list[str]] = {
    "std-duckdb-csv-sniff-override": ["rows", "rows_csv"],
    "std-spearman-pearson-corr-matrix": ["data_json", "data_csv"],
}

# Narrowed per-workflow schema contracts mirroring manifest.json / bare_output_schema.
WORKFLOW_ERROR_ENUMS: dict[str, frozenset[str]] = {
    "std-duckdb-csv-sniff-override": frozenset({"bad_columns", "bad_csv", "bad_path", "bad_payload", "bad_rows", "bad_shape"}),
    "std-duckdb-iceberg-delta-query": frozenset({"bad_filter", "bad_partition", "bad_path", "bad_payload", "bad_shape"}),
    "std-entity-blocking-key-gen": frozenset({"bad_payload", "bad_records", "bad_shape"}),
    "std-entity-survivorship-rules": frozenset({"bad_payload", "bad_records", "bad_rules", "bad_shape", "bad_value"}),
    "std-entity-transitive-closure": frozenset({"bad_pairs", "bad_payload", "bad_records", "bad_shape"}),
    "std-soda-checks-yaml-gen": frozenset({"bad_cols", "bad_id", "bad_num", "bad_shape"}),
    "std-spark-sql-skew-join-rewrite": frozenset({"bad_id", "bad_keys", "bad_num", "bad_shape"}),
    "std-spearman-pearson-corr-matrix": frozenset({"bad_cols", "bad_csv", "bad_rows", "bad_shape", "bad_val", "zero_var"}),
    "std-sql-asof-point-in-time-join": frozenset({"bad_id", "bad_shape"}),
    "std-sql-batch-chunk-delete-sql": frozenset({"bad_date", "bad_id", "bad_num", "bad_range", "bad_shape"}),
}

VALID_FIELD_TYPES: dict[str, dict[str, str]] = {
    "std-duckdb-csv-sniff-override": {"sql": "str", "types": "dict_str", "row_count": "int"},
    "std-duckdb-iceberg-delta-query": {
        "sql": "str", "partition_key": "str_or_none", "filter_columns": "list_str", "partition_pruned": "list_str",
    },
    "std-entity-blocking-key-gen": {"results": "list_blocking", "record_count": "int"},
    "std-entity-survivorship-rules": {"golden": "dict", "record_count": "int"},
    "std-entity-transitive-closure": {"clusters": "list_cluster", "mapping": "dict_str"},
    "std-soda-checks-yaml-gen": {"checks_yaml": "str", "check_count": "int"},
    "std-spark-sql-skew-join-rewrite": {"buckets": "int", "sql": "str"},
    "std-spearman-pearson-corr-matrix": {
        "columns": "list_str", "n_rows": "int", "scale": "int", "pearson": "mat_int", "spearman": "mat_int",
    },
    "std-sql-asof-point-in-time-join": {"asof_sql": "str", "fallback_sql": "str"},
    "std-sql-batch-chunk-delete-sql": {"cutoff": "str", "batch_count": "int", "batches": "list_str"},
}


def _reject_dup_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for key, val in pairs:
        if key in seen:
            raise ValueError(f"duplicate JSON key: {key}")
        seen[key] = val
    return seen


def _reject_nonstandard_const(token: str) -> Any:
    raise ValueError(f"non-standard JSON constant: {token}")


def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_reject_dup_keys, parse_constant=_reject_nonstandard_const)


def _eq(lhs: Any, rhs: Any) -> bool:
    if type(lhs) is not type(rhs):
        return False
    if isinstance(lhs, dict):
        return len(lhs) == len(rhs) and all(k in rhs and _eq(v, rhs[k]) for k, v in lhs.items())
    if isinstance(lhs, list):
        return len(lhs) == len(rhs) and all(_eq(x, y) for x, y in zip(lhs, rhs))
    return lhs == rhs


def _is_exact_int(val: Any) -> bool:
    return type(val) is int


def _bounded_int(val: Any, lo: int, hi: int) -> int | None:
    return val if (type(val) is int and lo <= val <= hi) else None


def _is_printable_text(val: str) -> bool:
    return all(ord(ch) >= 32 and ord(ch) != 127 for ch in val)


def _valid_text_id(val: Any, cap: int = 80) -> str | None:
    if type(val) is not str or not val or len(val) > cap:
        return None
    if val != val.strip() or not _is_printable_text(val):
        return None
    return val


def _valid_sql_ident(val: Any) -> str | None:
    if type(val) is not str or _SQL_IDENT_RE.fullmatch(val) is None:
        return None
    return val


def _valid_iso_date(val: Any) -> date | None:
    if type(val) is not str:
        return None
    m = _ISO_DATE_RE.fullmatch(val)
    if m is None:
        return None
    year = int(m.group(1))
    if not (1900 <= year <= 2100):
        return None
    try:
        return date.fromisoformat(val)
    except ValueError:
        return None


def _parse_csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096 or _CSV_INT_RE.fullmatch(cell) is None:
        return None
    if cell[0] == "-" and (lo >= 0 or len(cell) == 1):
        return None
    neg = cell[0] == "-"
    digits = cell[1:] if neg else cell
    sig = digits.lstrip("0") or "0"
    max_digits = max(len(str(abs(lo))), len(str(abs(hi))))
    if len(sig) > max_digits:
        return None
    num = -int(sig) if neg else int(sig)
    return num if lo <= num <= hi else None


def _decode_rfc4180_csv(raw: Any, expected_header: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    """Clean-room RFC 4180 row/field scanner independent of render.py's state machine."""
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    n = len(raw)
    width = len(expected_header)
    pos = 0
    records: list[list[str]] = []
    while pos < n:
        if raw[pos] in ("\n", "\r"):
            return None
        row: list[str] = []
        while True:
            if pos < n and raw[pos] == '"':
                pos += 1
                parts: list[str] = []
                cell_len = 0
                closed = False
                while pos < n:
                    q_idx = raw.find('"', pos)
                    if q_idx == -1:
                        return None
                    seg = raw[pos:q_idx]
                    cell_len += len(seg)
                    if cell_len > 4096:
                        return None
                    parts.append(seg)
                    pos = q_idx + 1
                    if pos < n and raw[pos] == '"':
                        cell_len += 1
                        if cell_len > 4096:
                            return None
                        parts.append('"')
                        pos += 1
                    else:
                        closed = True
                        break
                if not closed:
                    return None
                field = "".join(parts)
                if pos < n and raw[pos] not in (",", "\n", "\r"):
                    return None
            else:
                start = pos
                while pos < n and raw[pos] not in (",", "\n", "\r"):
                    if raw[pos] == '"':
                        return None
                    pos += 1
                if pos - start > 4096:
                    return None
                field = raw[start:pos]
            row.append(field)
            if pos == n:
                break
            ch = raw[pos]
            if ch == ",":
                pos += 1
                continue
            if ch == "\n":
                pos += 1
                break
            if ch == "\r":
                if pos + 1 < n and raw[pos + 1] == "\n":
                    pos += 2
                    break
                return None
            return None
        records.append(row)
        if len(records) > max_rows + 1:
            return None
    if len(records) < 2 or tuple(records[0]) != expected_header:
        return None
    data_rows = records[1:]
    if any(len(r) != width for r in data_rows):
        return None
    return data_rows


def _split_yaml_mapping_line(content: str) -> tuple[str, str | None] | None:
    """Split a block YAML mapping line 'key:' or 'key: val'; return None if plain scalar."""
    if content.endswith(":"):
        key = content[:-1]
        if not key or key != key.strip():
            return None
        return key, None
    idx = content.find(": ")
    if idx != -1:
        key = content[:idx]
        val = content[idx + 2:]
        if not key or key != key.strip():
            return None
        return key, val
    return None


def _reject_unsafe_yaml_scalar(text: str) -> None:
    if any(ch in text for ch in ("{", "}", "[", "]", "#")):
        raise ValueError(f"disallowed YAML flow/comment token in scalar: {text!r}")


def parse_yaml_strict(text: str) -> Any:
    """Pure-Python strict block YAML parser for validating SodaCL output without PyYAML."""
    if type(text) is not str or not text.strip():
        raise ValueError("empty YAML document")
    if "\t" in text or "\r" in text:
        raise ValueError("tabs and CR are forbidden in strict YAML")
    raw_lines = text.split("\n")
    lines: list[tuple[int, str]] = []
    for raw in raw_lines:
        if not raw.strip():
            raise ValueError("blank lines are forbidden in strict SodaCL YAML")
        stripped = raw.lstrip(" ")
        indent = len(raw) - len(stripped)
        if stripped.startswith("#"):
            raise ValueError("comments are forbidden in strict SodaCL YAML")
        lines.append((indent, stripped))

    def parse_block(idx: int, expected_indent: int) -> tuple[Any, int]:
        if idx >= len(lines):
            raise ValueError("unexpected end of YAML block")
        ind, content = lines[idx]
        if ind != expected_indent:
            raise ValueError(f"unexpected indent {ind}, expected {expected_indent}")
        if content == "-" or content.startswith("- "):
            return parse_seq(idx, expected_indent)
        return parse_map(idx, expected_indent)

    def parse_seq(idx: int, seq_indent: int) -> tuple[list[Any], int]:
        items: list[Any] = []
        while idx < len(lines):
            ind, content = lines[idx]
            if ind < seq_indent:
                break
            if ind > seq_indent:
                raise ValueError(f"unexpected over-indented line in sequence: {content!r}")
            if not (content == "-" or content.startswith("- ")):
                raise ValueError(f"expected sequence item at indent {seq_indent}: {content!r}")
            body = "" if content == "-" else content[2:]
            idx += 1
            if not body:
                if idx >= len(lines) or lines[idx][0] <= seq_indent:
                    raise ValueError("empty sequence item with no nested block")
                child, idx = parse_block(idx, lines[idx][0])
                items.append(child)
                continue
            kv = _split_yaml_mapping_line(body)
            if kv is not None:
                key, val = kv
                _reject_unsafe_yaml_scalar(key)
                item_indent = seq_indent + 2
                entry: dict[str, Any] = {}
                if val is None:
                    if idx >= len(lines) or lines[idx][0] <= item_indent:
                        raise ValueError(f"mapping key {key!r} missing nested block")
                    child, idx = parse_block(idx, lines[idx][0])
                    entry[key] = child
                else:
                    _reject_unsafe_yaml_scalar(val)
                    if idx < len(lines) and lines[idx][0] > item_indent:
                        raise ValueError(f"unexpected indented block after scalar value for {key!r}")
                    entry[key] = val
                while idx < len(lines) and lines[idx][0] == item_indent:
                    sib_kv = _split_yaml_mapping_line(lines[idx][1])
                    if sib_kv is None:
                        raise ValueError(f"expected mapping key at indent {item_indent}: {lines[idx][1]!r}")
                    sk, sv = sib_kv
                    _reject_unsafe_yaml_scalar(sk)
                    if sk in entry:
                        raise ValueError(f"duplicate YAML key: {sk!r}")
                    idx += 1
                    if sv is None:
                        if idx >= len(lines) or lines[idx][0] <= item_indent:
                            raise ValueError(f"mapping key {sk!r} missing nested block")
                        child, idx = parse_block(idx, lines[idx][0])
                        entry[sk] = child
                    else:
                        _reject_unsafe_yaml_scalar(sv)
                        if idx < len(lines) and lines[idx][0] > item_indent:
                            raise ValueError(f"unexpected indented block after scalar value for {sk!r}")
                        entry[sk] = sv
                items.append(entry)
            else:
                _reject_unsafe_yaml_scalar(body)
                if idx < len(lines) and lines[idx][0] > seq_indent:
                    raise ValueError(f"plain scalar list item cannot have indented children: {body!r}")
                items.append(body)
        return items, idx

    def parse_map(idx: int, map_indent: int) -> tuple[dict[str, Any], int]:
        mapping: dict[str, Any] = {}
        while idx < len(lines):
            ind, content = lines[idx]
            if ind < map_indent:
                break
            if ind > map_indent:
                raise ValueError(f"unexpected over-indented line in mapping: {content!r}")
            kv = _split_yaml_mapping_line(content)
            if kv is None:
                raise ValueError(f"YAML syntax error: expected 'key:' mapping entry, got {content!r}")
            key, val = kv
            _reject_unsafe_yaml_scalar(key)
            if key in mapping:
                raise ValueError(f"duplicate YAML key: {key!r}")
            idx += 1
            if val is None:
                if idx >= len(lines) or lines[idx][0] <= map_indent:
                    raise ValueError(f"mapping key {key!r} missing nested block")
                child, idx = parse_block(idx, lines[idx][0])
                mapping[key] = child
            else:
                _reject_unsafe_yaml_scalar(val)
                if idx < len(lines) and lines[idx][0] > map_indent:
                    raise ValueError(f"unexpected indented block after scalar value for {key!r}")
                mapping[key] = val
        return mapping, idx

    root, end_idx = parse_block(0, 0)
    if end_idx != len(lines):
        raise ValueError("trailing unparsed lines in YAML document")
    return root


def _check_field_type(kind: str, val: Any) -> bool:
    if kind == "str":
        return type(val) is str
    if kind == "str_or_none":
        return val is None or type(val) is str
    if kind == "int":
        return type(val) is int
    if kind == "dict":
        return type(val) is dict
    if kind == "dict_str":
        return type(val) is dict and all(type(k) is str and type(v) is str for k, v in val.items())
    if kind == "list_str":
        return type(val) is list and all(type(x) is str for x in val)
    if kind == "mat_int":
        return (
            type(val) is list
            and all(type(row) is list and all(type(x) is int for x in row) for row in val)
        )
    if kind == "list_blocking":
        if type(val) is not list:
            return False
        for item in val:
            if type(item) is not dict or set(item.keys()) != {"id", "soundex", "metaphone", "keys"}:
                return False
            if not (type(item["id"]) is str and type(item["soundex"]) is str and type(item["metaphone"]) is str):
                return False
            if type(item["keys"]) is not list or any(type(k) is not str for k in item["keys"]):
                return False
        return True
    if kind == "list_cluster":
        if type(val) is not list:
            return False
        for item in val:
            if type(item) is not dict or set(item.keys()) != {"key", "members"}:
                return False
            if type(item["key"]) is not str or type(item["members"]) is not list:
                return False
            if any(type(m) is not str for m in item["members"]):
                return False
        return True
    return False


def verify_output_invariants(out: dict[str, Any]) -> list[str]:
    """Independent structural, semantic, mathematical, and schema conformance checks on any output."""
    if type(out) is not dict:
        return ["FIX: output must be a JSON object."]
    tid = out.get("task_id")
    status = out.get("status")
    if type(tid) is not str or tid not in VALID_FIELD_TYPES:
        return ["FIX: unsupported or missing task_id."]
    if status == "invalid":
        if set(out.keys()) != {"task_id", "status", "error"}:
            return ["FIX: invalid output must contain only task_id, status, error."]
        err = out.get("error")
        if type(err) is not str or err not in WORKFLOW_ERROR_ENUMS[tid]:
            return [f"FIX: error code {err!r} is outside allowed enum for {tid}."]
        return []
    if status == "needs_more_data":
        if set(out.keys()) != {"task_id", "status", "missing"}:
            return ["FIX: needs_more_data output must contain only task_id, status, missing."]
        miss = out.get("missing")
        if type(miss) is not list or not miss or any(type(m) is not str for m in miss):
            return ["FIX: missing must be a non-empty list of strings."]
        if miss != sorted(set(miss)):
            return ["FIX: missing fields must be sorted and unique."]
        return []
    if status != "valid":
        return ["FIX: status must be valid, invalid, or needs_more_data."]

    spec = VALID_FIELD_TYPES[tid]
    expected_keys = {"task_id", "status"} | set(spec.keys())
    if set(out.keys()) != expected_keys:
        return [f"FIX: schema key mismatch for {tid}."]
    for fname, fkind in spec.items():
        if not _check_field_type(fkind, out[fname]):
            return [f"FIX: schema type mismatch on {tid}.{fname}."]

    # Workflow-specific semantic and mathematical invariants
    if tid == "std-duckdb-csv-sniff-override":
        if out["row_count"] < 0 or out["row_count"] > 50:
            return ["FIX: row_count out of bounds."]
        if not out["sql"].startswith("SELECT * FROM read_csv('") or ", header=true)" not in out["sql"]:
            return ["FIX: malformed read_csv SQL."]
        for col, ctype in out["types"].items():
            if _valid_sql_ident(col) is None or ctype not in ("VARCHAR", "DATE", "BIGINT"):
                return ["FIX: invalid column identifier or DuckDB type."]
            if (col == "id" or col.lower().endswith("_id")) and ctype != "VARCHAR":
                return ["FIX: id/*_id columns must be VARCHAR."]

    elif tid == "std-duckdb-iceberg-delta-query":
        if not out["sql"].startswith("SELECT * FROM read_parquet('") or "hive_partitioning=true)" not in out["sql"]:
            return ["FIX: malformed read_parquet SQL."]
        pkey = out["partition_key"]
        if pkey is not None and _valid_sql_ident(pkey) is None:
            return ["FIX: invalid partition_key identifier."]
        for fc in out["filter_columns"]:
            if _valid_sql_ident(fc) is None:
                return ["FIX: invalid filter column identifier."]
        expected_pruned = [c for c in out["filter_columns"] if pkey is not None and c == pkey]
        if out["partition_pruned"] != expected_pruned:
            return ["FIX: partition_pruned disagrees with partition_key and filter_columns."]

    elif tid == "std-entity-blocking-key-gen":
        if out["record_count"] != len(out["results"]) or out["record_count"] < 1:
            return ["FIX: record_count mismatch."]
        for rec in out["results"]:
            if rec["soundex"] != "" and _SOUNDEX_RE.fullmatch(rec["soundex"]) is None:
                return ["FIX: malformed Soundex code."]
            if len(rec["metaphone"]) > 4:
                return ["FIX: Metaphone exceeds 4 characters."]
            if rec["keys"] != sorted(set(rec["keys"])):
                return ["FIX: blocking keys must be sorted and unique."]

    elif tid == "std-entity-survivorship-rules":
        if out["record_count"] < 1 or out["record_count"] > 50:
            return ["FIX: record_count out of bounds."]
        for attr, val in out["golden"].items():
            if _valid_sql_ident(attr) is None:
                return ["FIX: invalid golden attribute identifier."]
            if isinstance(val, list):
                if any(type(x) is not str for x in val) or val != sorted(set(val)):
                    return ["FIX: array_union output must be sorted unique strings."]
            elif val is not None and type(val) is not str:
                return ["FIX: golden scalar must be string or null."]

    elif tid == "std-entity-transitive-closure":
        clusters = out["clusters"]
        mapping = out["mapping"]
        keys = [c["key"] for c in clusters]
        if keys != sorted(set(keys)):
            return ["FIX: cluster keys must be sorted and unique."]
        seen_members: set[str] = set()
        for cl in clusters:
            ms = cl["members"]
            if not ms or ms != sorted(set(ms)) or cl["key"] != ms[0]:
                return ["FIX: cluster members must be non-empty, sorted, unique, and keyed by min member."]
            if seen_members.intersection(ms):
                return ["FIX: clusters overlap."]
            seen_members.update(ms)
            for m in ms:
                if mapping.get(m) != cl["key"]:
                    return ["FIX: mapping disagrees with clusters."]
        if set(mapping.keys()) != seen_members:
            return ["FIX: mapping keys do not match union of cluster members."]

    elif tid == "std-soda-checks-yaml-gen":
        try:
            doc = parse_yaml_strict(out["checks_yaml"])
        except ValueError as exc:
            return [f"FIX: invalid SodaCL YAML ({exc})."]
        if type(doc) is not dict or len(doc) != 1:
            return ["FIX: SodaCL YAML must have a single top-level checks block."]
        root_key = next(iter(doc))
        m_tbl = re.fullmatch(r"checks for ([A-Za-z_][A-Za-z0-9_]{0,63})", root_key)
        if m_tbl is None:
            return ["FIX: invalid SodaCL table header."]
        checks = doc[root_key]
        if type(checks) is not list or len(checks) != 5 or out["check_count"] != 5:
            return ["FIX: SodaCL checks block must contain exactly 5 checks."]
        if not (
            isinstance(checks[0], str) and re.fullmatch(r"row_count between [0-9]+ and [0-9]+", checks[0])
            and isinstance(checks[1], str) and re.fullmatch(r"missing_count\([A-Za-z_][A-Za-z0-9_]{0,63}\) = 0", checks[1])
            and isinstance(checks[2], str) and re.fullmatch(r"duplicate_count\([A-Za-z_][A-Za-z0-9_]{0,63}\) = 0", checks[2])
            and isinstance(checks[3], str) and re.fullmatch(r"freshness\([A-Za-z_][A-Za-z0-9_]{0,63}\) <= [0-9]+h", checks[3])
        ):
            return ["FIX: SodaCL check syntax invalid."]
        schema_blk = checks[4]
        if type(schema_blk) is not dict or set(schema_blk.keys()) != {"schema"}:
            return ["FIX: missing SodaCL schema check."]
        fail_blk = schema_blk["schema"].get("fail") if type(schema_blk["schema"]) is dict else None
        if type(fail_blk) is not dict or set(fail_blk.keys()) != {"when required column missing", "when schema changes"}:
            return ["FIX: invalid SodaCL schema.fail structure."]
        req_cols = fail_blk["when required column missing"]
        if type(req_cols) is not list or not req_cols or any(_valid_sql_ident(c) is None for c in req_cols):
            return ["FIX: invalid SodaCL required column list."]
        if len(set(req_cols)) != len(req_cols):
            return ["FIX: duplicate columns in SodaCL schema check."]
        if fail_blk["when schema changes"] != "any":
            return ["FIX: SodaCL when schema changes must be 'any'."]

    elif tid == "std-spark-sql-skew-join-rewrite":
        sql = out["sql"]
        b = out["buckets"]
        if not (2 <= b <= 64):
            return ["FIX: skew buckets out of range."]
        # Strip single-quoted SQL string literals (respecting \\ and '' escapes) before scanning
        no_lit_chars = []
        in_sq = False
        idx_s = 0
        n_s = len(sql)
        while idx_s < n_s:
            ch = sql[idx_s]
            if in_sq:
                if ch == "\\" and idx_s + 1 < n_s:
                    idx_s += 2
                    continue
                if ch == "'":
                    if idx_s + 1 < n_s and sql[idx_s + 1] == "'":
                        idx_s += 2
                        continue
                    in_sq = False
                    no_lit_chars.append("'")
                idx_s += 1
            else:
                if ch == "'":
                    in_sq = True
                no_lit_chars.append(ch)
                idx_s += 1
        sql_no_lit = "".join(no_lit_chars)
        if in_sq:
            return ["FIX: unterminated SQL string literal in skew SQL."]
        if ";" in sql_no_lit or "--" in sql_no_lit:
            return ["FIX: disallowed SQL statement terminator or comment in skew SQL."]
        if "abs(xxhash64" in sql_no_lit.lower():
            return ["FIX: skew SQL must not wrap xxhash64 in abs()."]
        idx_salt = sql.find("salt_buckets AS (")
        idx_rhot = sql.find("right_hot AS (")
        if idx_salt == -1 or idx_rhot == -1 or idx_salt > idx_rhot:
            return ["FIX: salt_buckets CTE must be defined before right_hot."]
        if f"pmod(xxhash64(CAST(" not in sql or f"), {b}) AS __salt" not in sql:
            return ["FIX: left_hot must compute pmod(xxhash64(CAST(... AS STRING)), buckets) AS __salt."]
        if "CROSS JOIN salt_buckets s" not in sql:
            return ["FIX: right_hot must replicate via CROSS JOIN salt_buckets."]
        if "AND l.__salt = r.__salt" not in sql:
            return ["FIX: hot join must include salt key equality ON ... AND l.__salt = r.__salt."]
        if "SELECT * EXCEPT (l.__salt, r.__salt)" not in sql:
            return ["FIX: hot branch must exclude l.__salt and r.__salt from UNION ALL projection."]

    elif tid == "std-spearman-pearson-corr-matrix":
        scale = out["scale"]
        k = len(out["columns"])
        if scale != 1000000 or not (2 <= k <= 6) or not (2 <= out["n_rows"] <= 20):
            return ["FIX: invalid correlation dimensions or scale."]
        for name in ("pearson", "spearman"):
            mat = out[name]
            if len(mat) != k or any(len(row) != k for row in mat):
                return [f"FIX: {name} matrix is not {k}x{k}."]
            for i in range(k):
                if mat[i][i] != scale:
                    return [f"FIX: {name} diagonal must equal {scale}."]
                for j in range(k):
                    v = mat[i][j]
                    if not (-scale <= v <= scale):
                        return [f"FIX: {name}[{i}][{j}] out of [-{scale}, {scale}]."]
                    if mat[j][i] != v:
                        return [f"FIX: {name} matrix is not symmetric."]
            # 3x3 principal minor PSD check (allowing 1e-6 integer truncation slack)
            for i in range(k):
                for j in range(i + 1, k):
                    for m in range(j + 1, k):
                        a = mat[i][j] / scale
                        b = mat[i][m] / scale
                        c = mat[j][m] / scale
                        det3 = 1.0 + 2.0 * a * b * c - a * a - b * b - c * c
                        if det3 < -1e-4:
                            return [f"FIX: {name} 3x3 submatrix violates positive semidefiniteness."]

    elif tid == "std-sql-asof-point-in-time-join":
        for key in ("asof_sql", "fallback_sql"):
            if ";" in out[key] or "--" in out[key]:
                return [f"FIX: disallowed terminator or comment in {key}."]
        if "ASOF LEFT JOIN " not in out["asof_sql"]:
            return ["FIX: asof_sql missing ASOF LEFT JOIN."]
        if "SELECT MAX(q2." not in out["fallback_sql"]:
            return ["FIX: fallback_sql missing correlated MAX subquery."]

    elif tid == "std-sql-batch-chunk-delete-sql":
        if _valid_iso_date(out["cutoff"]) is None:
            return ["FIX: invalid cutoff date."]
        batches = out["batches"]
        if out["batch_count"] != len(batches) or not (1 <= len(batches) <= 200):
            return ["FIX: invalid batch_count."]
        prev_hi: int | None = None
        first_sig: tuple[str, str, str, str] | None = None
        for stmt in batches:
            m = _DEL_STMT_RE.fullmatch(stmt)
            if m is None:
                return ["FIX: malformed or unsafe DELETE batch statement."]
            tbl, id1, lo_s, id2, hi_s, ts_c, cut = m.groups()
            if id1 != id2 or cut != out["cutoff"]:
                return ["FIX: inconsistent DELETE batch columns or cutoff."]
            lo_v, hi_v = int(lo_s), int(hi_s)
            if lo_v > hi_v:
                return ["FIX: inverted DELETE range."]
            sig = (tbl, id1, ts_c, cut)
            if first_sig is None:
                first_sig = sig
            elif sig != first_sig:
                return ["FIX: inconsistent table/columns across DELETE batches."]
            if prev_hi is not None and lo_v != prev_hi + 1:
                return ["FIX: non-contiguous DELETE chunk boundaries."]
            prev_hi = hi_v

    return []


class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    int_in = staticmethod(_bounded_int)
    str_id = staticmethod(_valid_text_id)
    sql_id = staticmethod(_valid_sql_ident)
    parse_date = staticmethod(_valid_iso_date)
    csv_int = staticmethod(_parse_csv_int)
    parse_csv = staticmethod(_decode_rfc4180_csv)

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
    if not set(payload.keys()).issubset(allowed):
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


def _finalize(res: dict[str, Any]) -> dict[str, Any]:
    errs = verify_output_invariants(res)
    if errs:
        raise ValueError(f"internal verifier invariant violation: {errs[0]}")
    return res


def _verify_csv(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    cols = d.get("columns")
    if cols is None:
        return _finalize(u.need(tid, ["columns"]))
    if type(cols) is not list or not (1 <= len(cols) <= 40):
        return _finalize(u.inv(tid, "bad_columns"))
    if any(_valid_sql_ident(c) is None for c in cols) or len(set(cols)) != len(cols):
        return _finalize(u.inv(tid, "bad_columns"))
    if d.get("rows_csv") is None and d.get("rows") is None:
        return _finalize(u.need(tid, ["rows"]))
    if d.get("rows_csv") is not None:
        if type(d["rows_csv"]) is not str:
            return _finalize(u.inv(tid, "bad_rows"))
        rows = _decode_rfc4180_csv(d["rows_csv"], tuple(cols), max_rows=50)
        if rows is None:
            return _finalize(u.inv(tid, "bad_csv"))
    else:
        rows = d["rows"]
    if type(rows) is not list or len(rows) > 50:
        return _finalize(u.inv(tid, "bad_rows"))
    for row in rows:
        if type(row) is not list or len(row) != len(cols) or any(type(cell) is not str for cell in row):
            return _finalize(u.inv(tid, "bad_rows"))
    path = "data.csv" if d.get("path") is None else d.get("path")
    if type(path) is not str or not (1 <= len(path) <= 120) or "'" in path or not _is_printable_text(path):
        return _finalize(u.inv(tid, "bad_path"))

    def infer_type(col_name: str, values: list[str]) -> str:
        if col_name == "id" or col_name.lower().endswith("_id"):
            return "VARCHAR"
        non_empty = [v for v in values if v != ""]
        if not non_empty:
            return "VARCHAR"
        if all(_valid_iso_date(v) is not None for v in non_empty):
            return "DATE"
        if all(_BIGINT_CELL_RE.fullmatch(v) is not None for v in non_empty):
            return "BIGINT"
        return "VARCHAR"

    types = {col: infer_type(col, [r[idx] for r in rows]) for idx, col in enumerate(cols)}
    col_spec = ", ".join(f"'{col}': '{types[col]}'" for col in cols)
    sql = (
        f"SELECT * FROM read_csv('{path}', columns={{{col_spec}}}, "
        "dateformat='%Y-%m-%d', nullstr='', delim=',', quote='\"', header=true)"
    )
    return _finalize({"task_id": tid, "status": "valid", "sql": sql, "types": types, "row_count": len(rows)})


def _verify_parquet(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    miss = [k for k in ("filters", "path") if d.get(k) is None]
    if miss:
        return _finalize(u.need(tid, miss))
    path = d["path"]
    if type(path) is not str or not (1 <= len(path) <= 200) or "'" in path or not _is_printable_text(path):
        return _finalize(u.inv(tid, "bad_path"))
    filters = d["filters"]
    if type(filters) is not list or len(filters) > 30:
        return _finalize(u.inv(tid, "bad_filter"))
    valid_ops = frozenset({"=", "!=", "<", "<=", ">", ">="})
    fcols: list[str] = []
    predicates: list[str] = []
    for item in filters:
        if type(item) is not list or len(item) != 3:
            return _finalize(u.inv(tid, "bad_filter"))
        col, op, val = item
        if _valid_sql_ident(col) is None or type(op) is not str or op not in valid_ops:
            return _finalize(u.inv(tid, "bad_filter"))
        if _is_exact_int(val):
            if not (-1000000000 <= val <= 1000000000):
                return _finalize(u.inv(tid, "bad_filter"))
            lit = str(val)
        elif type(val) is str:
            if len(val) > 80 or not _is_printable_text(val):
                return _finalize(u.inv(tid, "bad_filter"))
            lit = "'" + val.replace("'", "''") + "'"
        else:
            return _finalize(u.inv(tid, "bad_filter"))
        fcols.append(col)
        predicates.append(f"{col} {op} {lit}")
    pcol = d.get("partition_col")
    if pcol is not None and _valid_sql_ident(pcol) is None:
        return _finalize(u.inv(tid, "bad_partition"))
    glob_target = path if "*" in path else path.rstrip("/") + "/**/*.parquet"
    sql = f"SELECT * FROM read_parquet('{glob_target}', hive_partitioning=true)"
    if predicates:
        sql += " WHERE " + " AND ".join(predicates)
    pruned = [c for c in fcols if pcol is not None and c == pcol]
    return _finalize({
        "task_id": tid, "status": "valid", "sql": sql,
        "partition_key": pcol, "filter_columns": fcols, "partition_pruned": pruned,
    })


_SOUNDEX_TABLE: dict[str, str] = {
    "B": "1", "F": "1", "P": "1", "V": "1",
    "C": "2", "G": "2", "J": "2", "K": "2", "Q": "2", "S": "2", "X": "2", "Z": "2",
    "D": "3", "T": "3", "L": "4", "M": "5", "N": "5", "R": "6",
}
_STREET_SUFFIXES = frozenset({
    "ave", "avenue", "blvd", "boulevard", "court", "ct", "dr", "drive",
    "lane", "ln", "pl", "place", "rd", "road", "st", "street", "way",
})


def _soundex_code(raw: str) -> str:
    letters = [ch for ch in raw.upper() if "A" <= ch <= "Z"]
    if not letters:
        return ""
    digits: list[str] = []
    prev = _SOUNDEX_TABLE.get(letters[0], "")
    for ch in letters[1:]:
        if ch in "AEIOU":
            prev = ""
            continue
        if ch in "HWY":
            continue
        code = _SOUNDEX_TABLE[ch]
        if code != prev and len(digits) < 3:
            digits.append(code)
        prev = code
    return (letters[0] + "".join(digits) + "000")[:4]


def _metaphone_code(raw: str) -> str:
    txt = "".join(ch for ch in raw.upper() if "A" <= ch <= "Z")
    if not txt:
        return ""
    for src, dst in (
        ("PH", "F"), ("TH", "0"), ("GH", ""), ("CK", "K"), ("DG", "J"),
        ("GN", "N"), ("KN", "N"), ("PN", "N"), ("WR", "R"), ("QU", "K"),
    ):
        txt = txt.replace(src, dst)
    if not txt:
        return ""
    trans = {"X": "KS", "Q": "K", "V": "F", "Z": "S", "C": "K"}
    mapped = "".join(trans.get(ch, ch) for ch in txt)
    if not mapped:
        return ""
    lead = mapped[0] if mapped[0] in "AEIOU" else ""
    dedup: list[str] = []
    for ch in mapped:
        if ch in "AEIOU":
            continue
        if not dedup or dedup[-1] != ch:
            dedup.append(ch)
    return (lead + "".join(dedup))[:4]


def _verify_blocking(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    recs = d.get("records")
    if recs is None:
        return _finalize(u.need(tid, ["records"]))
    if type(recs) is not list or not (1 <= len(recs) <= 50):
        return _finalize(u.inv(tid, "bad_records"))
    results: list[dict[str, Any]] = []
    for rec in recs:
        if type(rec) is not dict:
            return _finalize(u.inv(tid, "bad_records"))
        rid = _valid_text_id(rec.get("id"), 80)
        if rid is None:
            return _finalize(u.inv(tid, "bad_records"))
        fields: dict[str, str] = {}
        for key in ("name", "street", "zip", "email"):
            val = rec.get(key)
            if val is not None and (type(val) is not str or len(val) > 200):
                return _finalize(u.inv(tid, "bad_records"))
            fields[key] = "" if val is None else val
        sx_val = _soundex_code(fields["name"])
        mp_val = _metaphone_code(fields["name"])
        key_set: set[str] = set()
        if fields["name"].strip():
            key_set.add("sx:" + sx_val)
            key_set.add("mp:" + mp_val)
            toks = re.findall(r"[a-z0-9]+", fields["name"].lower())
            if toks:
                key_set.add("px:" + toks[0][:3])
        st_toks = re.findall(r"[a-z0-9]+", fields["street"].lower())
        while st_toks and st_toks[-1] in _STREET_SUFFIXES:
            st_toks.pop()
        zip_digits = "".join(ch for ch in fields["zip"] if "0" <= ch <= "9")
        if st_toks and len(zip_digits) >= 3:
            key_set.add("st:" + "".join(st_toks) + ":" + zip_digits[:3])
        if "@" in fields["email"]:
            local, dom = fields["email"].split("@", 1)
            if local and dom:
                key_set.add("dt:" + dom.lower() + "#" + local.lower())
        results.append({"id": rid, "soundex": sx_val, "metaphone": mp_val, "keys": sorted(key_set)})
    return _finalize({"task_id": tid, "status": "valid", "results": results, "record_count": len(recs)})


def _verify_survivorship(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    miss = [k for k in ("records", "rules") if d.get(k) is None]
    if miss:
        return _finalize(u.need(tid, miss))
    rules = d["rules"]
    policies = frozenset({"source_priority", "most_recent_non_null", "longest", "array_union"})
    if type(rules) is not dict or not (1 <= len(rules) <= 30):
        return _finalize(u.inv(tid, "bad_rules"))
    for attr, policy in rules.items():
        if _valid_sql_ident(attr) is None or type(policy) is not str or policy not in policies:
            return _finalize(u.inv(tid, "bad_rules"))
    recs = d["records"]
    if type(recs) is not list or not (1 <= len(recs) <= 50):
        return _finalize(u.inv(tid, "bad_records"))
    entries: list[tuple[int, int, dict[str, Any]]] = []
    for rec in recs:
        if type(rec) is not dict:
            return _finalize(u.inv(tid, "bad_records"))
        pr = _bounded_int(rec.get("source_priority"), 0, 1000000)
        dt = _valid_iso_date(rec.get("updated"))
        if pr is None or dt is None:
            return _finalize(u.inv(tid, "bad_records"))
        entries.append((pr, dt.toordinal(), rec))
    for attr in sorted(rules):
        policy = rules[attr]
        for _, _, rec in entries:
            val = rec.get(attr)
            if policy == "array_union":
                if val is not None and (type(val) is not list or len(val) > 100 or any(type(x) is not str for x in val)):
                    return _finalize(u.inv(tid, "bad_value"))
            elif val is not None and type(val) is not str:
                return _finalize(u.inv(tid, "bad_value"))
    golden: dict[str, Any] = {}
    for attr in sorted(rules):
        policy = rules[attr]
        if policy == "array_union":
            union_vals = {x for _, _, rec in entries for x in (rec.get(attr) or [])}
            golden[attr] = sorted(union_vals)
        else:
            ranked: list[tuple[tuple[int, ...], str]] = []
            for idx, (pr, ord_d, rec) in enumerate(entries):
                val = rec.get(attr)
                if val is None:
                    continue
                if policy == "source_priority":
                    score: tuple[int, ...] = (pr, idx)
                elif policy == "most_recent_non_null":
                    score = (-ord_d, pr, idx)
                else:
                    score = (-len(val), pr, idx)
                ranked.append((score, val))
            golden[attr] = min(ranked, key=lambda pair: pair[0])[1] if ranked else None
    return _finalize({"task_id": tid, "status": "valid", "golden": golden, "record_count": len(recs)})


def _verify_closure(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    miss = [k for k in ("pairs", "records") if d.get(k) is None]
    if miss:
        return _finalize(u.need(tid, miss))
    raw_ids = d["records"]
    if type(raw_ids) is not list or not (1 <= len(raw_ids) <= 200):
        return _finalize(u.inv(tid, "bad_records"))
    ids: list[str] = []
    for item in raw_ids:
        clean = _valid_text_id(item, 80)
        if clean is None:
            return _finalize(u.inv(tid, "bad_records"))
        ids.append(clean)
    known = set(ids)
    if len(known) != len(ids):
        return _finalize(u.inv(tid, "bad_records"))
    raw_pairs = d["pairs"]
    if type(raw_pairs) is not list or len(raw_pairs) > 1000:
        return _finalize(u.inv(tid, "bad_pairs"))
    graph: dict[str, list[str]] = {node: [] for node in ids}
    for edge in raw_pairs:
        if type(edge) is not list or len(edge) != 2:
            return _finalize(u.inv(tid, "bad_pairs"))
        a, b = edge
        if _valid_text_id(a, 80) is None or _valid_text_id(b, 80) is None or a not in known or b not in known:
            return _finalize(u.inv(tid, "bad_pairs"))
        graph[a].append(b)
        graph[b].append(a)
    visited: set[str] = set()
    clusters: list[dict[str, Any]] = []
    mapping: dict[str, str] = {}
    for seed in ids:
        if seed in visited:
            continue
        q: deque[str] = deque([seed])
        visited.add(seed)
        comp: list[str] = []
        while q:
            node = q.popleft()
            comp.append(node)
            for nb in graph[node]:
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        comp.sort()
        rep = comp[0]
        clusters.append({"key": rep, "members": comp})
        for member in comp:
            mapping[member] = rep
    clusters.sort(key=lambda c: c["key"])
    return _finalize({"task_id": tid, "status": "valid", "clusters": clusters, "mapping": mapping})


def _verify_soda(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    req = ("table", "min_rows", "max_rows", "key_col", "ts_col", "max_age_hours", "columns")
    miss = [k for k in req if d.get(k) is None]
    if miss:
        return _finalize(u.need(tid, miss))
    tbl = _valid_sql_ident(d["table"])
    kcol = _valid_sql_ident(d["key_col"])
    tcol = _valid_sql_ident(d["ts_col"])
    if tbl is None or kcol is None or tcol is None:
        return _finalize(u.inv(tid, "bad_id"))
    lo = _bounded_int(d["min_rows"], 0, 10 ** 12)
    hi = _bounded_int(d["max_rows"], 0, 10 ** 12)
    age = _bounded_int(d["max_age_hours"], 1, 87600)
    if lo is None or hi is None or age is None or lo > hi:
        return _finalize(u.inv(tid, "bad_num"))
    cols = d["columns"]
    if type(cols) is not list or not (1 <= len(cols) <= 32):
        return _finalize(u.inv(tid, "bad_cols"))
    clean_cols: list[str] = []
    for c in cols:
        cid = _valid_sql_ident(c)
        if cid is None:
            return _finalize(u.inv(tid, "bad_cols"))
        clean_cols.append(cid)
    if len(set(clean_cols)) != len(clean_cols):
        return _finalize(u.inv(tid, "bad_cols"))
    col_lines = "\n".join(f"          - {c}" for c in clean_cols)
    checks_yaml = (
        f"checks for {tbl}:\n"
        f"  - row_count between {lo} and {hi}\n"
        f"  - missing_count({kcol}) = 0\n"
        f"  - duplicate_count({kcol}) = 0\n"
        f"  - freshness({tcol}) <= {age}h\n"
        "  - schema:\n"
        "      fail:\n"
        "        when required column missing:\n"
        f"{col_lines}\n"
        "        when schema changes: any"
    )
    # Round-trip structural verification through pure-Python YAML parser
    parsed = parse_yaml_strict(checks_yaml)
    schema_cols = parsed[f"checks for {tbl}"][4]["schema"]["fail"]["when required column missing"]
    if schema_cols != clean_cols:
        raise ValueError("SodaCL YAML round-trip column mismatch")
    return _finalize({"task_id": tid, "status": "valid", "checks_yaml": checks_yaml, "check_count": 5})


def _escape_spark_str_literal(val: str) -> str:
    return "'" + val.replace("\\", "\\\\").replace("'", "''") + "'"


def _verify_skew(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    req = ("left_table", "right_table", "join_key", "salt_col", "buckets", "hot_keys")
    miss = [k for k in req if d.get(k) is None]
    if miss:
        return _finalize(u.need(tid, miss))
    lt = _valid_sql_ident(d["left_table"])
    rt = _valid_sql_ident(d["right_table"])
    jk = _valid_sql_ident(d["join_key"])
    sc = _valid_sql_ident(d["salt_col"])
    if lt is None or rt is None or jk is None or sc is None:
        return _finalize(u.inv(tid, "bad_id"))
    buckets = _bounded_int(d["buckets"], 2, 64)
    if buckets is None:
        return _finalize(u.inv(tid, "bad_num"))
    raw_keys = d["hot_keys"]
    if type(raw_keys) is not list or not (1 <= len(raw_keys) <= 16):
        return _finalize(u.inv(tid, "bad_keys"))
    keys: list[str] = []
    for item in raw_keys:
        k = _valid_text_id(item, 64)
        if k is None:
            return _finalize(u.inv(tid, "bad_keys"))
        keys.append(k)
    if len(set(keys)) != len(keys):
        return _finalize(u.inv(tid, "bad_keys"))
    in_list = ", ".join(_escape_spark_str_literal(k) for k in keys)
    sql = "\n".join([
        "WITH",
        "  salt_buckets AS (",
        f"    SELECT explode(sequence(0, {buckets} - 1)) AS __salt",
        "  ),",
        "  left_cold AS (",
        f"    SELECT * FROM {lt} WHERE {jk} IS NOT NULL AND {jk} NOT IN ({in_list})",
        "  ),",
        "  right_cold AS (",
        f"    SELECT * FROM {rt} WHERE {jk} IS NOT NULL AND {jk} NOT IN ({in_list})",
        "  ),",
        "  left_hot AS (",
        f"    SELECT *, pmod(xxhash64(CAST({sc} AS STRING)), {buckets}) AS __salt",
        f"    FROM {lt}",
        f"    WHERE {jk} IS NOT NULL AND {jk} IN ({in_list})",
        "  ),",
        "  right_hot AS (",
        "    SELECT r.*, s.__salt",
        f"    FROM {rt} r",
        "    CROSS JOIN salt_buckets s",
        f"    WHERE r.{jk} IS NOT NULL AND r.{jk} IN ({in_list})",
        "  )",
        "SELECT l.*, r.*",
        "FROM left_cold l",
        f"JOIN right_cold r ON l.{jk} = r.{jk}",
        "UNION ALL",
        "SELECT * EXCEPT (l.__salt, r.__salt)",
        "FROM left_hot l",
        f"JOIN right_hot r ON l.{jk} = r.{jk} AND l.__salt = r.__salt",
    ])
    return _finalize({"task_id": tid, "status": "valid", "buckets": buckets, "sql": sql})


def _centered_corr_matrix(cols_data: list[list[int]], scale: int = 1000000) -> list[list[int]] | None:
    """Clean-room correlation via exact integer centered residuals dx_r = n*x_r - sum(x)."""
    k = len(cols_data)
    n = len(cols_data[0])
    residuals: list[list[int]] = []
    variances: list[int] = []
    for col in cols_data:
        total = sum(col)
        dev = [n * x - total for x in col]
        var = sum(dx * dx for dx in dev)
        if var == 0:
            return None
        residuals.append(dev)
        variances.append(var)
    mat = [[0] * k for _ in range(k)]
    for i in range(k):
        mat[i][i] = scale
        for j in range(i + 1, k):
            cov = sum(a * b for a, b in zip(residuals[i], residuals[j]))
            num = cov * scale
            den = variances[i] * variances[j]
            mag = min(scale, math.isqrt((num * num) // den))
            val = -mag if num < 0 else mag
            mat[i][j] = val
            mat[j][i] = val
    return mat


def _double_average_ranks(col: list[int]) -> list[int]:
    """Compute 2 * average_rank (1-indexed) independently using value frequency buckets."""
    buckets: dict[int, list[int]] = {}
    for idx, val in enumerate(col):
        buckets.setdefault(val, []).append(idx)
    out = [0] * len(col)
    rank_cursor = 1
    for val in sorted(buckets):
        indices = buckets[val]
        count = len(indices)
        # Sum of 1-based ranks [rank_cursor .. rank_cursor + count - 1] is count*(2*rank_cursor + count - 1)/2
        twice_avg = 2 * rank_cursor + count - 1
        for idx in indices:
            out[idx] = twice_avg
        rank_cursor += count
    return out


def _verify_corr(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    if d.get("data_csv") is not None:
        miss = [k for k in ("columns",) if d.get(k) is None]
    else:
        miss = [k for k in ("columns", "data_json") if d.get(k) is None]
    if miss:
        return _finalize(u.need(tid, miss))
    cols = d["columns"]
    if type(cols) is not list or not (2 <= len(cols) <= 6):
        return _finalize(u.inv(tid, "bad_cols"))
    cnames: list[str] = []
    for c in cols:
        cn = _valid_text_id(c, 40)
        if cn is None:
            return _finalize(u.inv(tid, "bad_cols"))
        cnames.append(cn)
    if len(set(cnames)) != len(cnames):
        return _finalize(u.inv(tid, "bad_cols"))
    k = len(cnames)
    rows_int: list[list[int]] = []
    if d.get("data_csv") is not None:
        parsed = _decode_rfc4180_csv(d["data_csv"], tuple(cnames), max_rows=20)
        if parsed is None:
            return _finalize(u.inv(tid, "bad_csv"))
        for row in parsed:
            nums: list[int] = []
            for cell in row:
                v = _parse_csv_int(cell, -1000000, 1000000)
                if v is None:
                    return _finalize(u.inv(tid, "bad_val"))
                nums.append(v)
            rows_int.append(nums)
        if len(rows_int) < 2:
            return _finalize(u.inv(tid, "bad_rows"))
    else:
        raw = d["data_json"]
        if type(raw) is not list or not (2 <= len(raw) <= 20):
            return _finalize(u.inv(tid, "bad_rows"))
        for row in raw:
            if type(row) is not list or len(row) != k:
                return _finalize(u.inv(tid, "bad_rows"))
            nums = []
            for x in row:
                v = _bounded_int(x, -1000000, 1000000)
                if v is None:
                    return _finalize(u.inv(tid, "bad_val"))
                nums.append(v)
            rows_int.append(nums)
    cols_raw = [[rows_int[r][c] for r in range(len(rows_int))] for c in range(k)]
    cols_ranked = [_double_average_ranks(col) for col in cols_raw]
    pearson = _centered_corr_matrix(cols_raw, 1000000)
    spearman = _centered_corr_matrix(cols_ranked, 1000000)
    if pearson is None or spearman is None:
        return _finalize(u.inv(tid, "zero_var"))
    return _finalize({
        "task_id": tid, "status": "valid", "columns": cnames,
        "n_rows": len(rows_int), "scale": 1000000, "pearson": pearson, "spearman": spearman,
    })


def _verify_asof(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    req = ("trades_table", "quotes_table", "symbol_col", "trade_ts_col", "quote_ts_col")
    miss = [k for k in req if d.get(k) is None]
    if miss:
        return _finalize(u.need(tid, miss))
    trades = _valid_sql_ident(d["trades_table"])
    quotes = _valid_sql_ident(d["quotes_table"])
    sym = _valid_sql_ident(d["symbol_col"])
    tts = _valid_sql_ident(d["trade_ts_col"])
    qts = _valid_sql_ident(d["quote_ts_col"])
    if any(x is None for x in (trades, quotes, sym, tts, qts)):
        return _finalize(u.inv(tid, "bad_id"))
    asof_sql = "\n".join([
        "SELECT t.*, q.*",
        f"FROM {trades} t",
        f"ASOF LEFT JOIN {quotes} q",
        f"  ON t.{sym} = q.{sym}",
        f" AND t.{tts} > q.{qts}",
    ])
    fallback_sql = "\n".join([
        "SELECT t.*, q.*",
        f"FROM {trades} t",
        f"LEFT JOIN {quotes} q",
        f"  ON q.{sym} = t.{sym}",
        f" AND q.{qts} = (",
        f"   SELECT MAX(q2.{qts}) FROM {quotes} q2",
        f"   WHERE q2.{sym} = t.{sym} AND q2.{qts} < t.{tts}",
        " )",
    ])
    return _finalize({"task_id": tid, "status": "valid", "asof_sql": asof_sql, "fallback_sql": fallback_sql})


def _verify_del(tid: str, d: dict[str, Any], u: Any) -> dict[str, Any]:
    req = ("table", "id_col", "ts_col", "cutoff", "min_id", "max_id", "chunk_size")
    miss = [k for k in req if d.get(k) is None]
    if miss:
        return _finalize(u.need(tid, miss))
    tbl = _valid_sql_ident(d["table"])
    icol = _valid_sql_ident(d["id_col"])
    tcol = _valid_sql_ident(d["ts_col"])
    if tbl is None or icol is None or tcol is None:
        return _finalize(u.inv(tid, "bad_id"))
    day = _valid_iso_date(d["cutoff"])
    if day is None:
        return _finalize(u.inv(tid, "bad_date"))
    lo = _bounded_int(d["min_id"], 0, 10 ** 12)
    hi = _bounded_int(d["max_id"], 0, 10 ** 12)
    step = _bounded_int(d["chunk_size"], 1, 100000)
    if lo is None or hi is None or step is None or lo > hi:
        return _finalize(u.inv(tid, "bad_num"))
    if (hi - lo) // step + 1 > 200:
        return _finalize(u.inv(tid, "bad_range"))
    ds = day.isoformat()
    batches = [
        f"DELETE FROM {tbl} WHERE {icol} >= {start} AND {icol} <= {min(start + step - 1, hi)} AND {tcol} < '{ds}';"
        for start in range(lo, hi + 1, step)
    ]
    return _finalize({"task_id": tid, "status": "valid", "cutoff": ds, "batch_count": len(batches), "batches": batches})


VERIFIERS = {
    "std-duckdb-csv-sniff-override": _verify_csv,
    "std-duckdb-iceberg-delta-query": _verify_parquet,
    "std-entity-blocking-key-gen": _verify_blocking,
    "std-entity-survivorship-rules": _verify_survivorship,
    "std-entity-transitive-closure": _verify_closure,
    "std-soda-checks-yaml-gen": _verify_soda,
    "std-spark-sql-skew-join-rewrite": _verify_skew,
    "std-spearman-pearson-corr-matrix": _verify_corr,
    "std-sql-asof-point-in-time-join": _verify_asof,
    "std-sql-batch-chunk-delete-sql": _verify_del,
}



TITLE_TO_TASK: dict[str, str] = {
  "Dirty CSV sample to explicit DuckDB read_csv schema & dateformat SQL": "std-duckdb-csv-sniff-override",
  "Partitioned Parquet/Delta layout + filter to predicate-pushdown SQL": "std-duckdb-iceberg-delta-query",
  "Entity records normalized to Soundex/Metaphone/prefix blocking keys": "std-entity-blocking-key-gen",
  "Entity duplicate clusters merged via field-level survivorship policy": "std-entity-survivorship-rules",
  "Pairwise match edges resolved via Union-Find to entity clusters": "std-entity-transitive-closure",
  "Table SLA & metric thresholds compiled into SodaCL checks.yml": "std-soda-checks-yaml-gen",
  "Skewed null/hotspot join SQL rewritten with explicit salting branches": "std-spark-sql-skew-join-rewrite",
  "Multi-column numeric CSV to exact Pearson r & Spearman rho matrices": "std-spearman-pearson-corr-matrix",
  "Trades & quotes tables to latest-prior ASOF join SQL verified on DuckDB": "std-sql-asof-point-in-time-join",
  "Unbounded purge DELETE rewritten to bounded PK-range chunk batches": "std-sql-batch-chunk-delete-sql"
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
    inv_errs = verify_output_invariants(out)
    if inv_errs:
        return inv_errs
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
