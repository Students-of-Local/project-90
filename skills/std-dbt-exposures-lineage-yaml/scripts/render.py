from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

TASKS = {
    "std-dbt-exposures-lineage-yaml": "dbt_exp",
    "std-dbt-snapshot-strategy-yaml": "dbt_snap",
    "std-dbt-source-freshness-yaml": "dbt_fresh",
    "std-dbt-unit-test-yaml-gen": "dbt_utest",
    "std-dbt-metricflow-semantic-yaml": "dbt_mf",
    "std-odcs-data-contract-validate": "odcs_lint",
}

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_DOTTED = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
_DBT_INPUT = re.compile(r"^(?:ref\('[A-Za-z_][A-Za-z0-9_]*'\)|source\('[A-Za-z_][A-Za-z0-9_]*',\s*'[A-Za-z_][A-Za-z0-9_]*'\))$")
_LOCAL_EMAIL = re.compile(r"^[A-Za-z0-9_%+-]+(?:\.[A-Za-z0-9_%+-]+)*$")
_HOST_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_EXPOSURE_TYPES = frozenset({"dashboard", "notebook", "analysis", "ml", "application"})
_MATURITIES = frozenset({"high", "medium", "low"})
_PERIOD_MINS = {"minute": 1, "hour": 60, "day": 1440}
_MF_ENT_TYPES = frozenset({"primary", "foreign", "unique"})
_MF_DIM_TYPES = frozenset({"time", "categorical"})
_MF_GRANS = frozenset({"day", "week", "month", "quarter", "year"})
_MF_AGGS = frozenset({"sum", "count", "count_distinct", "average", "min", "max"})
_ODCS_VERS = frozenset({"v3.0.0", "v3.0.1", "v3.0.2"})
_ODCS_STATUS = frozenset({"proposed", "draft", "active", "deprecated", "retired"})
_ODCS_CLASS = frozenset({"public", "internal", "confidential", "restricted"})
_ODCS_LOGICAL = frozenset({"string", "date", "number", "integer", "object", "array", "boolean"})
_ODCS_SLA_UNITS = frozenset({"seconds", "minutes", "hours", "days", "percent", "ms"})
_ODCS_TOP_KEYS = frozenset({"apiVersion", "kind", "id", "version", "status", "name", "domain", "dataProduct", "tenant", "description", "schema", "slaProperties"})
_ODCS_OBJ_KEYS = frozenset({"name", "physicalName", "logicalType", "description", "businessName", "properties"})
_ODCS_PROP_KEYS = frozenset({"name", "physicalName", "physicalType", "logicalType", "description", "businessName", "primaryKey", "primaryKeyPosition", "unique", "required", "classification", "criticalDataElement", "partitioned", "partitionKeyPosition"})
_ODCS_SLA_KEYS = frozenset({"property", "value", "unit", "valueExt", "driver", "element"})
_YAML11_RES = frozenset({"null", "true", "false", "on", "off", "yes", "no", "y", "n", "~"})
_INT32_MAX = (1 << 31) - 1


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


def _pint(x: Any) -> bool:
    return type(x) is int and x.bit_length() <= 64


def _pnum(x: Any) -> bool:
    if type(x) is int:
        return x.bit_length() <= 350
    return type(x) is float and math.isfinite(x)


def _yk(name: str) -> str:
    if not isinstance(name, str):
        return ""
    return f"'{name}'" if name.lower() in _YAML11_RES else name


def _has_ctrl(s: str) -> bool:
    return any(ord(c) < 32 or ord(c) == 127 for c in s)


def _yaml_email(email: str) -> str:
    if email and email[0] in "%&*!|>'\"@#,?:-{}[]":
        return json.dumps(email)
    return email


def _yaml_scalar(v: Any) -> str:
    if v is None:
        return "null"
    if type(v) is bool:
        return "true" if v else "false"
    if type(v) is int:
        return str(v)
    if type(v) is float:
        s = repr(v)
        if ("e" in s or "E" in s) and "." not in s.split("e", 1)[0].split("E", 1)[0]:
            idx = s.lower().index("e")
            s = s[:idx] + ".0" + s[idx:]
        return s
    if isinstance(v, str):
        if _has_ctrl(v):
            return json.dumps(v)
        return "'" + v.replace("'", "''") + "'"
    return json.dumps(v, ensure_ascii=True, separators=(",", ":"))


