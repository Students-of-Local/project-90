from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

KEY_TO_TASK = {
    "dbt_exp": "std-dbt-exposures-lineage-yaml",
    "dbt_snap": "std-dbt-snapshot-strategy-yaml",
    "dbt_fresh": "std-dbt-source-freshness-yaml",
    "dbt_utest": "std-dbt-unit-test-yaml-gen",
    "dbt_mf": "std-dbt-metricflow-semantic-yaml",
    "odcs_lint": "std-odcs-data-contract-validate",
}

ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DOT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
DBT_IN_RE = re.compile(r"^(?:ref\('[A-Za-z_][A-Za-z0-9_]*'\)|source\('[A-Za-z_][A-Za-z0-9_]*',\s*'[A-Za-z_][A-Za-z0-9_]*'\))$")
LOCAL_RE = re.compile(r"^[A-Za-z0-9_%+-]+(?:\.[A-Za-z0-9_%+-]+)*$")
HOST_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
PERIODS = {"minute": 1, "hour": 60, "day": 1440}
YAML_RES = frozenset({"null", "true", "false", "on", "off", "yes", "no", "y", "n", "~"})
ODCS_TOP = frozenset({"apiVersion", "kind", "id", "version", "status", "name", "domain", "dataProduct", "tenant", "description", "schema", "slaProperties"})
ODCS_OBJ = frozenset({"name", "physicalName", "logicalType", "description", "businessName", "properties"})
ODCS_PROP = frozenset({"name", "physicalName", "physicalType", "logicalType", "description", "businessName", "primaryKey", "primaryKeyPosition", "unique", "required", "classification", "criticalDataElement", "partitioned", "partitionKeyPosition"})
ODCS_SLA = frozenset({"property", "value", "unit", "valueExt", "driver", "element"})
ODCS_LOGICAL = frozenset({"string", "date", "number", "integer", "object", "array", "boolean"})
INT32_MAX = (1 << 31) - 1


def _pnum(x: Any) -> bool:
    if type(x) is int:
        return x.bit_length() <= 350
    return type(x) is float and math.isfinite(x)


def _yk(s: str) -> str:
    return (f"'{s}'" if s.lower() in YAML_RES else s) if isinstance(s, str) else ""


