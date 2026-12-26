#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-05 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    ".gitmodules & ls-tree to submodule drift audit JSON": "submodule-pin-audit",
    "bitbucket-pipelines.yml to step image, cache & branch-trigger audit": "sw-git-bitbucket-pipeline-lint",
    "Primary vs mirror ls-remote ref tables to missing/diverged ref report": "sw-git-mirror-sync-check",
    "git diff --word-diff=porcelain docs diff to net terminology change CSV": "sw-git-word-diff-prose-audit",
    "PagerDuty/Opsgenie 30-day alert CSV to auto-resolved & flaky-alert Pareto": "alert-fatigue-noise-audit",
    "Backup job logs CSV + RPO/RTO targets to compliance & gap-window JSON": "db-backup-rpo-rto-audit",
    "URL redirect CSV to verified Nginx/Caddy rules": "nginx-redirect-rules",
    "CI workflow job timing CSV to runner-minute Pareto breakdown": "sec-ci-minutes-pareto",
    "On-call roster shifts JSON/CSV to 24/7 coverage & equity audit": "sec-pagerduty-oncall-gap",
    "Release SHA256SUMS + binary file list to completeness check": "sec-release-checksum-verify",
    "renovate.json to automerge guardrails & cron schedule lint": "sec-renovate-json-validate",
    "rsyslog / syslog-ng config to TLS forwarding & disk-queue lint": "sec-rsyslog-syslogng-lint",
    "vmstat / iostat / mpstat CSV dump to CPU/IO bottleneck report": "sec-sar-vmstat-bottleneck",
    "Airgap image mirror list to skopeo/crane sync YAML manifest": "sec-skopeo-mirror-manifest",
    "SQLite PRAGMA stats & WAL sizes to checkpoint & vacuum plan": "sec-sqlite-wal-checkpoint",
    "supervisord.conf programs to log-rotation & restart lint": "sec-supervisord-conf-lint",
    "NFS/CIFS/disk mount spec to escaped systemd .mount & .automount": "sec-systemd-mount-unit",
    "Thanos/Mimir compaction YAML to downsampling retention audit": "sec-thanos-ruler-retention",
    "Vector vector.toml to acyclic DAG & sink connectivity audit": "sec-vector-toml-pipeline",
    "Disk inventory (/dev/disk/by-id) to balanced ZFS vdev layout": "sec-zfs-pool-vdev-plan",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "submodule-pin-audit": ('pinned_sha', 'head_sha'),
    "sw-git-bitbucket-pipeline-lint": ('has_image', 'has_cache', 'branch'),
    "sw-git-mirror-sync-check": ('prim_cnt', 'mir_cnt', 'diverged', 'remote'),
    "sw-git-word-diff-prose-audit": ('added_w', 'removed_w', 'doc_path'),
    "alert-fatigue-noise-audit": ('total_alerts', 'auto_res', 'service'),
    "db-backup-rpo-rto-audit": ('max_gap_min', 'rpo_min', 'db_name'),
    "nginx-redirect-rules": ('src_path', 'dst_path', 'code'),
    "sec-ci-minutes-pareto": ('top_min', 'total_min'),
    "sec-pagerduty-oncall-gap": ('covered_hr', 'gap_hr'),
    "sec-release-checksum-verify": ('files_cnt', 'sums_cnt'),
    "sec-renovate-json-validate": ('automerge', 'has_cron'),
    "sec-rsyslog-syslogng-lint": ('tls_on', 'disk_q'),
    "sec-sar-vmstat-bottleneck": ('cpu_busy', 'io_wait'),
    "sec-skopeo-mirror-manifest": ('img', 'tag'),
    "sec-sqlite-wal-checkpoint": ('wal_mb', 'thresh_mb'),
    "sec-supervisord-conf-lint": ('autorestart', 'max_mb'),
    "sec-systemd-mount-unit": ('fs_type', 'where_path'),
    "sec-thanos-ruler-retention": ('raw_d', 'h1_d'),
    "sec-vector-toml-pipeline": ('has_cycle', 'dangling'),
    "sec-zfs-pool-vdev-plan": ('disks', 'width'),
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



