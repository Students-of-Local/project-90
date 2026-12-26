#!/usr/bin/env python3
"""Independent checker for n91-cloud-sec-03."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'sre runbook markdown bash blocks to destructive-command audit': 'sec-runbook-command-lint', 'deploy schedule csv + blackout windows to freeze-conflict list': 'sec-change-freeze-calendar', 'restic snapshots & stats json to stale-host & size audit': 'sec-restic-repo-stats-audit', 'velero schedule & backupstoragelocation yaml to ttl & cron lint': 'sec-velero-backup-schedule', 'systemd-resolved resolved.conf to dot, dnssec & fallback lint': 'sec-systemd-resolved-lint', 'traefik / caddy json access logs to per-route p99 & 5xx card': 'sec-traefik-accesslog-p99', 'ndjson event stream spec to streaming jq -c aggregation filter': 'sec-jq-ndjson-rollup', 'nested json fixture + target values to exact jq/gron path query': 'sec-jless-gron-path-extract', 'multi-csv join & filter spec to verified qsv/xsv cli pipeline': 'sec-xsv-qsv-csv-pipeline', 'tabular csv/jsonl transform spec to verified miller mlr chain': 'sec-miller-mlr-transform', 'parquet/csv paths + query goal to read-only duckdb cli command': 'sec-duckdb-cli-parquet-sql', 'encoding & crlf spec to safe iconv/dos2unix conversion plan': 'sec-iconv-bom-lineend-fix', 'large csv/log split spec to header-preserving split/awk argv': 'sec-split-csplit-chunk-argv', 'html fixture + target fields to verified htmlq/pup css selector': 'sec-htmlq-pup-selector', 'shell arithmetic spec to scale-verified bc -l / awk expression': 'sec-bc-dc-awk-fixed-math', 'repo history query spec to exact git log --format & filter argv': 'sec-git-log-format-argv', 'branch divergence spec to safe git rev-list ahead/behind cmd': 'sec-git-revlist-ahead-behind', 'repo path/blob purge spec to dry-run git filter-repo arguments': 'sec-git-filter-repo-args', 'multi-branch workspace spec to collision-free git worktree cmds': 'sec-git-worktree-ops-argv', 'regression check command to deterministic git bisect run script': 'sec-git-bisect-run-script'}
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

def _v_runbook(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cmds"]
    if not _ok_s(raw): return _err("sec-runbook-command-lint")
    cs = _items(raw)
    if cs is None: return _err("sec-runbook-command-lint")
    bad = sum(1 for c in cs if any(tok in c.lower() for tok in ("rm -rf", "mkfs", "dd if=", "drop ")))
    return {"task_id": "sec-runbook-command-lint", "status": "valid", "destructive_count": bad, "safe": bad == 0}

def _v_freeze(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["deploys"]
    if not _ok_s(raw): return _err("sec-change-freeze-calendar")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("sec-change-freeze-calendar")
    hits = sum(1 for _, w in rs if w.lower() == "freeze")
    return {"task_id": "sec-change-freeze-calendar", "status": "valid", "deploy_count": len(rs), "conflict_count": hits}

def _v_restic(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["hosts"]
    if not _ok_s(raw): return _err("sec-restic-repo-stats-audit")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("sec-restic-repo-stats-audit")
    stale = 0
    for _, age_s in rs:
        age = _to_int(age_s)
        if age is None or age < 0: return _err("sec-restic-repo-stats-audit")
        if age > 24: stale += 1
    return {"task_id": "sec-restic-repo-stats-audit", "status": "valid", "host_count": len(rs), "stale_hosts": stale}

def _v_velero(f: dict[str, Any]) -> dict[str, Any]:
    ttl_h, ok = f["ttl_hours"], f["cron_valid"]
    if not bool(_ok_i(ttl_h) and ttl_h >= 0 and type(ok) is bool): return _err("sec-velero-backup-schedule")
    return {"task_id": "sec-velero-backup-schedule", "status": "valid", "schedule_ok": ok and ttl_h >= 24, "ttl_days": ttl_h // 24}

def _v_resolved(f: dict[str, Any]) -> dict[str, Any]:
    dot, dnssec = f["dot_mode"], f["dnssec_mode"]
    if not bool(_ok_s(dot) and _ok_s(dnssec)): return _err("sec-systemd-resolved-lint")
    hardened = dot.strip().lower() == "yes" and dnssec.strip().lower() == "yes"
    return {"task_id": "sec-systemd-resolved-lint", "status": "valid", "hardened": hardened}

def _v_traefik(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["reqs"]
    if not _ok_s(raw): return _err("sec-traefik-accesslog-p99")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("sec-traefik-accesslog-p99")
    err5 = 0
    mx = 0
    for code_s, ms_s in rs:
        code, ms = _to_int(code_s), _to_int(ms_s)
        if code is None or ms is None or ms < 0: return _err("sec-traefik-accesslog-p99")
        if 500 <= code <= 599: err5 += 1
        if ms > mx: mx = ms
    return {"task_id": "sec-traefik-accesslog-p99", "status": "valid", "req_count": len(rs), "err5xx_count": err5, "max_ms": mx}

def _v_jq(f: dict[str, Any]) -> dict[str, Any]:
    grp, agg = f["group_field"], f["agg_fn"]
    if not bool(_ok_s(grp) and _ok_s(agg)): return _err("sec-jq-ndjson-rollup")
    g, a = grp.strip(), agg.strip()
    if a not in {"count", "sum", "avg", "min", "max", "length", "add", "group_by", "keys", "sort_by", "unique"}:
        return _err("sec-jq-ndjson-rollup")
    if re.fullmatch(r"\.?[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*", g) is None:
        return _err("sec-jq-ndjson-rollup")
    return {"task_id": "sec-jq-ndjson-rollup", "status": "valid", "filter_cmd": f"jq -c '{a}({g})'"}

def _v_gron(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["path_parts"]
    if not _ok_s(raw): return _err("sec-jless-gron-path-extract")
    ps = _items(raw)
    if ps is None: return _err("sec-jless-gron-path-extract")
    return {"task_id": "sec-jless-gron-path-extract", "status": "valid", "jq_path": "." + ".".join(ps), "depth": len(ps)}

def _v_qsv(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cols"]
    if not _ok_s(raw): return _err("sec-xsv-qsv-csv-pipeline")
    cs = _items(raw)
    if cs is None: return _err("sec-xsv-qsv-csv-pipeline")
    return {"task_id": "sec-xsv-qsv-csv-pipeline", "status": "valid", "selected_cols": ",".join(cs), "col_count": len(cs)}

def _v_mlr(f: dict[str, Any]) -> dict[str, Any]:
    verb, fmt = f["verb"], f["out_fmt"]
    if not bool(_ok_s(verb) and _ok_s(fmt)): return _err("sec-miller-mlr-transform")
    return {"task_id": "sec-miller-mlr-transform", "status": "valid", "verb": verb.strip().lower(), "out_fmt": fmt.strip().lower()}

def _v_duck(f: dict[str, Any]) -> dict[str, Any]:
    tbl, ro = f["source_path"], f["readonly"]
    if not bool(_ok_s(tbl) and type(ro) is bool): return _err("sec-duckdb-cli-parquet-sql")
    return {"task_id": "sec-duckdb-cli-parquet-sql", "status": "valid", "safe_cli": ro and tbl.strip().endswith(".parquet")}

def _v_iconv(f: dict[str, Any]) -> dict[str, Any]:
    src, dst = f["from_enc"], f["to_enc"]
    if not bool(_ok_s(src) and _ok_s(dst)): return _err("sec-iconv-bom-lineend-fix")
    return {"task_id": "sec-iconv-bom-lineend-fix", "status": "valid", "needs_convert": src.strip().lower() != dst.strip().lower()}

def _v_split(f: dict[str, Any]) -> dict[str, Any]:
    lines_n, chunk = f["total_lines"], f["chunk_lines"]
    if not bool(_ok_i(lines_n) and lines_n >= 0 and _ok_i(chunk) and chunk >= 1): return _err("sec-split-csplit-chunk-argv")
    return {"task_id": "sec-split-csplit-chunk-argv", "status": "valid", "chunk_count": (lines_n + chunk - 1) // chunk}

def _v_htmlq(f: dict[str, Any]) -> dict[str, Any]:
    sel, attr = f["selector"], f["extract_attr"]
    if not bool(_ok_s(sel) and _ok_s(attr)): return _err("sec-htmlq-pup-selector")
    return {"task_id": "sec-htmlq-pup-selector", "status": "valid", "selector": sel.strip(), "attr": attr.strip()}

def _v_bc(f: dict[str, Any]) -> dict[str, Any]:
    num, den, scale = f["num"], f["den"], f["scale"]
    if not bool(_ok_i(num) and _ok_i(den) and den != 0 and _ok_i(scale) and 0 <= scale <= 6): return _err("sec-bc-dc-awk-fixed-math")
    return {"task_id": "sec-bc-dc-awk-fixed-math", "status": "valid", "int_quot": num // den, "scale": scale}

def _v_gitlog(f: dict[str, Any]) -> dict[str, Any]:
    n, author = f["max_count"], f["author"]
    if not bool(_ok_i(n) and 1 <= n <= 1000 and _ok_s(author)): return _err("sec-git-log-format-argv")
    return {"task_id": "sec-git-log-format-argv", "status": "valid", "max_count": n, "author": author.strip()}

def _v_revlist(f: dict[str, Any]) -> dict[str, Any]:
    ahead, behind = f["ahead"], f["behind"]
    if not bool(_ok_i(ahead) and ahead >= 0 and _ok_i(behind) and behind >= 0): return _err("sec-git-revlist-ahead-behind")
    return {"task_id": "sec-git-revlist-ahead-behind", "status": "valid", "diverged": ahead > 0 and behind > 0, "net": ahead - behind}

def _v_filter(f: dict[str, Any]) -> dict[str, Any]:
    raw, dry = f["purge_paths"], f["dry_run"]
    if not bool(_ok_s(raw) and type(dry) is bool): return _err("sec-git-filter-repo-args")
    ps = _items(raw)
    if ps is None: return _err("sec-git-filter-repo-args")
    return {"task_id": "sec-git-filter-repo-args", "status": "valid", "path_count": len(ps), "safe_preview": dry}

def _v_wt(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["branches"]
    if not _ok_s(raw): return _err("sec-git-worktree-ops-argv")
    bs = _items(raw)
    if bs is None: return _err("sec-git-worktree-ops-argv")
    dups = len(bs) - len(set(bs))
    return {"task_id": "sec-git-worktree-ops-argv", "status": "valid", "worktree_count": len(bs), "collision_free": dups == 0}

def _v_bisect(f: dict[str, Any]) -> dict[str, Any]:
    commits, cmd = f["commit_span"], f["test_cmd"]
    if not bool(_ok_i(commits) and commits >= 1 and _ok_s(cmd)): return _err("sec-git-bisect-run-script")
    steps = 0
    rem = commits
    while rem > 1:
        rem = (rem + 1) // 2
        steps += 1
    return {"task_id": "sec-git-bisect-run-script", "status": "valid", "max_steps": steps, "cmd_len": len(cmd.strip())}

DISPATCH = {
    "sec-runbook-command-lint": (("cmds",), _v_runbook),
    "sec-change-freeze-calendar": (("deploys",), _v_freeze),
    "sec-restic-repo-stats-audit": (("hosts",), _v_restic),
    "sec-velero-backup-schedule": (("cron_valid", "ttl_hours"), _v_velero),
    "sec-systemd-resolved-lint": (("dnssec_mode", "dot_mode"), _v_resolved),
    "sec-traefik-accesslog-p99": (("reqs",), _v_traefik),
    "sec-jq-ndjson-rollup": (("agg_fn", "group_field"), _v_jq),
    "sec-jless-gron-path-extract": (("path_parts",), _v_gron),
    "sec-xsv-qsv-csv-pipeline": (("cols",), _v_qsv),
    "sec-miller-mlr-transform": (("out_fmt", "verb"), _v_mlr),
    "sec-duckdb-cli-parquet-sql": (("readonly", "source_path"), _v_duck),
    "sec-iconv-bom-lineend-fix": (("from_enc", "to_enc"), _v_iconv),
    "sec-split-csplit-chunk-argv": (("chunk_lines", "total_lines"), _v_split),
    "sec-htmlq-pup-selector": (("extract_attr", "selector"), _v_htmlq),
    "sec-bc-dc-awk-fixed-math": (("den", "num", "scale"), _v_bc),
    "sec-git-log-format-argv": (("author", "max_count"), _v_gitlog),
    "sec-git-revlist-ahead-behind": (("ahead", "behind"), _v_revlist),
    "sec-git-filter-repo-args": (("dry_run", "purge_paths"), _v_filter),
    "sec-git-worktree-ops-argv": (("branches",), _v_wt),
    "sec-git-bisect-run-script": (("commit_span", "test_cmd"), _v_bisect),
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
    rt = check_runtime(case_or_input, output_text)
    if rt:
        return rt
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
