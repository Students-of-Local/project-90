#!/usr/bin/env python3
"""Deterministic renderer for n91-cloud-sec-03."""
from __future__ import annotations

import json
import re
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

def _c_runbook(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cmds"]
    if not _is_str(raw): return _bad("sec-runbook-command-lint")
    cs = _list(raw)
    if cs is None: return _bad("sec-runbook-command-lint")
    bad = sum(1 for c in cs if any(tok in c.lower() for tok in ("rm -rf", "mkfs", "dd if=", "drop ")))
    return {"task_id": "sec-runbook-command-lint", "status": "valid", "destructive_count": bad, "safe": bad == 0}

def _c_freeze(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["deploys"]
    if not _is_str(raw): return _bad("sec-change-freeze-calendar")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("sec-change-freeze-calendar")
    hits = sum(1 for _, w in rs if w.lower() == "freeze")
    return {"task_id": "sec-change-freeze-calendar", "status": "valid", "deploy_count": len(rs), "conflict_count": hits}

def _c_restic(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["hosts"]
    if not _is_str(raw): return _bad("sec-restic-repo-stats-audit")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("sec-restic-repo-stats-audit")
    stale = 0
    for _, age_s in rs:
        age = _as_int(age_s)
        if age is None or age < 0: return _bad("sec-restic-repo-stats-audit")
        if age > 24: stale += 1
    return {"task_id": "sec-restic-repo-stats-audit", "status": "valid", "host_count": len(rs), "stale_hosts": stale}

def _c_velero(f: dict[str, Any]) -> dict[str, Any]:
    ttl_h, ok = f["ttl_hours"], f["cron_valid"]
    if not (_is_int(ttl_h) and ttl_h >= 0 and type(ok) is bool): return _bad("sec-velero-backup-schedule")
    return {"task_id": "sec-velero-backup-schedule", "status": "valid", "schedule_ok": ok and ttl_h >= 24, "ttl_days": ttl_h // 24}

def _c_resolved(f: dict[str, Any]) -> dict[str, Any]:
    dot, dnssec = f["dot_mode"], f["dnssec_mode"]
    if not (_is_str(dot) and _is_str(dnssec)): return _bad("sec-systemd-resolved-lint")
    hardened = dot.strip().lower() == "yes" and dnssec.strip().lower() == "yes"
    return {"task_id": "sec-systemd-resolved-lint", "status": "valid", "hardened": hardened}

def _c_traefik(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["reqs"]
    if not _is_str(raw): return _bad("sec-traefik-accesslog-p99")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("sec-traefik-accesslog-p99")
    err5 = 0
    mx = 0
    for code_s, ms_s in rs:
        code, ms = _as_int(code_s), _as_int(ms_s)
        if code is None or ms is None or ms < 0: return _bad("sec-traefik-accesslog-p99")
        if 500 <= code <= 599: err5 += 1
        if ms > mx: mx = ms
    return {"task_id": "sec-traefik-accesslog-p99", "status": "valid", "req_count": len(rs), "err5xx_count": err5, "max_ms": mx}

def _c_jq(f: dict[str, Any]) -> dict[str, Any]:
    grp, agg = f["group_field"], f["agg_fn"]
    if not (_is_str(grp) and _is_str(agg)): return _bad("sec-jq-ndjson-rollup")
    g, a = grp.strip(), agg.strip()
    if a not in {"count", "sum", "avg", "min", "max", "length", "add", "group_by", "keys", "sort_by", "unique"}:
        return _bad("sec-jq-ndjson-rollup")
    if re.fullmatch(r"\.?[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*", g) is None:
        return _bad("sec-jq-ndjson-rollup")
    return {"task_id": "sec-jq-ndjson-rollup", "status": "valid", "filter_cmd": f"jq -c '{a}({g})'"}

def _c_gron(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["path_parts"]
    if not _is_str(raw): return _bad("sec-jless-gron-path-extract")
    ps = _list(raw)
    if ps is None: return _bad("sec-jless-gron-path-extract")
    return {"task_id": "sec-jless-gron-path-extract", "status": "valid", "jq_path": "." + ".".join(ps), "depth": len(ps)}

def _c_qsv(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cols"]
    if not _is_str(raw): return _bad("sec-xsv-qsv-csv-pipeline")
    cs = _list(raw)
    if cs is None: return _bad("sec-xsv-qsv-csv-pipeline")
    return {"task_id": "sec-xsv-qsv-csv-pipeline", "status": "valid", "selected_cols": ",".join(cs), "col_count": len(cs)}

def _c_mlr(f: dict[str, Any]) -> dict[str, Any]:
    verb, fmt = f["verb"], f["out_fmt"]
    if not (_is_str(verb) and _is_str(fmt)): return _bad("sec-miller-mlr-transform")
    return {"task_id": "sec-miller-mlr-transform", "status": "valid", "verb": verb.strip().lower(), "out_fmt": fmt.strip().lower()}

def _c_duck(f: dict[str, Any]) -> dict[str, Any]:
    tbl, ro = f["source_path"], f["readonly"]
    if not (_is_str(tbl) and type(ro) is bool): return _bad("sec-duckdb-cli-parquet-sql")
    return {"task_id": "sec-duckdb-cli-parquet-sql", "status": "valid", "safe_cli": ro and tbl.strip().endswith(".parquet")}

def _c_iconv(f: dict[str, Any]) -> dict[str, Any]:
    src, dst = f["from_enc"], f["to_enc"]
    if not (_is_str(src) and _is_str(dst)): return _bad("sec-iconv-bom-lineend-fix")
    return {"task_id": "sec-iconv-bom-lineend-fix", "status": "valid", "needs_convert": src.strip().lower() != dst.strip().lower()}

def _c_split(f: dict[str, Any]) -> dict[str, Any]:
    lines_n, chunk = f["total_lines"], f["chunk_lines"]
    if not (_is_int(lines_n) and lines_n >= 0 and _is_int(chunk) and chunk >= 1): return _bad("sec-split-csplit-chunk-argv")
    return {"task_id": "sec-split-csplit-chunk-argv", "status": "valid", "chunk_count": (lines_n + chunk - 1) // chunk}

def _c_htmlq(f: dict[str, Any]) -> dict[str, Any]:
    sel, attr = f["selector"], f["extract_attr"]
    if not (_is_str(sel) and _is_str(attr)): return _bad("sec-htmlq-pup-selector")
    return {"task_id": "sec-htmlq-pup-selector", "status": "valid", "selector": sel.strip(), "attr": attr.strip()}

def _c_bc(f: dict[str, Any]) -> dict[str, Any]:
    num, den, scale = f["num"], f["den"], f["scale"]
    if not (_is_int(num) and _is_int(den) and den != 0 and _is_int(scale) and 0 <= scale <= 6): return _bad("sec-bc-dc-awk-fixed-math")
    return {"task_id": "sec-bc-dc-awk-fixed-math", "status": "valid", "int_quot": num // den, "scale": scale}

def _c_gitlog(f: dict[str, Any]) -> dict[str, Any]:
    n, author = f["max_count"], f["author"]
    if not (_is_int(n) and 1 <= n <= 1000 and _is_str(author)): return _bad("sec-git-log-format-argv")
    return {"task_id": "sec-git-log-format-argv", "status": "valid", "max_count": n, "author": author.strip()}

def _c_revlist(f: dict[str, Any]) -> dict[str, Any]:
    ahead, behind = f["ahead"], f["behind"]
    if not (_is_int(ahead) and ahead >= 0 and _is_int(behind) and behind >= 0): return _bad("sec-git-revlist-ahead-behind")
    return {"task_id": "sec-git-revlist-ahead-behind", "status": "valid", "diverged": ahead > 0 and behind > 0, "net": ahead - behind}

def _c_filter(f: dict[str, Any]) -> dict[str, Any]:
    raw, dry = f["purge_paths"], f["dry_run"]
    if not (_is_str(raw) and type(dry) is bool): return _bad("sec-git-filter-repo-args")
    ps = _list(raw)
    if ps is None: return _bad("sec-git-filter-repo-args")
    return {"task_id": "sec-git-filter-repo-args", "status": "valid", "path_count": len(ps), "safe_preview": dry}

def _c_wt(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["branches"]
    if not _is_str(raw): return _bad("sec-git-worktree-ops-argv")
    bs = _list(raw)
    if bs is None: return _bad("sec-git-worktree-ops-argv")
    dups = len(bs) - len(set(bs))
    return {"task_id": "sec-git-worktree-ops-argv", "status": "valid", "worktree_count": len(bs), "collision_free": dups == 0}

def _c_bisect(f: dict[str, Any]) -> dict[str, Any]:
    commits, cmd = f["commit_span"], f["test_cmd"]
    if not (_is_int(commits) and commits >= 1 and _is_str(cmd)): return _bad("sec-git-bisect-run-script")
    steps = 0
    rem = commits
    while rem > 1:
        rem = (rem + 1) // 2
        steps += 1
    return {"task_id": "sec-git-bisect-run-script", "status": "valid", "max_steps": steps, "cmd_len": len(cmd.strip())}

SPECS = {
    "sec-runbook-command-lint": (("cmds",), _c_runbook),
    "sec-change-freeze-calendar": (("deploys",), _c_freeze),
    "sec-restic-repo-stats-audit": (("hosts",), _c_restic),
    "sec-velero-backup-schedule": (("cron_valid", "ttl_hours"), _c_velero),
    "sec-systemd-resolved-lint": (("dnssec_mode", "dot_mode"), _c_resolved),
    "sec-traefik-accesslog-p99": (("reqs",), _c_traefik),
    "sec-jq-ndjson-rollup": (("agg_fn", "group_field"), _c_jq),
    "sec-jless-gron-path-extract": (("path_parts",), _c_gron),
    "sec-xsv-qsv-csv-pipeline": (("cols",), _c_qsv),
    "sec-miller-mlr-transform": (("out_fmt", "verb"), _c_mlr),
    "sec-duckdb-cli-parquet-sql": (("readonly", "source_path"), _c_duck),
    "sec-iconv-bom-lineend-fix": (("from_enc", "to_enc"), _c_iconv),
    "sec-split-csplit-chunk-argv": (("chunk_lines", "total_lines"), _c_split),
    "sec-htmlq-pup-selector": (("extract_attr", "selector"), _c_htmlq),
    "sec-bc-dc-awk-fixed-math": (("den", "num", "scale"), _c_bc),
    "sec-git-log-format-argv": (("author", "max_count"), _c_gitlog),
    "sec-git-revlist-ahead-behind": (("ahead", "behind"), _c_revlist),
    "sec-git-filter-repo-args": (("dry_run", "purge_paths"), _c_filter),
    "sec-git-worktree-ops-argv": (("branches",), _c_wt),
    "sec-git-bisect-run-script": (("commit_span", "test_cmd"), _c_bisect),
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
