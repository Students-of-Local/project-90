#!/usr/bin/env python3
"""Independent clean-room verifier for n94-sw-dev-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "fzf preview & bind script to shell-injection-safe quoting diff": "sec-fzf-preview-cmd-safe",
    "Failed CI run inspection spec to gh run view log filter script": "sec-gh-actions-rerun-audit",
    "GitHub API audit question to read-only gh api/pr --jq command": "sec-gh-cli-jq-query-argv",
    "Release artifact + .asc + key fingerprint to gpg --verify cmd": "sec-gpg-detach-verify-argv",
    "Helm chart release upgrade spec to safe diff & atomic argv": "sec-helm-diff-upgrade-argv",
    "CLI performance comparison spec to verified hyperfine argv": "sec-hyperfine-bench-argv",
    "Image resize & EXIF-strip spec to safe vipsthumbnail/magick cmd": "sec-imagemagick-vips-argv",
    "Local rebuild watcher spec to watchexec/entr exclude & debounce": "sec-inotify-fswatch-debounce",
    "Linux ip -j addr & ip -j route JSON to interface & route card": "sec-ip-route-addr-parse",
    "iperf3 -J JSON test result to Gbps, jitter & retransmit card": "sec-iperf3-json-summary",
    "Project dev command matrix to valid justfile with doc comments": "sec-justfile-recipe-gen",
    "Linux perf stat CSV output to IPC, cache-miss & branch card": "sec-perf-stat-flame-parse",
    "CSV headers & sample rows to typed SQLite CREATE TABLE + .import script": "sqlite-cli-import-sql",
    "Generate JSON Schema from sample payloads": "json-schema-from-sample",
    "Sample JSON payloads to compiling Go structs with json tags": "json-to-go-struct-gen",
    "Sample JSONL records to normalized SQLite/Postgres CREATE TABLE DDL": "json-to-sql-ddl-gen",
    "Targeted minimal patch for single lint rule": "lint-fix-explain",
    "Project command list to clean GNU Makefile with .PHONY": "makefile-targets-gen",
    "JSON Schema to deterministic boundary & valid test fixtures": "mock-fixture-gen",
    "package.json exports/main/types/files to ESM+CJS dual-package lint": "npm-package-exports-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "sec-fzf-preview-cmd-safe": ('uses_single_q', 'raw_interp'),
    "sec-gh-actions-rerun-audit": ('run_id', 'job_failed'),
    "sec-gh-cli-jq-query-argv": ('method', 'endpoint'),
    "sec-gpg-detach-verify-argv": ('has_asc', 'fpr_len'),
    "sec-helm-diff-upgrade-argv": ('atomic', 'dry_run'),
    "sec-hyperfine-bench-argv": ('warmup', 'runs'),
    "sec-imagemagick-vips-argv": ('width_px', 'strip_meta'),
    "sec-inotify-fswatch-debounce": ('debounce_ms', 'has_ignore'),
    "sec-ip-route-addr-parse": ('iface', 'is_up'),
    "sec-iperf3-json-summary": ('mbps', 'retrans'),
    "sec-justfile-recipe-gen": ('recipe', 'has_doc'),
    "sec-perf-stat-flame-parse": ('insns', 'cycles'),
    "sqlite-cli-import-sql": ('tbl', 'col_cnt'),
    "json-schema-from-sample": ('req_cnt', 'addl_props'),
    "json-to-go-struct-gen": ('struct_name', 'field_cnt'),
    "json-to-sql-ddl-gen": ('dialect', 'has_pk'),
    "lint-fix-explain": ('rule', 'changed_lines'),
    "makefile-targets-gen": ('targets', 'phony_ok'),
    "mock-fixture-gen": ('boundary_cnt', 'seed'),
    "npm-package-exports-lint": ('has_esm', 'has_cjs', 'has_types'),
}


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



def _exp_sw02(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    def parts(v: Any) -> list[str] | None:
        if not ok(v): return None
        ps = [p.strip() for p in v.split("|")]
        return ps if ps and all(ps) else None
    if wf == "sec-fzf-preview-cmd-safe":
        if type(f["uses_single_q"]) is not bool or type(f["raw_interp"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "safe_cmd": f["uses_single_q"] and not f["raw_interp"]}
    if wf == "sec-gh-actions-rerun-audit":
        if type(f["run_id"]) is not int or f["run_id"] <= 0 or type(f["job_failed"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "run_id": f["run_id"], "inspect_logs": f["job_failed"]}
    if wf == "sec-gh-cli-jq-query-argv":
        if f["method"] not in ("GET", "POST", "DELETE") or not ok(f["endpoint"]): return bad
        return {"task_id": wf, "status": "valid", "read_only": f["method"] == "GET", "endpoint": f["endpoint"].strip()}
    if wf == "sec-gpg-detach-verify-argv":
        if type(f["has_asc"]) is not bool or type(f["fpr_len"]) is not int or f["fpr_len"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "verify_ok": f["has_asc"] and f["fpr_len"] == 40}
    if wf == "sec-helm-diff-upgrade-argv":
        if type(f["atomic"]) is not bool or type(f["dry_run"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "safe_upgrade": f["atomic"] or f["dry_run"]}
    if wf == "sec-hyperfine-bench-argv":
        if type(f["warmup"]) is not int or type(f["runs"]) is not int or f["warmup"] < 0 or f["runs"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "bench_ok": f["warmup"] >= 1 and f["runs"] >= 5}
    if wf == "sec-imagemagick-vips-argv":
        if type(f["width_px"]) is not int or f["width_px"] <= 0 or type(f["strip_meta"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "width_px": f["width_px"], "exif_safe": f["strip_meta"]}
    if wf == "sec-inotify-fswatch-debounce":
        if type(f["debounce_ms"]) is not int or f["debounce_ms"] < 0 or type(f["has_ignore"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "watch_ok": f["debounce_ms"] >= 100 and f["has_ignore"]}
    if wf == "sec-ip-route-addr-parse":
        if not ok(f["iface"]) or type(f["is_up"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "iface": f["iface"].strip(), "active": f["is_up"]}
    if wf == "sec-iperf3-json-summary":
        if type(f["mbps"]) is not int or type(f["retrans"]) is not int or f["mbps"] < 0 or f["retrans"] < 0: return bad
        return {"task_id": wf, "status": "valid", "gbps_x10": f["mbps"] // 100, "clean_link": f["retrans"] == 0}
    if wf == "sec-justfile-recipe-gen":
        if not ok(f["recipe"]) or type(f["has_doc"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "recipe": f["recipe"].strip().lower(), "documented": f["has_doc"]}
    if wf == "sec-perf-stat-flame-parse":
        if type(f["insns"]) is not int or type(f["cycles"]) is not int or f["insns"] < 0 or f["cycles"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "ipc_x100": (f["insns"] * 100) // f["cycles"]}
    if wf == "sqlite-cli-import-sql":
        if not ok(f["tbl"]) or type(f["col_cnt"]) is not int or f["col_cnt"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "table": f["tbl"].strip().lower(), "col_cnt": f["col_cnt"]}
    if wf == "json-schema-from-sample":
        if type(f["req_cnt"]) is not int or f["req_cnt"] < 0 or type(f["addl_props"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "strict_schema": not f["addl_props"], "req_cnt": f["req_cnt"]}
    if wf == "json-to-go-struct-gen":
        if not ok(f["struct_name"]) or type(f["field_cnt"]) is not int or f["field_cnt"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "go_type": f["struct_name"].strip(), "field_cnt": f["field_cnt"]}
    if wf == "json-to-sql-ddl-gen":
        if f["dialect"] not in ("sqlite", "postgres") or type(f["has_pk"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "dialect": f["dialect"], "pk_ok": f["has_pk"]}
    if wf == "lint-fix-explain":
        if not ok(f["rule"]) or type(f["changed_lines"]) is not int or f["changed_lines"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "rule": f["rule"].strip(), "minimal": f["changed_lines"] <= 10}
    if wf == "makefile-targets-gen":
        ps = parts(f["targets"])
        if not ps or type(f["phony_ok"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "target_cnt": len(ps), "phony_ok": f["phony_ok"]}
    if wf == "mock-fixture-gen":
        if type(f["boundary_cnt"]) is not int or type(f["seed"]) is not int or f["boundary_cnt"] < 0 or f["seed"] < 0: return bad
        return {"task_id": wf, "status": "valid", "boundary_cnt": f["boundary_cnt"], "det_ok": f["seed"] >= 0}
    if wf == "npm-package-exports-lint":
        if type(f["has_esm"]) is not bool or type(f["has_cjs"]) is not bool or type(f["has_types"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "dual_pkg_ok": f["has_esm"] and f["has_cjs"] and f["has_types"]}
    return bad

CHECKERS = {k: _exp_sw02 for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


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
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: workflow must match the memo Subject row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: Wrong workflow slug; re-read every word of the memo Subject line and pick the exact matching row in SKILL.md."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
