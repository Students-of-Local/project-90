from __future__ import annotations

import argparse
import json
import math
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

TASKS = {
    "std-bigquery-clustering-ddl": "bq_ddl",
    "std-clickhouse-replacing-mergetree": "ch_ddl",
    "std-csr-subject-san-lint": "x509_lint",
}

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_DOTTED = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}(\.[A-Za-z_][A-Za-z0-9_]{0,127})*$")
_BQ_TYPES = frozenset({"INT64", "FLOAT64", "NUMERIC", "BOOL", "STRING", "BYTES", "DATE", "DATETIME", "TIMESTAMP"})
_BQ_CLUSTER_TYPES = frozenset({"INT64", "NUMERIC", "BOOL", "STRING", "DATE", "DATETIME", "TIMESTAMP"})
_BQ_GRANS = frozenset({"HOUR", "DAY", "MONTH", "YEAR"})
_BQ_RESERVED_PREFIXES = ("_TABLE_", "_FILE_", "_PARTITION", "_ROW_TIMESTAMP")
_SQL_KEYWORDS = frozenset({
    "ALL", "ALTER", "AND", "ANY", "ARRAY", "AS", "ASC", "ASSERT_ROWS_MODIFIED", "AT",
    "BEGIN", "BETWEEN", "BY", "CASE", "CAST", "CHECK", "CLUSTER", "COLLATE", "COMMIT",
    "CONSTRAINT", "CONTAINS", "CREATE", "CROSS", "CUBE", "CURRENT", "DEFAULT", "DEFINE",
    "DELETE", "DESC", "DISTINCT", "DROP", "ELSE", "END", "ENUM", "ESCAPE", "EXCEPT",
    "EXCLUDE", "EXISTS", "EXTRACT", "FALSE", "FETCH", "FOLLOWING", "FOR", "FOREIGN",
    "FROM", "FULL", "GROUP", "GROUPING", "GROUPS", "HASH", "HAVING", "IF", "IGNORE",
    "IN", "INDEX", "INNER", "INSERT", "INTERSECT", "INTERVAL", "INTO", "IS", "JOIN",
    "KEY", "LATERAL", "LEFT", "LIKE", "LIMIT", "LOOKUP", "MERGE", "NATURAL", "NEW",
    "NO", "NOT", "NULL", "NULLS", "OF", "ON", "OR", "ORDER", "OUTER", "OVER",
    "PARTITION", "PRECEDING", "PRIMARY", "PROTO", "QUALIFY", "RANGE", "RECURSIVE",
    "REFERENCES", "RESPECT", "RIGHT", "ROLLBACK", "ROLLUP", "ROWS", "SELECT", "SET",
    "SOME", "STRUCT", "TABLE", "TABLESAMPLE", "THEN", "TO", "TREAT", "TRUE",
    "UNBOUNDED", "UNION", "UNIQUE", "UNNEST", "UPDATE", "USING", "VALUES", "WHEN",
    "WHERE", "WINDOW", "WITH", "WITHIN",
})
_CH_BASE_TYPES = frozenset({
    "UInt8", "UInt16", "UInt32", "UInt64", "Int32", "Int64",
    "Float32", "Float64", "String", "UUID", "Date", "DateTime",
    "DateTime64(3)", "DateTime64(6)", "Bool",
})
_CH_VER_TYPES = frozenset({
    "UInt8", "UInt16", "UInt32", "UInt64",
    "Date", "DateTime", "DateTime64(3)", "DateTime64(6)",
})
_KEY_USAGES = frozenset({
    "digitalSignature", "contentCommitment", "keyEncipherment", "dataEncipherment",
    "keyAgreement", "keyCertSign", "cRLSign", "encipherOnly", "decipherOnly",
})
_SUBJ_KEYS = frozenset({"CN", "O", "OU", "C", "ST", "L"})
_DNS_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_HEX_GROUP_RE = re.compile(r"^[0-9A-Fa-f]{1,4}$")
_COUNTRY_RE = re.compile(r"^[A-Z]{2}$")