def _valid_email(s: str) -> bool:
    if not isinstance(s, str) or not s.isascii() or s.count("@") != 1:
        return False
    local, domain = s.split("@", 1)
    if not local or not domain or len(local) > 64 or len(domain) > 253:
        return False
    if not _LOCAL_EMAIL.fullmatch(local):
        return False
    labels = domain.split(".")
    if len(labels) < 2 or not re.fullmatch(r"[A-Za-z]{2,}", labels[-1]):
        return False
    return all(_HOST_LABEL.fullmatch(lb) is not None for lb in labels)


def _valid_row_cell(v: Any) -> bool:
    if v is None or type(v) is bool:
        return True
    if _pnum(v):
        return True
    if isinstance(v, str):
        return v.isascii() and "\x00" not in v and all((ord(c) >= 32 and ord(c) != 127) or c in ("\n", "\t") for c in v)
    return False


def _task_dbt_exp(spec: Any) -> dict[str, Any]:
    tid = "std-dbt-exposures-lineage-yaml"
    base = {"task_id": tid, "status": "invalid", "exposure_count": 0, "yaml": None, "errors": []}
    if not isinstance(spec, dict) or set(spec) != {"models", "sources", "exposures"}:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    models, sources, exps = spec["models"], spec["sources"], spec["exposures"]
    if not isinstance(models, list) or not isinstance(sources, list) or not isinstance(exps, list):
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    if not exps:
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_EXPOSURES"]
        return base

    errors: set[str] = set()
    model_set: set[str] = set()
    for m in models:
        if not isinstance(m, str) or not _IDENT.fullmatch(m):
            errors.add("INVALID_MODEL_NAME")
        else:
            model_set.add(m)
    source_set: set[tuple[str, str]] = set()
    for s in sources:
        if not isinstance(s, list) or len(s) != 2 or not all(isinstance(x, str) and _IDENT.fullmatch(x) for x in s):
            errors.add("INVALID_SOURCE_PAIR")
        else:
            source_set.add((s[0], s[1]))

    lines = ["version: 2", "exposures:"]
    seen_names: set[str] = set()
    for e in exps:
        req = {"name", "type", "maturity", "owner_name", "owner_email", "depends_on"}
        if not isinstance(e, dict) or set(e) != req:
            errors.add("INVALID_EXPOSURE_SPEC")
            continue
        en, et, emat, oname, oemail, deps = (e[k] for k in ("name", "type", "maturity", "owner_name", "owner_email", "depends_on"))
        if not isinstance(en, str) or not _IDENT.fullmatch(en):
            errors.add("INVALID_EXPOSURE_NAME")
            continue
        if en in seen_names:
            errors.add("DUPLICATE_EXPOSURE")
            continue
        seen_names.add(en)
        if not isinstance(et, str) or et not in _EXPOSURE_TYPES:
            errors.add("INVALID_EXPOSURE_TYPE")
        if not isinstance(emat, str) or emat not in _MATURITIES:
            errors.add("INVALID_MATURITY")
        if not isinstance(oname, str) or not oname.strip() or not oname.isascii() or "\x00" in oname:
            errors.add("INVALID_OWNER")
        if not isinstance(oemail, str) or not _valid_email(oemail):
            errors.add("INVALID_OWNER_EMAIL")
        if not isinstance(deps, list) or not deps:
            errors.add("EMPTY_DEPENDS_ON")
            continue
        dep_strs: list[str] = []
        for d in deps:
            if not isinstance(d, dict) or "kind" not in d:
                errors.add("INVALID_DEPENDENCY")
                continue
            if d["kind"] == "ref" and set(d) == {"kind", "model"} and isinstance(d["model"], str):
                if d["model"] not in model_set:
                    errors.add("UNRESOLVED_REF")
                else:
                    dep_strs.append(f"ref('{d['model']}')")
            elif d["kind"] == "source" and set(d) == {"kind", "source", "table"} and isinstance(d["source"], str) and isinstance(d["table"], str):
                if (d["source"], d["table"]) not in source_set:
                    errors.add("UNRESOLVED_SOURCE")
                else:
                    dep_strs.append(f"source('{d['source']}', '{d['table']}')")
            else:
                errors.add("INVALID_DEPENDENCY")
        if not errors:
            lines.append(f"  - name: {_yk(en)}")
            lines.append(f"    type: {et}")
            lines.append(f"    maturity: {emat}")
            lines.append("    owner:")
            lines.append(f"      name: {_yaml_scalar(oname.strip())}")
            lines.append(f"      email: {_yaml_email(oemail)}")
            lines.append("    depends_on:")
            for ds in dep_strs:
                lines.append(f'      - "{ds}"')

    if errors:
        base["errors"] = sorted(errors)
        return base
    return {"task_id": tid, "status": "valid", "exposure_count": len(seen_names), "yaml": "\n".join(lines), "errors": []}


