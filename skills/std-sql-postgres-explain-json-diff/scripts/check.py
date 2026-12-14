#!/usr/bin/env python3
"""Independent verification checker for SQL Engineering, Schema DDL, Execution Plan & Query Audit Suite (16 standards)."""
from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal
import json
import math
import re
import sys
from typing import Any

KNOWN_TASKS = (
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
    "std-sql-weighted-avg-zero-div-safe",
)
KNOWN_SET = frozenset(KNOWN_TASKS)
NAME_PAT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
RESERVED_RUST = frozenset({
    "as", "break", "const", "continue", "crate", "else", "enum", "extern", "false", "fn", "for",
    "if", "impl", "in", "let", "loop", "match", "mod", "move", "mut", "pub", "ref", "return",
    "self", "Self", "static", "struct", "super", "trait", "true", "type", "unsafe", "use",
    "where", "while", "async", "await", "dyn", "abstract", "become", "box", "do", "final",
    "macro", "override", "priv", "try", "typeof", "unsized", "virtual", "yield",
})
CONSTR_HEAD = re.compile(r"^(?:CONSTRAINT\b|PRIMARY\s+KEY\b|FOREIGN\s+KEY\b|UNIQUE\b|CHECK\s*\()", re.I)


def _reject_const(tok: str) -> Any:
    raise ValueError(tok)


