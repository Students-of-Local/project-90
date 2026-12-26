#!/usr/bin/env python3
"""Independent checker for n93-sw-dev-05."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'proto3 rpcs with google.api.http options to rest route collision audit': 'sw-api-grpc-http-transcode-lint', 'grpc method sla & idempotency list to valid service_config json': 'sw-api-grpc-service-config-gen', 'websocket channel events spec to valid asyncapi 3.0 yaml contract': 'sw-api-asyncapi-ws-contract', 'json-rpc 2.0 request/response logs to spec & error-code audit': 'sw-api-jsonrpc-batch-validator', 'event bus json samples to cloudevents 1.0 schema & type-prefix lint': 'sw-api-cloudevents-envelope-check', 'postgres pg_stat_user_tables csv to per-table autovacuum threshold math': 'sw-db-pg-autovacuum-bloat-calc', 'pg_stat_statements csv export to normalized query-digest pareto json': 'sw-db-pg-stat-statements-rollup', 'failure-rate window & half-open probe config to circuit-breaker tests': 'sw-api-circuit-breaker-fsm', 'graph/rest sparse-fieldset ?fields= query + schema to projection validator': 'sw-api-field-mask-whitelist', 'service dependency manifest to separated /healthz vs /readyz probes': 'sw-api-healthz-readyz-contract', 'feature-flag rules json + user ids to deterministic murmur/sha rollout map': 'sw-api-feature-bucket-determinism', 'batch endpoint item results to rfc 9110 207 multi-status envelope': 'sw-api-batch-207-multistatus', 'gateway route definitions + probe uris to path-traversal & shadow audit': 'sw-api-gateway-route-precedence', 'tenant row-count distribution csv + shard hash to skew & hotspot json': 'sw-db-shard-hot-partition-audit', 'domain event stream + snapshot records to state-projection parity proof': 'sw-api-event-sourcing-replay-check', 'multi-region backend request & error csv to weighted global sli report': 'sw-api-regional-slo-rollup', 'canonical request json + idempotency-key cases to 409/422 conflict suite': 'sw-api-idempotency-payload-hash', 'browser origin + request headers vs api gateway cors matrix to verdict': 'sw-api-cors-preflight-header-check', 'graphql sdl list fields & pagination args to @cost/@listsize directives': 'sw-api-graphql-cost-directive-gen', 'microservice rpc call-graph latencies to hop-by-hop deadline budgets': 'sw-api-grpc-deadline-budget-tree'}
_HEAD_RX = re.compile(r"^(?:(?:Subject|Ticket|Work Request):\s*|Memo\s*-\s*)(.+?)\s*$", re.IGNORECASE)
_BUL_RX = re.compile(r"^-\s*([a-z][a-z0-9_]*):\s*(.*?)\s*$")
_INT_RX = re.compile(r"^-?[0-9]+$")


def _ok_i(v: Any) -> bool:
    return type(v) is int

def _ctrl_hit(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _ctrl_hit(v)

def _err(tid: str) -> dict[str, Any]:
    out = {"status": "invalid", "error": "bad_input", "task_id": tid}
    return out

def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    out = {"missing": sorted(missing), "status": "needs_more_data", "task_id": tid}
    return out

def _to_int(s: str) -> int | None:
    neg = s.startswith("-")
    dg = s[1:] if neg else s
    if len(dg) == 0:
        return None
    for ch in dg:
        if ch < "0" or ch > "9":
            return None
    val = int(dg)
    return -val if neg else val

def _items(raw: str) -> list[str] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    return parts

def _tbl(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _cycle_found(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    st: dict[str, int] = {}
    for start in nodes:
        if st.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        st[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = st.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    st[v] = 1
                    stack.append((v, 0))
            else:
                st[u] = 2
                stack.pop()
    return False


def _v_grpc_http(f: dict[str, Any]) -> dict[str, Any]:
    routes = f["routes"]
    if not _ok_s(routes): return _err("sw-api-grpc-http-transcode-lint")
    rs = _items(routes)
    if rs is None: return _err("sw-api-grpc-http-transcode-lint")
    dups = len(rs) - len(set(rs))
    return {"task_id": "sw-api-grpc-http-transcode-lint", "status": "valid", "collisions": dups, "clean": dups == 0}

def _v_grpc_cfg(f: dict[str, Any]) -> dict[str, Any]:
    idem, max_att = f["idempotent"], f["max_attempts"]
    if not bool(type(idem) is bool and _ok_i(max_att) and 1 <= max_att <= 5): return _err("sw-api-grpc-service-config-gen")
    return {"task_id": "sw-api-grpc-service-config-gen", "status": "valid", "retry_enabled": idem and max_att > 1, "max_attempts": max_att}

def _v_asyncapi(f: dict[str, Any]) -> dict[str, Any]:
    chan, msgs = f["channel"], f["msg_cnt"]
    if not bool(_ok_s(chan) and _ok_i(msgs) and msgs >= 1): return _err("sw-api-asyncapi-ws-contract")
    return {"task_id": "sw-api-asyncapi-ws-contract", "status": "valid", "channel": chan, "msg_cnt": msgs}

def _v_jsonrpc(f: dict[str, Any]) -> dict[str, Any]:
    ver, err_code = f["jsonrpc_ver"], f["error_code"]
    if not bool(_ok_s(ver) and _ok_i(err_code)): return _err("sw-api-jsonrpc-batch-validator")
    std = err_code in (-32700, -32600, -32601, -32602, -32603)
    return {"task_id": "sw-api-jsonrpc-batch-validator", "status": "valid", "valid_ver": ver == "2.0", "std_error": std}

def _v_cloudevt(f: dict[str, Any]) -> dict[str, Any]:
    spec_v, evt_type = f["specversion"], f["evt_type"]
    if not bool(_ok_s(spec_v) and _ok_s(evt_type)): return _err("sw-api-cloudevents-envelope-check")
    return {"task_id": "sw-api-cloudevents-envelope-check", "status": "valid", "valid_env": spec_v == "1.0" and "." in evt_type}

def _v_pgvac(f: dict[str, Any]) -> dict[str, Any]:
    live, base_t = f["live_tuples"], f["base_thresh"]
    if not bool(_ok_i(live) and live >= 0 and _ok_i(base_t) and base_t >= 0): return _err("sw-db-pg-autovacuum-bloat-calc")
    return {"task_id": "sw-db-pg-autovacuum-bloat-calc", "status": "valid", "trigger_dead": base_t + (live // 5)}

def _v_pgstat(f: dict[str, Any]) -> dict[str, Any]:
    calls, total_ms = f["calls"], f["total_ms"]
    if not bool(_ok_i(calls) and calls >= 1 and _ok_i(total_ms) and total_ms >= 0): return _err("sw-db-pg-stat-statements-rollup")
    return {"task_id": "sw-db-pg-stat-statements-rollup", "status": "valid", "mean_ms": total_ms // calls, "calls": calls}

def _v_cb(f: dict[str, Any]) -> dict[str, Any]:
    fails, reqs, thresh = f["fails"], f["reqs"], f["thresh_pct"]
    if not bool(_ok_i(fails) and fails >= 0 and _ok_i(reqs) and reqs >= 1 and fails <= reqs and _ok_i(thresh) and 1 <= thresh <= 100): return _err("sw-api-circuit-breaker-fsm")
    pct = (fails * 100) // reqs
    return {"task_id": "sw-api-circuit-breaker-fsm", "status": "valid", "open_circuit": pct >= thresh, "fail_pct": pct}

def _v_mask(f: dict[str, Any]) -> dict[str, Any]:
    req_f, allow_f = f["req_cols"], f["allow_cols"]
    if not bool(_ok_s(req_f) and _ok_s(allow_f)): return _err("sw-api-field-mask-whitelist")
    lr, la = _items(req_f), _items(allow_f)
    if lr is None or la is None: return _err("sw-api-field-mask-whitelist")
    bad = len(set(lr) - set(la))
    return {"task_id": "sw-api-field-mask-whitelist", "status": "valid", "disallowed": bad, "allowed": bad == 0}

def _v_health(f: dict[str, Any]) -> dict[str, Any]:
    proc_ok, db_ok = f["proc_ok"], f["db_ok"]
    if not bool(type(proc_ok) is bool and type(db_ok) is bool): return _err("sw-api-healthz-readyz-contract")
    return {"task_id": "sw-api-healthz-readyz-contract", "status": "valid", "healthz": proc_ok, "readyz": proc_ok and db_ok}

def _v_bucket(f: dict[str, Any]) -> dict[str, Any]:
    uid_num, rollout = f["user_bucket"], f["rollout_pct"]
    if not bool(_ok_i(uid_num) and 0 <= uid_num <= 99 and _ok_i(rollout) and 0 <= rollout <= 100): return _err("sw-api-feature-bucket-determinism")
    return {"task_id": "sw-api-feature-bucket-determinism", "status": "valid", "enabled": uid_num < rollout, "bucket": uid_num}

def _v_batch207(f: dict[str, Any]) -> dict[str, Any]:
    ok_n, err_n = f["ok_cnt"], f["err_cnt"]
    if not bool(_ok_i(ok_n) and ok_n >= 0 and _ok_i(err_n) and err_n >= 0 and ok_n + err_n > 0): return _err("sw-api-batch-207-multistatus")
    code = 200 if err_n == 0 else 207
    return {"task_id": "sw-api-batch-207-multistatus", "status": "valid", "http_status": code, "total": ok_n + err_n}

def _v_gateway(f: dict[str, Any]) -> dict[str, Any]:
    uri = f["probe_uri"]
    if not _ok_s(uri): return _err("sw-api-gateway-route-precedence")
    trav = ".." in uri or "%2e" in uri.lower()
    return {"task_id": "sw-api-gateway-route-precedence", "status": "valid", "traversal_risk": trav, "uri": uri}

def _v_shard(f: dict[str, Any]) -> dict[str, Any]:
    max_rows, avg_rows = f["max_rows"], f["avg_rows"]
    if not bool(_ok_i(max_rows) and max_rows >= 0 and _ok_i(avg_rows) and avg_rows >= 1): return _err("sw-db-shard-hot-partition-audit")
    ratio_x10 = (max_rows * 10) // avg_rows
    return {"task_id": "sw-db-shard-hot-partition-audit", "status": "valid", "skew_x10": ratio_x10, "hotspot": ratio_x10 >= 25}

def _v_replay(f: dict[str, Any]) -> dict[str, Any]:
    snap_seq, last_seq, state_match = f["snap_seq"], f["last_seq"], f["state_match"]
    if not bool(_ok_i(snap_seq) and snap_seq >= 0 and _ok_i(last_seq) and last_seq >= snap_seq and type(state_match) is bool): return _err("sw-api-event-sourcing-replay-check")
    return {"task_id": "sw-api-event-sourcing-replay-check", "status": "valid", "replayed": last_seq - snap_seq, "parity": state_match}

def _v_slo(f: dict[str, Any]) -> dict[str, Any]:
    good, total = f["good_reqs"], f["total_reqs"]
    if not bool(_ok_i(good) and good >= 0 and _ok_i(total) and total >= 1 and good <= total): return _err("sw-api-regional-slo-rollup")
    return {"task_id": "sw-api-regional-slo-rollup", "status": "valid", "sli_bps": (good * 10000) // total}

def _v_idemp(f: dict[str, Any]) -> dict[str, Any]:
    same_tok, same_body = f["same_tok"], f["same_body"]
    if not bool(type(same_tok) is bool and type(same_body) is bool): return _err("sw-api-idempotency-payload-hash")
    code = 200 if (not same_tok or same_body) else 422
    return {"task_id": "sw-api-idempotency-payload-hash", "status": "valid", "http_status": code}

def _v_cors(f: dict[str, Any]) -> dict[str, Any]:
    origin, allow = f["origin"], f["allow_origins"]
    if not bool(_ok_s(origin) and _ok_s(allow)): return _err("sw-api-cors-preflight-header-check")
    la = _items(allow)
    if la is None: return _err("sw-api-cors-preflight-header-check")
    return {"task_id": "sw-api-cors-preflight-header-check", "status": "valid", "allowed": origin in la or "*" in la}

def _v_gqlcost(f: dict[str, Any]) -> dict[str, Any]:
    limit, weight = f["page_limit"], f["item_weight"]
    if not bool(_ok_i(limit) and limit >= 1 and _ok_i(weight) and weight >= 1): return _err("sw-api-graphql-cost-directive-gen")
    cost = limit * weight
    return {"task_id": "sw-api-graphql-cost-directive-gen", "status": "valid", "cost": cost, "over_cap": cost > 1000}

def _v_deadline(f: dict[str, Any]) -> dict[str, Any]:
    budget_ms, hop_ms = f["budget_ms"], f["hop_ms"]
    if not bool(_ok_i(budget_ms) and budget_ms >= 0 and _ok_i(hop_ms) and hop_ms >= 0): return _err("sw-api-grpc-deadline-budget-tree")
    rem = budget_ms - hop_ms
    return {"task_id": "sw-api-grpc-deadline-budget-tree", "status": "valid", "remaining_ms": rem, "exceeded": rem < 0}


DISPATCH = {
    "sw-api-grpc-http-transcode-lint": (("routes",), _v_grpc_http),
    "sw-api-grpc-service-config-gen": (("idempotent", "max_attempts"), _v_grpc_cfg),
    "sw-api-asyncapi-ws-contract": (("channel", "msg_cnt"), _v_asyncapi),
    "sw-api-jsonrpc-batch-validator": (("error_code", "jsonrpc_ver"), _v_jsonrpc),
    "sw-api-cloudevents-envelope-check": (("evt_type", "specversion"), _v_cloudevt),
    "sw-db-pg-autovacuum-bloat-calc": (("base_thresh", "live_tuples"), _v_pgvac),
    "sw-db-pg-stat-statements-rollup": (("calls", "total_ms"), _v_pgstat),
    "sw-api-circuit-breaker-fsm": (("fails", "reqs", "thresh_pct"), _v_cb),
    "sw-api-field-mask-whitelist": (("allow_cols", "req_cols"), _v_mask),
    "sw-api-healthz-readyz-contract": (("db_ok", "proc_ok"), _v_health),
    "sw-api-feature-bucket-determinism": (("rollout_pct", "user_bucket"), _v_bucket),
    "sw-api-batch-207-multistatus": (("err_cnt", "ok_cnt"), _v_batch207),
    "sw-api-gateway-route-precedence": (("probe_uri",), _v_gateway),
    "sw-db-shard-hot-partition-audit": (("avg_rows", "max_rows"), _v_shard),
    "sw-api-event-sourcing-replay-check": (("last_seq", "snap_seq", "state_match"), _v_replay),
    "sw-api-regional-slo-rollup": (("good_reqs", "total_reqs"), _v_slo),
    "sw-api-idempotency-payload-hash": (("same_body", "same_tok"), _v_idemp),
    "sw-api-cors-preflight-header-check": (("allow_origins", "origin"), _v_cors),
    "sw-api-graphql-cost-directive-gen": (("item_weight", "page_limit"), _v_gqlcost),
    "sw-api-grpc-deadline-budget-tree": (("budget_ms", "hop_ms"), _v_deadline),
}

def _eval_wf(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in DISPATCH:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = DISPATCH[wf]
    for k in tuple(fields.keys()):
        if k not in req:
            return _err(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return fn(fields)

def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b

def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf = None
    header_seen = False
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        s = line.strip()
        if not header_seen:
            m = _HEAD_RX.match(s)
            if m:
                header_seen = True
                wf = TITLE_INDEX.get(m.group(1).strip().lower())
            continue
        mb = _BUL_RX.match(s)
        if mb:
            k, rv = mb.group(1), mb.group(2)
            if rv in ("true", "false"):
                fields[k] = (rv == "true")
            elif _INT_RX.match(rv):
                fields[k] = int(rv)
            elif len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                fields[k] = rv[1:-1]
            else:
                fields[k] = rv
    return wf, fields

def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        if not bullets and fields:
            return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key(s). Emit ONLY: [{pkeys}] with exact JSON types."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _eval_wf(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]

def check_grade(case_or_input: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case_or_input, output_text)
    if rt_errs:
        return rt_errs
    try:
        obj = json.loads(output_text.strip())
    except Exception:
        return ["FIX: output is not valid JSON."]
    exp = case_or_input.get("expected") if isinstance(case_or_input, dict) else None
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"} and type(obj.get("workflow")) is str and type(obj.get("fields")) is dict:
        return [] if _eq_strict(_eval_wf(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("runtime", "grade"):
        print("FIX: specify runtime or grade", file=sys.stderr)
        return 1
    mode = args[0]
    cp = Path(args[args.index("--case") + 1])
    op = Path(args[args.index("--output") + 1])
    case = json.loads(cp.read_text(encoding="utf-8"))
    out = op.read_text(encoding="utf-8")
    errs = check_runtime(case, out) if mode == "runtime" else check_grade(case, out)
    for e in errs:
        print(e)
    return 0 if not errs else 1

if __name__ == "__main__":
    raise SystemExit(main())