def _task_dbt_snap(spec: Any) -> dict[str, Any]:
    tid = "std-dbt-snapshot-strategy-yaml"
    base = {"task_id": tid, "status": "invalid", "snapshot_name": None, "strategy": None, "yaml": None, "errors": []}
    if not isinstance(spec, dict) or not spec:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    allowed = {"name", "relation", "target_schema", "unique_key", "strategy", "updated_at", "check_cols", "invalidate_hard_deletes", "columns"}
    req = {"name", "relation", "target_schema", "unique_key", "strategy", "invalidate_hard_deletes", "columns"}
    if not set(spec).issubset(allowed) or not req.issubset(spec):
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    name, rel, tsch, ukey, strat, ihd, cols = (spec[k] for k in ("name", "relation", "target_schema", "unique_key", "strategy", "invalidate_hard_deletes", "columns"))
    if not isinstance(name, str) or not name.strip() or not isinstance(cols, list) or not cols:
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return base

    errors: set[str] = set()
    if not _IDENT.fullmatch(name):
        errors.add("INVALID_SNAPSHOT_NAME")
    if not isinstance(rel, str) or not _DOTTED.fullmatch(rel):
        errors.add("INVALID_RELATION")
    if not isinstance(tsch, str) or not _IDENT.fullmatch(tsch):
        errors.add("INVALID_TARGET_SCHEMA")
    if type(ihd) is not bool:
        errors.add("INVALID_BOOLEAN_FLAG")
    col_set: set[str] = set()
    for c in cols:
        if not isinstance(c, str) or not _IDENT.fullmatch(c):
            errors.add("INVALID_COLUMN")
        elif c in col_set:
            errors.add("DUPLICATE_COLUMN")
        else:
            col_set.add(c)
    if not isinstance(ukey, str) or ukey not in col_set:
        errors.add("UNKNOWN_UNIQUE_KEY")

    extra_line = ""
    if strat == "timestamp":
        if "check_cols" in spec and spec["check_cols"] is not None:
            errors.add("CONFLICTING_STRATEGY_FIELDS")
        ua = spec.get("updated_at")
        if not isinstance(ua, str) or ua not in col_set:
            errors.add("MISSING_OR_UNKNOWN_UPDATED_AT")
        else:
            extra_line = f"      updated_at: {_yk(ua)}"
    elif strat == "check":
        if "updated_at" in spec and spec["updated_at"] is not None:
            errors.add("CONFLICTING_STRATEGY_FIELDS")
        cc = spec.get("check_cols")
        if cc == "all":
            extra_line = "      check_cols: all"
        elif isinstance(cc, list) and cc and all(isinstance(x, str) and x in col_set for x in cc) and len(set(cc)) == len(cc):
            extra_line = "      check_cols: [" + ", ".join(_yk(x) for x in cc) + "]"
        else:
            errors.add("INVALID_CHECK_COLS")
    else:
        errors.add("INVALID_STRATEGY")

    if errors:
        base["snapshot_name"] = name
        base["strategy"] = strat if isinstance(strat, str) else None
        base["errors"] = sorted(errors)
        return base

    lines = [
        "snapshots:",
        f"  - name: {_yk(name)}",
        f"    relation: {_yk(rel)}",
        "    config:",
        f"      target_schema: {_yk(tsch)}",
        f"      unique_key: {_yk(ukey)}",
        f"      strategy: {strat}",
        extra_line,
        f"      invalidate_hard_deletes: {'true' if ihd else 'false'}",
    ]
    return {"task_id": tid, "status": "valid", "snapshot_name": name, "strategy": strat, "yaml": "\n".join(lines), "errors": []}