def _unique_obj(items: list[tuple[str, Any]]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for k, v in items:
        if k in res:
            raise ValueError(f"dup:{k}")
        res[k] = v
    return res


def _load_strict(s: str) -> Any:
    return json.loads(s, parse_constant=_reject_const, object_pairs_hook=_unique_obj)


def _finite_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _strict_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _rnd(v: float, d: int = 4) -> float:
    x = round(float(v), d)
    return 0.0 if x == 0.0 else x


def _lex_sql(text: str) -> list[tuple[bool, bool, str]]:
    """Return list of (is_code, is_comment, chunk)."""
    out: list[tuple[bool, bool, str]] = []
    pos, end = 0, len(text)
    code_start = 0

    def emit_code(upto: int) -> None:
        nonlocal code_start
        if upto > code_start:
            out.append((True, False, text[code_start:upto]))

    while pos < end:
        c = text[pos]
        nxt = text[pos + 1] if pos + 1 < end else ""
        if c == "$" and (tag := re.match(r"\$(?:[A-Za-z_][A-Za-z_0-9]*)?\$", text[pos:])):
            emit_code(pos)
            delim = tag.group()
            close = text.find(delim, pos + len(delim))
            j = end if close < 0 else close + len(delim)
            out.append((False, False, text[pos:j]))
            pos = code_start = j
        elif c == "'" or c == '"':
            emit_code(pos)
            q = c
            j = pos + 1
            while j < end:
                if text[j] == q:
                    if j + 1 < end and text[j + 1] == q:
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            out.append((False, False, text[pos:j]))
            pos = code_start = j
        elif c == "-" and nxt == "-":
            emit_code(pos)
            nl = text.find("\n", pos + 2)
            j = end if nl < 0 else nl + 1
            out.append((False, True, text[pos:j]))
            pos = code_start = j
        elif c == "/" and nxt == "*":
            emit_code(pos)
            depth, j = 1, end
            for token in re.compile(r"/\*|\*/").finditer(text, pos + 2):
                depth += 1 if token.group() == "/*" else -1
                if not depth:
                    j = token.end()
                    break
            out.append((False, True, text[pos:j]))
            pos = code_start = j
        else:
            pos += 1
    emit_code(end)
    return out


def _sql_structure(text: str) -> str:
    return "".join(seg if code else " " * len(seg) for code, _, seg in _lex_sql(text))


def _no_comments(sql: str) -> str:
    return "".join(" " if is_cmt else seg for _, is_cmt, seg in _lex_sql(sql))


def _map_code(sql: str, fn: Any) -> str:
    return "".join(fn(seg) if is_code else seg for is_code, _, seg in _lex_sql(sql))


def _csv_items(body: str) -> list[str]:
    res, cur, dep, sq, dq = [], [], 0, False, False
    i, n = 0, len(body)
    while i < n:
        c = body[i]
        if c == "'" and not dq:
            if sq and i + 1 < n and body[i + 1] == "'":
                cur.append("''")
                i += 2
                continue
            sq = not sq
            cur.append(c)
        elif c == '"' and not sq:
            dq = not dq
            cur.append(c)
        elif not sq and not dq:
            if c == "(":
                dep += 1
                cur.append(c)
            elif c == ")":
                dep = max(0, dep - 1)
                cur.append(c)
            elif c == "," and dep == 0:
                res.append("".join(cur).strip())
                cur = []
            else:
                cur.append(c)
        else:
            cur.append(c)
        i += 1
    if cur:
        s = "".join(cur).strip()
        if s:
            res.append(s)
    return res


def _extract_tables(ddl_in: str) -> list[dict[str, Any]] | None:
    ddl = _no_comments(ddl_in)
    found: list[dict[str, Any]] = []
    hdr_re = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s*\(", re.I)
    cursor = 0
    masked = _sql_structure(ddl)
    while m := hdr_re.search(masked, cursor):
        tname = m.group(1).lower()
        i, depth, in_sq = m.end(), 1, False
        while i < len(ddl) and depth > 0:
            ch = ddl[i]
            if ch == "'":
                in_sq = not in_sq
            elif not in_sq:
                depth += 1 if ch == "(" else (-1 if ch == ")" else 0)
            i += 1
        if depth != 0:
            return None
        inner = ddl[m.end() : i - 1]
        cursor = i
        cols, fks, pks, tcs = [], [], [], []
        for entry in _csv_items(inner):
            if not entry:
                continue
            if CONSTR_HEAD.match(entry.lstrip()):
                tcs.append(entry.strip())
                if mpk := re.search(r"PRIMARY\s+KEY\s*\(([^)]+)\)", entry, re.I):
                    pks.extend(x.strip().lower() for x in mpk.group(1).split(",") if x.strip())
                if mfk := re.search(r"FOREIGN\s+KEY\s*\(([^)]+)\)\s+REFERENCES\s+([A-Za-z_][A-Za-z0-9_.]*)(?:\s*\(([^)]+)\))?(.*)", entry, re.I):
                    fks.append({
                        "columns": [x.strip().lower() for x in mfk.group(1).split(",") if x.strip()],
                        "ref_table": mfk.group(2).lower(),
                        "on_delete_cascade": bool(re.search(r"ON\s+DELETE\s+CASCADE", mfk.group(4) or "", re.I)),
                    })
                continue
            mc = re.match(
                r"([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z0-9_]+(?:\s*\([^)]*\))?(?:\s*\[\])?(?:\s+PRECISION|\s+WITH\s+TIME\s+ZONE|\s+WITHOUT\s+TIME\s+ZONE)?)(.*)",
                entry,
                re.I | re.S,
            )
            if not mc:
                return None
            cn, ct, rest = mc.group(1).lower(), re.sub(r"\s+", " ", mc.group(2).strip()).upper(), (mc.group(3) or "").strip()
            if any(col["name"] == cn for col in cols):
                return None
            structural = _sql_structure(rest)
            nn = bool(re.search(r"\bNOT\s+NULL\b|\bPRIMARY\s+KEY\b", structural, re.I))
            if re.search(r"\bPRIMARY\s+KEY\b", structural, re.I):
                pks.append(cn)
            if mref := re.search(r"\bREFERENCES\s+([A-Za-z_][A-Za-z0-9_.]*)(?:\s*\(([^)]+)\))?(.*)", structural, re.I):
                fks.append({"columns": [cn], "ref_table": mref.group(1).lower(), "on_delete_cascade": bool(re.search(r"ON\s+DELETE\s+CASCADE", mref.group(3) or "", re.I))})
            cols.append({"name": cn, "type": ct, "not_null": nn, "rest": rest})
        pk_cols = set(pks)
        for col in cols:
            if col["name"] in pk_cols:
                col["not_null"] = True
        found.append({"name": tname, "columns": cols, "fks": fks, "pks": pks, "table_constraints": tcs})
    return found


def _route_task(raw: str) -> str | None:
    s = raw.strip()
    if not s.startswith("{"):
        return None
    try:
        obj = _load_strict(s)
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    keys = set(obj.keys())
    mapping = (
        (("plan_before", "plan_after"), "std-sql-postgres-explain-json-diff"),
        (("dep_ddl",), "std-sql-table-dependency-order"),
        (("fk_audit_ddl",), "std-sql-foreign-key-cascade-audit"),
        (("tx_blocks",), "std-sql-deadlock-lock-order-audit"),
        (("star_sql", "schema_ddl"), "std-sql-select-star-expand"),
        (("arrow_ddl",), "std-sql-ddl-to-arrow-schema"),
        (("rust_ddl",), "std-sql-ddl-to-rust-serde-struct"),
        (("sqlite_loose_ddl",), "std-sql-sqlite-strict-table-ddl"),
        (("check_rules",), "std-sql-check-constraint-synth"),
        (("partition_spec",), "std-sql-postgres-partition-ddl"),
        (("rls_spec",), "std-sql-postgres-rls-policy-gen"),
        (("index_predicates",), "std-sql-postgres-gin-gist-index"),
        (("null_audit_sql",), "std-sql-null-three-valued-audit"),
        (("money_audit_sql",), "std-sql-float-money-decimal-fix"),
        (("tz_audit_sql",), "std-sql-timestamp-tz-audit"),
        (("div_audit_sql",), "std-sql-weighted-avg-zero-div-safe"),
    )
    matches = [tid for triggers, tid in mapping if keys.intersection(triggers)]
    return matches[0] if len(matches) == 1 else None


def _v_plan(raw: str) -> dict[str, Any]:
    tid = "std-sql-postgres-explain-json-diff"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict):
        return {"task_id": tid, "status": "invalid", "error": "EXPECTED_OBJECT"}
    pb, pa = d.get("plan_before"), d.get("plan_after")
    if pb is None or pa is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_PLAN"}

    def parse_one(doc: Any) -> dict[str, Any] | None:
        if isinstance(doc, list):
            if len(doc) != 1 or not isinstance(doc[0], dict):
                return None
            doc = doc[0]
        if not isinstance(doc, dict) or not isinstance(doc.get("Plan"), dict):
            return None
        root = doc["Plan"]
        ms = doc.get("Execution Time", root.get("Actual Total Time"))
        if not _finite_num(ms) or float(ms) < 0:
            return None
        scans: list[dict[str, str]] = []
        stack = [root]
        while stack:
            nd = stack.pop()
            if not isinstance(nd, dict) or not isinstance(nd.get("Node Type"), str):
                return None
            nt = nd["Node Type"]
            if not nt.strip():
                return None
            if "Scan" in nt:
                scans.append({"relation": str(nd.get("Relation Name", "")), "node_type": nt})
            for fld in ("Shared Hit Blocks", "Shared Read Blocks", "Temp Read Blocks", "Temp Written Blocks"):
                if fld in nd and (not _strict_int(nd[fld]) or nd[fld] < 0):
                    return None
            if "Plans" in nd:
                if not isinstance(nd["Plans"], list):
                    return None
                stack.extend(nd["Plans"])
        if len({x["relation"] for x in scans}) != len(scans):
            return None
        return {
            "ms": float(ms),
            "hits": int(root.get("Shared Hit Blocks", 0)),
            "reads": int(root.get("Shared Read Blocks", 0)),
            "spill": (int(root.get("Temp Read Blocks", 0)) + int(root.get("Temp Written Blocks", 0))) * 8192,
            "scans": {s["relation"]: s["node_type"] for s in sorted(scans, key=lambda x: (x["relation"], x["node_type"]))},
        }

    b, a = parse_one(pb), parse_one(pa)
    if b is None or a is None:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_EXPLAIN_PLAN"}
    changes = [{"relation": rel, "before": b["scans"].get(rel), "after": a["scans"].get(rel)} for rel in sorted(set(b["scans"]) | set(a["scans"])) if b["scans"].get(rel) != a["scans"].get(rel)]
    return {
        "task_id": tid, "status": "valid",
        "total_time_ms_delta": _rnd(a["ms"] - b["ms"]),
        "shared_hit_blocks_delta": a["hits"] - b["hits"],
        "shared_read_blocks_delta": a["reads"] - b["reads"],
        "temp_spill_bytes_delta": a["spill"] - b["spill"],
        "scan_node_changes": changes,
    }


def _v_dep(raw: str) -> dict[str, Any]:
    tid = "std-sql-table-dependency-order"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("dep_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    if not isinstance(d["dep_ddl"], str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    clean = _sql_structure(d["dep_ddl"])
    tbls = _extract_tables(clean)
    if tbls is None:
        return {"task_id": tid, "status": "invalid", "error": "UNBALANCED_DDL"}
    deps: dict[str, set[str]] = {}
    for t in tbls:
        if t["name"] in deps:
            return {"task_id": tid, "status": "invalid", "error": "DUPLICATE_DECLARATION"}
        deps[t["name"]] = {fk["ref_table"] for fk in t["fks"] if fk["ref_table"] != t["name"]}
    for mv in re.finditer(r"CREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+([A-Za-z_][A-Za-z0-9_.]*)\s+AS\s+([^;]+)", clean, re.I):
        if re.search(r"\bFROM\b[^;]*,", mv.group(2), re.I):
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_VIEW_SOURCE"}
        vn = mv.group(1).lower()
        if vn in deps:
            return {"task_id": tid, "status": "invalid", "error": "DUPLICATE_DECLARATION"}
        deps[vn] = {m.group(1).lower() for m in re.finditer(r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_.]*)", mv.group(2), re.I) if m.group(1).lower() != vn}
    if not deps:
        return {"task_id": tid, "status": "needs_more_data", "error": "NO_CREATE_STATEMENTS"}
    if any(ds - set(deps) for ds in deps.values()):
        return {"task_id": tid, "status": "invalid", "error": "UNDECLARED_DEPENDENCY"}
    rem = {k: set(v) for k, v in deps.items()}
    order: list[str] = []
    while rem:
        avail = sorted(k for k, ds in rem.items() if not ds)
        if not avail:
            return {"task_id": tid, "status": "invalid", "error": "DEPENDENCY_CYCLE"}
        pick = avail[0]
        order.append(pick)
        del rem[pick]
        for ds in rem.values():
            ds.discard(pick)
    return {"task_id": tid, "status": "valid", "create_order": order, "drop_order": list(reversed(order))}


def _v_fk(raw: str) -> dict[str, Any]:
    tid = "std-sql-foreign-key-cascade-audit"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("fk_audit_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    if not isinstance(d["fk_audit_ddl"], str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    clean = _sql_structure(d["fk_audit_ddl"])
    tbls = _extract_tables(clean)
    if tbls is None or not tbls:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    idxs: dict[str, list[list[str]]] = {t["name"]: ([t["pks"]] if t["pks"] else []) for t in tbls}
    for mi in re.finditer(r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?[A-Za-z_][A-Za-z0-9_]*\s+ON\s+([A-Za-z_][A-Za-z0-9_.]*)\s*\(([^)]+)\)", clean, re.I):
        if re.match(r"\s*WHERE\b", clean[mi.end():], re.I):
            continue
        idxs.setdefault(mi.group(1).lower(), []).append([c.strip().split()[0].lower() for c in mi.group(2).split(",") if c.strip()])
    unidx, casc, g = [], [], {t["name"]: set() for t in tbls}
    for t in tbls:
        for fk in t["fks"]:
            fc = fk["columns"]
            g[t["name"]].add(fk["ref_table"])
            if not any(len(ix) >= len(fc) and ix[: len(fc)] == fc for ix in idxs.get(t["name"], [])):
                unidx.append({"table": t["name"], "columns": fc, "ref_table": fk["ref_table"]})
            if fk["on_delete_cascade"]:
                casc.append({"table": t["name"], "columns": fc, "ref_table": fk["ref_table"]})
    cycs, seen = [], set()
    for st in sorted(g):
        q: list[tuple[str, list[str]]] = [(st, [st])]
        while q:
            u, p = q.pop()
            for v in sorted(g.get(u, set())):
                if v == st and len(p) >= 2:
                    key = tuple(sorted(set(p)))
                    if key not in seen:
                        seen.add(key)
                        cycs.append(p + [st])
                elif v not in p and v in g:
                    q.append((v, p + [v]))
    return {
        "task_id": tid, "status": "valid",
        "unindexed_fks": sorted(unidx, key=lambda x: (x["table"], x["columns"])),
        "cascade_paths": sorted(casc, key=lambda x: (x["table"], x["columns"])),
        "fk_cycles": sorted(cycs),
        "has_findings": bool(unidx or casc or cycs),
    }


def _v_deadlock(raw: str) -> dict[str, Any]:
    tid = "std-sql-deadlock-lock-order-audit"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("tx_blocks") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_TX_BLOCKS"}
    txs = d["tx_blocks"]
    if isinstance(txs, list) and len(txs) < 2:
        return {"task_id": tid, "status": "needs_more_data", "error": "INSUFFICIENT_TX_BLOCKS"}
    if not isinstance(txs, list) or not all(isinstance(x, str) and x.strip() for x in txs):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_TX_BLOCK"}
    lp = re.compile(r"\b(?:UPDATE|DELETE\s+FROM|INSERT\s+INTO)\s+([A-Za-z_][A-Za-z0-9_.]*)|\bFROM\s+([A-Za-z_][A-Za-z0-9_.]*)[^;]*\bFOR\s+UPDATE\b", re.I)
    orders, edges, adj = [], {}, {}
    for idx, blk in enumerate(txs):
        seq: list[str] = []
        for m in lp.finditer(_sql_structure(blk)):
            tb = (m.group(1) or m.group(2)).lower()
            if tb not in seq:
                seq.append(tb)
        orders.append(seq)
        for i, a in enumerate(seq):
            adj.setdefault(a, set())
            for b in seq[i + 1 :]:
                edges.setdefault((a, b), set()).add(idx)
                adj[a].add(b)
                adj.setdefault(b, set())
    pairs, seen = [], set()
    for a, b in sorted(edges):
        if (b, a) in edges:
            k = (min(a, b), max(a, b))
            if k not in seen:
                seen.add(k)
                pairs.append({"tables": list(k), "tx_ab": sorted(edges[(k[0], k[1])]), "tx_ba": sorted(edges[(k[1], k[0])])})
    # Reachability check for arbitrary directed cycle
    cycle = bool(pairs)
    if not cycle:
        for st in adj:
            vis = set()
            stk = list(adj[st])
            while stk:
                cur = stk.pop()
                if cur == st:
                    cycle = True
                    break
                if cur not in vis:
                    vis.add(cur)
                    stk.extend(adj.get(cur, ()))
            if cycle:
                break
    return {"task_id": tid, "status": "valid", "tx_lock_orders": orders, "deadlock_risk": cycle, "conflicting_pairs": pairs}


_STOP_KW = frozenset({"WHERE", "ON", "USING", "INNER", "LEFT", "RIGHT", "FULL", "CROSS", "NATURAL", "OUTER", "JOIN", "ORDER", "GROUP", "LIMIT", "HAVING", "UNION", "EXCEPT", "INTERSECT"})


def _v_star(raw: str) -> dict[str, Any]:
    tid = "std-sql-select-star-expand"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("schema_ddl") or not d.get("star_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_DDL_OR_SQL"}
    if not isinstance(d["schema_ddl"], str) or not isinstance(d["star_sql"], str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_INPUT"}
    tbls = _extract_tables(d["schema_ddl"])
    if tbls is None or not tbls:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    tmap = {t["name"]: [c["name"] for c in t["columns"]] for t in tbls}
    sql = _no_comments(d["star_sql"]).strip()
    ms = re.match(r"^SELECT\s+(.*?)\s+FROM\s+(.*)$", sql, re.I | re.S)
    if not ms:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SELECT_SQL"}
    proj, rest = ms.group(1), ms.group(2)
    modifier = ""
    prefix = re.match(r"(DISTINCT|ALL)\s+", proj, re.I)
    if prefix:
        modifier = prefix.group(1).upper() + " "
        proj = proj[prefix.end():]
        if re.match(r"ON\b", proj, re.I):
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_PROJECTION"}
    me = re.search(r"\b(?:WHERE|GROUP\s+BY|HAVING|ORDER\s+BY|LIMIT|UNION|EXCEPT|INTERSECT)\b|;", rest, re.I)
    clause = rest[: me.start()].strip() if me else rest.strip()
    if not clause or "(" in re.sub(r"\bUSING\s*\([^)]*\)", "", clause, flags=re.I) or re.search(r"\bNATURAL\b", clause, re.I):
        return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_FROM_CLAUSE"}
    parts = re.split(r"(?:,|\b(?:INNER|LEFT(?:\s+OUTER)?|RIGHT(?:\s+OUTER)?|FULL(?:\s+OUTER)?|CROSS)?\s*JOIN\b)", clause, flags=re.I)
    refs = []
    for idx, seg in enumerate(parts):
        seg = seg.strip()
        if not seg:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_FROM_CLAUSE"}
        mu = re.search(r"\bUSING\s*\(([^)]+)\)", seg, re.I)
        ucols = {c.strip().lower() for c in mu.group(1).split(",") if c.strip()} if (mu and idx > 0) else set()
        toks = re.split(r"\b(?:ON|USING)\b", seg, maxsplit=1, flags=re.I)[0].strip().split()
        if not toks or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", toks[0]):
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_FROM_CLAUSE"}
        tn = toks[0].lower()
        if len(toks) == 1:
            al = tn
        elif len(toks) == 2 and toks[1].upper() not in _STOP_KW and NAME_PAT.match(toks[1]):
            al = toks[1].lower()
        elif len(toks) == 3 and toks[1].upper() == "AS" and NAME_PAT.match(toks[2]):
            al = toks[2].lower()
        else:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_FROM_CLAUSE"}
        if tn not in tmap:
            return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_TABLE_IN_QUERY"}
        refs.append((al, tn, ucols))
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
    amap = {a: t for a, t, _ in refs}
    exp = []
    for it in _csv_items(proj):
        if it == "*":
            for al, tn, skip in refs:
                for c in tmap[tn]:
                    if c not in skip:
                        exp.append(c if c in merged or len(refs) == 1 else f"{al}.{c}")
        elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.\*", it):
            al = it[:-2].lower()
            if al not in amap:
                return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_ALIAS_STAR"}
            for col in tmap[amap[al]]:
                exp.append(col if al == refs[0][0] and col in merged else f"{al}.{col}")
        else:
            exp.append(it)
    return {"task_id": tid, "status": "valid", "expanded_columns": exp, "expanded_sql": f"SELECT {modifier}{', '.join(exp)} FROM {rest}"}


def _arrow_t(u: str) -> dict[str, Any] | None:
    u = u.upper().strip()
    if u.endswith("[]"):
        inn = _arrow_t(u[:-2].strip())
        return None if inn is None else {"type": "list", "item": inn}
    if m := re.fullmatch(r"(?:NUMERIC|DECIMAL)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", u):
        p, s = int(m.group(1)), int(m.group(2))
        return {"type": "decimal128", "precision": p, "scale": s} if (1 <= p <= 38 and 0 <= s <= p) else None
    tbl = {
        "BIGINT": {"type": "int64"}, "INT8": {"type": "int64"},
        "INT": {"type": "int32"}, "INTEGER": {"type": "int32"}, "INT4": {"type": "int32"},
        "SMALLINT": {"type": "int16"}, "INT2": {"type": "int16"},
        "DOUBLE": {"type": "float64"}, "DOUBLE PRECISION": {"type": "float64"}, "FLOAT8": {"type": "float64"},
        "REAL": {"type": "float32"}, "FLOAT4": {"type": "float32"},
        "BOOL": {"type": "bool"}, "BOOLEAN": {"type": "bool"},
        "UUID": {"type": "fixed_size_binary", "byte_width": 16, "extension": "arrow.uuid"},
        "DATE": {"type": "date32"}, "BYTEA": {"type": "binary"}, "BLOB": {"type": "binary"},
    }
    if u in tbl:
        return tbl[u]
    if u in ("TEXT", "VARCHAR", "JSONB", "JSON") or u.startswith(("VARCHAR(", "CHAR(")):
        return {"type": "utf8"}
    if u in ("TIMESTAMPTZ", "TIMESTAMP WITH TIME ZONE") or re.fullmatch(r"TIMESTAMP\s*\(\s*\d+\s*\)\s+WITH\s+TIME\s+ZONE", u):
        return {"type": "timestamp", "unit": "us", "timezone": "UTC"}
    if u in ("TIMESTAMP", "TIMESTAMP WITHOUT TIME ZONE") or re.fullmatch(r"TIMESTAMP\s*\(\s*\d+\s*\)(?:\s+WITHOUT\s+TIME\s+ZONE)?", u):
        return {"type": "timestamp", "unit": "us", "timezone": None}
    return None


def _v_arrow(raw: str) -> dict[str, Any]:
    tid = "std-sql-ddl-to-arrow-schema"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("arrow_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    if not isinstance(d["arrow_ddl"], str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    tbls = _extract_tables(d["arrow_ddl"])
    if tbls is None or len(tbls) != 1 or not tbls[0]["columns"]:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    flds = []
    for c in tbls[0]["columns"]:
        at = _arrow_t(c["type"])
        if at is None:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_SQL_TYPE"}
        flds.append({"name": c["name"], "arrow": at, "nullable": not c["not_null"]})
    return {"task_id": tid, "status": "valid", "table": tbls[0]["name"], "fields": flds}


def _rust_t(u: str) -> str | None:
    u = u.upper().strip()
    if u.startswith(("NUMERIC", "DECIMAL")):
        return "rust_decimal::Decimal"
    if u in ("TEXT", "VARCHAR", "UUID") or u.startswith("VARCHAR("):
        return "String"
    return {
        "BIGINT": "i64", "INT8": "i64", "INT": "i32", "INTEGER": "i32", "INT4": "i32",
        "SMALLINT": "i16", "INT2": "i16", "DOUBLE": "f64", "DOUBLE PRECISION": "f64",
        "FLOAT8": "f64", "REAL": "f64", "BOOL": "bool", "BOOLEAN": "bool",
        "TIMESTAMPTZ": "chrono::DateTime<chrono::Utc>", "TIMESTAMP WITH TIME ZONE": "chrono::DateTime<chrono::Utc>",
        "TIMESTAMP": "chrono::NaiveDateTime", "TIMESTAMP WITHOUT TIME ZONE": "chrono::NaiveDateTime",
        "DATE": "chrono::NaiveDate", "BYTEA": "Vec<u8>", "BLOB": "Vec<u8>",
    }.get(u)


def _v_rust(raw: str) -> dict[str, Any]:
    tid = "std-sql-ddl-to-rust-serde-struct"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("rust_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    if not isinstance(d["rust_ddl"], str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    tbls = _extract_tables(d["rust_ddl"])
    if tbls is None or len(tbls) != 1 or not tbls[0]["columns"]:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    t = tbls[0]
    sn = "".join(p.capitalize() for p in re.split(r"[_.]", t["name"]) if p)
    lines = ["#[derive(Debug, Clone, Serialize, Deserialize)]", f"pub struct {sn} {{"]
    flds = []
    for c in t["columns"]:
        rt = _rust_t(c["type"])
        if rt is None:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_SQL_TYPE"}
        ft = rt if c["not_null"] else f"Option<{rt}>"
        nm = c["name"]
        if nm in RESERVED_RUST:
            lines.append(f'    #[serde(rename = "{nm}")]')
            lines.append(f"    pub r#{nm}: {ft},")
        else:
            lines.append(f"    pub {nm}: {ft},")
        flds.append({"name": nm, "rust_type": ft})
    lines.append("}")
    return {"task_id": tid, "status": "valid", "struct_name": sn, "fields": flds, "rust_code": "\n".join(lines)}


def _v_sqlite(raw: str) -> dict[str, Any]:
    tid = "std-sql-sqlite-strict-table-ddl"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("sqlite_loose_ddl"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_DDL"}
    if not isinstance(d["sqlite_loose_ddl"], str):
        return {"task_id": tid, "status": "invalid", "error": "NON_STRING_DDL"}
    tbls = _extract_tables(d["sqlite_loose_ddl"])
    if tbls is None or len(tbls) != 1 or not tbls[0]["columns"]:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    t = tbls[0]
    smap = {
        "INT": "INT", "INTEGER": "INTEGER", "BIGINT": "INTEGER", "SMALLINT": "INTEGER", "BOOL": "INTEGER", "BOOLEAN": "INTEGER",
        "REAL": "REAL", "FLOAT": "REAL", "DOUBLE": "REAL", "DOUBLE PRECISION": "REAL", "NUMERIC": "REAL",
        "TEXT": "TEXT", "VARCHAR": "TEXT", "CHAR": "TEXT", "DATETIME": "TEXT", "TIMESTAMP": "TEXT", "DATE": "TEXT",
        "BLOB": "BLOB", "BYTEA": "BLOB",
    }
    layout = _sql_structure(d["sqlite_loose_ddl"])
    prefix = "IF NOT EXISTS " if re.search(r"\bIF\s+NOT\s+EXISTS\b", layout, re.I) else ""
    suffix = ", WITHOUT ROWID" if re.search(r"\bWITHOUT\s+ROWID\s*;?\s*$", layout, re.I) else ""
    defs = []
    for c in t["columns"]:
        st = smap.get(re.sub(r"\s*\([^)]*\)", "", c["type"]).strip().upper())
        if st is None:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_SQLITE_TYPE"}
        defs.append(f"{c['name']} {st} {c['rest']}" if c["rest"] else f"{c['name']} {st}")
    defs.extend(t["table_constraints"])
    return {"task_id": tid, "status": "valid", "table": t["name"], "strict_ddl": f"CREATE TABLE {prefix}{t['name']} ({', '.join(defs)}) STRICT{suffix};"}


def _v_check(raw: str) -> dict[str, Any]:
    tid = "std-sql-check-constraint-synth"
    try:
        d = json.loads(raw, parse_float=Decimal, parse_constant=_reject_const, object_pairs_hook=_unique_obj)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("check_rules") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_CHECK_RULES"}
    rules = d["check_rules"]
    if isinstance(rules, list) and not rules:
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_CHECK_RULES"}
    if not isinstance(rules, list):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_RULES_LIST"}
    out = []
    def numeric(value):
        return (type(value) in (int, Decimal) and Decimal(value).is_finite()
                and abs(Decimal(value).adjusted()) <= 1000)

    for r in rules:
        if not isinstance(r, dict) or "kind" not in r:
            return {"task_id": tid, "status": "invalid", "error": "MALFORMED_RULE"}
        k = r["kind"]
        if k == "enum":
            col, vs = r.get("column"), r.get("values")
            if not isinstance(col, str) or not NAME_PAT.match(col) or not isinstance(vs, list) or not vs or not all(isinstance(v, str) for v in vs):
                return {"task_id": tid, "status": "invalid", "error": "INVALID_ENUM_RULE"}
            quoted = ", ".join("'" + v.replace("'", "''") + "'" for v in vs)
            out.append(f"CHECK ({col} IN ({quoted}))")
        elif k == "range":
            col, lo, hi = r.get("column"), r.get("min"), r.get("max")
            if not isinstance(col, str) or not NAME_PAT.match(col) or (lo is None and hi is None):
                return {"task_id": tid, "status": "invalid", "error": "INVALID_RANGE_RULE"}
            if (lo is not None and not numeric(lo)) or (hi is not None and not numeric(hi)):
                return {"task_id": tid, "status": "invalid", "error": "NON_NUMERIC_BOUND"}
            if lo is not None and hi is not None and Decimal(str(lo)) > Decimal(str(hi)):
                return {"task_id": tid, "status": "invalid", "error": "INVERTED_RANGE_BOUNDS"}
            ps = ([f"{col} >= {lo}"] if lo is not None else []) + ([f"{col} <= {hi}"] if hi is not None else [])
            out.append(f"CHECK ({' AND '.join(ps)})")
        elif k == "regex":
            col, pat = r.get("column"), r.get("pattern")
            if not isinstance(col, str) or not NAME_PAT.match(col) or not isinstance(pat, str) or not pat:
                return {"task_id": tid, "status": "invalid", "error": "INVALID_REGEX_RULE"}
            try:
                re.compile(pat)
            except re.error:
                return {"task_id": tid, "status": "invalid", "error": "MALFORMED_REGEX"}
            out.append(f"CHECK ({col} ~ '" + pat.replace("'", "''") + "')")
        elif k == "order":
            lf, op, rt = r.get("left"), r.get("op"), r.get("right")
            if not isinstance(lf, str) or not NAME_PAT.match(lf) or not isinstance(rt, str) or not NAME_PAT.match(rt) or op not in ("<", "<=", ">", ">="):
                return {"task_id": tid, "status": "invalid", "error": "INVALID_ORDER_RULE"}
            out.append(f"CHECK ({lf} {op} {rt})")
        else:
            return {"task_id": tid, "status": "invalid", "error": "UNKNOWN_RULE_KIND"}
    return {"task_id": tid, "status": "valid", "constraints": out}


def _v_part(raw: str) -> dict[str, Any]:
    tid = "std-sql-postgres-partition-ddl"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("partition_spec") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_PARTITION_SPEC"}
    sp = d["partition_spec"]
    if not isinstance(sp, dict):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SPEC"}
    tbl, pk, pkey, sym, mos = sp.get("table"), sp.get("pk"), sp.get("partition_key"), sp.get("start_month"), sp.get("months")
    if not tbl or not pk or not pkey or not sym or mos is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "INCOMPLETE_PARTITION_SPEC"}
    if not all(isinstance(x, str) and NAME_PAT.match(x) for x in (tbl, pk, pkey)):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_IDENTIFIER"}
    if len(tbl) + 8 > 63 or max(len(pk), len(pkey)) > 63:
        return {"task_id": tid, "status": "invalid", "error": "IDENTIFIER_TOO_LONG"}
    if pk.lower() == pkey.lower():
        return {"task_id": tid, "status": "invalid", "error": "OVERLAPPING_PK_AND_PARTITION_KEY"}
    if not _strict_int(mos) or not (1 <= mos <= 24) or not isinstance(sym, str) or not re.fullmatch(r"\d{4}-\d{2}", sym):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_MONTH_COUNT" if (isinstance(sym, str) and re.fullmatch(r"\d{4}-\d{2}", sym)) else "INVALID_START_MONTH"}
    y, m = int(sym[:4]), int(sym[5:7])
    try:
        date(y, m, 1)
    except ValueError:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_START_MONTH"}
    ch = []
    cy, cm = y, m
    for _ in range(mos):
        ny, nm = (cy + 1, 1) if cm == 12 else (cy, cm + 1)
        if ny > 9999:
            return {"task_id": tid, "status": "invalid", "error": "INVALID_START_MONTH"}
        ch.append(f"CREATE TABLE {tbl}_{cy:04d}_{cm:02d} PARTITION OF {tbl} FOR VALUES FROM ('{cy:04d}-{cm:02d}-01T00:00:00Z') TO ('{ny:04d}-{nm:02d}-01T00:00:00Z');")
        cy, cm = ny, nm
    return {
        "task_id": tid, "status": "valid",
        "parent_ddl": f"CREATE TABLE {tbl} ({pk} BIGINT NOT NULL, {pkey} TIMESTAMPTZ NOT NULL, PRIMARY KEY ({pk}, {pkey})) PARTITION BY RANGE ({pkey});",
        "child_ddls": ch, "default_ddl": f"CREATE TABLE {tbl}_default PARTITION OF {tbl} DEFAULT;",
    }


def _v_rls(raw: str) -> dict[str, Any]:
    tid = "std-sql-postgres-rls-policy-gen"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("rls_spec") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_RLS_SPEC"}
    sp = d["rls_spec"]
    if not isinstance(sp, dict):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_SPEC"}
    ddl, tc, st = sp.get("ddl"), sp.get("tenant_column"), sp.get("session_setting", "app.tenant_id")
    if not ddl or not tc:
        return {"task_id": tid, "status": "needs_more_data", "error": "INCOMPLETE_RLS_SPEC"}
    if not isinstance(ddl, str) or not isinstance(tc, str) or not NAME_PAT.match(tc) or not isinstance(st, str) or not re.fullmatch(r"[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*", st):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_RLS_PARAMS"}
    tbls = _extract_tables(ddl)
    if tbls is None or len(tbls) != 1:
        return {"task_id": tid, "status": "invalid", "error": "MALFORMED_DDL"}
    t = tbls[0]
    cmap = {c["name"]: c["type"] for c in t["columns"]}
    if tc.lower() not in cmap:
        return {"task_id": tid, "status": "invalid", "error": "TENANT_COLUMN_NOT_IN_DDL"}
    ct = re.sub(r"\s*\([^)]*\)", "", cmap[tc.lower()]).strip().upper()
    cast = {"UUID": "::uuid", "BIGINT": "::bigint", "INT8": "::bigint", "INT": "::integer", "INTEGER": "::integer", "INT4": "::integer", "SMALLINT": "::smallint", "INT2": "::smallint", "TEXT": "::text", "VARCHAR": "::text", "CHAR": "::text"}.get(ct)
    if cast is None:
        return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_TENANT_TYPE"}
    ex = f"{tc.lower()} = current_setting('{st}', true){cast}"
    return {"task_id": tid, "status": "valid", "table": t["name"], "tenant_column": tc.lower(), "statements": [f"ALTER TABLE {t['name']} ENABLE ROW LEVEL SECURITY;", f"ALTER TABLE {t['name']} FORCE ROW LEVEL SECURITY;", f"CREATE POLICY {t['name'].split('.')[-1]}_tenant_isolation ON {t['name']} USING ({ex}) WITH CHECK ({ex});"]}


def _v_idx(raw: str) -> dict[str, Any]:
    tid = "std-sql-postgres-gin-gist-index"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or d.get("index_predicates") is None:
        return {"task_id": tid, "status": "needs_more_data", "error": "MISSING_PREDICATES"}
    ps = d["index_predicates"]
    if isinstance(ps, list) and not ps:
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_PREDICATES"}
    if not isinstance(ps, list):
        return {"task_id": tid, "status": "invalid", "error": "INVALID_PREDICATES_LIST"}
    out, seen = [], set()
    for p in ps:
        if not isinstance(p, dict):
            return {"task_id": tid, "status": "invalid", "error": "MALFORMED_PREDICATE"}
        tb, cl, op = p.get("table"), p.get("column"), p.get("op")
        if not (isinstance(tb, str) and NAME_PAT.match(tb) and isinstance(cl, str) and NAME_PAT.match(cl) and isinstance(op, str)):
            return {"task_id": tid, "status": "invalid", "error": "INVALID_PREDICATE_FIELDS"}
        meth = {"@>": "GIN", "@@": "GIN", "&&": "GIN", "<->": "GIST", "&&_range": "GIST", "gist_geo": "GIST", "monotonic_range": "BRIN"}.get(op)
        if meth is None:
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_OPERATOR"}
        nm = f"idx_{tb}_{cl}_{meth.lower()}"
        if len(nm) > 63:
            return {"task_id": tid, "status": "invalid", "error": "IDENTIFIER_TOO_LONG"}
        if nm.lower() in seen:
            return {"task_id": tid, "status": "invalid", "error": "DUPLICATE_INDEX_NAME"}
        seen.add(nm.lower())
        out.append({"method": meth, "ddl": f"CREATE INDEX {nm} ON {tb} USING {meth} ({cl});"})
    return {"task_id": tid, "status": "valid", "indexes": out}


def _v_null(raw: str) -> dict[str, Any]:
    tid = "std-sql-null-three-valued-audit"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("null_audit_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SQL"}
    sql = d["null_audit_sql"]
    if not isinstance(sql, str) or not re.search(r"\bSELECT\b", _no_comments(sql), re.I):
        return {"task_id": tid, "status": "invalid", "error": "NOT_A_SELECT_QUERY"}
    fnd: set[str] = set()

    def rw(s: str) -> str:
        if re.search(r"(?<![!<>=])\s*={1,2}\s*NULL\b", s, re.I):
            fnd.add("EQ_NULL")
            s = re.sub(r"(?<![!<>=])\s*={1,2}\s*NULL\b", " IS NULL", s, flags=re.I)
        if re.search(r"\s*(?:!=|<>)\s*NULL\b", s, re.I):
            fnd.add("NEQ_NULL")
            s = re.sub(r"\s*(?:!=|<>)\s*NULL\b", " IS NOT NULL", s, flags=re.I)
        if re.search(r"\bNOT\s+IN\s*\(\s*SELECT\b", s, re.I):
            fnd.add("NOT_IN_SUBQUERY")
        if re.search(r"\bNOT\s*\(\s*[A-Za-z_][A-Za-z0-9_.]*\s*=\s*[^)]+\)", s, re.I):
            fnd.add("NEGATED_NULLABLE_EQ")
            s = re.sub(r"\bNOT\s*\(\s*([A-Za-z_][A-Za-z0-9_.]*)\s*=\s*([^)]+)\)", r"\1 IS DISTINCT FROM \2", s, flags=re.I)
        return s

    out_sql = _map_code(sql, rw)
    return {"task_id": tid, "status": "valid", "findings": sorted(fnd), "has_issues": bool(fnd), "rewritten_sql": out_sql}


_MONEY_PAT = re.compile(r"(?:^|_)(?:price|amount|amt|cost|fee|tax|balance|total|revenue|rev|salary|wage|payment|discount|subtotal|credit|debit)(?:$|_)", re.I)


def _v_money(raw: str) -> dict[str, Any]:
    tid = "std-sql-float-money-decimal-fix"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("money_audit_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SQL"}
    sql = d["money_audit_sql"]
    if not isinstance(sql, str) or not re.search(r"\b(CREATE\s+TABLE|SELECT)\b", _no_comments(sql), re.I):
        return {"task_id": tid, "status": "invalid", "error": "UNRECOGNIZED_SQL"}
    flg: set[str] = set()

    def rw(s: str) -> str:
        def rep(m: re.Match[str]) -> str:
            c = m.group(1)
            if _MONEY_PAT.search(c):
                flg.add(c.lower())
                return f"{c} DECIMAL(18,2)"
            return m.group(0)
        return re.sub(r"\b([A-Za-z_][A-Za-z0-9_]*)\s+(?:DOUBLE\s+PRECISION|FLOAT8|FLOAT4|FLOAT|REAL)\b(?:\s*\(\s*\d+\s*\))?", rep, s, flags=re.I)

    out_sql = _map_code(sql, rw)
    return {"task_id": tid, "status": "valid", "flagged_columns": sorted(flg), "has_float_money": bool(flg), "rewritten_sql": out_sql}


def _v_tz(raw: str) -> dict[str, Any]:
    tid = "std-sql-timestamp-tz-audit"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("tz_audit_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SQL"}
    sql = d["tz_audit_sql"]
    if not isinstance(sql, str) or not re.search(r"\b(CREATE\s+TABLE|SELECT|ALTER\s+TABLE)\b", _no_comments(sql), re.I):
        return {"task_id": tid, "status": "invalid", "error": "UNRECOGNIZED_SQL"}
    fnd: set[str] = set()
    ts_re = re.compile(r"\bTIMESTAMP\b(?!\s*(?:\(\s*\d+\s*\)\s*)?WITH\s+TIME\s+ZONE)(?:\s*(\(\s*\d+\s*\)))?(?:\s+WITHOUT\s+TIME\s+ZONE)?", re.I)

    def rw(s: str) -> str:
        if ts_re.search(s):
            fnd.add("NAIVE_TIMESTAMP")
            s = ts_re.sub(lambda m: "TIMESTAMPTZ" + (m.group(1) or ""), s)
        if re.search(r"\bNOW\s*\(\s*\)", s, re.I):
            fnd.add("LOCAL_NOW")
            s = re.sub(r"\bNOW\s*\(\s*\)", "CURRENT_TIMESTAMP", s, flags=re.I)
        if re.search(r"\bCURRENT_DATE\b", s, re.I):
            fnd.add("LOCAL_CURRENT_DATE")
            s = re.sub(r"\bCURRENT_DATE\b", "(CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date", s, flags=re.I)
        return s

    out_sql = _map_code(sql, rw)
    return {"task_id": tid, "status": "valid", "findings": sorted(fnd), "has_tz_issues": bool(fnd), "rewritten_sql": out_sql}


def _v_div(raw: str) -> dict[str, Any]:
    tid = "std-sql-weighted-avg-zero-div-safe"
    try:
        d = _load_strict(raw)
    except Exception:
        return {"task_id": tid, "status": "invalid", "error": "INVALID_JSON"}
    if not isinstance(d, dict) or not d.get("div_audit_sql"):
        return {"task_id": tid, "status": "needs_more_data", "error": "EMPTY_SQL"}
    sql = d["div_audit_sql"]
    if not isinstance(sql, str) or not re.search(r"\bSELECT\b", _no_comments(sql), re.I):
        return {"task_id": tid, "status": "invalid", "error": "NOT_A_SELECT_QUERY"}
    # Operands are identifiers or calls with at most one level of inner calls.
    cnt = 0
    operand = r"[A-Za-z_][A-Za-z0-9_.]*(?:\((?:[^()/]|\([^()/]*\))*\))?"
    dp = re.compile(rf"(?<![\w.])({operand})\s*/\s*({operand})(?![\w.(])")
    for code in (text for code, _, text in _lex_sql(sql) if code):
        if sum(1 for _ in dp.finditer(code)) != code.count("/"):
            return {"task_id": tid, "status": "invalid", "error": "UNSUPPORTED_DIVISION"}

    def rw(s: str) -> str:
        def rep(m: re.Match[str]) -> str:
            nonlocal cnt
            n, dn = m.group(1).strip(), m.group(2).strip()
            if dn.upper().startswith("NULLIF("):
                return m.group(0)
            cnt += 1
            return f"CAST({n} AS DOUBLE PRECISION) / NULLIF({dn}, 0)"
        return dp.sub(rep, s)

    out_sql = _map_code(sql, rw)
    return {"task_id": tid, "status": "valid", "rewrites": cnt, "rewritten_sql": out_sql}


RECOMPUTE = {
    "std-sql-postgres-explain-json-diff": _v_plan,
    "std-sql-table-dependency-order": _v_dep,
    "std-sql-foreign-key-cascade-audit": _v_fk,
    "std-sql-deadlock-lock-order-audit": _v_deadlock,
    "std-sql-select-star-expand": _v_star,
    "std-sql-ddl-to-arrow-schema": _v_arrow,
    "std-sql-ddl-to-rust-serde-struct": _v_rust,
    "std-sql-sqlite-strict-table-ddl": _v_sqlite,
    "std-sql-check-constraint-synth": _v_check,
    "std-sql-postgres-partition-ddl": _v_part,
    "std-sql-postgres-rls-policy-gen": _v_rls,
    "std-sql-postgres-gin-gist-index": _v_idx,
    "std-sql-null-three-valued-audit": _v_null,
    "std-sql-float-money-decimal-fix": _v_money,
    "std-sql-timestamp-tz-audit": _v_tz,
    "std-sql-weighted-avg-zero-div-safe": _v_div,
}


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    try:
        out = _load_strict(output_text)
    except Exception as exc:
        return [f"FIX: output must be valid JSON ({exc})"]
    if not isinstance(out, dict):
        return ["FIX: output must be a JSON object"]
    tid = out.get("task_id")
    if not isinstance(tid, str) or tid not in KNOWN_SET:
        return [f"FIX: unknown task_id {tid!r}"]
    det = _route_task(raw_input)
    if det != tid:
        return ["FIX: task_id does not match the input payload format."]
    expected = RECOMPUTE[tid](raw_input)
    if json.dumps(out, sort_keys=True) != json.dumps(expected, sort_keys=True):
        return ["FIX: computed output disagrees with deterministic verification."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _load_strict(output_text)
    exp = case_obj.get("expected")
    if isinstance(exp, dict) and json.dumps(out, sort_keys=True) != json.dumps(exp, sort_keys=True):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check Suite 19 SQL engineering report")
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(open(args.case, encoding="utf-8").read())
    out_text = open(args.output, encoding="utf-8").read()
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