def _exp_go05(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    if wf == "submodule-pin-audit":
        if not ok(f["pinned_sha"]) or not ok(f["head_sha"]): return bad
        return {"task_id": wf, "status": "valid", "drifted": f["pinned_sha"].strip().lower() != f["head_sha"].strip().lower()}
    if wf == "sw-git-bitbucket-pipeline-lint":
        if type(f["has_image"]) is not bool or type(f["has_cache"]) is not bool or not ok(f["branch"]): return bad
        return {"task_id": wf, "status": "valid", "branch": f["branch"].strip(), "lint_ok": f["has_image"] and f["has_cache"], "missing_cache": not f["has_cache"]}
    if wf == "sw-git-mirror-sync-check":
        pc, mc, dv = f["prim_cnt"], f["mir_cnt"], f["diverged"]
        if type(pc) is not int or type(mc) is not int or type(dv) is not int or pc < 0 or mc < 0 or dv < 0 or not ok(f["remote"]): return bad
        return {"task_id": wf, "status": "valid", "remote": f["remote"].strip().lower(), "missing_refs": max(0, pc - mc), "in_sync": pc == mc and dv == 0}
    if wf == "sw-git-word-diff-prose-audit":
        aw, rw = f["added_w"], f["removed_w"]
        if type(aw) is not int or type(rw) is not int or aw < 0 or rw < 0 or not ok(f["doc_path"]): return bad
        return {"task_id": wf, "status": "valid", "doc_path": f["doc_path"].strip(), "net_words": aw - rw, "churn": aw + rw}
    if wf == "alert-fatigue-noise-audit":
        ta, ar = f["total_alerts"], f["auto_res"]
        if type(ta) is not int or type(ar) is not int or ta <= 0 or ar < 0 or ar > ta or not ok(f["service"]): return bad
        p = (ar * 100) // ta
        return {"task_id": wf, "status": "valid", "service": f["service"].strip().lower(), "noise_pct": p, "noisy": p >= 40}
    if wf == "db-backup-rpo-rto-audit":
        mg, rp = f["max_gap_min"], f["rpo_min"]
        if type(mg) is not int or type(rp) is not int or mg < 0 or rp <= 0 or not ok(f["db_name"]): return bad
        return {"task_id": wf, "status": "valid", "db_name": f["db_name"].strip().lower(), "rpo_ok": mg <= rp, "overage_min": max(0, mg - rp)}
    if wf == "nginx-redirect-rules":
        if not ok(f["src_path"]) or not ok(f["dst_path"]) or f["code"] not in (301, 302, 307, 308): return bad
        return {"task_id": wf, "status": "valid", "permanent": f["code"] in (301, 308), "code": f["code"]}
    if wf == "sec-ci-minutes-pareto":
        tm, tot = f["top_min"], f["total_min"]
        if type(tm) is not int or type(tot) is not int or tm < 0 or tot <= 0 or tm > tot: return bad
        return {"task_id": wf, "status": "valid", "top_share_pct": (tm * 100) // tot, "dominated": tm * 2 >= tot}
    if wf == "sec-pagerduty-oncall-gap":
        cv, gp = f["covered_hr"], f["gap_hr"]
        if type(cv) is not int or type(gp) is not int or cv < 0 or gp < 0: return bad
        return {"task_id": wf, "status": "valid", "full_cov": gp == 0 and cv >= 168, "gap_hr": gp}
    if wf == "sec-release-checksum-verify":
        fc, sc = f["files_cnt"], f["sums_cnt"]
        if type(fc) is not int or type(sc) is not int or fc < 0 or sc < 0: return bad
        return {"task_id": wf, "status": "valid", "complete": fc == sc and fc > 0, "missing_sums": max(0, fc - sc)}
    if wf == "sec-renovate-json-validate":
        if type(f["automerge"]) is not bool or type(f["has_cron"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "safe_automerge": (not f["automerge"]) or f["has_cron"]}
    if wf == "sec-rsyslog-syslogng-lint":
        if type(f["tls_on"]) is not bool or type(f["disk_q"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "hardened": f["tls_on"] and f["disk_q"]}
    if wf == "sec-sar-vmstat-bottleneck":
        cb, iw = f["cpu_busy"], f["io_wait"]
        if type(cb) is not int or type(iw) is not int or not (0 <= cb <= 100) or not (0 <= iw <= 100): return bad
        return {"task_id": wf, "status": "valid", "bottleneck": "io" if iw >= 25 else ("cpu" if cb >= 85 else "balanced")}
    if wf == "sec-skopeo-mirror-manifest":
        if not ok(f["img"]) or not ok(f["tag"]): return bad
        return {"task_id": wf, "status": "valid", "ref": f"{f['img'].strip().lower()}:{f['tag'].strip()}", "pinned": f["tag"].strip().lower() != "latest"}
    if wf == "sec-sqlite-wal-checkpoint":
        wm, th = f["wal_mb"], f["thresh_mb"]
        if type(wm) is not int or type(th) is not int or wm < 0 or th <= 0: return bad
        return {"task_id": wf, "status": "valid", "needs_checkpoint": wm >= th, "wal_mb": wm}
    if wf == "sec-supervisord-conf-lint":
        if type(f["autorestart"]) is not bool or type(f["max_mb"]) is not int or f["max_mb"] < 0: return bad
        return {"task_id": wf, "status": "valid", "ops_ok": f["autorestart"] and f["max_mb"] > 0}
    if wf == "sec-systemd-mount-unit":
        if f["fs_type"] not in ("nfs", "cifs", "ext4") or not ok(f["where_path"]) or not f["where_path"].startswith("/"): return bad
        return {"task_id": wf, "status": "valid", "unit": f["where_path"].strip("/").replace("/", "-") + ".mount", "fs_type": f["fs_type"]}
    if wf == "sec-thanos-ruler-retention":
        rd, h1 = f["raw_d"], f["h1_d"]
        if type(rd) is not int or type(h1) is not int or rd <= 0 or h1 <= 0: return bad
        return {"task_id": wf, "status": "valid", "tier_ok": h1 >= rd, "raw_d": rd}
    if wf == "sec-vector-toml-pipeline":
        if type(f["has_cycle"]) is not bool or type(f["dangling"]) is not int or f["dangling"] < 0: return bad
        return {"task_id": wf, "status": "valid", "dag_ok": (not f["has_cycle"]) and f["dangling"] == 0}
    if wf == "sec-zfs-pool-vdev-plan":
        dk, wd = f["disks"], f["width"]
        if type(dk) is not int or type(wd) is not int or dk <= 0 or wd <= 0 or dk < wd: return bad
        return {"task_id": wf, "status": "valid", "vdev_cnt": dk // wd, "spare_cnt": dk % wd}
    return bad

CHECKERS = {k: _exp_go05 for k in REQ_SCHEMA}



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
            return ["FIX: task_id must match the memo Subject row."]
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