def _deny(tok: str) -> Any:
    raise ValueError(f"Non-finite JSON constant: {tok}")


def _nodup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"Duplicate JSON key: {k}")
        out[k] = v
    return out


def _fin(obj: Any) -> None:
    if isinstance(obj, float) and not math.isfinite(obj):
        raise ValueError("Non-finite float")
    if isinstance(obj, dict):
        for v in obj.values():
            _fin(v)
    elif isinstance(obj, list):
        for v in obj:
            _fin(v)


def strict_json_loads(raw: str) -> Any:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Empty JSON input")
    obj = json.loads(raw, parse_constant=_deny, object_pairs_hook=_nodup)
    _fin(obj)
    return obj


def _dec(x: Any) -> Decimal | None:
    if type(x) is int:
        return None if x.bit_length() > 350 else Decimal(x)
    if type(x) is float and math.isfinite(x):
        try:
            return Decimal(str(x))
        except InvalidOperation:
            return None
    return None


def _is_clean_ascii(s: Any, *, allow_empty: bool = False) -> bool:
    if not isinstance(s, str):
        return False
    if not allow_empty and not s.strip():
        return False
    if not s.isascii():
        return False
    return all(0x20 <= ord(ch) <= 0x7E for ch in s)


def _parse_ipv4_octets(text: str) -> list[int] | None:
    parts = text.split(".")
    if len(parts) != 4:
        return None
    octets: list[int] = []
    for p in parts:
        if not p or len(p) > 3 or not p.isascii() or not all("0" <= c <= "9" for c in p):
            return None
        if len(p) > 1 and p[0] == "0":
            return None
        val = int(p)
        if val > 255:
            return None
        octets.append(val)
    return octets


def _canonical_ip(text: str) -> str | None:
    if not isinstance(text, str) or not text or not text.isascii() or "%" in text or any(c.isspace() for c in text):
        return None
    if ":" not in text:
        octs = _parse_ipv4_octets(text)
        if octs is None:
            return None
        return ".".join(str(o) for o in octs)

    if text.count("::") > 1:
        return None
    if "::" in text:
        left_s, right_s = text.split("::", 1)
        left_toks = left_s.split(":") if left_s else []
        right_toks = right_s.split(":") if right_s else []
        has_compress = True
    else:
        left_toks = text.split(":")
        right_toks = []
        has_compress = False

    def _expand_side(toks: list[str], allow_v4_tail: bool) -> list[int] | None:
        out: list[int] = []
        for idx, tok in enumerate(toks):
            if "." in tok:
                if not allow_v4_tail or idx != len(toks) - 1:
                    return None
                octs = _parse_ipv4_octets(tok)
                if octs is None:
                    return None
                out.append((octs[0] << 8) | octs[1])
                out.append((octs[2] << 8) | octs[3])
            else:
                if not _HEX_GROUP_RE.fullmatch(tok):
                    return None
                out.append(int(tok, 16))
        return out

    if has_compress:
        # RFC 4291: IPv4 dotted-quad may ONLY appear as the trailing 32 bits, never before ::
        left_v = _expand_side(left_toks, allow_v4_tail=False)
        right_v = _expand_side(right_toks, allow_v4_tail=True)
        if left_v is None or right_v is None:
            return None
        missing = 8 - (len(left_v) + len(right_v))
        if missing < 1:
            return None
        groups = left_v + ([0] * missing) + right_v
    else:
        groups = _expand_side(left_toks, allow_v4_tail=True)
        if groups is None or len(groups) != 8:
            return None

    if groups[:5] == [0, 0, 0, 0, 0] and groups[5] == 0xFFFF:
        a, b = groups[6] >> 8, groups[6] & 0xFF
        c, d = groups[7] >> 8, groups[7] & 0xFF
        return f"::ffff:{a}.{b}.{c}.{d}"

    best_start, best_len = -1, 0
    cur_start, cur_len = -1, 0
    for i, g in enumerate(groups):
        if g == 0:
            if cur_start == -1:
                cur_start, cur_len = i, 1
            else:
                cur_len += 1
            if cur_len > best_len:
                best_start, best_len = cur_start, cur_len
        else:
            cur_start, cur_len = -1, 0

    hex_groups = [f"{g:x}" for g in groups]
    if best_len < 2:
        return ":".join(hex_groups)
    prefix = ":".join(hex_groups[:best_start])
    suffix = ":".join(hex_groups[best_start + best_len:])
    return f"{prefix}::{suffix}"


