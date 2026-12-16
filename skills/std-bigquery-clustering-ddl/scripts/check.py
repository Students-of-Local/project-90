from __future__ import annotations

import argparse
import json
import math
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

KEY_TO_TASK = {
    "bq_ddl": "std-bigquery-clustering-ddl",
    "ch_ddl": "std-clickhouse-replacing-mergetree",
    "x509_lint": "std-csr-subject-san-lint",
}

UNIFORM_RUNTIME_FIX = (
    "FIX: Output does not match the input payload. Return one JSON object with exact keys "
    "task_id and input matching the table, copying the complete original JSON object into input verbatim."
)

_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_DOT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}(?:\.[A-Za-z_][A-Za-z0-9_]{0,127})*$")
_BQ_COL_TYPES = frozenset({"INT64", "FLOAT64", "NUMERIC", "BOOL", "STRING", "BYTES", "DATE", "DATETIME", "TIMESTAMP"})
_BQ_CLUST_OK = frozenset({"INT64", "NUMERIC", "BOOL", "STRING", "DATE", "DATETIME", "TIMESTAMP"})
_BQ_GRAN_OK = frozenset({"HOUR", "DAY", "MONTH", "YEAR"})
_BQ_BAD_PREF = ("_TABLE_", "_FILE_", "_PARTITION", "_ROW_TIMESTAMP")
_KW_BAN = frozenset({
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
_CH_TYPES = frozenset({
    "UInt8", "UInt16", "UInt32", "UInt64", "Int32", "Int64",
    "Float32", "Float64", "String", "UUID", "Date", "DateTime",
    "DateTime64(3)", "DateTime64(6)", "Bool",
})
_CH_VER_OK = frozenset({
    "UInt8", "UInt16", "UInt32", "UInt64",
    "Date", "DateTime", "DateTime64(3)", "DateTime64(6)",
})
_KU_SET = frozenset({
    "digitalSignature", "contentCommitment", "keyEncipherment", "dataEncipherment",
    "keyAgreement", "keyCertSign", "cRLSign", "encipherOnly", "decipherOnly",
})
_SUBJ_ALLOWED = frozenset({"CN", "O", "OU", "C", "ST", "L"})
_LABEL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_CC_RE = re.compile(r"^[A-Z]{2}$")


def _reject_const(tok: str) -> Any:
    raise ValueError(f"Non-finite constant: {tok}")


def _reject_dup_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for k, v in pairs:
        if k in res:
            raise ValueError(f"Duplicate key: {k}")
        res[k] = v
    return res


def _check_finite(v: Any) -> None:
    if isinstance(v, float) and not math.isfinite(v):
        raise ValueError("Non-finite number")
    if isinstance(v, dict):
        for x in v.values():
            _check_finite(x)
    elif isinstance(v, list):
        for x in v:
            _check_finite(x)


def _loads_strict(text: str) -> Any:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Empty JSON")
    obj = json.loads(text, parse_constant=_reject_const, object_pairs_hook=_reject_dup_keys)
    _check_finite(obj)
    return obj


def _typed_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if a.keys() != b.keys():
            return False
        return all(_typed_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_typed_equal(x, y) for x, y in zip(a, b))
    return a == b


def _as_decimal(val: Any) -> Decimal | None:
    if type(val) is int:
        return None if val.bit_length() > 350 else Decimal(val)
    if type(val) is float and math.isfinite(val):
        try:
            return Decimal(str(val))
        except InvalidOperation:
            return None
    return None


def _printable_ascii(val: Any, *, allow_empty: bool = False) -> bool:
    if not isinstance(val, str) or not val.isascii():
        return False
    if not allow_empty and not val.strip():
        return False
    return all(32 <= ord(c) <= 126 for c in val)


def _ipv4_int(s: str) -> int | None:
    segs = s.split(".")
    if len(segs) != 4:
        return None
    acc = 0
    for seg in segs:
        if not (1 <= len(seg) <= 3) or not seg.isascii() or not all("0" <= c <= "9" for c in seg):
            return None
        if len(seg) > 1 and seg[0] == "0":
            return None
        n = int(seg)
        if n > 255:
            return None
        acc = (acc << 8) | n
    return acc


def _canon_ip_independent(s: str) -> str | None:
    if not isinstance(s, str) or not s or not s.isascii() or "%" in s or any(c.isspace() for c in s):
        return None
    if ":" not in s:
        v4 = _ipv4_int(s)
        if v4 is None:
            return None
        return f"{(v4 >> 24) & 255}.{(v4 >> 16) & 255}.{(v4 >> 8) & 255}.{v4 & 255}"
    chunks = s.split("::")
    if len(chunks) > 2:
        return None

    def _parse_side(part: str, allow_dot_tail: bool) -> list[int] | None:
        if not part:
            return []
        toks = part.split(":")
        res: list[int] = []
        for idx, tok in enumerate(toks):
            if "." in tok:
                if not allow_dot_tail or idx != len(toks) - 1:
                    return None
                v4 = _ipv4_int(tok)
                if v4 is None:
                    return None
                res.extend([(v4 >> 16) & 0xFFFF, v4 & 0xFFFF])
            else:
                if not (1 <= len(tok) <= 4) or not all(c in "0123456789abcdefABCDEF" for c in tok):
                    return None
                res.append(int(tok, 16))
        return res

    if len(chunks) == 2:
        # IPv4 dotted-quad never allowed before ::
        lhs = _parse_side(chunks[0], allow_dot_tail=False)
        rhs = _parse_side(chunks[1], allow_dot_tail=True)
        if lhs is None or rhs is None or len(lhs) + len(rhs) >= 8:
            return None
        words = lhs + [0] * (8 - len(lhs) - len(rhs)) + rhs
    else:
        words = _parse_side(chunks[0], allow_dot_tail=True)
        if words is None or len(words) != 8:
            return None

    num = 0
    for w in words:
        num = (num << 16) | w
    hextets = [(num >> (16 * (7 - i))) & 0xFFFF for i in range(8)]

    if hextets[:5] == [0, 0, 0, 0, 0] and hextets[5] == 0xFFFF:
        v4 = (hextets[6] << 16) | hextets[7]
        return f"::ffff:{(v4 >> 24) & 255}.{(v4 >> 16) & 255}.{(v4 >> 8) & 255}.{v4 & 255}"

    runs: list[tuple[int, int]] = []
    i = 0
    while i < 8:
        if hextets[i] == 0:
            j = i
            while j < 8 and hextets[j] == 0:
                j += 1
            if j - i >= 2:
                runs.append((j - i, i))
            i = j
        else:
            i += 1
    if not runs:
        return ":".join(format(h, "x") for h in hextets)
    best_len, best_pos = max(runs, key=lambda r: (r[0], -r[1]))
    left_s = ":".join(format(h, "x") for h in hextets[:best_pos])
    right_s = ":".join(format(h, "x") for h in hextets[best_pos + best_len:])
    return f"{left_s}::{right_s}"


def _verify_bq(spec: Any, out: dict[str, Any]) -> bool:
    if set(out) != {"task_id", "status", "partition_expr", "cluster_by", "ddl", "errors"}:
        return False
    if out["task_id"] != "std-bigquery-clustering-ddl":
        return False
    if not isinstance(spec, dict) or set(spec) != {"table", "columns", "partition", "filters"}:
        return _typed_equal(out, {"task_id": out["task_id"], "status": "needs_more_data", "partition_expr": None, "cluster_by": [], "ddl": None, "errors": ["BAD_SPEC"]})
    tbl, cols, part, flts = spec["table"], spec["columns"], spec["partition"], spec["filters"]
    if not isinstance(tbl, str) or not tbl.strip() or not isinstance(cols, list) or not cols or not isinstance(part, dict) or not part or not isinstance(flts, list):
        return _typed_equal(out, {"task_id": out["task_id"], "status": "needs_more_data", "partition_expr": None, "cluster_by": [], "ddl": None, "errors": ["EMPTY_SPEC"]})

    errs: set[str] = set()
    if not _DOT_RE.fullmatch(tbl) or len(tbl.split(".")) not in (2, 3):
        errs.add("INVALID_TABLE_NAME")

    cmap: dict[str, str] = {}
    clow: set[str] = set()
    expected_col_lines: list[str] = []
    for c in cols:
        if not isinstance(c, dict) or not set(c).issubset({"name", "type", "not_null"}) or not {"name", "type"}.issubset(c):
            errs.add("INVALID_COLUMN")
            continue
        cn, ct, nn = c["name"], c["type"], c.get("not_null", False)
        if not isinstance(cn, str) or not _ID_RE.fullmatch(cn) or not isinstance(ct, str) or ct not in _BQ_COL_TYPES or type(nn) is not bool:
            errs.add("INVALID_COLUMN")
            continue
        up = cn.upper()
        if up in _KW_BAN or any(up.startswith(pref) for pref in _BQ_BAD_PREF):
            errs.add("INVALID_COLUMN")
            continue
        lw = cn.lower()
        if lw in clow:
            errs.add("DUPLICATE_COLUMN")
            continue
        clow.add(lw)
        cmap[cn] = ct
        expected_col_lines.append(f"  {cn} {ct}{' NOT NULL' if nn else ''}")

    pexpr: str | None = None
    if set(part) != {"column", "granularity"} or not isinstance(part["column"], str) or part["column"] not in cmap or not isinstance(part["granularity"], str) or part["granularity"] not in _BQ_GRAN_OK:
        errs.add("INVALID_PARTITION")
    else:
        pc, pg = part["column"], part["granularity"]
        pt = cmap[pc]
        if pt == "DATE":
            if pg == "HOUR":
                errs.add("INCOMPATIBLE_PARTITION_GRANULARITY")
            else:
                pexpr = pc if pg == "DAY" else f"DATE_TRUNC({pc}, {pg})"
        elif pt in ("TIMESTAMP", "DATETIME"):
            pexpr = f"{pt}_TRUNC({pc}, {pg})"
        else:
            errs.add("INCOMPATIBLE_PARTITION_TYPE")

    pri = {"eq": 0, "in": 1, "range": 2}
    cand: list[tuple[int, Decimal, str]] = []
    seen_fc: set[str] = set()
    for f in flts:
        if not isinstance(f, dict) or set(f) != {"column", "op", "selectivity"}:
            errs.add("INVALID_FILTER")
            continue
        fc, fo, fs = f["column"], f["op"], f["selectivity"]
        sd = _as_decimal(fs)
        if not isinstance(fc, str) or fc not in cmap or not isinstance(fo, str) or fo not in pri or sd is None or not (Decimal("0") < sd <= Decimal("1")):
            errs.add("INVALID_FILTER")
            continue
        if cmap[fc] not in _BQ_CLUST_OK:
            errs.add("UNCLUSTERABLE_TYPE")
            continue
        if fc in seen_fc:
            errs.add("DUPLICATE_FILTER_COLUMN")
            continue
        seen_fc.add(fc)
        cand.append((pri[fo], sd, fc))

    if errs:
        return _typed_equal(out, {"task_id": out["task_id"], "status": "invalid", "partition_expr": None, "cluster_by": [], "ddl": None, "errors": sorted(errs)})

    exp_cluster = [x[2] for x in sorted(cand)[:4]]
    if out["status"] != "valid" or out["errors"] != [] or out["partition_expr"] != pexpr or not _typed_equal(out["cluster_by"], exp_cluster):
        return False
    ddl = out["ddl"]
    if not isinstance(ddl, str) or not ddl.endswith(";"):
        return False
    body = ddl[:-1].split("\n")
    if len(body) < 4 or body[0] != f"CREATE TABLE `{tbl}` (":
        return False
    close_idx = body.index(")") if ")" in body else -1
    if close_idx != 1 + len(expected_col_lines):
        return False
    for idx, ln in enumerate(body[1:close_idx]):
        want = expected_col_lines[idx] + ("," if idx < len(expected_col_lines) - 1 else "")
        if ln != want:
            return False
    tail = body[close_idx + 1:]
    expected_tail = [f"PARTITION BY {pexpr}"] + ([f"CLUSTER BY {', '.join(exp_cluster)}"] if exp_cluster else [])
    return tail == expected_tail


def _verify_ch(spec: Any, out: dict[str, Any]) -> bool:
    if set(out) != {"task_id", "status", "engine", "order_by", "ddl", "errors"}:
        return False
    if out["task_id"] != "std-clickhouse-replacing-mergetree":
        return False
    req = {"table", "columns", "version_column", "partition_by", "order_by"}
    if not isinstance(spec, dict) or set(spec) != req:
        return _typed_equal(out, {"task_id": out["task_id"], "status": "needs_more_data", "engine": None, "order_by": [], "ddl": None, "errors": ["BAD_SPEC"]})
    tbl, cols, vcol, pcol, ob = spec["table"], spec["columns"], spec["version_column"], spec["partition_by"], spec["order_by"]
    if not isinstance(tbl, str) or not tbl.strip() or not isinstance(cols, list) or not cols or not isinstance(ob, list) or not ob:
        return _typed_equal(out, {"task_id": out["task_id"], "status": "needs_more_data", "engine": None, "order_by": [], "ddl": None, "errors": ["EMPTY_SPEC"]})

    errs: set[str] = set()
    if not _DOT_RE.fullmatch(tbl) or len(tbl.split(".")) not in (1, 2) or any(seg.upper() in _KW_BAN for seg in tbl.split(".")):
        errs.add("INVALID_TABLE_NAME")

    ctypes: dict[str, str] = {}
    clow: set[str] = set()
    exp_lines: list[str] = []
    for c in cols:
        if not isinstance(c, dict) or not set(c).issubset({"name", "type", "low_cardinality"}) or not {"name", "type"}.issubset(c):
            errs.add("INVALID_COLUMN")
            continue
        cn, ct, lc = c["name"], c["type"], c.get("low_cardinality", False)
        if not isinstance(cn, str) or not _ID_RE.fullmatch(cn) or cn.upper() in _KW_BAN or not isinstance(ct, str) or ct not in _CH_TYPES or type(lc) is not bool:
            errs.add("INVALID_COLUMN")
            continue
        if lc and ct != "String":
            errs.add("INVALID_LOW_CARDINALITY")
            continue
        lw = cn.lower()
        if lw in clow:
            errs.add("DUPLICATE_COLUMN")
            continue
        clow.add(lw)
        ctypes[cn] = ct
        exp_lines.append(f"  {cn} {'LowCardinality(String)' if lc else ct}")

    if not isinstance(vcol, str) or vcol not in ctypes:
        errs.add("UNKNOWN_VERSION_COLUMN")
    elif ctypes[vcol] not in _CH_VER_OK:
        errs.add("INVALID_VERSION_TYPE")

    if not isinstance(pcol, str) or pcol not in ctypes:
        errs.add("UNKNOWN_PARTITION_COLUMN")
    elif ctypes[pcol] not in ("Date", "DateTime", "DateTime64(3)", "DateTime64(6)"):
        errs.add("INVALID_PARTITION_TYPE")

    ob_seen: set[str] = set()
    for oc in ob:
        if not isinstance(oc, str) or oc not in ctypes:
            errs.add("UNKNOWN_ORDER_BY_COLUMN")
        elif oc in ob_seen:
            errs.add("DUPLICATE_ORDER_BY_COLUMN")
        else:
            ob_seen.add(oc)
    if isinstance(vcol, str) and vcol in ob_seen:
        errs.add("VERSION_IN_ORDER_BY")

    if errs:
        return _typed_equal(out, {"task_id": out["task_id"], "status": "invalid", "engine": None, "order_by": [], "ddl": None, "errors": sorted(errs)})

    exp_eng = f"ReplacingMergeTree({vcol})"
    if out["status"] != "valid" or out["errors"] != [] or out["engine"] != exp_eng or not _typed_equal(out["order_by"], ob):
        return False
    ddl = out["ddl"]
    if not isinstance(ddl, str) or not ddl.endswith(";"):
        return False
    lines = ddl[:-1].split("\n")
    if lines[0] != f"CREATE TABLE {tbl} (" or ")" not in lines:
        return False
    cidx = lines.index(")")
    if cidx != 1 + len(exp_lines):
        return False
    for idx, ln in enumerate(lines[1:cidx]):
        want = exp_lines[idx] + ("," if idx < len(exp_lines) - 1 else "")
        if ln != want:
            return False
    return lines[cidx + 1:] == [f"ENGINE = {exp_eng}", f"PARTITION BY toYYYYMM({pcol})", f"ORDER BY ({', '.join(ob)})"]


def _verify_x509(spec: Any, out: dict[str, Any]) -> bool:
    keys = {"task_id", "status", "common_name", "san_dns", "san_ips", "is_ca", "key_usage", "errors"}
    if set(out) != keys or out["task_id"] != "std-csr-subject-san-lint":
        return False
    allowed = {"subject", "san_dns", "san_ips", "basic_constraints", "key_usage"}
    if not isinstance(spec, dict) or not spec or not set(spec).issubset(allowed) or "subject" not in spec:
        return _typed_equal(out, {
            "task_id": out["task_id"], "status": "needs_more_data", "common_name": None,
            "san_dns": [], "san_ips": [], "is_ca": None, "key_usage": [], "errors": ["BAD_SPEC"],
        })
    subj = spec["subject"]
    if not isinstance(subj, dict) or not subj:
        return _typed_equal(out, {
            "task_id": out["task_id"], "status": "needs_more_data", "common_name": None,
            "san_dns": [], "san_ips": [], "is_ca": None, "key_usage": [], "errors": ["EMPTY_SUBJECT"],
        })

    errs: set[str] = set()
    if not set(subj).issubset(_SUBJ_ALLOWED):
        errs.add("INVALID_SUBJECT_ATTR")
    for k, v in subj.items():
        if k in _SUBJ_ALLOWED and k != "CN":
            if k == "C":
                if not isinstance(v, str) or not _CC_RE.fullmatch(v):
                    errs.add("INVALID_COUNTRY")
            elif not _printable_ascii(v):
                errs.add("INVALID_SUBJECT_ATTR")

    cn = subj.get("CN")
    if not _printable_ascii(cn):
        errs.add("MISSING_COMMON_NAME")
        cn_out = None
    else:
        cn_out = cn.strip()

    rdns = spec.get("san_dns", [])
    rips = spec.get("san_ips", [])
    if not isinstance(rdns, list) or not isinstance(rips, list):
        errs.add("INVALID_SAN")
        rdns, rips = [], []

    ok_dns: set[str] = set()
    for d in rdns:
        if not isinstance(d, str) or not d or len(d) > 253 or not d.isascii() or d.endswith("."):
            errs.add("INVALID_SAN_DNS")
            continue
        lbs = d.split(".")
        if all("0" <= c <= "9" for c in lbs[-1]):
            errs.add("INVALID_SAN_DNS")
            continue
        if lbs[0] == "*":
            if len(lbs) < 3 or not all(_LABEL_RE.fullmatch(lb) for lb in lbs[1:]):
                errs.add("INVALID_SAN_DNS")
                continue
        elif any("*" in lb for lb in lbs) or not all(_LABEL_RE.fullmatch(lb) for lb in lbs):
            errs.add("INVALID_SAN_DNS")
            continue
        ok_dns.add(d.lower())

    ok_ips: set[str] = set()
    for ip in rips:
        c = _canon_ip_independent(ip) if isinstance(ip, str) else None
        if c is None:
            errs.add("INVALID_SAN_IP")
        else:
            ok_ips.add(c)

    bc = spec.get("basic_constraints")
    is_ca: bool | None = None
    if not isinstance(bc, dict) or not set(bc).issubset({"ca", "pathlen"}) or "ca" not in bc or type(bc["ca"]) is not bool:
        errs.add("INVALID_BASIC_CONSTRAINTS")
    else:
        is_ca = bc["ca"]
        if "pathlen" in bc and bc["pathlen"] is not None:
            pl = bc["pathlen"]
            if not is_ca:
                errs.add("LEAF_WITH_PATHLEN")
            elif type(pl) is not int or pl < 0 or pl > 10:
                errs.add("INVALID_PATHLEN")

    if is_ca is False and not ok_dns and not ok_ips and "INVALID_SAN_DNS" not in errs and "INVALID_SAN_IP" not in errs:
        errs.add("EMPTY_SAN")

    ku_raw = spec.get("key_usage")
    ku_seen: set[str] = set()
    if not isinstance(ku_raw, list) or not ku_raw:
        errs.add("MISSING_KEY_USAGE")
    else:
        for k in ku_raw:
            if not isinstance(k, str) or k not in _KU_SET:
                errs.add("INVALID_KEY_USAGE")
            elif k in ku_seen:
                errs.add("DUPLICATE_KEY_USAGE")
            else:
                ku_seen.add(k)
        if is_ca is True and "keyCertSign" not in ku_seen:
            errs.add("CA_MISSING_KEY_CERT_SIGN")
        if is_ca is False and "keyCertSign" in ku_seen:
            errs.add("LEAF_WITH_KEY_CERT_SIGN")
        if ("encipherOnly" in ku_seen or "decipherOnly" in ku_seen) and "keyAgreement" not in ku_seen:
            errs.add("INVALID_KEY_USAGE_COMBO")
        if "encipherOnly" in ku_seen and "decipherOnly" in ku_seen:
            errs.add("INVALID_KEY_USAGE_COMBO")

    if errs:
        return _typed_equal(out, {
            "task_id": out["task_id"], "status": "invalid", "common_name": cn_out,
            "san_dns": [], "san_ips": [], "is_ca": is_ca, "key_usage": [], "errors": sorted(errs),
        })
    return _typed_equal(out, {
        "task_id": out["task_id"], "status": "valid", "common_name": cn_out,
        "san_dns": sorted(ok_dns), "san_ips": sorted(ok_ips),
        "is_ca": is_ca, "key_usage": sorted(ku_seen), "errors": [],
    })


VERIFIERS = {
    "std-bigquery-clustering-ddl": _verify_bq,
    "std-clickhouse-replacing-mergetree": _verify_ch,
    "std-csr-subject-san-lint": _verify_x509,
}


def check_runtime(case_input_text: str, output_text: str) -> tuple[bool, str]:
    try:
        native = _loads_strict(case_input_text)
        rendered = _loads_strict(output_text)
    except ValueError:
        return False, UNIFORM_RUNTIME_FIX
    if not isinstance(native, dict) or len(native) != 1 or not isinstance(rendered, dict):
        return False, UNIFORM_RUNTIME_FIX
    top_key = next(iter(native))
    if top_key not in KEY_TO_TASK:
        return False, UNIFORM_RUNTIME_FIX
    task_id = KEY_TO_TASK[top_key]
    if rendered.get("task_id") != task_id:
        return False, UNIFORM_RUNTIME_FIX
    if VERIFIERS[task_id](native[top_key], rendered):
        return True, "PASS"
    return False, UNIFORM_RUNTIME_FIX


def check_grade(case_obj: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        rendered = _loads_strict(output_text)
    except ValueError:
        return False, "FIX: Graded output is not valid strict JSON."
    if _typed_equal(rendered, case_obj.get("expected")):
        return True, "PASS"
    return False, "FIX: Graded output does not match expected result."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    if args.phase == "runtime":
        ok, msg = check_runtime(case_obj["input"], out_text)
    else:
        ok, msg = check_grade(case_obj, out_text)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