def _task_dbt_fresh(spec: Any) -> dict[str, Any]:
    tid = "std-dbt-source-freshness-yaml"
    base = {"task_id": tid, "status": "invalid", "source_name": None, "table_count": 0, "yaml": None, "errors": []}
    if not isinstance(spec, dict) or set(spec) != {"source_name", "database", "schema", "tables"}:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    sn, db, sch, tbls = spec["source_name"], spec["database"], spec["schema"], spec["tables"]
    if not isinstance(sn, str) or not sn.strip() or not isinstance(tbls, list) or not tbls:
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return base

    errors: set[str] = set()
    if not _IDENT.fullmatch(sn):
        errors.add("INVALID_SOURCE_NAME")
    if not isinstance(db, str) or not _IDENT.fullmatch(db):
        errors.add("INVALID_DATABASE")
    if not isinstance(sch, str) or not _IDENT.fullmatch(sch):
        errors.add("INVALID_SCHEMA")

    tbl_lines: list[str] = []
    seen_tbls: set[str] = set()
    for t in tbls:
        if not isinstance(t, dict) or set(t) != {"name", "loaded_at_field", "warn_after", "error_after"}:
            errors.add("INVALID_TABLE_SPEC")
            continue
        tn, laf, wa, ea = t["name"], t["loaded_at_field"], t["warn_after"], t["error_after"]
        if not isinstance(tn, str) or not _IDENT.fullmatch(tn):
            errors.add("INVALID_TABLE_NAME")
            continue
        if tn in seen_tbls:
            errors.add("DUPLICATE_TABLE")
            continue
        seen_tbls.add(tn)
        if not isinstance(laf, str) or not _IDENT.fullmatch(laf):
            errors.add("INVALID_LOADED_AT_FIELD")
        w_min = e_min = None
        for tag, obj in (("w", wa), ("e", ea)):
            if (
                not isinstance(obj, dict) or set(obj) != {"count", "period"}
                or not _pint(obj["count"]) or not (1 <= obj["count"] <= _INT32_MAX)
                or not isinstance(obj["period"], str) or obj["period"] not in _PERIOD_MINS
            ):
                errors.add("INVALID_FRESHNESS_BOUND")
            else:
                mins = obj["count"] * _PERIOD_MINS[obj["period"]]
                if tag == "w":
                    w_min = mins
                else:
                    e_min = mins
        if w_min is not None and e_min is not None and w_min >= e_min:
            errors.add("WARN_NOT_LESS_THAN_ERROR")
        if not errors and w_min is not None and e_min is not None:
            tbl_lines.append(f"      - name: {_yk(tn)}")
            tbl_lines.append(f"        loaded_at_field: {_yk(laf)}")
            tbl_lines.append("        freshness:")
            tbl_lines.append(f"          warn_after: {{count: {wa['count']}, period: {wa['period']}}}")
            tbl_lines.append(f"          error_after: {{count: {ea['count']}, period: {ea['period']}}}")

    if errors:
        base["source_name"] = sn
        base["errors"] = sorted(errors)
        return base

    lines = [
        "version: 2",
        "sources:",
        f"  - name: {_yk(sn)}",
        f"    database: {_yk(db)}",
        f"    schema: {_yk(sch)}",
        "    tables:",
        *tbl_lines,
    ]
    return {"task_id": tid, "status": "valid", "source_name": sn, "table_count": len(seen_tbls), "yaml": "\n".join(lines), "errors": []}