def _task_bq_ddl(spec: Any) -> dict[str, Any]:
    tid = "std-bigquery-clustering-ddl"
    base = {"task_id": tid, "status": "invalid", "partition_expr": None, "cluster_by": [], "ddl": None, "errors": []}
    if not isinstance(spec, dict) or set(spec) != {"table", "columns", "partition", "filters"}:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    tbl, cols, part, flts = spec["table"], spec["columns"], spec["partition"], spec["filters"]
    if not isinstance(tbl, str) or not tbl.strip() or not isinstance(cols, list) or not cols or not isinstance(part, dict) or not part or not isinstance(flts, list):
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return base

    errors: set[str] = set()
    if not _DOTTED.fullmatch(tbl) or len(tbl.split(".")) not in (2, 3):
        errors.add("INVALID_TABLE_NAME")

    col_map: dict[str, str] = {}
    col_lower: set[str] = set()
    col_defs: list[str] = []
    for c in cols:
        if not isinstance(c, dict) or not set(c).issubset({"name", "type", "not_null"}) or not {"name", "type"}.issubset(c):
            errors.add("INVALID_COLUMN")
            continue
        cn, ct = c["name"], c["type"]
        nn = c.get("not_null", False)
        if not isinstance(cn, str) or not _IDENT.fullmatch(cn) or not isinstance(ct, str) or ct not in _BQ_TYPES or type(nn) is not bool:
            errors.add("INVALID_COLUMN")
            continue
        up = cn.upper()
        if up in _SQL_KEYWORDS or any(up.startswith(pref) for pref in _BQ_RESERVED_PREFIXES):
            errors.add("INVALID_COLUMN")
            continue
        low = cn.lower()
        if low in col_lower:
            errors.add("DUPLICATE_COLUMN")
            continue
        col_lower.add(low)
        col_map[cn] = ct
        col_defs.append(f"  {cn} {ct}" + (" NOT NULL" if nn else ""))

    part_expr: str | None = None
    pcol = part.get("column")
    pgran = part.get("granularity")
    if set(part) != {"column", "granularity"} or not isinstance(pcol, str) or pcol not in col_map or not isinstance(pgran, str) or pgran not in _BQ_GRANS:
        errors.add("INVALID_PARTITION")
    else:
        pt = col_map[pcol]
        if pt == "DATE":
            if pgran == "HOUR":
                errors.add("INCOMPATIBLE_PARTITION_GRANULARITY")
            elif pgran == "DAY":
                part_expr = pcol
            else:
                part_expr = f"DATE_TRUNC({pcol}, {pgran})"
        elif pt in ("TIMESTAMP", "DATETIME"):
            fn = "TIMESTAMP_TRUNC" if pt == "TIMESTAMP" else "DATETIME_TRUNC"
            part_expr = f"{fn}({pcol}, {pgran})"
        else:
            errors.add("INCOMPATIBLE_PARTITION_TYPE")

    ranked: list[tuple[int, Decimal, str]] = []
    seen_f: set[str] = set()
    for f in flts:
        if not isinstance(f, dict) or set(f) != {"column", "op", "selectivity"}:
            errors.add("INVALID_FILTER")
            continue
        fc, fop, fsel = f["column"], f["op"], f["selectivity"]
        sel_d = _dec(fsel)
        if not isinstance(fc, str) or fc not in col_map or not isinstance(fop, str) or fop not in ("eq", "in", "range") or sel_d is None or not (Decimal("0") < sel_d <= Decimal("1")):
            errors.add("INVALID_FILTER")
            continue
        if col_map[fc] not in _BQ_CLUSTER_TYPES:
            errors.add("UNCLUSTERABLE_TYPE")
            continue
        if fc in seen_f:
            errors.add("DUPLICATE_FILTER_COLUMN")
            continue
        seen_f.add(fc)
        op_rank = 0 if fop == "eq" else (1 if fop == "in" else 2)
        ranked.append((op_rank, sel_d, fc))

    ranked.sort(key=lambda x: (x[0], x[1], x[2]))
    cluster_cols = [x[2] for x in ranked[:4]]

    if errors:
        base["errors"] = sorted(errors)
        return base

    ddl_lines = [f"CREATE TABLE `{tbl}` (", ",\n".join(col_defs), ")", f"PARTITION BY {part_expr}"]
    if cluster_cols:
        ddl_lines.append("CLUSTER BY " + ", ".join(cluster_cols))
    ddl = "\n".join(ddl_lines) + ";"
    return {"task_id": tid, "status": "valid", "partition_expr": part_expr, "cluster_by": cluster_cols, "ddl": ddl, "errors": []}


