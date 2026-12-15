#!/usr/bin/env python3
"""Deterministic renderer for SQL Engineering, Schema DDL, Execution Plan & Query Audit Suite (15 standards)."""
from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal
import json
import math
import re
import sys
from typing import Any, Callable

TASKS = (
    "std-sql-postgres-explain-json-diff",
    "std-sql-table-dependency-order",
    "std-sql-foreign-key-cascade-audit",
    "std-sql-deadlock-lock-order-audit",
    "std-sql-select-star-expand",
    "std-sql-ddl-to-arrow-schema",
    "std-sql-ddl-to-rust-serde-struct",
    "std-sql-sqlite-strict-table-ddl",
    "std-sql-check-constraint-synth",
    "std-sql-postgres-partition-ddl",
    "std-sql-postgres-rls-policy-gen",
    "std-sql-postgres-gin-gist-index",
    "std-sql-null-three-valued-audit",
    "std-sql-float-money-decimal-fix",
    "std-sql-timestamp-tz-audit",
)
TASK_SET = frozenset(TASKS)
IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\Z")
RUST_NON_RAW = frozenset({"crate", "self", "Self", "super"})
RUST_KEYWORDS = frozenset({
    "as", "break", "const", "continue", "crate", "else", "enum", "extern", "false", "fn", "for",
    "if", "impl", "in", "let", "loop", "match", "mod", "move", "mut", "pub", "ref", "return",
    "self", "Self", "static", "struct", "super", "trait", "true", "type", "unsafe", "use",
    "where", "while", "async", "await", "dyn", "abstract", "become", "box", "do", "final",
    "macro", "override", "priv", "try", "typeof", "unsized", "virtual", "yield",
})
TABLE_CONSTRAINT_RE = re.compile(r"^(?:CONSTRAINT\b|PRIMARY\s+KEY\b|FOREIGN\s+KEY\b|UNIQUE\b|CHECK\s*\()", re.I)