def _task_dbt_utest(spec: Any) -> dict[str, Any]:
    tid = "std-dbt-unit-test-yaml-gen"
    base = {"task_id": tid, "status": "invalid", "model": None, "test_count": 0, "yaml": None, "errors": []}
    if not isinstance(spec, dict) or set(spec) != {"model", "output_columns", "upstream_schemas", "tests"}:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    model, out_cols, up_sch, tests = spec["model"], spec["output_columns"], spec["upstream_schemas"], spec["tests"]
    if not isinstance(model, str) or not model.strip() or not isinstance(out_cols, list) or not isinstance(up_sch, dict) or not isinstance(tests, list) or not tests:
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return base

    errors: set[str] = set()
    if not _IDENT.fullmatch(model):
        errors.add("INVALID_MODEL_NAME")
    if not out_cols or not all(isinstance(c, str) and _IDENT.fullmatch(c) for c in out_cols) or len(set(out_cols)) != len(out_cols):
        errors.add("INVALID_OUTPUT_COLUMNS")
    out_set = set(out_cols) if all(isinstance(c, str) for c in out_cols) else set()
    up_map: dict[str, set[str]] = {}
    for uk, ucols in up_sch.items():
        if not isinstance(uk, str) or not _DBT_INPUT.fullmatch(uk.strip()) or not isinstance(ucols, list) or not ucols or not all(isinstance(c, str) and _IDENT.fullmatch(c) for c in ucols):
            errors.add("INVALID_UPSTREAM_SCHEMA")
        elif len(set(ucols)) != len(ucols):
            errors.add("DUPLICATE_UPSTREAM_COLUMN")
        else:
            up_map[uk.strip()] = set(ucols)

    lines = ["unit_tests:"]
    seen_tests: set[str] = set()
    for t in tests:
        if not isinstance(t, dict) or set(t) != {"name", "given", "expect_rows"}:
            errors.add("INVALID_TEST_SPEC")
            continue
        tn, given, exp_rows = t["name"], t["given"], t["expect_rows"]
        if not isinstance(tn, str) or not _IDENT.fullmatch(tn):
            errors.add("INVALID_TEST_NAME")
            continue
        if tn in seen_tests:
            errors.add("DUPLICATE_TEST_NAME")
            continue
        seen_tests.add(tn)
        if not isinstance(given, list) or not given or not isinstance(exp_rows, list) or not exp_rows:
            errors.add("EMPTY_TEST_ROWS")
            continue
        lines.append(f"  - name: {_yk(tn)}")
        lines.append(f"    model: {_yk(model)}")
        lines.append("    given:")
        seen_inps: set[str] = set()
        for g in given:
            if not isinstance(g, dict) or set(g) != {"input", "rows"} or not isinstance(g["input"], str) or not isinstance(g["rows"], list):
                errors.add("INVALID_GIVEN_SPEC")
                continue
            inp = g["input"].strip()
            if inp not in up_map:
                errors.add("UNKNOWN_UPSTREAM_INPUT")
                continue
            if inp in seen_inps:
                errors.add("DUPLICATE_GIVEN_INPUT")
                continue
            seen_inps.add(inp)
            lines.append(f'      - input: "{inp}"')
            allowed_cols = up_map[inp]
            if not g["rows"]:
                lines.append("        rows: []")
            else:
                lines.append("        rows:")
                for row in g["rows"]:
                    if not isinstance(row, dict) or not row or not set(row).issubset(allowed_cols):
                        errors.add("UNKNOWN_GIVEN_COLUMN")
                        continue
                    if not all(_valid_row_cell(v) for v in row.values()):
                        errors.add("INVALID_ROW_VALUE")
                        continue
                    pairs = ", ".join(f"{_yk(k)}: {_yaml_scalar(row[k])}" for k in sorted(row))
                    lines.append(f"          - {{{pairs}}}")
        if up_map and seen_inps != set(up_map.keys()):
            errors.add("MISSING_UPSTREAM_FIXTURE")
        lines.append("    expect:")
        lines.append("      rows:")
        for er in exp_rows:
            if not isinstance(er, dict) or not er or not set(er).issubset(out_set):
                errors.add("UNKNOWN_EXPECT_COLUMN")
                continue
            if not all(_valid_row_cell(v) for v in er.values()):
                errors.add("INVALID_ROW_VALUE")
                continue
            pairs = ", ".join(f"{_yk(k)}: {_yaml_scalar(er[k])}" for k in sorted(er))
            lines.append(f"        - {{{pairs}}}")

    if errors:
        base["model"] = model
        base["errors"] = sorted(errors)
        return base
    return {"task_id": tid, "status": "valid", "model": model, "test_count": len(seen_tests), "yaml": "\n".join(lines), "errors": []}