def _task_ch_ddl(spec: Any) -> dict[str, Any]:
    tid = "std-clickhouse-replacing-mergetree"
    base = {"task_id": tid, "status": "invalid", "engine": None, "order_by": [], "ddl": None, "errors": []}
    req = {"table", "columns", "version_column", "partition_by", "order_by"}
    if not isinstance(spec, dict) or set(spec) != req:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    tbl, cols, vcol, pcol, ob = (spec[k] for k in ("table", "columns", "version_column", "partition_by", "order_by"))
    if not isinstance(tbl, str) or not tbl.strip() or not isinstance(cols, list) or not cols or not isinstance(ob, list) or not ob:
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return base

    errors: set[str] = set()
    if not _DOTTED.fullmatch(tbl) or len(tbl.split(".")) not in (1, 2) or any(seg.upper() in _SQL_KEYWORDS for seg in tbl.split(".")):
        errors.add("INVALID_TABLE_NAME")

    col_types: dict[str, str] = {}
    col_lower: set[str] = set()
    col_defs: list[str] = []
    for c in cols:
        if not isinstance(c, dict) or not set(c).issubset({"name", "type", "low_cardinality"}) or not {"name", "type"}.issubset(c):
            errors.add("INVALID_COLUMN")
            continue
        cn, ct = c["name"], c["type"]
        lc = c.get("low_cardinality", False)
        if not isinstance(cn, str) or not _IDENT.fullmatch(cn) or cn.upper() in _SQL_KEYWORDS or not isinstance(ct, str) or ct not in _CH_BASE_TYPES or type(lc) is not bool:
            errors.add("INVALID_COLUMN")
            continue
        if lc and ct != "String":
            errors.add("INVALID_LOW_CARDINALITY")
            continue
        low = cn.lower()
        if low in col_lower:
            errors.add("DUPLICATE_COLUMN")
            continue
        col_lower.add(low)
        col_types[cn] = ct
        eff_t = "LowCardinality(String)" if lc else ct
        col_defs.append(f"  {cn} {eff_t}")

    if not isinstance(vcol, str) or vcol not in col_types:
        errors.add("UNKNOWN_VERSION_COLUMN")
    elif col_types[vcol] not in _CH_VER_TYPES:
        errors.add("INVALID_VERSION_TYPE")

    if not isinstance(pcol, str) or pcol not in col_types:
        errors.add("UNKNOWN_PARTITION_COLUMN")
    elif col_types[pcol] not in ("Date", "DateTime", "DateTime64(3)", "DateTime64(6)"):
        errors.add("INVALID_PARTITION_TYPE")

    seen_ob: set[str] = set()
    for oc in ob:
        if not isinstance(oc, str) or oc not in col_types:
            errors.add("UNKNOWN_ORDER_BY_COLUMN")
        elif oc in seen_ob:
            errors.add("DUPLICATE_ORDER_BY_COLUMN")
        else:
            seen_ob.add(oc)

    if isinstance(vcol, str) and vcol in seen_ob:
        errors.add("VERSION_IN_ORDER_BY")

    if errors:
        base["errors"] = sorted(errors)
        return base

    engine = f"ReplacingMergeTree({vcol})"
    ddl = (
        f"CREATE TABLE {tbl} (\n"
        + ",\n".join(col_defs)
        + f"\n)\nENGINE = {engine}\nPARTITION BY toYYYYMM({pcol})\nORDER BY ({', '.join(ob)});"
    )
    return {"task_id": tid, "status": "valid", "engine": engine, "order_by": list(ob), "ddl": ddl, "errors": []}


