#!/usr/bin/env python3
"""Deterministic renderer for n93-sw-dev-05."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any


def _is_int(v: Any) -> bool:
    return type(v) is int

def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _is_str(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _has_ctrl(v)

def _bad(tid: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": "bad_input"}

def _miss(tid: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

def _as_int(s: str) -> int | None:
    if not s:
        return None
    neg = s[0] == "-"
    body = s[1:] if neg else s
    if not body or not all("0" <= c <= "9" for c in body):
        return None
    return -int(body) if neg else int(body)

def _list(raw: str) -> list[str] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    return parts

def _rows(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _has_cycle(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    color: dict[str, int] = {}
    for start in nodes:
        if color.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        color[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = color.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    color[v] = 1
                    stack.append((v, 0))
            else:
                color[u] = 2
                stack.pop()
    return False


def _c_grpc_http(f: dict[str, Any]) -> dict[str, Any]:
    routes = f["routes"]
    if not _is_str(routes): return _bad("sw-api-grpc-http-transcode-lint")
    rs = _list(routes)
    if rs is None: return _bad("sw-api-grpc-http-transcode-lint")
    dups = len(rs) - len(set(rs))
    return {"task_id": "sw-api-grpc-http-transcode-lint", "status": "valid", "collisions": dups, "clean": dups == 0}

def _c_grpc_cfg(f: dict[str, Any]) -> dict[str, Any]:
    idem, max_att = f["idempotent"], f["max_attempts"]
    if not (type(idem) is bool and _is_int(max_att) and 1 <= max_att <= 5): return _bad("sw-api-grpc-service-config-gen")
    return {"task_id": "sw-api-grpc-service-config-gen", "status": "valid", "retry_enabled": idem and max_att > 1, "max_attempts": max_att}

def _c_asyncapi(f: dict[str, Any]) -> dict[str, Any]:
    chan, msgs = f["channel"], f["msg_cnt"]
    if not (_is_str(chan) and _is_int(msgs) and msgs >= 1): return _bad("sw-api-asyncapi-ws-contract")
    return {"task_id": "sw-api-asyncapi-ws-contract", "status": "valid", "channel": chan, "msg_cnt": msgs}

def _c_jsonrpc(f: dict[str, Any]) -> dict[str, Any]:
    ver, err_code = f["jsonrpc_ver"], f["error_code"]
    if not (_is_str(ver) and _is_int(err_code)): return _bad("sw-api-jsonrpc-batch-validator")
    std = err_code in (-32700, -32600, -32601, -32602, -32603)
    return {"task_id": "sw-api-jsonrpc-batch-validator", "status": "valid", "valid_ver": ver == "2.0", "std_error": std}

def _c_cloudevt(f: dict[str, Any]) -> dict[str, Any]:
    spec_v, evt_type = f["specversion"], f["evt_type"]
    if not (_is_str(spec_v) and _is_str(evt_type)): return _bad("sw-api-cloudevents-envelope-check")
    return {"task_id": "sw-api-cloudevents-envelope-check", "status": "valid", "valid_env": spec_v == "1.0" and "." in evt_type}

def _c_pgvac(f: dict[str, Any]) -> dict[str, Any]:
    live, base_t = f["live_tuples"], f["base_thresh"]
    if not (_is_int(live) and live >= 0 and _is_int(base_t) and base_t >= 0): return _bad("sw-db-pg-autovacuum-bloat-calc")
    return {"task_id": "sw-db-pg-autovacuum-bloat-calc", "status": "valid", "trigger_dead": base_t + (live // 5)}

def _c_pgstat(f: dict[str, Any]) -> dict[str, Any]:
    calls, total_ms = f["calls"], f["total_ms"]
    if not (_is_int(calls) and calls >= 1 and _is_int(total_ms) and total_ms >= 0): return _bad("sw-db-pg-stat-statements-rollup")
    return {"task_id": "sw-db-pg-stat-statements-rollup", "status": "valid", "mean_ms": total_ms // calls, "calls": calls}

def _c_cb(f: dict[str, Any]) -> dict[str, Any]:
    fails, reqs, thresh = f["fails"], f["reqs"], f["thresh_pct"]
    if not (_is_int(fails) and fails >= 0 and _is_int(reqs) and reqs >= 1 and fails <= reqs and _is_int(thresh) and 1 <= thresh <= 100): return _bad("sw-api-circuit-breaker-fsm")
    pct = (fails * 100) // reqs
    return {"task_id": "sw-api-circuit-breaker-fsm", "status": "valid", "open_circuit": pct >= thresh, "fail_pct": pct}

def _c_mask(f: dict[str, Any]) -> dict[str, Any]:
    req_f, allow_f = f["req_cols"], f["allow_cols"]
    if not (_is_str(req_f) and _is_str(allow_f)): return _bad("sw-api-field-mask-whitelist")
    lr, la = _list(req_f), _list(allow_f)
    if lr is None or la is None: return _bad("sw-api-field-mask-whitelist")
    bad = len(set(lr) - set(la))
    return {"task_id": "sw-api-field-mask-whitelist", "status": "valid", "disallowed": bad, "allowed": bad == 0}

def _c_health(f: dict[str, Any]) -> dict[str, Any]:
    proc_ok, db_ok = f["proc_ok"], f["db_ok"]
    if not (type(proc_ok) is bool and type(db_ok) is bool): return _bad("sw-api-healthz-readyz-contract")
    return {"task_id": "sw-api-healthz-readyz-contract", "status": "valid", "healthz": proc_ok, "readyz": proc_ok and db_ok}

def _c_bucket(f: dict[str, Any]) -> dict[str, Any]:
    uid_num, rollout = f["user_bucket"], f["rollout_pct"]
    if not (_is_int(uid_num) and 0 <= uid_num <= 99 and _is_int(rollout) and 0 <= rollout <= 100): return _bad("sw-api-feature-bucket-determinism")
    return {"task_id": "sw-api-feature-bucket-determinism", "status": "valid", "enabled": uid_num < rollout, "bucket": uid_num}

def _c_batch207(f: dict[str, Any]) -> dict[str, Any]:
    ok_n, err_n = f["ok_cnt"], f["err_cnt"]
    if not (_is_int(ok_n) and ok_n >= 0 and _is_int(err_n) and err_n >= 0 and ok_n + err_n > 0): return _bad("sw-api-batch-207-multistatus")
    code = 200 if err_n == 0 else 207
    return {"task_id": "sw-api-batch-207-multistatus", "status": "valid", "http_status": code, "total": ok_n + err_n}

def _c_gateway(f: dict[str, Any]) -> dict[str, Any]:
    uri = f["probe_uri"]
    if not _is_str(uri): return _bad("sw-api-gateway-route-precedence")
    trav = ".." in uri or "%2e" in uri.lower()
    return {"task_id": "sw-api-gateway-route-precedence", "status": "valid", "traversal_risk": trav, "uri": uri}

def _c_shard(f: dict[str, Any]) -> dict[str, Any]:
    max_rows, avg_rows = f["max_rows"], f["avg_rows"]
    if not (_is_int(max_rows) and max_rows >= 0 and _is_int(avg_rows) and avg_rows >= 1): return _bad("sw-db-shard-hot-partition-audit")
    ratio_x10 = (max_rows * 10) // avg_rows
    return {"task_id": "sw-db-shard-hot-partition-audit", "status": "valid", "skew_x10": ratio_x10, "hotspot": ratio_x10 >= 25}

def _c_replay(f: dict[str, Any]) -> dict[str, Any]:
    snap_seq, last_seq, state_match = f["snap_seq"], f["last_seq"], f["state_match"]
    if not (_is_int(snap_seq) and snap_seq >= 0 and _is_int(last_seq) and last_seq >= snap_seq and type(state_match) is bool): return _bad("sw-api-event-sourcing-replay-check")
    return {"task_id": "sw-api-event-sourcing-replay-check", "status": "valid", "replayed": last_seq - snap_seq, "parity": state_match}

def _c_slo(f: dict[str, Any]) -> dict[str, Any]:
    good, total = f["good_reqs"], f["total_reqs"]
    if not (_is_int(good) and good >= 0 and _is_int(total) and total >= 1 and good <= total): return _bad("sw-api-regional-slo-rollup")
    return {"task_id": "sw-api-regional-slo-rollup", "status": "valid", "sli_bps": (good * 10000) // total}

def _c_idemp(f: dict[str, Any]) -> dict[str, Any]:
    same_tok, same_body = f["same_tok"], f["same_body"]
    if not (type(same_tok) is bool and type(same_body) is bool): return _bad("sw-api-idempotency-payload-hash")
    code = 200 if (not same_tok or same_body) else 422
    return {"task_id": "sw-api-idempotency-payload-hash", "status": "valid", "http_status": code}

def _c_cors(f: dict[str, Any]) -> dict[str, Any]:
    origin, allow = f["origin"], f["allow_origins"]
    if not (_is_str(origin) and _is_str(allow)): return _bad("sw-api-cors-preflight-header-check")
    la = _list(allow)
    if la is None: return _bad("sw-api-cors-preflight-header-check")
    return {"task_id": "sw-api-cors-preflight-header-check", "status": "valid", "allowed": origin in la or "*" in la}

def _c_gqlcost(f: dict[str, Any]) -> dict[str, Any]:
    limit, weight = f["page_limit"], f["item_weight"]
    if not (_is_int(limit) and limit >= 1 and _is_int(weight) and weight >= 1): return _bad("sw-api-graphql-cost-directive-gen")
    cost = limit * weight
    return {"task_id": "sw-api-graphql-cost-directive-gen", "status": "valid", "cost": cost, "over_cap": cost > 1000}

def _c_deadline(f: dict[str, Any]) -> dict[str, Any]:
    budget_ms, hop_ms = f["budget_ms"], f["hop_ms"]
    if not (_is_int(budget_ms) and budget_ms >= 0 and _is_int(hop_ms) and hop_ms >= 0): return _bad("sw-api-grpc-deadline-budget-tree")
    rem = budget_ms - hop_ms
    return {"task_id": "sw-api-grpc-deadline-budget-tree", "status": "valid", "remaining_ms": rem, "exceeded": rem < 0}


SPECS = {
    "sw-api-grpc-http-transcode-lint": (("routes",), _c_grpc_http),
    "sw-api-grpc-service-config-gen": (("idempotent", "max_attempts"), _c_grpc_cfg),
    "sw-api-asyncapi-ws-contract": (("channel", "msg_cnt"), _c_asyncapi),
    "sw-api-jsonrpc-batch-validator": (("error_code", "jsonrpc_ver"), _c_jsonrpc),
    "sw-api-cloudevents-envelope-check": (("evt_type", "specversion"), _c_cloudevt),
    "sw-db-pg-autovacuum-bloat-calc": (("base_thresh", "live_tuples"), _c_pgvac),
    "sw-db-pg-stat-statements-rollup": (("calls", "total_ms"), _c_pgstat),
    "sw-api-circuit-breaker-fsm": (("fails", "reqs", "thresh_pct"), _c_cb),
    "sw-api-field-mask-whitelist": (("allow_cols", "req_cols"), _c_mask),
    "sw-api-healthz-readyz-contract": (("db_ok", "proc_ok"), _c_health),
    "sw-api-feature-bucket-determinism": (("rollout_pct", "user_bucket"), _c_bucket),
    "sw-api-batch-207-multistatus": (("err_cnt", "ok_cnt"), _c_batch207),
    "sw-api-gateway-route-precedence": (("probe_uri",), _c_gateway),
    "sw-db-shard-hot-partition-audit": (("avg_rows", "max_rows"), _c_shard),
    "sw-api-event-sourcing-replay-check": (("last_seq", "snap_seq", "state_match"), _c_replay),
    "sw-api-regional-slo-rollup": (("good_reqs", "total_reqs"), _c_slo),
    "sw-api-idempotency-payload-hash": (("same_body", "same_tok"), _c_idemp),
    "sw-api-cors-preflight-header-check": (("allow_origins", "origin"), _c_cors),
    "sw-api-graphql-cost-directive-gen": (("item_weight", "page_limit"), _c_gqlcost),
    "sw-api-grpc-deadline-budget-tree": (("budget_ms", "hop_ms"), _c_deadline),
}

def _compute(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in SPECS:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = SPECS[wf]
    for k in fields:
        if k not in req:
            return _bad(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(fields)


def render_output(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_payload"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPECS:
        return {"task_id": str(wf) if wf is not None else "unknown", "status": "invalid", "error": "unknown_workflow"}
    if type(fields) is not dict:
        return _bad(wf)
    return _compute(wf, fields)

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--input" in args:
        idx = args.index("--input")
        if idx + 1 >= len(args):
            print("FIX: missing --input path", file=sys.stderr)
            return 1
        raw = Path(args[idx + 1]).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    raw = raw.strip()
    if not raw:
        print("FIX: empty input", file=sys.stderr)
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON", file=sys.stderr)
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object", file=sys.stderr)
        return 1
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