def _loads(s: str) -> Any:
    def _bad(tok: str) -> Any:
        raise ValueError(f"bad {tok!r}")

    def _uniq(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in pairs:
            if k in d:
                raise ValueError(f"dup {k!r}")
            d[k] = v
        return d

    def _fin(x: Any) -> None:
        if isinstance(x, float) and not math.isfinite(x):
            raise ValueError("inf")
        if isinstance(x, dict):
            for v in x.values():
                _fin(v)
        elif isinstance(x, list):
            for v in x:
                _fin(v)

    obj = json.loads(s, parse_constant=_bad, object_pairs_hook=_uniq)
    _fin(obj)
    return obj


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _ok_email(s: str) -> bool:
    if not isinstance(s, str) or not s.isascii() or s.count("@") != 1:
        return False
    lp, dp = s.split("@", 1)
    if not lp or not dp or len(lp) > 64 or len(dp) > 253 or not LOCAL_RE.fullmatch(lp):
        return False
    lbs = dp.split(".")
    return len(lbs) >= 2 and bool(re.fullmatch(r"[A-Za-z]{2,}", lbs[-1])) and all(HOST_RE.fullmatch(x) for x in lbs)


def _ymail(s: str) -> str:
    return json.dumps(s) if (s and s[0] in "%&*!|>'\"@#,?:-{}[]") else s


def _ys(v: Any) -> str:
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
        if any(ord(c) < 32 or ord(c) == 127 for c in v):
            return json.dumps(v)
        return "'" + v.replace("'", "''") + "'"
    return json.dumps(v, ensure_ascii=True, separators=(",", ":"))


def _ok_cell(v: Any) -> bool:
    if v is None or type(v) is bool or _pnum(v):
        return True
    if isinstance(v, str):
        return v.isascii() and "\x00" not in v and all((ord(c) >= 32 and ord(c) != 127) or c in ("\n", "\t") for c in v)
    return False


def _chk_exp(p: Any) -> dict[str, Any]:
    tid = "std-dbt-exposures-lineage-yaml"
    out: dict[str, Any] = {"task_id": tid, "status": "invalid", "exposure_count": 0, "yaml": None, "errors": []}
    if not isinstance(p, dict) or set(p) != {"models", "sources", "exposures"} or not isinstance(p["models"], list) or not isinstance(p["sources"], list) or not isinstance(p["exposures"], list):
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    if not p["exposures"]:
        out["status"], out["errors"] = "needs_more_data", ["EMPTY_EXPOSURES"]
        return out
    errs: set[str] = set()
    mset, sset = set(), set()
    for m in p["models"]:
        if isinstance(m, str) and ID_RE.fullmatch(m):
            mset.add(m)
        else:
            errs.add("INVALID_MODEL_NAME")
    for s in p["sources"]:
        if isinstance(s, list) and len(s) == 2 and all(isinstance(x, str) and ID_RE.fullmatch(x) for x in s):
            sset.add((s[0], s[1]))
        else:
            errs.add("INVALID_SOURCE_PAIR")
    lines, seen = ["version: 2", "exposures:"], set()
    for e in p["exposures"]:
        if not isinstance(e, dict) or set(e) != {"name", "type", "maturity", "owner_name", "owner_email", "depends_on"}:
            errs.add("INVALID_EXPOSURE_SPEC")
            continue
        en, et, em, on, oe, deps = (e[k] for k in ("name", "type", "maturity", "owner_name", "owner_email", "depends_on"))
        if not isinstance(en, str) or not ID_RE.fullmatch(en):
            errs.add("INVALID_EXPOSURE_NAME")
            continue
        if en in seen:
            errs.add("DUPLICATE_EXPOSURE")
            continue
        seen.add(en)
        if not isinstance(et, str) or et not in {"dashboard", "notebook", "analysis", "ml", "application"}:
            errs.add("INVALID_EXPOSURE_TYPE")
        if not isinstance(em, str) or em not in {"high", "medium", "low"}:
            errs.add("INVALID_MATURITY")
        if not isinstance(on, str) or not on.strip() or not on.isascii() or "\x00" in on:
            errs.add("INVALID_OWNER")
        if not isinstance(oe, str) or not _ok_email(oe):
            errs.add("INVALID_OWNER_EMAIL")
        if not isinstance(deps, list) or not deps:
            errs.add("EMPTY_DEPENDS_ON")
            continue
        dlist = []
        for d in deps:
            if not isinstance(d, dict) or "kind" not in d:
                errs.add("INVALID_DEPENDENCY")
            elif d["kind"] == "ref" and set(d) == {"kind", "model"} and isinstance(d["model"], str):
                if d["model"] in mset:
                    dlist.append(f"ref('{d['model']}')")
                else:
                    errs.add("UNRESOLVED_REF")
            elif d["kind"] == "source" and set(d) == {"kind", "source", "table"} and isinstance(d["source"], str) and isinstance(d["table"], str):
                if (d["source"], d["table"]) in sset:
                    dlist.append(f"source('{d['source']}', '{d['table']}')")
                else:
                    errs.add("UNRESOLVED_SOURCE")
            else:
                errs.add("INVALID_DEPENDENCY")
        if not errs:
            lines.extend([f"  - name: {_yk(en)}", f"    type: {et}", f"    maturity: {em}", "    owner:", f"      name: {_ys(on.strip())}", f"      email: {_ymail(oe)}", "    depends_on:"])
            lines.extend(f'      - "{ds}"' for ds in dlist)
    if errs:
        out["errors"] = sorted(errs)
        return out
    out.update({"status": "valid", "exposure_count": len(seen), "yaml": "\n".join(lines)})
    return out


def _chk_snap(p: Any) -> dict[str, Any]:
    tid = "std-dbt-snapshot-strategy-yaml"
    out: dict[str, Any] = {"task_id": tid, "status": "invalid", "snapshot_name": None, "strategy": None, "yaml": None, "errors": []}
    allowed = {"name", "relation", "target_schema", "unique_key", "strategy", "updated_at", "check_cols", "invalidate_hard_deletes", "columns"}
    req = {"name", "relation", "target_schema", "unique_key", "strategy", "invalidate_hard_deletes", "columns"}
    if not isinstance(p, dict) or not set(p).issubset(allowed) or not req.issubset(p):
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    nm, rel, ts, uk, st, ihd, cols = (p[k] for k in ("name", "relation", "target_schema", "unique_key", "strategy", "invalidate_hard_deletes", "columns"))
    if not isinstance(nm, str) or not nm.strip() or not isinstance(cols, list) or not cols:
        out["status"], out["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return out
    errs: set[str] = set()
    if not ID_RE.fullmatch(nm):
        errs.add("INVALID_SNAPSHOT_NAME")
    if not isinstance(rel, str) or not DOT_RE.fullmatch(rel):
        errs.add("INVALID_RELATION")
    if not isinstance(ts, str) or not ID_RE.fullmatch(ts):
        errs.add("INVALID_TARGET_SCHEMA")
    if type(ihd) is not bool:
        errs.add("INVALID_BOOLEAN_FLAG")
    cset = set()
    for c in cols:
        if not isinstance(c, str) or not ID_RE.fullmatch(c):
            errs.add("INVALID_COLUMN")
        elif c in cset:
            errs.add("DUPLICATE_COLUMN")
        else:
            cset.add(c)
    if not isinstance(uk, str) or uk not in cset:
        errs.add("UNKNOWN_UNIQUE_KEY")
    extra = ""
    if st == "timestamp":
        if p.get("check_cols") is not None:
            errs.add("CONFLICTING_STRATEGY_FIELDS")
        ua = p.get("updated_at")
        if not isinstance(ua, str) or ua not in cset:
            errs.add("MISSING_OR_UNKNOWN_UPDATED_AT")
        else:
            extra = f"      updated_at: {_yk(ua)}"
    elif st == "check":
        if p.get("updated_at") is not None:
            errs.add("CONFLICTING_STRATEGY_FIELDS")
        cc = p.get("check_cols")
        if cc == "all":
            extra = "      check_cols: all"
        elif isinstance(cc, list) and cc and all(isinstance(x, str) and x in cset for x in cc) and len(set(cc)) == len(cc):
            extra = "      check_cols: [" + ", ".join(_yk(x) for x in cc) + "]"
        else:
            errs.add("INVALID_CHECK_COLS")
    else:
        errs.add("INVALID_STRATEGY")
    if errs:
        out.update({"snapshot_name": nm, "strategy": st if isinstance(st, str) else None, "errors": sorted(errs)})
        return out
    lines = ["snapshots:", f"  - name: {_yk(nm)}", f"    relation: {_yk(rel)}", "    config:", f"      target_schema: {_yk(ts)}", f"      unique_key: {_yk(uk)}", f"      strategy: {st}", extra, f"      invalidate_hard_deletes: {'true' if ihd else 'false'}"]
    out.update({"status": "valid", "snapshot_name": nm, "strategy": st, "yaml": "\n".join(lines)})
    return out


def _chk_fresh(p: Any) -> dict[str, Any]:
    tid = "std-dbt-source-freshness-yaml"
    out: dict[str, Any] = {"task_id": tid, "status": "invalid", "source_name": None, "table_count": 0, "yaml": None, "errors": []}
    if not isinstance(p, dict) or set(p) != {"source_name", "database", "schema", "tables"}:
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    sn, db, sc, tbls = p["source_name"], p["database"], p["schema"], p["tables"]
    if not isinstance(sn, str) or not sn.strip() or not isinstance(tbls, list) or not tbls:
        out["status"], out["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return out
    errs: set[str] = set()
    if not ID_RE.fullmatch(sn):
        errs.add("INVALID_SOURCE_NAME")
    if not isinstance(db, str) or not ID_RE.fullmatch(db):
        errs.add("INVALID_DATABASE")
    if not isinstance(sc, str) or not ID_RE.fullmatch(sc):
        errs.add("INVALID_SCHEMA")
    tlines, seen = [], set()
    for t in tbls:
        if not isinstance(t, dict) or set(t) != {"name", "loaded_at_field", "warn_after", "error_after"}:
            errs.add("INVALID_TABLE_SPEC")
            continue
        tn, lf, wa, ea = t["name"], t["loaded_at_field"], t["warn_after"], t["error_after"]
        if not isinstance(tn, str) or not ID_RE.fullmatch(tn):
            errs.add("INVALID_TABLE_NAME")
            continue
        if tn in seen:
            errs.add("DUPLICATE_TABLE")
            continue
        seen.add(tn)
        if not isinstance(lf, str) or not ID_RE.fullmatch(lf):
            errs.add("INVALID_LOADED_AT_FIELD")
        wm = em = None
        for tag, b in (("w", wa), ("e", ea)):
            if not isinstance(b, dict) or set(b) != {"count", "period"} or type(b["count"]) is not int or not (1 <= b["count"] <= INT32_MAX) or not isinstance(b["period"], str) or b["period"] not in PERIODS:
                errs.add("INVALID_FRESHNESS_BOUND")
            else:
                mins = b["count"] * PERIODS[b["period"]]
                if tag == "w":
                    wm = mins
                else:
                    em = mins
        if wm is not None and em is not None and wm >= em:
            errs.add("WARN_NOT_LESS_THAN_ERROR")
        if not errs and wm is not None and em is not None:
            tlines.extend([
                f"      - name: {_yk(tn)}",
                f"        loaded_at_field: {_yk(lf)}",
                "        freshness:",
                f"          warn_after: {{count: {wa['count']}, period: {wa['period']}}}",
                f"          error_after: {{count: {ea['count']}, period: {ea['period']}}}",
            ])
    if errs:
        out.update({"source_name": sn, "errors": sorted(errs)})
        return out
    lines = ["version: 2", "sources:", f"  - name: {_yk(sn)}", f"    database: {_yk(db)}", f"    schema: {_yk(sc)}", "    tables:", *tlines]
    out.update({"status": "valid", "source_name": sn, "table_count": len(seen), "yaml": "\n".join(lines)})
    return out


def _chk_utest(p: Any) -> dict[str, Any]:
    tid = "std-dbt-unit-test-yaml-gen"
    out: dict[str, Any] = {"task_id": tid, "status": "invalid", "model": None, "test_count": 0, "yaml": None, "errors": []}
    if not isinstance(p, dict) or set(p) != {"model", "output_columns", "upstream_schemas", "tests"}:
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    m, oc, us, ts = p["model"], p["output_columns"], p["upstream_schemas"], p["tests"]
    if not isinstance(m, str) or not m.strip() or not isinstance(oc, list) or not isinstance(us, dict) or not isinstance(ts, list) or not ts:
        out["status"], out["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return out
    errs: set[str] = set()
    if not ID_RE.fullmatch(m):
        errs.add("INVALID_MODEL_NAME")
    if not oc or not all(isinstance(c, str) and ID_RE.fullmatch(c) for c in oc) or len(set(oc)) != len(oc):
        errs.add("INVALID_OUTPUT_COLUMNS")
    oset = set(oc) if all(isinstance(c, str) for c in oc) else set()
    umap: dict[str, set[str]] = {}
    for k, v in us.items():
        if not isinstance(k, str) or not DBT_IN_RE.fullmatch(k.strip()) or not isinstance(v, list) or not v or not all(isinstance(c, str) and ID_RE.fullmatch(c) for c in v):
            errs.add("INVALID_UPSTREAM_SCHEMA")
        elif len(set(v)) != len(v):
            errs.add("DUPLICATE_UPSTREAM_COLUMN")
        else:
            umap[k.strip()] = set(v)
    lines, seen = ["unit_tests:"], set()
    for t in ts:
        if not isinstance(t, dict) or set(t) != {"name", "given", "expect_rows"}:
            errs.add("INVALID_TEST_SPEC")
            continue
        tn, gv, er = t["name"], t["given"], t["expect_rows"]
        if not isinstance(tn, str) or not ID_RE.fullmatch(tn):
            errs.add("INVALID_TEST_NAME")
            continue
        if tn in seen:
            errs.add("DUPLICATE_TEST_NAME")
            continue
        seen.add(tn)
        if not isinstance(gv, list) or not gv or not isinstance(er, list) or not er:
            errs.add("EMPTY_TEST_ROWS")
            continue
        lines.extend([f"  - name: {_yk(tn)}", f"    model: {_yk(m)}", "    given:"])
        sinps: set[str] = set()
        for g in gv:
            if not isinstance(g, dict) or set(g) != {"input", "rows"} or not isinstance(g["input"], str) or not isinstance(g["rows"], list):
                errs.add("INVALID_GIVEN_SPEC")
                continue
            inp = g["input"].strip()
            if inp not in umap:
                errs.add("UNKNOWN_UPSTREAM_INPUT")
                continue
            if inp in sinps:
                errs.add("DUPLICATE_GIVEN_INPUT")
                continue
            sinps.add(inp)
            lines.append(f'      - input: "{inp}"')
            if not g["rows"]:
                lines.append("        rows: []")
            else:
                lines.append("        rows:")
                for row in g["rows"]:
                    if not isinstance(row, dict) or not row or not set(row).issubset(umap[inp]):
                        errs.add("UNKNOWN_GIVEN_COLUMN")
                        continue
                    if not all(_ok_cell(v) for v in row.values()):
                        errs.add("INVALID_ROW_VALUE")
                        continue
                    lines.append("          - {" + ", ".join(f"{_yk(k)}: {_ys(row[k])}" for k in sorted(row)) + "}")
        if umap and sinps != set(umap.keys()):
            errs.add("MISSING_UPSTREAM_FIXTURE")
        lines.extend(["    expect:", "      rows:"])
        for row in er:
            if not isinstance(row, dict) or not row or not set(row).issubset(oset):
                errs.add("UNKNOWN_EXPECT_COLUMN")
                continue
            if not all(_ok_cell(v) for v in row.values()):
                errs.add("INVALID_ROW_VALUE")
                continue
            lines.append("        - {" + ", ".join(f"{_yk(k)}: {_ys(row[k])}" for k in sorted(row)) + "}")
    if errs:
        out.update({"model": m, "errors": sorted(errs)})
        return out
    out.update({"status": "valid", "model": m, "test_count": len(seen), "yaml": "\n".join(lines)})
    return out


def _chk_mf(p: Any) -> dict[str, Any]:
    tid = "std-dbt-metricflow-semantic-yaml"
    out: dict[str, Any] = {"task_id": tid, "status": "invalid", "semantic_model": None, "metric_count": 0, "yaml": None, "errors": []}
    req = {"name", "model", "columns", "entities", "dimensions", "measures", "metrics"}
    if not isinstance(p, dict) or set(p) != req:
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    nm, md, cols, ents, dims, meas, mets = (p[k] for k in ("name", "model", "columns", "entities", "dimensions", "measures", "metrics"))
    if not isinstance(nm, str) or not nm.strip() or not isinstance(cols, list) or not cols or not isinstance(ents, list) or not isinstance(dims, list) or not isinstance(meas, list) or not isinstance(mets, list):
        out["status"], out["errors"] = "needs_more_data", ["EMPTY_SPEC"]
        return out
    errs: set[str] = set()
    if not ID_RE.fullmatch(nm):
        errs.add("INVALID_SEMANTIC_MODEL_NAME")
    if not isinstance(md, str) or not ID_RE.fullmatch(md):
        errs.add("INVALID_MODEL_NAME")
    if not all(isinstance(c, str) and ID_RE.fullmatch(c) for c in cols) or len(set(cols)) != len(cols):
        errs.add("INVALID_COLUMNS")
    cset = set(cols) if all(isinstance(c, str) for c in cols) else set()
    lines = ["semantic_models:", f"  - name: {_yk(nm)}", f'    model: "ref(\'{md}\')"', "    entities:"]
    pcnt, se = 0, set()
    for e in ents:
        if not isinstance(e, dict) or set(e) != {"name", "type", "expr"} or not isinstance(e["name"], str) or not ID_RE.fullmatch(e["name"]) or not isinstance(e["type"], str) or e["type"] not in {"primary", "foreign", "unique"} or not isinstance(e["expr"], str) or e["expr"] not in cset:
            errs.add("INVALID_ENTITY")
            continue
        if e["name"] in se:
            errs.add("DUPLICATE_ENTITY")
            continue
        se.add(e["name"])
        pcnt += 1 if e["type"] == "primary" else 0
        lines.extend([f"      - name: {_yk(e['name'])}", f"        type: {e['type']}", f"        expr: {_yk(e['expr'])}"])
    if pcnt != 1:
        errs.add("INVALID_PRIMARY_ENTITY_COUNT")
    lines.append("    dimensions:")
    tcnt, sd = 0, set()
    for d in dims:
        if not isinstance(d, dict) or not set(d).issubset({"name", "type", "expr", "granularity"}) or not {"name", "type", "expr"}.issubset(d) or not isinstance(d["name"], str) or not ID_RE.fullmatch(d["name"]) or not isinstance(d["type"], str) or d["type"] not in {"time", "categorical"} or not isinstance(d["expr"], str) or d["expr"] not in cset:
            errs.add("INVALID_DIMENSION")
            continue
        if d["name"] in sd:
            errs.add("DUPLICATE_DIMENSION")
            continue
        sd.add(d["name"])
        lines.extend([f"      - name: {_yk(d['name'])}", f"        type: {d['type']}", f"        expr: {_yk(d['expr'])}"])
        if d["type"] == "time":
            gr = d.get("granularity")
            if not isinstance(gr, str) or gr not in {"day", "week", "month", "quarter", "year"}:
                errs.add("INVALID_TIME_GRANULARITY")
            else:
                tcnt += 1
                lines.append(f"        type_params: {{time_granularity: {gr}}}")
        elif d.get("granularity") is not None:
            errs.add("INVALID_TIME_GRANULARITY")
    if tcnt < 1:
        errs.add("MISSING_TIME_DIMENSION")
    lines.append("    measures:")
    ms = set()
    for m in meas:
        if not isinstance(m, dict) or set(m) != {"name", "agg", "expr"} or not isinstance(m["name"], str) or not ID_RE.fullmatch(m["name"]) or not isinstance(m["agg"], str) or m["agg"] not in {"sum", "count", "count_distinct", "average", "min", "max"} or not isinstance(m["expr"], str) or m["expr"] not in cset:
            errs.add("INVALID_MEASURE")
            continue
        if m["name"] in ms:
            errs.add("DUPLICATE_MEASURE")
            continue
        ms.add(m["name"])
        lines.extend([f"      - name: {_yk(m['name'])}", f"        agg: {m['agg']}", f"        expr: {_yk(m['expr'])}"])
    if not ms:
        errs.add("MISSING_MEASURES")
    lines.append("metrics:")
    sm = set()
    if not mets:
        errs.add("MISSING_METRICS")
    for mt in mets:
        if not isinstance(mt, dict) or "name" not in mt or "type" not in mt or not isinstance(mt["name"], str) or not ID_RE.fullmatch(mt["name"]):
            errs.add("INVALID_METRIC")
            continue
        if mt["name"] in sm:
            errs.add("DUPLICATE_METRIC")
            continue
        if mt["type"] == "simple":
            if set(mt) != {"name", "type", "measure"} or not isinstance(mt["measure"], str) or mt["measure"] not in ms:
                errs.add("UNKNOWN_MEASURE_REF")
                continue
            sm.add(mt["name"])
            lines.extend([f"  - name: {_yk(mt['name'])}", "    type: simple", f"    type_params: {{measure: {_yk(mt['measure'])}}}"])
        elif mt["type"] == "ratio":
            if set(mt) != {"name", "type", "numerator", "denominator"} or not isinstance(mt["numerator"], str) or not isinstance(mt["denominator"], str) or mt["numerator"] not in sm or mt["denominator"] not in sm:
                errs.add("UNKNOWN_METRIC_REF")
                continue
            sm.add(mt["name"])
            lines.extend([f"  - name: {_yk(mt['name'])}", "    type: ratio", f"    type_params: {{numerator: {_yk(mt['numerator'])}, denominator: {_yk(mt['denominator'])}}}"])
        else:
            errs.add("INVALID_METRIC_TYPE")
    if errs:
        out.update({"semantic_model": nm, "errors": sorted(errs)})
        return out
    out.update({"status": "valid", "semantic_model": nm, "metric_count": len(sm), "yaml": "\n".join(lines)})
    return out


def _chk_odcs(p: Any) -> dict[str, Any]:
    tid = "std-odcs-data-contract-validate"
    out: dict[str, Any] = {
        "task_id": tid, "status": "invalid", "contract_id": None, "api_version": None,
        "dataset_count": 0, "primary_keys": {}, "pii_columns": [], "sla_count": 0, "errors": [],
    }
    if not isinstance(p, dict) or set(p) != {"contract"} or not isinstance(p["contract"], dict) or not p["contract"]:
        out["status"], out["errors"] = "needs_more_data", ["BAD_SPEC"]
        return out
    c = p["contract"]
    errs: set[str] = set()
    if not set(c).issubset(ODCS_TOP):
        errs.add("UNKNOWN_FIELD")
    text_keys = {"name", "domain", "dataProduct", "tenant"}
    if not all(type(c[k]) is str for k in text_keys.intersection(c)):
        errs.add("INVALID_METADATA")
    if "description" in c:
        desc = c["description"]
        if type(desc) is not dict or any(
            k not in ("usage", "limitations", "purpose") or type(v) is not str
            for k, v in desc.items()
        ):
            errs.add("INVALID_METADATA")
    av = c.get("apiVersion")
    if not isinstance(av, str) or av not in {"v3.0.0", "v3.0.1", "v3.0.2"}:
        errs.add("INVALID_API_VERSION")
    if c.get("kind") != "DataContract":
        errs.add("INVALID_KIND")
    cid = c.get("id")
    if not isinstance(cid, str) or not cid.strip() or not cid.isascii():
        errs.add("MISSING_CONTRACT_ID")
        cid_o = None
    else:
        cid_o = cid.strip()
    if not isinstance(c.get("version"), str) or not re.fullmatch(r"\d+\.\d+\.\d+", c["version"]):
        errs.add("INVALID_VERSION")
    if not isinstance(c.get("status"), str) or c.get("status") not in {"proposed", "draft", "active", "deprecated", "retired"}:
        errs.add("INVALID_STATUS")
    sch = c.get("schema")
    pks, piis, dseen = {}, [], set()
    if not isinstance(sch, list) or not sch:
        errs.add("MISSING_SCHEMA")
    else:
        for obj in sch:
            if not isinstance(obj, dict):
                errs.add("INVALID_SCHEMA_OBJECT")
                continue
            if not set(obj).issubset(ODCS_OBJ):
                errs.add("UNKNOWN_FIELD")
            labels = {"description", "businessName", "physicalName"}
            if not all(type(obj[k]) is str for k in labels.intersection(obj)):
                errs.add("INVALID_METADATA")
            if "logicalType" in obj and obj["logicalType"] != "object":
                errs.add("INVALID_SCHEMA_OBJECT")
            if not isinstance(obj.get("name"), str) or not ID_RE.fullmatch(obj["name"]) or not isinstance(obj.get("properties"), list) or not obj["properties"]:
                errs.add("INVALID_SCHEMA_OBJECT")
                continue
            on = obj["name"]
            if on in dseen:
                errs.add("DUPLICATE_SCHEMA_OBJECT")
                continue
            dseen.add(on)
            opks, pseen = [], set()
            for pr in obj["properties"]:
                if not isinstance(pr, dict):
                    errs.add("INVALID_PROPERTY")
                    continue
                if not set(pr).issubset(ODCS_PROP):
                    errs.add("UNKNOWN_FIELD")
                if not all(type(pr[k]) is str for k in labels.intersection(pr)):
                    errs.add("INVALID_METADATA")
                if not isinstance(pr.get("name"), str) or not ID_RE.fullmatch(pr["name"]) or not isinstance(pr.get("physicalType"), str) or not pr["physicalType"].strip():
                    errs.add("INVALID_PROPERTY")
                    continue
                pn = pr["name"]
                if pn in pseen:
                    errs.add("DUPLICATE_PROPERTY")
                    continue
                pseen.add(pn)
                for bk in ("primaryKey", "unique", "required", "criticalDataElement", "partitioned"):
                    if bk in pr and type(pr[bk]) is not bool:
                        errs.add("INVALID_CONSTRAINT_FLAG")
                for pk_pos in ("primaryKeyPosition", "partitionKeyPosition"):
                    if pk_pos in pr and (type(pr[pk_pos]) is not int or pr[pk_pos] < 1 or pr[pk_pos].bit_length() > 64):
                        errs.add("INVALID_KEY_POSITION")
                if "logicalType" in pr and (not isinstance(pr["logicalType"], str) or pr["logicalType"] not in ODCS_LOGICAL):
                    errs.add("INVALID_LOGICAL_TYPE")
                if pr.get("primaryKey") is True:
                    opks.append(pn)
                cls = pr.get("classification")
                if "classification" in pr:
                    if not isinstance(cls, str) or cls not in {"public", "internal", "confidential", "restricted"}:
                        errs.add("INVALID_CLASSIFICATION")
                    elif cls in ("confidential", "restricted"):
                        piis.append(f"{on}.{pn}")
            if not opks:
                errs.add("MISSING_PRIMARY_KEY")
            pks[on] = opks
    slas = c.get("slaProperties", [])
    scnt = 0
    if not isinstance(slas, list):
        errs.add("INVALID_SLA")
    else:
        for sl in slas:
            if not isinstance(sl, dict) or not set(sl).issubset(ODCS_SLA) or not {"property", "value", "unit"}.issubset(sl) or not isinstance(sl["property"], str) or not sl["property"].strip() or not _pnum(sl["value"]) or sl["value"] <= 0 or not isinstance(sl["unit"], str) or sl["unit"] not in {"seconds", "minutes", "hours", "days", "percent", "ms"}:
                errs.add("INVALID_SLA")
            elif (type(sl.get("element", "")) is not str or type(sl.get("driver", "")) is not str
                  or type(sl.get("valueExt")) not in (str, bool, int, float, type(None))):
                errs.add("INVALID_SLA")
            else:
                scnt += 1
    el = sorted(errs)
    out.update({
        "status": "valid" if not el else "invalid",
        "contract_id": cid_o, "api_version": av if isinstance(av, str) else None,
        "dataset_count": len(dseen), "primary_keys": pks, "pii_columns": sorted(piis),
        "sla_count": scnt, "errors": el,
    })
    return out


def check_output(mode: str, case: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        actual = _loads(output_text)
    except Exception as exc:
        return False, f"FIX: Output must be strict JSON ({exc})."
    if not isinstance(actual, dict):
        return False, "FIX: Output must be a JSON object."
    raw_in = case.get("input")
    if not isinstance(raw_in, str):
        return False, "FIX: Missing case input."
    try:
        pin = _loads(raw_in)
    except Exception:
        return False, "FIX: Invalid case input JSON."
    if not isinstance(pin, dict) or len(pin) != 1:
        return False, "FIX: Case input must have one top-level key."
    top = next(iter(pin))
    tid = KEY_TO_TASK.get(top)
    if tid is None:
        return False, "FIX: Unknown task key in input."
    verifiers = {
        "std-dbt-exposures-lineage-yaml": _chk_exp,
        "std-dbt-snapshot-strategy-yaml": _chk_snap,
        "std-dbt-source-freshness-yaml": _chk_fresh,
        "std-dbt-unit-test-yaml-gen": _chk_utest,
        "std-dbt-metricflow-semantic-yaml": _chk_mf,
        "std-odcs-data-contract-validate": _chk_odcs,
    }
    ok_rt = _eq(actual, verifiers[tid](pin[top]))
    msg_rt = (
        "PASS"
        if ok_rt
        else "FIX: Output does not match the input payload. Return one JSON object with exact keys task_id and input matching the table, copying the complete original JSON object into input verbatim."
    )
    if mode == "grade":
        expected = case.get("expected")
        if not ok_rt or (expected is not None and not _eq(actual, expected)):
            return False, "FIX: Graded output does not match expected result."
        return True, "PASS"
    if mode == "runtime":
        return ok_rt, msg_rt
    return False, "FIX: Unknown check mode."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    ok, msg = check_output(args.phase, case, out)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