def _valid_san_dns(name: str) -> bool:
    if not name or len(name) > 253 or not name.isascii() or name.endswith("."):
        return False
    labels = name.split(".")
    if all("0" <= c <= "9" for c in labels[-1]):
        return False
    if labels[0] == "*":
        if len(labels) < 3:
            return False
        return all(_DNS_LABEL.fullmatch(lb) is not None for lb in labels[1:])
    if any("*" in lb for lb in labels):
        return False
    return all(_DNS_LABEL.fullmatch(lb) is not None for lb in labels)


def _task_x509_lint(spec: Any) -> dict[str, Any]:
    tid = "std-csr-subject-san-lint"
    base = {
        "task_id": tid, "status": "invalid", "common_name": None,
        "san_dns": [], "san_ips": [], "is_ca": None, "key_usage": [], "errors": [],
    }
    allowed = {"subject", "san_dns", "san_ips", "basic_constraints", "key_usage"}
    if not isinstance(spec, dict) or not spec or not set(spec).issubset(allowed) or "subject" not in spec:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    subj = spec["subject"]
    if not isinstance(subj, dict) or not subj:
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_SUBJECT"]
        return base

    errors: set[str] = set()
    if not set(subj).issubset(_SUBJ_KEYS):
        errors.add("INVALID_SUBJECT_ATTR")
    for k, v in subj.items():
        if k in _SUBJ_KEYS and k != "CN":
            if k == "C":
                if not isinstance(v, str) or not _COUNTRY_RE.fullmatch(v):
                    errors.add("INVALID_COUNTRY")
            elif not _is_clean_ascii(v):
                errors.add("INVALID_SUBJECT_ATTR")

    cn = subj.get("CN")
    if not _is_clean_ascii(cn):
        errors.add("MISSING_COMMON_NAME")
        cn_out = None
    else:
        cn_out = cn.strip()

    raw_dns = spec.get("san_dns", [])
    raw_ips = spec.get("san_ips", [])
    if not isinstance(raw_dns, list) or not isinstance(raw_ips, list):
        errors.add("INVALID_SAN")
        raw_dns, raw_ips = [], []

    valid_dns: list[str] = []
    for d in raw_dns:
        if not isinstance(d, str) or not _valid_san_dns(d):
            errors.add("INVALID_SAN_DNS")
        else:
            valid_dns.append(d.lower())

    valid_ips: list[str] = []
    for ip in raw_ips:
        canon = _canonical_ip(ip) if isinstance(ip, str) else None
        if canon is None:
            errors.add("INVALID_SAN_IP")
        else:
            valid_ips.append(canon)

    bc = spec.get("basic_constraints")
    is_ca: bool | None = None
    if not isinstance(bc, dict) or not set(bc).issubset({"ca", "pathlen"}) or "ca" not in bc or type(bc["ca"]) is not bool:
        errors.add("INVALID_BASIC_CONSTRAINTS")
    else:
        is_ca = bc["ca"]
        if "pathlen" in bc and bc["pathlen"] is not None:
            pl = bc["pathlen"]
            if not is_ca:
                errors.add("LEAF_WITH_PATHLEN")
            elif type(pl) is not int or pl < 0 or pl > 10:
                errors.add("INVALID_PATHLEN")

    if is_ca is False and not valid_dns and not valid_ips and "INVALID_SAN_DNS" not in errors and "INVALID_SAN_IP" not in errors:
        errors.add("EMPTY_SAN")

    ku_raw = spec.get("key_usage")
    ku_out: list[str] = []
    if not isinstance(ku_raw, list) or not ku_raw:
        errors.add("MISSING_KEY_USAGE")
    else:
        seen_ku: set[str] = set()
        for k in ku_raw:
            if not isinstance(k, str) or k not in _KEY_USAGES:
                errors.add("INVALID_KEY_USAGE")
            elif k in seen_ku:
                errors.add("DUPLICATE_KEY_USAGE")
            else:
                seen_ku.add(k)
        ku_out = sorted(seen_ku)
        if is_ca is True and "keyCertSign" not in seen_ku:
            errors.add("CA_MISSING_KEY_CERT_SIGN")
        if is_ca is False and "keyCertSign" in seen_ku:
            errors.add("LEAF_WITH_KEY_CERT_SIGN")
        if ("encipherOnly" in seen_ku or "decipherOnly" in seen_ku) and "keyAgreement" not in seen_ku:
            errors.add("INVALID_KEY_USAGE_COMBO")
        if "encipherOnly" in seen_ku and "decipherOnly" in seen_ku:
            errors.add("INVALID_KEY_USAGE_COMBO")

    err_list = sorted(errors)
    if err_list:
        return {
            "task_id": tid,
            "status": "invalid",
            "common_name": cn_out,
            "san_dns": [],
            "san_ips": [],
            "is_ca": is_ca,
            "key_usage": [],
            "errors": err_list,
        }
    return {
        "task_id": tid,
        "status": "valid",
        "common_name": cn_out,
        "san_dns": sorted(set(valid_dns)),
        "san_ips": sorted(set(valid_ips)),
        "is_ca": is_ca,
        "key_usage": ku_out,
        "errors": [],
    }