def _deny(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _nd(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate JSON key {k!r}")
        out[k] = v
    return out


def _sloads(raw: str) -> Any:
    return json.loads(raw, parse_constant=_deny, object_pairs_hook=_nd)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _r(val: float, ndigits: int = 4) -> float:
    out = round(float(val), ndigits)
    return 0.0 if out == 0.0 else out


# ---- SQL lexical scanner (preserves string literals & strips comments safely) ----

def _tokenize_sql_segments(sql: str) -> list[tuple[str, str]]:
    """Split SQL into tagged segments: ('code'|'sq'|'dq'|'comment', text)."""
    segs: list[tuple[str, str]] = []
    n = len(sql)
    i = 0
    buf: list[str] = []

    def flush_code() -> None:
        if buf:
            segs.append(("code", "".join(buf)))
            buf.clear()

    while i < n:
        ch = sql[i]
        if ch == "$" and (tag := re.compile(r"\$(?:[A-Za-z_]\w*)?\$", re.ASCII).match(sql, i)):
            flush_code()
            delim = tag.group()
            close = sql.find(delim, tag.end())
            j = n if close < 0 else close + len(delim)
            segs.append(("sq", sql[i:j]))
            i = j
        elif ch == "'":
            flush_code()
            j = i + 1
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            segs.append(("sq", sql[i:j]))
            i = j
        elif ch == '"':
            flush_code()
            j = i + 1
            while j < n:
                if sql[j] == '"':
                    if j + 1 < n and sql[j + 1] == '"':
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            segs.append(("dq", sql[i:j]))
            i = j
        elif ch == "-" and i + 1 < n and sql[i + 1] == "-":
            flush_code()
            j = sql.find("\n", i + 2)
            j = n if j == -1 else j + 1
            segs.append(("comment", sql[i:j]))
            i = j
        elif ch == "/" and i + 1 < n and sql[i + 1] == "*":
            flush_code()
            depth, j = 1, i + 2
            while j < n and depth:
                if sql.startswith("/*", j):
                    depth += 1
                    j += 2
                elif sql.startswith("*/", j):
                    depth -= 1
                    j += 2
                else:
                    j += 1
            segs.append(("comment", sql[i:j]))
            i = j
        else:
            buf.append(ch)
            i += 1
    flush_code()
    return segs


def _sql_structure(sql: str) -> str:
    return "".join(txt if kind == "code" else " " * len(txt) for kind, txt in _tokenize_sql_segments(sql))


def _strip_sql_comments(sql: str) -> str:
    return "".join((" " if kind == "comment" else txt) for kind, txt in _tokenize_sql_segments(sql))


def _transform_sql_code(sql: str, fn: Callable[[str], str]) -> str:
    return "".join((fn(txt) if kind == "code" else txt) for kind, txt in _tokenize_sql_segments(sql))


def _split_top_level(text: str, sep: str = ",") -> list[str]:
    masked = _sql_structure(text)
    parts: list[str] = []
    depth = 0
    start = 0
    for i, ch in enumerate(masked):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == sep and depth == 0:
            part = text[start:i].strip()
            if part:
                parts.append(part)
            start = i + 1
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_create_tables(ddl_raw: str) -> list[dict[str, Any]] | None:
    ddl = _strip_sql_comments(ddl_raw)
    tables: list[dict[str, Any]] = []
    pat = re.compile(r"CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s*\(", re.I)
    masked = _sql_structure(ddl)
    pos = 0
    while True:
        m = pat.search(masked, pos)
        if not m:
            break
        start_pos = m.start()
        if_not_exists = bool(m.group(1))
        tname = m.group(2).lower()
        start = m.end()
        depth = 1
        i = start
        while i < len(masked) and depth > 0:
            c = masked[i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            i += 1
        if depth != 0:
            return None
        body = ddl[start : i - 1]
        end_pos = i
        pos = i
        cols: list[dict[str, Any]] = []
        fks: list[dict[str, Any]] = []
        pks: list[str] = []
        uniques: list[list[str]] = []
        table_constraints: list[str] = []
        for item in _split_top_level(body, ","):
            if not item:
                continue
            item_struct = _sql_structure(item)
            if TABLE_CONSTRAINT_RE.match(item_struct.lstrip()):
                table_constraints.append(item.strip())
                mpk = re.search(r"\bPRIMARY\s+KEY\s*\(([^)]+)\)", item_struct, re.I)
                if mpk:
                    pks.extend(c.strip().lower() for c in mpk.group(1).split(",") if c.strip())
                muq = re.search(r"\bUNIQUE\s*\(([^)]+)\)", item_struct, re.I)
                if muq:
                    ucols = [c.strip().lower() for c in muq.group(1).split(",") if c.strip()]
                    if ucols:
                        uniques.append(ucols)
                mfk = re.search(r"\bFOREIGN\s+KEY\s*\(([^)]+)\)\s+REFERENCES\s+([A-Za-z_][A-Za-z0-9_.]*)(?:\s*\(([^)]+)\))?(.*)", item_struct, re.I)
                if mfk:
                    fk_cols = [c.strip().lower() for c in mfk.group(1).split(",") if c.strip()]
                    ref_tbl = mfk.group(2).lower()
                    tail = mfk.group(4) or ""
                    fks.append({"columns": fk_cols, "ref_table": ref_tbl, "on_delete_cascade": bool(re.search(r"ON\s+DELETE\s+CASCADE", tail, re.I))})
                continue
            mc = re.match(
                r"([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z0-9_]+(?:\s*\([^)]*\))?(?:\s+PRECISION|\s+WITH\s+TIME\s+ZONE|\s+WITHOUT\s+TIME\s+ZONE)?(?:\s*\[\])*)(.*)",
                item,
                re.I | re.S,
            )
            if not mc:
                return None
            cname = mc.group(1).lower()
            ctype = re.sub(r"\s+", " ", mc.group(2).strip()).upper()
            rest = mc.group(3) or ""
            if any(col["name"] == cname for col in cols):
                return None
            structural = _sql_structure(rest)
            not_null = bool(re.search(r"\bNOT\s+NULL\b|\bPRIMARY\s+KEY\b", structural, re.I))
            if re.search(r"\bPRIMARY\s+KEY\b", structural, re.I):
                pks.append(cname)
            if re.search(r"\bUNIQUE\b", structural, re.I):
                uniques.append([cname])
            mref = re.search(r"\bREFERENCES\s+([A-Za-z_][A-Za-z0-9_.]*)(?:\s*\(([^)]+)\))?(.*)", structural, re.I)
            if mref:
                fks.append({"columns": [cname], "ref_table": mref.group(1).lower(), "on_delete_cascade": bool(re.search(r"ON\s+DELETE\s+CASCADE", mref.group(3) or "", re.I))})
            cols.append({"name": cname, "type": ctype, "not_null": not_null, "rest": rest.strip()})
        # Apply table-level PRIMARY KEY non-nullability to every referenced column
        pk_set = set(pks)
        for c in cols:
            if c["name"] in pk_set:
                c["not_null"] = True
        tables.append({
            "name": tname,
            "columns": cols,
            "fks": fks,
            "pks": pks,
            "uniques": uniques,
            "table_constraints": table_constraints,
            "start_pos": start_pos,
            "end_pos": end_pos,
            "if_not_exists": if_not_exists,
        })
    return tables


def _detect(raw: str) -> str | None:
    s = raw.strip()
    if not s.startswith("{"):
        return None
    try:
        d = _sloads(s)
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    ks = set(d.keys())
    matches = []
    if "plan_before" in ks or "plan_after" in ks:
        matches.append("std-sql-postgres-explain-json-diff")
    if "dep_ddl" in ks:
        matches.append("std-sql-table-dependency-order")
    if "fk_audit_ddl" in ks:
        matches.append("std-sql-foreign-key-cascade-audit")
    if "tx_blocks" in ks:
        matches.append("std-sql-deadlock-lock-order-audit")
    if "star_sql" in ks or "schema_ddl" in ks:
        matches.append("std-sql-select-star-expand")
    if "arrow_ddl" in ks:
        matches.append("std-sql-ddl-to-arrow-schema")
    if "rust_ddl" in ks:
        matches.append("std-sql-ddl-to-rust-serde-struct")
    if "sqlite_loose_ddl" in ks:
        matches.append("std-sql-sqlite-strict-table-ddl")
    if "check_rules" in ks:
        matches.append("std-sql-check-constraint-synth")
    if "partition_spec" in ks:
        matches.append("std-sql-postgres-partition-ddl")
    if "rls_spec" in ks:
        matches.append("std-sql-postgres-rls-policy-gen")
    if "index_predicates" in ks:
        matches.append("std-sql-postgres-gin-gist-index")
    if "null_audit_sql" in ks:
        matches.append("std-sql-null-three-valued-audit")
    if "money_audit_sql" in ks:
        matches.append("std-sql-float-money-decimal-fix")
    if "tz_audit_sql" in ks:
        matches.append("std-sql-timestamp-tz-audit")
    if len(matches) == 1:
        return matches[0]
    return None


# ---- 16 SQL evaluators ----

def _validate_and_collect_scans(node: Any, scans: list[dict[str, str]]) -> bool:
    if not isinstance(node, dict) or not isinstance(node.get("Node Type"), str):
        return False
    ntype = node["Node Type"]
    if not ntype.strip():
        return False
    if "Scan" in ntype and "Relation Name" in node:
        rel = node["Relation Name"]
        if not isinstance(rel, str) or not rel.strip():
            return False
        if any(scan["relation"] == rel for scan in scans):
            return False
        scans.append({"relation": rel, "node_type": ntype})
    for field in ("Shared Hit Blocks", "Shared Read Blocks", "Temp Read Blocks", "Temp Written Blocks"):
        if field in node:
            v = node[field]
            if not _is_int(v) or v < 0:
                return False
    if "Plans" in node:
        children = node["Plans"]
        if not isinstance(children, list):
            return False
        for ch in children:
            if not _validate_and_collect_scans(ch, scans):
                return False
    return True


def _extract_pg_plan(doc: Any) -> dict[str, Any] | None:
    if isinstance(doc, list):
        if len(doc) != 1 or not isinstance(doc[0], dict):
            return None
        doc = doc[0]
    if not isinstance(doc, dict) or "Plan" not in doc:
        return None
    root = doc["Plan"]
    if not isinstance(root, dict):
        return None
    exec_ms = doc.get("Execution Time", root.get("Actual Total Time"))
    if not _is_num(exec_ms) or float(exec_ms) < 0:
        return None
    scans: list[dict[str, str]] = []
    if not _validate_and_collect_scans(root, scans):
        return None
    # PostgreSQL EXPLAIN BUFFERS counters on parent nodes are inclusive of children;
    # use the root Plan node's inclusive counters to avoid double counting.
    shared_hits = int(root.get("Shared Hit Blocks", 0))
    shared_reads = int(root.get("Shared Read Blocks", 0))
    temp_read = int(root.get("Temp Read Blocks", 0))
    temp_written = int(root.get("Temp Written Blocks", 0))
    return {
        "total_ms": float(exec_ms),
        "shared_hits": shared_hits,
        "shared_reads": shared_reads,
        "temp_spill_bytes": (temp_read + temp_written) * 8192,
        "scans": sorted(scans, key=lambda s: (s["relation"], s["node_type"])),
    }


def _t_explain_diff(raw: str) -> dict[str, Any]:
    tid = "std-sql-postgres-explain-json-diff"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    pb, pa = d.get("plan_before"), d.get("plan_after")
    if pb is None or pa is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_PLAN"}
    b, a = _extract_pg_plan(pb), _extract_pg_plan(pa)
    if b is None or a is None:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_EXPLAIN_PLAN"}
    b_map = {s["relation"]: s["node_type"] for s in b["scans"]}
    a_map = {s["relation"]: s["node_type"] for s in a["scans"]}
    scan_changes = []
    for rel in sorted(set(b_map) | set(a_map)):
        if b_map.get(rel) != a_map.get(rel):
            scan_changes.append({"relation": rel, "before": b_map.get(rel), "after": a_map.get(rel)})
    return {
        "task_id": tid, "status": "valid",
        "total_time_ms_delta": _r(a["total_ms"] - b["total_ms"]),
        "shared_hit_blocks_delta": a["shared_hits"] - b["shared_hits"],
        "shared_read_blocks_delta": a["shared_reads"] - b["shared_reads"],
        "temp_spill_bytes_delta": a["temp_spill_bytes"] - b["temp_spill_bytes"],
        "scan_node_changes": scan_changes,
    }


def _t_dep_order(raw: str) -> dict[str, Any]:
    tid = "std-sql-table-dependency-order"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("dep_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    ddl_raw = d["dep_ddl"]
    if not isinstance(ddl_raw, str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    ddl = _sql_structure(ddl_raw)
    tables = _parse_create_tables(ddl)
    if tables is None:
        return {"task_id": tid, "status": "invalid", "error": "UNBALANCED_DDL"}
    nodes: dict[str, set[str]] = {}
    for t in tables:
        if t["name"] in nodes:
            return {"task_id": tid, "status": "invalid", "error": "DUPLICATE_DECLARATION"}
        nodes[t["name"]] = set()
        for fk in t["fks"]:
            if fk["ref_table"] != t["name"]:
                nodes[t["name"]].add(fk["ref_table"])
    view_end_re = re.compile(r"\b(?:WHERE|GROUP\s+BY|HAVING|ORDER\s+BY|LIMIT|FETCH|OFFSET|FOR|UNION|EXCEPT|INTERSECT)\b|;", re.I)
    view_spans: list[tuple[int, int]] = []
    for mv in re.finditer(r"CREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+([A-Za-z_][A-Za-z0-9_.]*)(?:\s*\([^)]*\))?\s+AS\s+([^;]+)", ddl, re.I):
        view_spans.append((mv.start(), mv.end()))
        body = mv.group(2)
        for mfrom in re.finditer(r"\bFROM\b", body, re.I):
            seg = body[mfrom.end():]
            depth = 0
            comma_in_from = False
            i = 0
            while i < len(seg):
                ch = seg[i]
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    if depth == 0:
                        break
                    depth -= 1
                elif depth == 0:
                    if ch == ",":
                        comma_in_from = True
                        break
                    if view_end_re.match(seg, i):
                        break
                i += 1
            if comma_in_from:
                return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_VIEW_SOURCE"}
        vname = mv.group(1).lower()
        if vname in nodes:
            return {"task_id": tid, "status": "invalid", "error": "DUPLICATE_DECLARATION"}
        refs = {m.group(1).lower() for m in re.finditer(r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_.]*)", body, re.I) if m.group(1).lower() != vname}
        nodes[vname] = refs
    rem_chars = list(ddl)
    for s_idx, e_idx in [(t["start_pos"], t["end_pos"]) for t in tables] + view_spans:
        for k in range(s_idx, min(e_idx, len(rem_chars))):
            rem_chars[k] = " "
    if re.search(r"\bCREATE\b", "".join(rem_chars), re.I):
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    if not nodes:
        return {"task_id": tid, "status": "needs_more_data", "error": "NO_CREATE_STATEMENTS"}
    for n, deps in nodes.items():
        if deps - set(nodes.keys()):
            return {"task_id": tid, "status": "invalid", "error": "UNDECLARED_DEPENDENCY"}
    indeg = {n: len(deps) for n, deps in nodes.items()}
    rev: dict[str, list[str]] = {n: [] for n in nodes}
    for n, deps in nodes.items():
        for dep in deps:
            rev[dep].append(n)
    ready = sorted(n for n, deg in indeg.items() if deg == 0)
    order: list[str] = []
    while ready:
        cur = ready.pop(0)
        order.append(cur)
        for nxt in sorted(rev[cur]):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                ready.append(nxt)
                ready.sort()
    if len(order) != len(nodes):
        return {"task_id": tid, "status": "invalid", "error": "DEPENDENCY_CYCLE"}
    return {"task_id": tid, "status": "valid", "create_order": order, "drop_order": list(reversed(order))}


def _t_fk_audit(raw: str) -> dict[str, Any]:
    tid = "std-sql-foreign-key-cascade-audit"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("fk_audit_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    ddl_raw = d["fk_audit_ddl"]
    if not isinstance(ddl_raw, str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    ddl = _sql_structure(ddl_raw)
    tables = _parse_create_tables(ddl)
    if tables is None or not tables:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    idx_prefixes: dict[str, list[list[str]]] = {
        t["name"]: (([t["pks"]] if t["pks"] else []) + list(t.get("uniques", []))) for t in tables
    }
    for mi in re.finditer(
        r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?(?:[A-Za-z_][A-Za-z0-9_]*\s+)?ON\s+(?:ONLY\s+)?([A-Za-z_][A-Za-z0-9_.]*)(?:\s+USING\s+[A-Za-z_][A-Za-z0-9_]*)?\s*\(([^)]+)\)",
        ddl,
        re.I,
    ):
        if re.match(r"\s*WHERE\b", ddl[mi.end():], re.I):
            continue
        tbl = mi.group(1).lower()
        cols = [c.strip().split()[0].lower() for c in mi.group(2).split(",") if c.strip()]
        idx_prefixes.setdefault(tbl, []).append(cols)
    unindexed: list[dict[str, Any]] = []
    cascades: list[dict[str, Any]] = []
    edges: dict[str, set[str]] = {t["name"]: set() for t in tables}
    for t in tables:
        for fk in t["fks"]:
            fc = fk["columns"]
            edges[t["name"]].add(fk["ref_table"])
            covered = any(len(ix) >= len(fc) and ix[: len(fc)] == fc for ix in idx_prefixes.get(t["name"], []))
            if not covered:
                unindexed.append({"table": t["name"], "columns": fc, "ref_table": fk["ref_table"]})
            if fk["on_delete_cascade"]:
                cascades.append({"table": t["name"], "columns": fc, "ref_table": fk["ref_table"]})
    # Tarjan's SCC in O(V+E) + bounded BFS per SCC vertex (O(V*(V+E)) worst case)
    index_counter = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: set[str] = set()
    tstack: list[str] = []
    sccs: list[set[str]] = []
    for root in sorted(edges):
        if root in indices:
            continue
        call_stack: list[tuple[str, list[str], int]] = [(root, sorted(v for v in edges[root] if v in edges), 0)]
        indices[root] = lowlink[root] = index_counter
        index_counter += 1
        tstack.append(root)
        on_stack.add(root)
        while call_stack:
            v, nbrs, ni = call_stack[-1]
            if ni < len(nbrs):
                w = nbrs[ni]
                call_stack[-1] = (v, nbrs, ni + 1)
                if w not in indices:
                    indices[w] = lowlink[w] = index_counter
                    index_counter += 1
                    tstack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, sorted(x for x in edges[w] if x in edges), 0))
                elif w in on_stack:
                    if indices[w] < lowlink[v]:
                        lowlink[v] = indices[w]
            else:
                if lowlink[v] == indices[v]:
                    comp: set[str] = set()
                    while True:
                        w = tstack.pop()
                        on_stack.remove(w)
                        comp.add(w)
                        if w == v:
                            break
                    if len(comp) >= 2:
                        sccs.append(comp)
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    if lowlink[v] < lowlink[parent]:
                        lowlink[parent] = lowlink[v]
    cycles: list[list[str]] = []
    seen_cyc: set[tuple[str, ...]] = set()
    for comp in sccs:
        for start in sorted(comp):
            allowed = {w for w in comp if w >= start}
            visited = {start}
            queue: list[tuple[str, list[str]]] = [(start, [start])]
            qi = 0
            while qi < len(queue):
                cur, path = queue[qi]
                qi += 1
                for nxt in sorted(edges.get(cur, set())):
                    if nxt == start and len(path) >= 2:
                        key = tuple(sorted(set(path)))
                        if key not in seen_cyc:
                            seen_cyc.add(key)
                            cycles.append(path + [start])
                    elif nxt in allowed and nxt not in visited:
                        visited.add(nxt)
                        queue.append((nxt, path + [nxt]))
    return {
        "task_id": tid, "status": "valid",
        "unindexed_fks": sorted(unindexed, key=lambda x: (x["table"], x["columns"])),
        "cascade_paths": sorted(cascades, key=lambda x: (x["table"], x["columns"])),
        "fk_cycles": sorted(cycles),
        "has_findings": bool(unindexed or cascades or cycles),
    }


def _t_deadlock(raw: str) -> dict[str, Any]:
    tid = "std-sql-deadlock-lock-order-audit"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("tx_blocks") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_TX_BLOCKS"}
    txs = d["tx_blocks"]
    if isinstance(txs, list) and len(txs) < 2:
        return {"task_id": tid, "status": "needs_more_data", "error": "INSUFFICIENT_TX_BLOCKS"}
    if not isinstance(txs, list) or not all(isinstance(x, str) and x.strip() for x in txs):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_TX_BLOCK"}
    dml_pat = re.compile(
        r"\b(?:UPDATE(?:\s+ONLY)?|DELETE\s+FROM(?:\s+ONLY)?|INSERT\s+INTO)\s+([A-Za-z_][A-Za-z0-9_.]*)",
        re.I,
    )
    from_join_pat = re.compile(
        r"\b(?:FROM|JOIN)\s+(?:ONLY\s+)?([A-Za-z_][A-Za-z0-9_.]*)",
        re.I,
    )
    orders: list[list[str]] = []
    edges: dict[tuple[str, str], set[int]] = {}
    adj: dict[str, set[str]] = {}
    for idx, blk in enumerate(txs):
        clean = _sql_structure(blk)
        seq: list[str] = []
        for stmt in clean.split(";"):
            hits: list[tuple[int, str]] = []
            for m in dml_pat.finditer(stmt):
                hits.append((m.start(), m.group(1).lower()))
            if re.search(r"\bFOR\s+UPDATE\b", stmt, re.I):
                for m in from_join_pat.finditer(stmt):
                    hits.append((m.start(), m.group(1).lower()))
            hits.sort(key=lambda x: x[0])
            for _, tbl in hits:
                if tbl not in seq:
                    seq.append(tbl)
        orders.append(seq)
        for i in range(len(seq)):
            adj.setdefault(seq[i], set())
            for j in range(i + 1, len(seq)):
                edges.setdefault((seq[i], seq[j]), set()).add(idx)
                adj[seq[i]].add(seq[j])
                adj.setdefault(seq[j], set())
    conflicts = []
    seen_pairs: set[tuple[str, str]] = set()
    for (a, b) in sorted(edges):
        if (b, a) in edges:
            pair = (min(a, b), max(a, b))
            if pair not in seen_pairs:
                seen_pairs.add(pair)
                conflicts.append({"tables": list(pair), "tx_ab": sorted(edges[(pair[0], pair[1])]), "tx_ba": sorted(edges[(pair[1], pair[0])])})
    # Detect arbitrary N-node directed lock-order cycles (e.g. a->b->c->a)
    has_cycle = bool(conflicts)
    if not has_cycle:
        color: dict[str, int] = {n: 0 for n in adj}
        for start in sorted(adj):
            if color[start] != 0:
                continue
            stack: list[tuple[str, Any]] = [(start, iter(sorted(adj[start])))]
            color[start] = 1
            while stack:
                node, it = stack[-1]
                try:
                    nxt = next(it)
                    if color[nxt] == 1:
                        has_cycle = True
                        break
                    if color[nxt] == 0:
                        color[nxt] = 1
                        stack.append((nxt, iter(sorted(adj[nxt]))))
                except StopIteration:
                    color[node] = 2
                    stack.pop()
            if has_cycle:
                break
    return {"task_id": tid, "status": "valid", "tx_lock_orders": orders, "deadlock_risk": has_cycle, "conflicting_pairs": conflicts}


_KW_STOP = frozenset({
    "WHERE", "ON", "USING", "INNER", "LEFT", "RIGHT", "FULL", "CROSS", "NATURAL",
    "OUTER", "JOIN", "ORDER", "GROUP", "LIMIT", "HAVING", "UNION", "EXCEPT", "INTERSECT",
})


def _find_top_level_keyword(struct: str, kw_pat: re.Pattern[str], start: int = 0) -> re.Match[str] | None:
    depth = 0
    i = start
    n = len(struct)
    while i < n:
        ch = struct[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0:
            m = kw_pat.match(struct, i)
            if m:
                return m
        i += 1
    return None


def _split_from_segments(clause_struct: str) -> list[str]:
    join_pat = re.compile(r"\b(?:INNER|LEFT(?:\s+OUTER)?|RIGHT(?:\s+OUTER)?|FULL(?:\s+OUTER)?|CROSS)?\s*JOIN\b", re.I)
    segments: list[str] = []
    depth = 0
    start = 0
    i = 0
    n = len(clause_struct)
    while i < n:
        ch = clause_struct[i]
        if ch == "(":
            depth += 1
            i += 1
        elif ch == ")":
            depth = max(0, depth - 1)
            i += 1
        elif depth == 0 and ch == ",":
            segments.append(clause_struct[start:i].strip())
            start = i + 1
            i += 1
        elif depth == 0:
            jm = join_pat.match(clause_struct, i)
            if jm and (i == 0 or not (clause_struct[i - 1].isalnum() or clause_struct[i - 1] == "_")):
                segments.append(clause_struct[start:i].strip())
                start = jm.end()
                i = jm.end()
            else:
                i += 1
        else:
            i += 1
    segments.append(clause_struct[start:].strip())
    return segments


def _parse_from_clause(from_struct: str) -> list[tuple[str, str, set[str]]] | None:
    """Parse FROM/JOIN/comma table references on masked SQL structure; returns [(alias, table_name, using_cols_to_omit)]."""
    end_re = re.compile(r"\b(?:WHERE|GROUP\s+BY|HAVING|ORDER\s+BY|LIMIT|UNION|EXCEPT|INTERSECT)\b|;", re.I)
    m_end = _find_top_level_keyword(from_struct, end_re, 0)
    clause = from_struct[: m_end.start()].strip() if m_end else from_struct.strip()
    if not clause:
        return None
    if re.search(r"\bNATURAL\b", clause, re.I):
        return None
    refs: list[tuple[str, str, set[str]]] = []
    segments = _split_from_segments(clause)
    for idx, seg in enumerate(segments):
        if not seg:
            return None
        using_cols: set[str] = set()
        m_using = re.search(r"\bUSING\s*\(([^()]+)\)", seg, re.I)
        if m_using:
            using_cols = {c.strip().lower() for c in m_using.group(1).split(",") if c.strip()}
            if not using_cols:
                return None
        head = re.split(r"\b(?:ON|USING)\b", seg, maxsplit=1, flags=re.I)[0].strip()
        if "(" in head or ")" in head:
            return None
        toks = head.split()
        if not toks or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", toks[0]):
            return None
        tname = toks[0].lower()
        alias = tname
        if len(toks) == 2 and toks[1].upper() not in _KW_STOP and IDENT_RE.match(toks[1]):
            alias = toks[1].lower()
        elif len(toks) == 3 and toks[1].upper() == "AS" and IDENT_RE.match(toks[2]):
            alias = toks[2].lower()
        elif len(toks) > 1:
            return None
        refs.append((alias, tname, using_cols if idx > 0 else set()))
    return refs if refs else None


def _t_star_expand(raw: str) -> dict[str, Any]:
    tid = "std-sql-select-star-expand"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("schema_ddl") or not d.get("star_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_DDL_OR_SQL"}
    ddl, sql = d["schema_ddl"], d["star_sql"]
    if not isinstance(ddl, str) or not isinstance(sql, str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_INPUT"}
    tables = _parse_create_tables(ddl)
    if tables is None or not tables:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    tmap = {t["name"]: [c["name"] for c in t["columns"]] for t in tables}
    clean_sql = _strip_sql_comments(sql).strip()
    struct_sql = _sql_structure(clean_sql)
    msel = re.match(r"^SELECT\b", struct_sql, re.I)
    if not msel:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SELECT_SQL"}
    mfrom = _find_top_level_keyword(struct_sql, re.compile(r"\bFROM\b", re.I), msel.end())
    if not mfrom:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SELECT_SQL"}
    proj_str = clean_sql[msel.end() : mfrom.start()].strip()
    rest = clean_sql[mfrom.end():].strip()
    rest_struct = struct_sql[mfrom.end():].strip()
    if not proj_str or not rest:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SELECT_SQL"}
    if _find_top_level_keyword(rest_struct, re.compile(r"\b(?:UNION|EXCEPT|INTERSECT)\b", re.I)):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SELECT_SQL"}
    msemi = _find_top_level_keyword(rest_struct, re.compile(r";"))
    if msemi and rest_struct[msemi.end():].strip():
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SELECT_SQL"}
    modifier = ""
    prefix = re.match(r"(DISTINCT|ALL)(?:\s+|(?=[*'\"(]))", proj_str, re.I)
    if prefix:
        modifier = prefix.group(1).upper() + " "
        proj_str = proj_str[prefix.end():]
        if re.match(r"ON\b", proj_str, re.I):
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_PROJECTION"}
    refs = _parse_from_clause(rest_struct)
    if refs is None:
        return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_FROM_CLAUSE"}
    for _, tn, _ in refs:
        if tn not in tmap:
            return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_TABLE_IN_QUERY"}
    if len({a for a, _, _ in refs}) != len(refs):
        return {"task_id": tid, "status": "invalid", "error": "DUPLICATE_ALIAS"}
    merged = set()
    if any(keys for _, _, keys in refs):
        if len(refs) != 2:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_FROM_CLAUSE"}
        merged = refs[1][2]
        if not all(merged.issubset(tmap[t]) for _, t, _ in refs):
            return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_USING_COLUMN"}
    # Unqualified USING columns retain the value from the unmatched side.
    # SQLite versions disagree on whether left_alias.* merges unmatched USING keys.
    unstable_left = merged and _find_top_level_keyword(
        rest_struct, re.compile(r"\b(?:RIGHT|FULL)(?:\s+OUTER)?\s+JOIN\b", re.I)
    )
    alias_to_tbl = {al: tn for al, tn, _ in refs}
    expanded_items: list[str] = []
    for item in _split_top_level(proj_str, ","):
        if item == "*":
            for al, tn, skip_using in refs:
                for col in tmap[tn]:
                    if col in skip_using:
                        continue
                    expanded_items.append(f"{al}.{col}" if len(refs) > 1 and col not in merged else col)
        elif re.fullmatch(r"([A-Za-z_][A-Za-z0-9_.]*)\.\*", item):
            al = item[:-2].lower()
            if al not in alias_to_tbl:
                return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_ALIAS_STAR"}
            if unstable_left and al == refs[0][0]:
                return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_PROJECTION"}
            for col in tmap[alias_to_tbl[al]]:
                expanded_items.append(col if col in merged and al == refs[0][0] else f"{al}.{col}")
        else:
            if re.search(r"\.\s*\*", _sql_structure(item)):
                return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_PROJECTION"}
            expanded_items.append(item)
    expanded_sql = f"SELECT {modifier}{', '.join(expanded_items)} FROM {rest}"
    return {"task_id": tid, "status": "valid", "expanded_columns": expanded_items, "expanded_sql": expanded_sql}


def _sql_to_arrow(ctype: str) -> dict[str, Any] | None:
    u = ctype.upper().strip()
    list_depth = 0
    while u.endswith("[]"):
        list_depth += 1
        if list_depth > 32:
            return None
        u = u[:-2].strip()
    base: dict[str, Any] | None = None
    m = re.fullmatch(r"(?:NUMERIC|DECIMAL)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", u)
    if m:
        p, s = int(m.group(1)), int(m.group(2))
        if p < 1 or p > 38 or s < 0 or s > p:
            return None
        base = {"type": "decimal128", "precision": p, "scale": s}
    elif u in ("BIGINT", "INT8"):
        base = {"type": "int64"}
    elif u in ("INT", "INTEGER", "INT4"):
        base = {"type": "int32"}
    elif u in ("SMALLINT", "INT2"):
        base = {"type": "int16"}
    elif u in ("DOUBLE", "DOUBLE PRECISION", "FLOAT8"):
        base = {"type": "float64"}
    elif u in ("REAL", "FLOAT4"):
        base = {"type": "float32"}
    elif u in ("BOOL", "BOOLEAN"):
        base = {"type": "bool"}
    elif u in ("TEXT", "VARCHAR", "JSONB", "JSON") or re.fullmatch(r"(?:VARCHAR|CHAR)\s*\(\s*\d+\s*\)", u):
        base = {"type": "utf8"}
    elif u == "UUID":
        base = {"type": "fixed_size_binary", "byte_width": 16, "extension": "arrow.uuid"}
    elif u in ("TIMESTAMPTZ", "TIMESTAMP WITH TIME ZONE") or re.fullmatch(r"TIMESTAMP\s*\(\s*\d+\s*\)\s+WITH\s+TIME\s+ZONE", u):
        base = {"type": "timestamp", "unit": "us", "timezone": "UTC"}
    elif u in ("TIMESTAMP", "TIMESTAMP WITHOUT TIME ZONE") or re.fullmatch(r"TIMESTAMP\s*\(\s*\d+\s*\)(?:\s+WITHOUT\s+TIME\s+ZONE)?", u):
        base = {"type": "timestamp", "unit": "us", "timezone": None}
    elif u == "DATE":
        base = {"type": "date32"}
    elif u in ("BYTEA", "BLOB"):
        base = {"type": "binary"}
    if base is None:
        return None
    for _ in range(list_depth):
        base = {"type": "list", "item": base}
    return base


def _t_ddl_arrow(raw: str) -> dict[str, Any]:
    tid = "std-sql-ddl-to-arrow-schema"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("arrow_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    ddl = d["arrow_ddl"]
    if not isinstance(ddl, str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    tables = _parse_create_tables(ddl)
    if tables is None or len(tables) != 1 or not tables[0]["columns"]:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    layout = _sql_structure(_strip_sql_comments(ddl))
    t0 = tables[0]
    if layout[: t0["start_pos"]].strip() or layout[t0["end_pos"] :].strip() not in ("", ";"):
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    fields = []
    for c in tables[0]["columns"]:
        at = _sql_to_arrow(c["type"])
        if at is None:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_SQL_TYPE"}
        fields.append({"name": c["name"], "arrow": at, "nullable": not c["not_null"]})
    return {"task_id": tid, "status": "valid", "table": tables[0]["name"], "fields": fields}


def _sql_to_rust(ctype: str) -> str | None:
    u = ctype.upper().strip()
    if re.fullmatch(r"(?:NUMERIC|DECIMAL)(?:\s*\(\s*\d+(?:\s*,\s*\d+)?\s*\))?", u):
        return "rust_decimal::Decimal"
    if u in ("BIGINT", "INT8"):
        return "i64"
    if u in ("INT", "INTEGER", "INT4"):
        return "i32"
    if u in ("SMALLINT", "INT2"):
        return "i16"
    if u in ("DOUBLE", "DOUBLE PRECISION", "FLOAT8", "REAL"):
        return "f64"
    if u in ("BOOL", "BOOLEAN"):
        return "bool"
    if u in ("TEXT", "VARCHAR", "UUID") or re.fullmatch(r"VARCHAR\s*\(\s*\d+\s*\)", u):
        return "String"
    if u in ("TIMESTAMPTZ", "TIMESTAMP WITH TIME ZONE"):
        return "chrono::DateTime<chrono::Utc>"
    if u in ("TIMESTAMP", "TIMESTAMP WITHOUT TIME ZONE"):
        return "chrono::NaiveDateTime"
    if u == "DATE":
        return "chrono::NaiveDate"
    if u in ("BYTEA", "BLOB"):
        return "Vec<u8>"
    return None


def _t_ddl_rust(raw: str) -> dict[str, Any]:
    tid = "std-sql-ddl-to-rust-serde-struct"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("rust_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    ddl = d["rust_ddl"]
    if not isinstance(ddl, str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    tables = _parse_create_tables(ddl)
    if tables is None or len(tables) != 1 or not tables[0]["columns"]:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    t = tables[0]
    layout = _sql_structure(_strip_sql_comments(ddl))
    if layout[: t["start_pos"]].strip() or layout[t["end_pos"] :].strip() not in ("", ";"):
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    sname = "".join(p.capitalize() for p in re.split(r"[_.]", t["name"]) if p)
    # Suffixing non-raw Rust keywords must not collapse two source columns.
    names = [c["name"] + ("_" if c["name"] in RUST_NON_RAW else "") for c in t["columns"]]
    if (not sname or sname == "Self" or sname[0].isdigit()
            or "_" in names or len(set(names)) != len(names)):
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    lines = ["#[derive(Debug, Clone, Serialize, Deserialize)]", f"pub struct {sname} {{"]
    fields = []
    for c in t["columns"]:
        rt = _sql_to_rust(c["type"])
        if rt is None:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_SQL_TYPE"}
        full_rt = rt if c["not_null"] else f"Option<{rt}>"
        fname = c["name"]
        if fname in RUST_NON_RAW:
            lines.append(f'    #[serde(rename = "{fname}")]')
            lines.append(f"    pub {fname}_: {full_rt},")
        elif fname in RUST_KEYWORDS:
            lines.append(f'    #[serde(rename = "{fname}")]')
            lines.append(f"    pub r#{fname}: {full_rt},")
        else:
            lines.append(f"    pub {fname}: {full_rt},")
        fields.append({"name": fname, "rust_type": full_rt})
    lines.append("}")
    return {"task_id": tid, "status": "valid", "struct_name": sname, "fields": fields, "rust_code": "\n".join(lines)}


def _t_sqlite_strict(raw: str) -> dict[str, Any]:
    tid = "std-sql-sqlite-strict-table-ddl"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("sqlite_loose_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    ddl = d["sqlite_loose_ddl"]
    if not isinstance(ddl, str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    tables = _parse_create_tables(ddl)
    if tables is None or len(tables) != 1 or not tables[0]["columns"]:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    t = tables[0]
    strict_map = {
        "INT": "INT", "INTEGER": "INTEGER", "BIGINT": "INTEGER", "SMALLINT": "INTEGER", "BOOL": "INTEGER", "BOOLEAN": "INTEGER",
        "REAL": "REAL", "FLOAT": "REAL", "DOUBLE": "REAL", "DOUBLE PRECISION": "REAL", "NUMERIC": "REAL",
        "TEXT": "TEXT", "VARCHAR": "TEXT", "CHAR": "TEXT", "DATETIME": "TEXT", "TIMESTAMP": "TEXT", "DATE": "TEXT",
        "BLOB": "BLOB", "BYTEA": "BLOB",
    }
    ddl_no_cmt = _strip_sql_comments(ddl)
    layout = _sql_structure(ddl_no_cmt)
    if layout[: t["start_pos"]].strip():
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    prefix = "IF NOT EXISTS " if t["if_not_exists"] else ""
    tail = layout[t["end_pos"]:].strip()
    if tail.endswith(";"):
        tail = tail[:-1].strip()
    has_without_rowid = False
    if tail:
        opts = [re.sub(r"\s+", " ", o.strip()).upper() for o in tail.split(",")]
        for o in opts:
            if o == "WITHOUT ROWID":
                has_without_rowid = True
            elif o == "STRICT":
                continue
            else:
                return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    if has_without_rowid and not t["pks"]:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    suffix = ", WITHOUT ROWID" if has_without_rowid else ""
    col_defs = []
    for c in t["columns"]:
        base = re.sub(r"\s*\([^)]*\)", "", c["type"]).strip().upper()
        st = strict_map.get(base)
        if st is None:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_SQLITE_TYPE"}
        rest_struct = _sql_structure(c["rest"])
        if re.search(r"\bAUTOINCREMENT\b", rest_struct, re.I):
            if st != "INTEGER" or not re.search(r"\bPRIMARY\s+KEY\b", rest_struct, re.I) or has_without_rowid:
                return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
        piece = f"{c['name']} {st}"
        if c["rest"]:
            piece += f" {c['rest']}"
        col_defs.append(piece)
    for tc in t["table_constraints"]:
        col_defs.append(tc)
    strict_ddl = f"CREATE TABLE {prefix}{t['name']} ({', '.join(col_defs)}) STRICT{suffix};"
    return {"task_id": tid, "status": "valid", "table": t["name"], "strict_ddl": strict_ddl}


def _t_check_synth(raw: str) -> dict[str, Any]:
    tid = "std-sql-check-constraint-synth"
    try:
        d = json.loads(raw, parse_float=Decimal, parse_constant=_deny, object_pairs_hook=_nd)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("check_rules") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_CHECK_RULES"}
    rules = d["check_rules"]
    if isinstance(rules, list) and not rules:
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_CHECK_RULES"}
    if not isinstance(rules, list):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_RULES_LIST"}
    clauses = []
    def numeric(value):
        return (type(value) in (int, Decimal) and Decimal(value).is_finite()
                and abs(Decimal(value).adjusted()) <= 1000)

    for r in rules:
        if not isinstance(r, dict) or "kind" not in r:
            return {"task_id": tid, "status": "invalid", "error": "MALFORMED_RULE"}
        kind = r["kind"]
        if kind == "enum":
            col, vals = r.get("column"), r.get("values")
            if not isinstance(col, str) or not IDENT_RE.match(col) or not isinstance(vals, list) or not vals or not all(isinstance(v, str) for v in vals):
                return {"task_id": tid, "status": "invalid", "error": "INVALID_ENUM_RULE"}
            quoted = ", ".join("'" + v.replace("'", "''") + "'" for v in vals)
            clauses.append(f"CHECK ({col} IN ({quoted}))")
        elif kind == "range":
            col, lo, hi = r.get("column"), r.get("min"), r.get("max")
            if not isinstance(col, str) or not IDENT_RE.match(col) or (lo is None and hi is None):
                return {"task_id": tid, "status": "invalid", "error": "INVALID_RANGE_RULE"}
            if (lo is not None and not numeric(lo)) or (hi is not None and not numeric(hi)):
                return {"task_id": tid, "status": "invalid", "error": "NON_NUMERIC_BOUND"}
            if lo is not None and hi is not None and Decimal(str(lo)) > Decimal(str(hi)):
                return {"task_id": tid, "status": "invalid", "error": "INVERTED_RANGE_BOUNDS"}
            parts = []
            if lo is not None:
                parts.append(f"{col} >= {lo}")
            if hi is not None:
                parts.append(f"{col} <= {hi}")
            clauses.append(f"CHECK ({' AND '.join(parts)})")
        elif kind == "regex":
            col, pat = r.get("column"), r.get("pattern")
            if not isinstance(col, str) or not IDENT_RE.match(col) or not isinstance(pat, str) or not pat:
                return {"task_id": tid, "status": "invalid", "error": "INVALID_REGEX_RULE"}
            try:
                re.compile(pat)
            except re.error:
                return {"task_id": tid, "status": "invalid", "error": "MALFORMED_REGEX"}
            clauses.append(f"CHECK ({col} ~ '" + pat.replace("'", "''") + "')")
        elif kind == "order":
            left, op, right = r.get("left"), r.get("op"), r.get("right")
            if not isinstance(left, str) or not IDENT_RE.match(left) or not isinstance(right, str) or not IDENT_RE.match(right) or op not in ("<", "<=", ">", ">="):
                return {"task_id": tid, "status": "invalid", "error": "INVALID_ORDER_RULE"}
            clauses.append(f"CHECK ({left} {op} {right})")
        else:
            return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_RULE_KIND"}
    return {"task_id": tid, "status": "valid", "constraints": clauses}


def _t_partition(raw: str) -> dict[str, Any]:
    tid = "std-sql-postgres-partition-ddl"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("partition_spec") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_PARTITION_SPEC"}
    sp = d["partition_spec"]
    if not isinstance(sp, dict):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SPEC"}
    tbl, pk, pkey, start_ym, months = sp.get("table"), sp.get("pk"), sp.get("partition_key"), sp.get("start_month"), sp.get("months")
    if not tbl or not pk or not pkey or not start_ym or months is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "INCOMPLETE_PARTITION_SPEC"}
    if not (isinstance(tbl, str) and IDENT_RE.match(tbl) and isinstance(pk, str) and IDENT_RE.match(pk) and isinstance(pkey, str) and IDENT_RE.match(pkey)):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_IDENTIFIER"}
    if len(tbl) + 8 > 63 or max(len(pk), len(pkey)) > 63:
        return {"task_id": tid, "status": "invalid", "error": "IDENTIFIER_TOO_LONG"}
    if pk.lower() == pkey.lower():
        return {"task_id": tid, "status": "invalid", "error": "OVERLAPPING_PK_AND_PARTITION_KEY"}
    if not _is_int(months) or not (1 <= months <= 24):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_MONTH_COUNT"}
    if not isinstance(start_ym, str) or not re.fullmatch(r"\d{4}-\d{2}", start_ym):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_START_MONTH"}
    y, m = int(start_ym[:4]), int(start_ym[5:7])
    try:
        date(y, m, 1)
    except ValueError:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_START_MONTH"}
    parent_ddl = f"CREATE TABLE {tbl} ({pk} BIGINT NOT NULL, {pkey} TIMESTAMPTZ NOT NULL, PRIMARY KEY ({pk}, {pkey})) PARTITION BY RANGE ({pkey});"
    children = []
    cy, cm = y, m
    for _ in range(months):
        ny, nm = (cy + 1, 1) if cm == 12 else (cy, cm + 1)
        if ny > 9999:
            return {"task_id": tid, "status": "invalid", "error": "INVALID_START_MONTH"}
        part_name = f"{tbl}_{cy:04d}_{cm:02d}"
        lo = f"{cy:04d}-{cm:02d}-01T00:00:00Z"
        hi = f"{ny:04d}-{nm:02d}-01T00:00:00Z"
        children.append(f"CREATE TABLE {part_name} PARTITION OF {tbl} FOR VALUES FROM ('{lo}') TO ('{hi}');")
        cy, cm = ny, nm
    default_ddl = f"CREATE TABLE {tbl}_default PARTITION OF {tbl} DEFAULT;"
    return {"task_id": tid, "status": "valid", "parent_ddl": parent_ddl, "child_ddls": children, "default_ddl": default_ddl}


def _t_rls(raw: str) -> dict[str, Any]:
    tid = "std-sql-postgres-rls-policy-gen"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("rls_spec") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_RLS_SPEC"}
    sp = d["rls_spec"]
    if not isinstance(sp, dict):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SPEC"}
    ddl, tcol, setting = sp.get("ddl"), sp.get("tenant_column"), sp.get("session_setting", "app.tenant_id")
    if not ddl or not tcol:
        return {"task_id": tid, "status": "needs_more_data", "error": "INCOMPLETE_RLS_SPEC"}
    if not isinstance(ddl, str) or not isinstance(tcol, str) or not IDENT_RE.match(tcol) or not isinstance(setting, str) or not re.fullmatch(r"[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*", setting):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_RLS_PARAMS"}
    tables = _parse_create_tables(ddl)
    if tables is None or len(tables) != 1:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    t = tables[0]
    layout = _sql_structure(_strip_sql_comments(ddl))
    if layout[: t["start_pos"]].strip() or layout[t["end_pos"] :].strip() not in ("", ";"):
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    policy_name = f"{t['name'].split('.')[-1]}_tenant_isolation"
    if len(policy_name) > 63:
        return {"task_id": tid, "status": "invalid", "error": "IDENTIFIER_TOO_LONG"}
    col_map = {c["name"]: c["type"] for c in t["columns"]}
    if tcol.lower() not in col_map:
        return {"task_id": tid, "status": "invalid", "error": "TENANT_COLUMN_NOT_IN_DDL"}
    ct = re.sub(r"\s*\([^)]*\)", "", col_map[tcol.lower()]).strip().upper()
    cast_map = {
        "UUID": "::uuid", "BIGINT": "::bigint", "INT8": "::bigint",
        "INT": "::integer", "INTEGER": "::integer", "INT4": "::integer",
        "SMALLINT": "::smallint", "INT2": "::smallint",
        "TEXT": "::text", "VARCHAR": "::text", "CHAR": "::text",
    }
    cast = cast_map.get(ct)
    if cast is None:
        return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_TENANT_TYPE"}
    expr = f"{tcol.lower()} = current_setting('{setting}', true){cast}"
    stmts = [
        f"ALTER TABLE {t['name']} ENABLE ROW LEVEL SECURITY;",
        f"ALTER TABLE {t['name']} FORCE ROW LEVEL SECURITY;",
        f"CREATE POLICY {t['name'].split('.')[-1]}_tenant_isolation ON {t['name']} USING ({expr}) WITH CHECK ({expr});",
    ]
    return {"task_id": tid, "status": "valid", "table": t["name"], "tenant_column": tcol.lower(), "statements": stmts}


def _t_pg_index(raw: str) -> dict[str, Any]:
    tid = "std-sql-postgres-gin-gist-index"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("index_predicates") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_PREDICATES"}
    preds = d["index_predicates"]
    if isinstance(preds, list) and not preds:
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_PREDICATES"}
    if not isinstance(preds, list):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_PREDICATES_LIST"}
    ddls = []
    seen_names: set[str] = set()
    for p in preds:
        if not isinstance(p, dict):
            return {"task_id": tid, "status": "invalid", "error": "MALFORMED_PREDICATE"}
        tbl, col, op = p.get("table"), p.get("column"), p.get("op")
        if not (isinstance(tbl, str) and IDENT_RE.match(tbl) and isinstance(col, str) and IDENT_RE.match(col) and isinstance(op, str)):
            return {"task_id": tid, "status": "invalid", "error": "INVALID_PREDICATE_FIELDS"}
        if op in ("@>", "@@", "&&"):
            method = "GIN"
        elif op in ("<->", "&&_range", "gist_geo"):
            method = "GIST"
        elif op == "monotonic_range":
            method = "BRIN"
        else:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_OPERATOR"}
        iname = f"idx_{tbl}_{col}_{method.lower()}"
        if len(iname) > 63:
            return {"task_id": tid, "status": "invalid", "error": "IDENTIFIER_TOO_LONG"}
        if iname.lower() in seen_names:
            return {"task_id": tid, "status": "invalid", "error": "DUPLICATE_INDEX_NAME"}
        seen_names.add(iname.lower())
        ddls.append({"method": method, "ddl": f"CREATE INDEX {iname} ON {tbl} USING {method} ({col});"})
    return {"task_id": tid, "status": "valid", "indexes": ddls}


_SQL_OP_KW = frozenset({
    "AND", "OR", "NOT", "NULL", "IS", "IN", "LIKE", "ILIKE", "BETWEEN", "SELECT", "FROM", "WHERE",
})
_SQL_LHS_DISALLOW = _SQL_OP_KW | frozenset({"TRUE", "FALSE"})


def _statements_match_head(sql: str, head_re: re.Pattern[str]) -> bool:
    if not isinstance(sql, str):
        return False
    struct = _sql_structure(sql)
    stmts = [s.strip() for s in struct.split(";") if s.strip()]
    for statement in stmts:
        if not head_re.match(statement):
            return False
        if re.match(r"WITH\b", statement, re.I):
            # This profile accepts read queries only, including the CTE bodies.
            depth = 0
            outer_select = False
            for token in re.findall(r"[()]|\b[A-Za-z_]\w*\b", statement.upper()):
                if token in {"UPDATE", "INSERT", "DELETE", "MERGE"}:
                    return False
                if token == "(":
                    depth += 1
                elif token == ")":
                    depth -= 1
                    if depth < 0:
                        return False
                elif depth == 0 and token == "SELECT":
                    outer_select = True
            if depth != 0 or not outer_select:
                return False
    return bool(stmts)


def _rewrite_negated_atomic_eq(sql: str, findings: set[str]) -> str:
    struct = _sql_structure(sql)
    tok_re = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*|[+-]?\d+(?:\.\d+)?|<>|!=|<=|>=|==|[^\s]")
    replacements: list[tuple[int, int, str]] = []
    search_pos = 0
    not_re = re.compile(r"\bNOT\s*\(", re.I)
    while True:
        m = not_re.search(struct, search_pos)
        if not m:
            break
        open_idx = m.end() - 1
        depth = 1
        j = open_idx + 1
        while j < len(struct) and depth > 0:
            if struct[j] == "(":
                depth += 1
            elif struct[j] == ")":
                depth -= 1
            j += 1
        if depth != 0:
            search_pos = m.end()
            continue
        close_idx = j - 1
        inner = sql[open_idx + 1 : close_idx]
        tokens: list[tuple[str, str]] = []
        for kind, seg in _tokenize_sql_segments(inner):
            if kind == "comment":
                continue
            if kind in ("sq", "dq"):
                tokens.append((kind, seg))
            else:
                for t in tok_re.findall(seg):
                    tokens.append(("code", t))
        if len(tokens) == 3:
            (k0, v0), (k1, v1), (k2, v2) = tokens
            lhs_ok = (
                k0 == "code"
                and bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", v0))
                and v0.upper() not in _SQL_LHS_DISALLOW
            )
            eq_ok = k1 == "code" and v1 == "="
            rhs_ok = (
                k2 == "sq"
                or (k2 == "code" and bool(re.fullmatch(r"[+-]?\d+(?:\.\d+)?", v2)))
                or (
                    k2 == "code"
                    and bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", v2))
                    and v2.upper() not in _SQL_OP_KW
                )
            )
            if lhs_ok and eq_ok and rhs_ok:
                findings.add("NEGATED_NULLABLE_EQ")
                replacements.append((m.start(), close_idx + 1, f"{v0} IS DISTINCT FROM {v2}"))
                search_pos = close_idx + 1
                continue
        search_pos = m.end()
    if not replacements:
        return sql
    out: list[str] = []
    cur = 0
    for s_idx, e_idx, rep in replacements:
        out.append(sql[cur:s_idx])
        out.append(rep)
        cur = e_idx
    out.append(sql[cur:])
    return "".join(out)


def _t_null_audit(raw: str) -> dict[str, Any]:
    tid = "std-sql-null-three-valued-audit"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("null_audit_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SQL"}
    sql = d["null_audit_sql"]
    if not _statements_match_head(sql, re.compile(r"^(?:WITH|SELECT)\b", re.I)):
        return {"task_id": tid, "status": "invalid", "error": "NOT_A_SELECT_QUERY"}
    findings: set[str] = set()

    def _rw(seg: str) -> str:
        out = seg
        if re.search(r"(?<![!<>=])\s*={1,2}\s*NULL\b", out, re.I):
            findings.add("EQ_NULL")
            out = re.sub(r"(?<![!<>=])\s*={1,2}\s*NULL\b", " IS NULL", out, flags=re.I)
        if re.search(r"\s*(?:!=|<>)\s*NULL\b", out, re.I):
            findings.add("NEQ_NULL")
            out = re.sub(r"\s*(?:!=|<>)\s*NULL\b", " IS NOT NULL", out, flags=re.I)
        if re.search(r"\bNOT\s+IN\s*\(\s*SELECT\b", out, re.I):
            findings.add("NOT_IN_SUBQUERY")
        return out

    rewritten = _transform_sql_code(sql, _rw)
    rewritten = _rewrite_negated_atomic_eq(rewritten, findings)
    return {"task_id": tid, "status": "valid", "findings": sorted(findings), "has_issues": bool(findings), "rewritten_sql": rewritten}


_MONEY_TOKEN_RE = re.compile(
    r"(?:^|_)(?:price|amount|amt|cost|fee|tax|balance|total|revenue|rev|salary|wage|payment|discount|subtotal|credit|debit)(?:$|_)",
    re.I,
)
_FLOAT_TYPE_SRC = r"(?:DOUBLE\s+PRECISION|FLOAT8|FLOAT4|FLOAT|REAL)\b(?:\s*\(\s*\d+(?:\s*,\s*\d+)?\s*\))?"


def _t_money_fix(raw: str) -> dict[str, Any]:
    tid = "std-sql-float-money-decimal-fix"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("money_audit_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SQL"}
    sql = d["money_audit_sql"]
    if not _statements_match_head(sql, re.compile(r"^(?:CREATE\s+TABLE|ALTER\s+TABLE|WITH|SELECT)\b", re.I)):
        return {"task_id": tid, "status": "invalid", "error": "UNRECOGNIZED_SQL"}
    flagged: set[str] = set()
    alter_col_re = re.compile(
        rf"(\bALTER(?:\s+COLUMN)?\s+)([A-Za-z_][A-Za-z0-9_]*)(\s+(?:SET\s+DATA\s+)?TYPE\s+){_FLOAT_TYPE_SRC}",
        re.I,
    )
    ddl_col_re = re.compile(rf"\b([A-Za-z_][A-Za-z0-9_]*)\s+{_FLOAT_TYPE_SRC}", re.I)
    cast_fn_re = re.compile(rf"\bCAST\s*\(\s*([A-Za-z_][A-Za-z0-9_.]*)\s+AS\s+{_FLOAT_TYPE_SRC}\s*\)", re.I)
    pg_cast_re = re.compile(rf"\b([A-Za-z_][A-Za-z0-9_.]*)\s*::\s*{_FLOAT_TYPE_SRC}", re.I)

    def _rw_casts(seg: str) -> str:
        def _rep_cast_fn(m: re.Match[str]) -> str:
            expr = m.group(1)
            leaf = expr.split(".")[-1]
            if _MONEY_TOKEN_RE.search(leaf):
                flagged.add(leaf.lower())
                return f"CAST({expr} AS DECIMAL(18,2))"
            return m.group(0)

        def _rep_pg_cast(m: re.Match[str]) -> str:
            expr = m.group(1)
            leaf = expr.split(".")[-1]
            if _MONEY_TOKEN_RE.search(leaf):
                flagged.add(leaf.lower())
                return f"{expr}::DECIMAL(18,2)"
            return m.group(0)

        out = cast_fn_re.sub(_rep_cast_fn, seg)
        return pg_cast_re.sub(_rep_pg_cast, out)

    def _rw_ddl(seg: str) -> str:
        def _rep_alter_col(m: re.Match[str]) -> str:
            cname = m.group(2)
            if _MONEY_TOKEN_RE.search(cname):
                flagged.add(cname.lower())
                return f"{m.group(1)}{cname}{m.group(3)}DECIMAL(18,2)"
            return m.group(0)

        def _rep_col(m: re.Match[str]) -> str:
            cname = m.group(1)
            if _MONEY_TOKEN_RE.search(cname):
                flagged.add(cname.lower())
                return f"{cname} DECIMAL(18,2)"
            return m.group(0)

        out = alter_col_re.sub(_rep_alter_col, _rw_casts(seg))
        return ddl_col_re.sub(_rep_col, out)

    # Split into statements preserving original text/delimiters via masked structure
    struct = _sql_structure(sql)
    parts: list[str] = []
    pos = 0
    for i, ch in enumerate(struct):
        if ch == ";":
            stmt_raw = sql[pos : i + 1]
            stmt_head = struct[pos:i].lstrip()
            is_ddl = bool(re.match(r"^(?:CREATE\s+TABLE|ALTER\s+TABLE)\b", stmt_head, re.I))
            parts.append(_transform_sql_code(stmt_raw, _rw_ddl if is_ddl else _rw_casts))
            pos = i + 1
    if pos < len(sql):
        stmt_raw = sql[pos:]
        stmt_head = struct[pos:].lstrip()
        is_ddl = bool(re.match(r"^(?:CREATE\s+TABLE|ALTER\s+TABLE)\b", stmt_head, re.I))
        parts.append(_transform_sql_code(stmt_raw, _rw_ddl if is_ddl else _rw_casts))
    rewritten = "".join(parts)
    return {"task_id": tid, "status": "valid", "flagged_columns": sorted(flagged), "has_float_money": bool(flagged), "rewritten_sql": rewritten}


_NAIVE_TS_PAT = re.compile(
    r"TIMESTAMP\b(?!\s*(?:\(\s*\d+\s*\)\s*)?WITH\s+TIME\s+ZONE)(?:\s*(\(\s*\d+\s*\)))?(?:\s+WITHOUT\s+TIME\s+ZONE)?",
    re.I,
)


def _rewrite_naive_timestamps(sql: str, findings: set[str]) -> str:
    """Rewrite naive TIMESTAMP only in SQL type positions (CREATE/ALTER column types, ::, CAST, typed literals)."""
    struct = _sql_structure(sql)
    spans: list[tuple[int, int, str]] = []
    seen_starts: set[int] = set()

    def add_span(s_idx: int, e_idx: int, prec: str | None) -> None:
        if s_idx in seen_starts:
            return
        seen_starts.add(s_idx)
        findings.add("NAIVE_TIMESTAMP")
        spans.append((s_idx, e_idx, "TIMESTAMPTZ" + (prec or "")))

    # 1. CREATE TABLE (...) column definitions: only the type immediately after column name
    ct_re = re.compile(r"\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[A-Za-z_][A-Za-z0-9_.]*\s*\(", re.I)
    pos = 0
    while True:
        m = ct_re.search(struct, pos)
        if not m:
            break
        body_start = m.end()
        depth = 1
        i = body_start
        while i < len(struct) and depth > 0:
            if struct[i] == "(":
                depth += 1
            elif struct[i] == ")":
                depth -= 1
            i += 1
        if depth != 0:
            break
        body_end = i - 1
        # Split body items by top-level comma using struct offsets
        item_start = body_start
        d2 = 0
        item_ranges: list[tuple[int, int]] = []
        for k in range(body_start, body_end):
            if struct[k] == "(":
                d2 += 1
            elif struct[k] == ")":
                d2 = max(0, d2 - 1)
            elif struct[k] == "," and d2 == 0:
                item_ranges.append((item_start, k))
                item_start = k + 1
        item_ranges.append((item_start, body_end))
        for a, b in item_ranges:
            seg = struct[a:b]
            lstrip_len = len(seg) - len(seg.lstrip())
            s0 = a + lstrip_len
            item_s = struct[s0:b]
            if not item_s.strip() or TABLE_CONSTRAINT_RE.match(item_s):
                continue
            mcol = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s+", item_s)
            if mcol:
                tpos = s0 + mcol.end()
                mts = _NAIVE_TS_PAT.match(struct, tpos, b)
                if mts:
                    add_span(mts.start(), mts.end(), mts.group(1))
        pos = i

    # 2. ALTER TABLE ... TYPE <ts> or ADD [COLUMN] <col> <ts>
    stmt_start = 0
    for stmt_end in [idx for idx, ch in enumerate(struct) if ch == ";"] + [len(struct)]:
        stmt_s = struct[stmt_start:stmt_end]
        if re.match(r"^\s*ALTER\s+TABLE\b", stmt_s, re.I):
            for m in re.finditer(r"(?:\b(?:SET\s+DATA\s+)?TYPE|\bADD(?:\s+COLUMN)?\s+[A-Za-z_][A-Za-z0-9_]*)\s+", stmt_s, re.I):
                mts = _NAIVE_TS_PAT.match(struct, stmt_start + m.end(), stmt_end)
                if mts:
                    add_span(mts.start(), mts.end(), mts.group(1))
        stmt_start = stmt_end + 1

    # 3. ::TIMESTAMP
    for m in re.finditer(r"::\s*", struct):
        mts = _NAIVE_TS_PAT.match(struct, m.end())
        if mts:
            add_span(mts.start(), mts.end(), mts.group(1))

    # 4. CAST(... AS TIMESTAMP)
    for m in re.finditer(r"\bCAST\s*\(", struct, re.I):
        depth = 1
        j = m.end()
        while j < len(struct) and depth > 0:
            if struct[j] == "(":
                depth += 1
            elif struct[j] == ")":
                depth -= 1
            j += 1
        if depth == 0:
            inner_s = struct[m.end() : j - 1]
            mas = _find_top_level_keyword(inner_s, re.compile(r"\bAS\s+", re.I), 0)
            if mas:
                tpos = m.end() + mas.end()
                mts = _NAIVE_TS_PAT.match(struct, tpos, j - 1)
                if mts:
                    add_span(mts.start(), mts.end(), mts.group(1))

    # 5. Typed literal: TIMESTAMP '...'
    for m in re.finditer(r"\b" + _NAIVE_TS_PAT.pattern, struct, re.I):
        after = _strip_sql_comments(sql[m.end():]).lstrip()
        if after.startswith("'"):
            add_span(m.start(), m.end(), m.group(1))

    if not spans:
        return sql
    spans.sort(key=lambda x: x[0])
    out: list[str] = []
    cur = 0
    for s_idx, e_idx, rep in spans:
        if s_idx < cur:
            continue
        out.append(sql[cur:s_idx])
        out.append(rep)
        cur = e_idx
    out.append(sql[cur:])
    return "".join(out)


def _t_tz_audit(raw: str) -> dict[str, Any]:
    tid = "std-sql-timestamp-tz-audit"
    try:
        d = _sloads(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("tz_audit_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SQL"}
    sql = d["tz_audit_sql"]
    if not _statements_match_head(sql, re.compile(r"^(?:CREATE\s+TABLE|ALTER\s+TABLE|WITH|SELECT)\b", re.I)):
        return {"task_id": tid, "status": "invalid", "error": "UNRECOGNIZED_SQL"}
    findings: set[str] = set()
    rewritten = _rewrite_naive_timestamps(sql, findings)

    def _rw(seg: str) -> str:
        out = seg
        if re.search(r"\bNOW\s*\(\s*\)", out, re.I):
            findings.add("LOCAL_NOW")
            out = re.sub(r"\bNOW\s*\(\s*\)", "CURRENT_TIMESTAMP", out, flags=re.I)
        if re.search(r"\bCURRENT_DATE\b", out, re.I):
            findings.add("LOCAL_CURRENT_DATE")
            out = re.sub(r"\bCURRENT_DATE\b", "(CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date", out, flags=re.I)
        return out

    rewritten = _transform_sql_code(rewritten, _rw)
    return {"task_id": tid, "status": "valid", "findings": sorted(findings), "has_tz_issues": bool(findings), "rewritten_sql": rewritten}


DISPATCH = {
    "std-sql-postgres-explain-json-diff": _t_explain_diff,
    "std-sql-table-dependency-order": _t_dep_order,
    "std-sql-foreign-key-cascade-audit": _t_fk_audit,
    "std-sql-deadlock-lock-order-audit": _t_deadlock,
    "std-sql-select-star-expand": _t_star_expand,
    "std-sql-ddl-to-arrow-schema": _t_ddl_arrow,
    "std-sql-ddl-to-rust-serde-struct": _t_ddl_rust,
    "std-sql-sqlite-strict-table-ddl": _t_sqlite_strict,
    "std-sql-check-constraint-synth": _t_check_synth,
    "std-sql-postgres-partition-ddl": _t_partition,
    "std-sql-postgres-rls-policy-gen": _t_rls,
    "std-sql-postgres-gin-gist-index": _t_pg_index,
    "std-sql-null-three-valued-audit": _t_null_audit,
    "std-sql-float-money-decimal-fix": _t_money_fix,
    "std-sql-timestamp-tz-audit": _t_tz_audit,
}


def _parse_json_request(text: str) -> tuple[str | None, str | None, str | None]:
    """Keep the payload's original numeric lexemes. Never round-trip through float."""
    invalid = (None, None, "FIX: return only task_id and the complete input object.")
    try:
        obj = _sloads(text)
        if not isinstance(obj, dict) or set(obj) != {"task_id", "input"}:
            return invalid
        task = obj["task_id"]
        if not isinstance(task, str) or task not in TASK_SET or not isinstance(obj["input"], dict):
            return invalid
        # The strict parse above already rejected duplicate keys and extra text.
        # Walk only the two outer pairs to retain the exact source slice.
        decoder = json.JSONDecoder(parse_float=Decimal, parse_constant=_deny, object_pairs_hook=_nd)
        pos = text.index("{") + 1
        for _ in range(2):
            key, end = decoder.raw_decode(text, text.index('"', pos))
            start = text.index(":", end) + 1
            while text[start].isspace():
                start += 1
            _, pos = decoder.raw_decode(text, start)
            if key == "input":
                return task, text[start:pos], None
    except (ValueError, ArithmeticError, RecursionError):
        return invalid
    return invalid


def _parse_envelope(text: str) -> tuple[str | None, str | None, str | None]:
    if text.lstrip().startswith("{"):
        return _parse_json_request(text)
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = norm.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines or not lines[0].startswith("TASK:"):
        return None, None, 'FIX: return one JSON object with exactly two keys: {"task_id": "<exact task_id>", "input": <original input object>} (no markdown fences or extra prose).'
    if len(lines) < 3:
        return None, None, "FIX: output TASK: <task_id>, BEGIN_DOC, exact input, END_DOC."
    tid = lines[0][5:].strip()
    if tid not in TASK_SET:
        return None, None, f"FIX: unknown TASK id {tid!r}. Use an exact task_id from SKILL.md."
    if lines[1].strip() != "BEGIN_DOC":
        return None, None, "FIX: line 2 must be 'BEGIN_DOC'."
    end_positions = [i for i in range(2, len(lines)) if lines[i].strip() == "END_DOC"]
    if not end_positions:
        return None, None, "FIX: missing closing 'END_DOC' line."
    if len(end_positions) > 1 or end_positions[0] != len(lines) - 1:
        return None, None, "FIX: stop immediately after the first and only 'END_DOC' line."
    if any(ln.strip() == "BEGIN_DOC" or ln.startswith("TASK:") for ln in lines[2:-1]):
        return None, None, "FIX: return a single envelope."
    return tid, "\n".join(lines[2 : end_positions[0]]), None


def render(text: str) -> str:
    tid, body, err = _parse_envelope(text)
    if err is not None or tid is None or body is None:
        raise ValueError(err or "FIX: invalid envelope")
    det = _detect(body)
    if det is None:
        raise ValueError("FIX: expected one JSON object with one unambiguous SQL task.")
    if det != tid:
        raise ValueError(f"FIX: input matches task {det!r}, not {tid!r}. Set task_id to {det!r}.")
    return json.dumps(DISPATCH[tid](body), sort_keys=True, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render Suite 19 SQL engineering report")
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    try:
        print(render(open(args.input, encoding="utf-8").read()))
        return 0
    except ValueError as exc:
        print(str(exc))
        return 1
    except Exception as exc:
        print(f"FIX: render error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