def _task_dbt_mf(spec: Any) -> dict[str, Any]:
    tid = "std-dbt-metricflow-semantic-yaml"
    base = {"task_id": tid, "status": "invalid", "semantic_model": None, "metric_count": 0, "yaml": None, "errors": []}
    req = {"name", "model", "columns", "entities", "dimensions", "measures", "metrics"}
    if not isinstance(spec, dict) or set(spec) != req:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    name, model, cols, ents, dims, meas, mets = (spec[k] for k in ("name", "model", "columns", "entities", "dimensions", "measures", "metrics"))
    if not isinstance(name, str) or not name.strip() or not isinstance(cols, list) or not cols or not isinstance(ents, list) or not isinstance(dims, list) or not isinstance(meas, list) or not isinstance(mets, list):
        base["status"], base["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return base

    errors: set[str] = set()
    if not _IDENT.fullmatch(name):
        errors.add("INVALID_SEMANTIC_MODEL_NAME")
    if not isinstance(model, str) or not _IDENT.fullmatch(model):
        errors.add("INVALID_MODEL_NAME")
    if not all(isinstance(c, str) and _IDENT.fullmatch(c) for c in cols) or len(set(cols)) != len(cols):
        errors.add("INVALID_COLUMNS")
    col_set = set(cols) if all(isinstance(c, str) for c in cols) else set()

    lines = [
        "semantic_models:",
        f"  - name: {_yk(name)}",
        f"    model: \"ref('{model}')\"",
        "    entities:",
    ]
    primary_cnt = 0
    seen_e: set[str] = set()
    for e in ents:
        if not isinstance(e, dict) or set(e) != {"name", "type", "expr"}:
            errors.add("INVALID_ENTITY")
            continue
        en, et, ex = e["name"], e["type"], e["expr"]
        if not isinstance(en, str) or not _IDENT.fullmatch(en) or not isinstance(et, str) or et not in _MF_ENT_TYPES or not isinstance(ex, str) or ex not in col_set:
            errors.add("INVALID_ENTITY")
            continue
        if en in seen_e:
            errors.add("DUPLICATE_ENTITY")
            continue
        seen_e.add(en)
        if et == "primary":
            primary_cnt += 1
        lines.append(f"      - name: {_yk(en)}")
        lines.append(f"        type: {et}")
        lines.append(f"        expr: {_yk(ex)}")
    if primary_cnt != 1:
        errors.add("INVALID_PRIMARY_ENTITY_COUNT")

    lines.append("    dimensions:")
    time_dim_cnt = 0
    seen_d: set[str] = set()
    for d in dims:
        if not isinstance(d, dict) or not set(d).issubset({"name", "type", "expr", "granularity"}) or not {"name", "type", "expr"}.issubset(d):
            errors.add("INVALID_DIMENSION")
            continue
        dn, dt, dx = d["name"], d["type"], d["expr"]
        if not isinstance(dn, str) or not _IDENT.fullmatch(dn) or not isinstance(dt, str) or dt not in _MF_DIM_TYPES or not isinstance(dx, str) or dx not in col_set:
            errors.add("INVALID_DIMENSION")
            continue
        if dn in seen_d:
            errors.add("DUPLICATE_DIMENSION")
            continue
        seen_d.add(dn)
        lines.append(f"      - name: {_yk(dn)}")
        lines.append(f"        type: {dt}")
        lines.append(f"        expr: {_yk(dx)}")
        if dt == "time":
            gr = d.get("granularity")
            if not isinstance(gr, str) or gr not in _MF_GRANS:
                errors.add("INVALID_TIME_GRANULARITY")
            else:
                time_dim_cnt += 1
                lines.append(f"        type_params: {{time_granularity: {gr}}}")
        elif d.get("granularity") is not None:
            errors.add("INVALID_TIME_GRANULARITY")
    if time_dim_cnt < 1:
        errors.add("MISSING_TIME_DIMENSION")

    lines.append("    measures:")
    meas_set: set[str] = set()
    for m in meas:
        if not isinstance(m, dict) or set(m) != {"name", "agg", "expr"}:
            errors.add("INVALID_MEASURE")
            continue
        mn, ma, mx = m["name"], m["agg"], m["expr"]
        if not isinstance(mn, str) or not _IDENT.fullmatch(mn) or not isinstance(ma, str) or ma not in _MF_AGGS or not isinstance(mx, str) or mx not in col_set:
            errors.add("INVALID_MEASURE")
            continue
        if mn in meas_set:
            errors.add("DUPLICATE_MEASURE")
            continue
        meas_set.add(mn)
        lines.append(f"      - name: {_yk(mn)}")
        lines.append(f"        agg: {ma}")
        lines.append(f"        expr: {_yk(mx)}")
    if not meas_set:
        errors.add("MISSING_MEASURES")

    lines.append("metrics:")
    seen_met: set[str] = set()
    if not mets:
        errors.add("MISSING_METRICS")
    for mt in mets:
        if not isinstance(mt, dict) or "name" not in mt or "type" not in mt:
            errors.add("INVALID_METRIC")
            continue
        mn, mtype = mt["name"], mt["type"]
        if not isinstance(mn, str) or not _IDENT.fullmatch(mn):
            errors.add("INVALID_METRIC")
            continue
        if mn in seen_met:
            errors.add("DUPLICATE_METRIC")
            continue
        if mtype == "simple":
            if set(mt) != {"name", "type", "measure"} or not isinstance(mt["measure"], str) or mt["measure"] not in meas_set:
                errors.add("UNKNOWN_MEASURE_REF")
                continue
            seen_met.add(mn)
            lines.append(f"  - name: {_yk(mn)}")
            lines.append("    type: simple")
            lines.append(f"    type_params: {{measure: {_yk(mt['measure'])}}}")
        elif mtype == "ratio":
            if set(mt) != {"name", "type", "numerator", "denominator"} or not isinstance(mt["numerator"], str) or not isinstance(mt["denominator"], str) or mt["numerator"] not in seen_met or mt["denominator"] not in seen_met:
                errors.add("UNKNOWN_METRIC_REF")
                continue
            seen_met.add(mn)
            lines.append(f"  - name: {_yk(mn)}")
            lines.append("    type: ratio")
            lines.append(f"    type_params: {{numerator: {_yk(mt['numerator'])}, denominator: {_yk(mt['denominator'])}}}")
        else:
            errors.add("INVALID_METRIC_TYPE")

    if errors:
        base["semantic_model"] = name
        base["errors"] = sorted(errors)
        return base
    return {"task_id": tid, "status": "valid", "semantic_model": name, "metric_count": len(seen_met), "yaml": "\n".join(lines), "errors": []}


def _task_odcs_lint(spec: Any) -> dict[str, Any]:
    tid = "std-odcs-data-contract-validate"
    base = {
        "task_id": tid, "status": "invalid", "contract_id": None, "api_version": None,
        "dataset_count": 0, "primary_keys": {}, "pii_columns": [], "sla_count": 0, "errors": [],
    }
    if not isinstance(spec, dict) or not spec or set(spec) != {"contract"} or not isinstance(spec["contract"], dict) or not spec["contract"]:
        base["status"], base["errors"] = "needs_more_data", ["BAD_SPEC"]
        return base
    c = spec["contract"]
    errors: set[str] = set()
    if not set(c).issubset(_ODCS_TOP_KEYS):
        errors.add("UNKNOWN_FIELD")
    for key in ("name", "tenant", "domain", "dataProduct"):
        if key in c and not isinstance(c[key], str):
            errors.add("INVALID_METADATA")
    desc = c.get("description", {})
    if (not isinstance(desc, dict) or not set(desc).issubset({"purpose", "usage", "limitations"})
            or not all(isinstance(text, str) for text in desc.values())):
        errors.add("INVALID_METADATA")
    av = c.get("apiVersion")
    if not isinstance(av, str) or av not in _ODCS_VERS:
        errors.add("INVALID_API_VERSION")
    if c.get("kind") != "DataContract":
        errors.add("INVALID_KIND")
    cid = c.get("id")
    if not isinstance(cid, str) or not cid.strip() or not cid.isascii():
        errors.add("MISSING_CONTRACT_ID")
        cid_out = None
    else:
        cid_out = cid.strip()
    ver = c.get("version")
    if not isinstance(ver, str) or not re.fullmatch(r"\d+\.\d+\.\d+", ver):
        errors.add("INVALID_VERSION")
    st = c.get("status")
    if not isinstance(st, str) or st not in _ODCS_STATUS:
        errors.add("INVALID_STATUS")

    schema = c.get("schema")
    pks: dict[str, list[str]] = {}
    pii_cols: list[str] = []
    ds_seen: set[str] = set()
    if not isinstance(schema, list) or not schema:
        errors.add("MISSING_SCHEMA")
    else:
        for obj in schema:
            if not isinstance(obj, dict):
                errors.add("INVALID_SCHEMA_OBJECT")
                continue
            if not set(obj).issubset(_ODCS_OBJ_KEYS):
                errors.add("UNKNOWN_FIELD")
            if any(k in obj and not isinstance(obj[k], str) for k in ("physicalName", "description", "businessName")):
                errors.add("INVALID_METADATA")
            if "logicalType" in obj and obj["logicalType"] != "object":
                errors.add("INVALID_SCHEMA_OBJECT")
            oname = obj.get("name")
            props = obj.get("properties")
            if not isinstance(oname, str) or not _IDENT.fullmatch(oname) or not isinstance(props, list) or not props:
                errors.add("INVALID_SCHEMA_OBJECT")
                continue
            if oname in ds_seen:
                errors.add("DUPLICATE_SCHEMA_OBJECT")
                continue
            ds_seen.add(oname)
            obj_pks: list[str] = []
            prop_seen: set[str] = set()
            for pr in props:
                if not isinstance(pr, dict):
                    errors.add("INVALID_PROPERTY")
                    continue
                if not set(pr).issubset(_ODCS_PROP_KEYS):
                    errors.add("UNKNOWN_FIELD")
                if any(k in pr and not isinstance(pr[k], str) for k in ("physicalName", "description", "businessName")):
                    errors.add("INVALID_METADATA")
                pn, pt = pr.get("name"), pr.get("physicalType")
                if not isinstance(pn, str) or not _IDENT.fullmatch(pn) or not isinstance(pt, str) or not pt.strip():
                    errors.add("INVALID_PROPERTY")
                    continue
                if pn in prop_seen:
                    errors.add("DUPLICATE_PROPERTY")
                    continue
                prop_seen.add(pn)
                for bkey in ("primaryKey", "unique", "required", "criticalDataElement", "partitioned"):
                    if bkey in pr and type(pr[bkey]) is not bool:
                        errors.add("INVALID_CONSTRAINT_FLAG")
                for pkey in ("primaryKeyPosition", "partitionKeyPosition"):
                    if pkey in pr and (not _pint(pr[pkey]) or pr[pkey] < 1):
                        errors.add("INVALID_KEY_POSITION")
                if "logicalType" in pr:
                    lt = pr["logicalType"]
                    if not isinstance(lt, str) or lt not in _ODCS_LOGICAL:
                        errors.add("INVALID_LOGICAL_TYPE")
                if pr.get("primaryKey") is True:
                    obj_pks.append(pn)
                cls = pr.get("classification")
                if "classification" in pr:
                    if not isinstance(cls, str) or cls not in _ODCS_CLASS:
                        errors.add("INVALID_CLASSIFICATION")
                    elif cls in ("confidential", "restricted"):
                        pii_cols.append(f"{oname}.{pn}")
            if not obj_pks:
                errors.add("MISSING_PRIMARY_KEY")
            pks[oname] = obj_pks

    slas = c.get("slaProperties", [])
    sla_count = 0
    if not isinstance(slas, list):
        errors.add("INVALID_SLA")
    else:
        for sl in slas:
            if not isinstance(sl, dict) or not set(sl).issubset(_ODCS_SLA_KEYS) or not {"property", "value", "unit"}.issubset(sl):
                errors.add("INVALID_SLA")
                continue
            if not isinstance(sl["property"], str) or not sl["property"].strip() or not _pnum(sl["value"]) or sl["value"] <= 0 or not isinstance(sl["unit"], str) or sl["unit"] not in _ODCS_SLA_UNITS:
                errors.add("INVALID_SLA")
                continue
            if (any(k in sl and not isinstance(sl[k], str) for k in ("driver", "element"))
                    or isinstance(sl.get("valueExt"), (dict, list))):
                errors.add("INVALID_SLA")
                continue
            sla_count += 1

    err_list = sorted(errors)
    return {
        "task_id": tid,
        "status": "valid" if not err_list else "invalid",
        "contract_id": cid_out,
        "api_version": av if isinstance(av, str) else None,
        "dataset_count": len(ds_seen),
        "primary_keys": pks,
        "pii_columns": sorted(pii_cols),
        "sla_count": sla_count,
        "errors": err_list,
    }


HANDLERS = {
    "std-dbt-exposures-lineage-yaml": _task_dbt_exp,
    "std-dbt-snapshot-strategy-yaml": _task_dbt_snap,
    "std-dbt-source-freshness-yaml": _task_dbt_fresh,
    "std-dbt-unit-test-yaml-gen": _task_dbt_utest,
    "std-dbt-metricflow-semantic-yaml": _task_dbt_mf,
    "std-odcs-data-contract-validate": _task_odcs_lint,
}


def compute(task_id: str, native_input: dict[str, Any]) -> dict[str, Any]:
    if task_id not in TASKS:
        raise ValueError(f"Unknown task_id: {task_id}")
    if not isinstance(native_input, dict):
        raise ValueError("input must be a JSON object")
    expected_key = TASKS[task_id]
    if len(native_input) > 1 and expected_key in native_input:
        raise ValueError(
            f"Remove every sibling of {expected_key!r} inside input. "
            "Copy only the single original key and its entire original value, including every field with an empty list. "
            "The other routing table entries must be absent."
        )
    if set(native_input.keys()) != {expected_key}:
        raise ValueError(f"Expected single top-level key {expected_key!r} for {task_id}")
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