HANDLERS = {
    "std-bigquery-clustering-ddl": _task_bq_ddl,
    "std-clickhouse-replacing-mergetree": _task_ch_ddl,
    "std-csr-subject-san-lint": _task_x509_lint,
}


def compute(task_id: str, native_input: dict[str, Any]) -> dict[str, Any]:
    if task_id not in TASKS:
        raise ValueError(f"Unknown task_id: {task_id}")
    if not isinstance(native_input, dict):
        raise ValueError("input must be a JSON object")
    expected_key = TASKS[task_id]
    if set(native_input.keys()) != {expected_key}:
        raise ValueError(
            f"Remove every sibling of {expected_key!r} inside input. "
            "Copy only the single original key and its entire original value verbatim."
        )
    return HANDLERS[task_id](native_input[expected_key])


def render(raw_output: str) -> str:
    obj = strict_json_loads(raw_output)
    if not isinstance(obj, dict) or set(obj.keys()) != {"task_id", "input"}:
        raise ValueError("Output must be a JSON object with exact keys task_id and input")
    task_id = obj["task_id"]
    native_input = obj["input"]
    if not isinstance(task_id, str) or task_id not in TASKS:
        raise ValueError(f"Unknown task_id: {task_id!r}")
    if not isinstance(native_input, dict):
        raise ValueError("input must be a JSON object")
    result = compute(task_id, native_input)
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    text = Path(args.input).read_text(encoding="utf-8")
    try:
        print(render(text))
    except ValueError as exc:
        print(f"FIX: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
