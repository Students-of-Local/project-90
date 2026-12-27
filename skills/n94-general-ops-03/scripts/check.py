#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "OpenSearch/Elastic daily GB & retention to shard & heap plan": "sec-elastic-shard-sizing",
    "Fly.io fly.toml to internal_port, healthcheck & scale bounds": "sec-fly-toml-config-lint",
    "Pod requests + VM machine types to bin-packed node-pool plan": "sec-gcp-gke-nodepool-binpack",
    "GCP Organization Policy YAML bundle to baseline security audit": "sec-gcp-org-policy-audit",
    "Discord/Forum moderation log CSV to rule-code & action-count summary": "community-mod-log-rollup",
    "Speaker & cue list to minute-exact Run of Show schedule CSV": "event-run-of-show",
    "Raw ranked-choice or multi-vote poll CSV to verified tally JSON": "poll-results-tally",
    "Raw RSVP replies/CSV to exact attendance & dietary count table": "rsvp-headcount-rollup",
    "Support ticket queue routing & severity": "support-routing",
    "Concrete batch & 7/28-day cylinder break PSI CSV to ACI 318 strength audit": "mfg-concrete-cylinder-aci318-qa",
    "Dwelling/commercial connected loads CSV to NEC Article 220 demand amperes": "mfg-nec220-service-demand-load",
    "Construction RFI register CSV to architect SLA overdue & critical-path log": "mfg-rfi-aging-cost-impact-log",
    "Annual RPZ/DCVA backflow assembly differential-gauge CSV to pass/fail audit": "mfg-rpz-backflow-test-log-qa",
    "Issue permits for construction, relocation, demolition, or occupancy": "onet-875-issue-permits-construction-relocation-demolition",
    "Monitor installation of plumbing, wiring, equipment": "onet-878-monitor-installation-plumbing-wiring-equipment",
    "Examine work orders and converse with equipment operators to detect equipment problems and": "onet-883-examine-orders-converse-equipment-detect",
    "Maintain equipment logs that record performance problems, repairs, calibrations, or tests": "onet-892-maintain-equipment-logs-record-performance",
    "Maintain archive of images, photos, or previous work products": "onet-15228-maintain-archive-images-photos-previous",
    "Create two-dimensional and three-dimensional images depicting objects in motion or illustrating a process": "onet-6883-create-two-dimensional-three-dimensional",
    "Docs Markdown image refs vs assets directory to broken & orphan asset list": "ops-docs-image-orphan-unused",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "sec-elastic-shard-sizing": ('daily_gb', 'ret_days'),
    "sec-fly-toml-config-lint": ('int_port', 'has_hc'),
    "sec-gcp-gke-nodepool-binpack": ('pod_cpu', 'node_cpu'),
    "sec-gcp-org-policy-audit": ('policies', 'enforced'),
    "community-mod-log-rollup": ('actions', 'rule_code'),
    "event-run-of-show": ('durs_min', 'buffer_min'),
    "poll-results-tally": ('votes', 'quorum'),
    "rsvp-headcount-rollup": ('yes_cnt', 'diet_list'),
    "support-routing": ('sev', 'area'),
    "mfg-concrete-cylinder-aci318-qa": ('spec_psi', 'avg_psi'),
    "mfg-nec220-service-demand-load": ('va_total', 'volts'),
    "mfg-rfi-aging-cost-impact-log": ('open_days', 'sla_days'),
    "mfg-rpz-backflow-test-log-qa": ('diff_psi', 'asm_type'),
    "onet-875-issue-permits-construction-relocation-demolition": ('permit_type', 'fee_usd'),
    "onet-878-monitor-installation-plumbing-wiring-equipment": ('trade', 'pass_chk'),
    "onet-883-examine-orders-converse-equipment-detect": ('wo_id', 'fault_code'),
    "onet-892-maintain-equipment-logs-record-performance": ('unit_id', 'status_tag'),
    "onet-15228-maintain-archive-images-photos-previous": ('asset_cnt', 'tagged'),
    "onet-6883-create-two-dimensional-three-dimensional": ('dim_mode', 'frames'),
    "ops-docs-image-orphan-unused": ('refs', 'assets'),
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



def _expected(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    if slug == "sec-elastic-shard-sizing":
        gb, rd = data["daily_gb"], data["ret_days"]
        if type(gb) is not int or type(rd) is not int or gb < 1 or rd < 1: return _fail_rec(slug)
        tot = gb * rd
        return {"task_id": slug, "status": "valid", "total_gb": tot, "shards": max(1, (tot + 29) // 30)}
    if slug == "sec-fly-toml-config-lint":
        pt, hc = data["int_port"], data["has_hc"]
        if type(pt) is not int or not (1 <= pt <= 65535) or type(hc) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "int_port": pt, "ready": hc}
    if slug == "sec-gcp-gke-nodepool-binpack":
        pc, nc = data["pod_cpu"], data["node_cpu"]
        if type(pc) is not int or type(nc) is not int or pc < 1 or nc < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "nodes_min": max(1, (pc + nc - 1) // nc)}
    if slug == "sec-gcp-org-policy-audit":
        ps, ef = _tok_pipe(data["policies"]), data["enforced"]
        if not ps or type(ef) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "policy_cnt": len(ps), "baseline_ok": ef}
    if slug == "community-mod-log-rollup":
        ac, rc = _tok_pipe(data["actions"]), data["rule_code"]
        if not ac or not _str_ok(rc): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "action_cnt": len(ac), "rule": rc.strip().upper()}
    if slug == "event-run-of-show":
        ds, bf = _num_pipe(data["durs_min"]), data["buffer_min"]
        if not ds or type(bf) is not int or bf < 0 or any(d <= 0 for d in ds): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "total_min": sum(ds) + bf * max(0, len(ds) - 1), "cues": len(ds)}
    if slug == "poll-results-tally":
        vs, q = _num_pipe(data["votes"]), data["quorum"]
        if not vs or type(q) is not int or q < 1: return _fail_rec(slug)
        t = sum(vs)
        return {"task_id": slug, "status": "valid", "total_votes": t, "quorum_met": t >= q}
    if slug == "rsvp-headcount-rollup":
        yc, dl = data["yes_cnt"], _tok_pipe(data["diet_list"])
        if type(yc) is not int or yc < 0 or not dl: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "attending": yc, "diet_cnt": len(dl)}
    if slug == "support-routing":
        sv, ar = data["sev"], data["area"]
        if sv not in {"P1", "P2", "P3"} or not _str_ok(ar): return _fail_rec(slug)
        hrs = 1 if sv == "P1" else (4 if sv == "P2" else 24)
        return {"task_id": slug, "status": "valid", "queue": ar.strip().lower(), "sla_hrs": hrs}
    if slug == "mfg-concrete-cylinder-aci318-qa":
        sp, ap = data["spec_psi"], data["avg_psi"]
        if type(sp) is not int or type(ap) is not int or sp < 1 or ap < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "margin_psi": ap - sp, "pass_aci": ap >= sp}
    if slug == "mfg-nec220-service-demand-load":
        va, v = data["va_total"], data["volts"]
        if type(va) is not int or type(v) is not int or va < 0 or v < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "amps": (va + v - 1) // v}
    if slug == "mfg-rfi-aging-cost-impact-log":
        od, sd = data["open_days"], data["sla_days"]
        if type(od) is not int or type(sd) is not int or od < 0 or sd < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "overdue": od > sd, "over_days": max(0, od - sd)}
    if slug == "mfg-rpz-backflow-test-log-qa":
        dp, at = data["diff_psi"], data["asm_type"]
        if type(dp) is not int or dp < 0 or at not in {"RPZ", "DCVA"}: return _fail_rec(slug)
        th = 5 if at == "RPZ" else 1
        return {"task_id": slug, "status": "valid", "asm_type": at, "pass_test": dp >= th}
    if slug == "onet-875-issue-permits-construction-relocation-demolition":
        pt, fu = data["permit_type"], data["fee_usd"]
        if pt not in {"build", "demo", "occ"} or type(fu) is not int or fu < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "permit_type": pt, "fee_usd": fu}
    if slug == "onet-878-monitor-installation-plumbing-wiring-equipment":
        tr, pc = data["trade"], data["pass_chk"]
        if tr not in {"plumb", "elec", "mech"} or type(pc) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "trade": tr, "approved": pc}
    if slug == "onet-883-examine-orders-converse-equipment-detect":
        wi, fc = data["wo_id"], data["fault_code"]
        if not _str_ok(wi) or not _str_ok(fc): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "wo_id": wi.strip().upper(), "fault": fc.strip().upper()}
    if slug == "onet-892-maintain-equipment-logs-record-performance":
        ui, st = data["unit_id"], data["status_tag"]
        if not _str_ok(ui) or st not in {"ok", "repair", "cal"}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "unit": ui.strip().upper(), "needs_action": st != "ok"}
    if slug == "onet-15228-maintain-archive-images-photos-previous":
        ac, tg = data["asset_cnt"], data["tagged"]
        if type(ac) is not int or ac < 0 or type(tg) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "asset_cnt": ac, "indexed": tg}
    if slug == "onet-6883-create-two-dimensional-three-dimensional":
        dm, fr = data["dim_mode"], data["frames"]
        if dm not in {"2D", "3D"} or type(fr) is not int or fr < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "dim_mode": dm, "frames": fr}
    if slug == "ops-docs-image-orphan-unused":
        rf, as_ = _tok_pipe(data["refs"]), _tok_pipe(data["assets"])
        if not rf or not as_: return _fail_rec(slug)
        sr, sa = set(rf), set(as_)
        return {"task_id": slug, "status": "valid", "broken_cnt": len(sr - sa), "orphan_cnt": len(sa - sr)}
    return _fail_rec(slug)

CHECKERS = {k: _expected for k in REQ_SCHEMA}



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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so DELETE every key and return fields as an empty object {}."]
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction for bullet key(s): [{pkeys}]. Copy EVERY character inside quotes verbatim (preserve '|' pipe separators, exact filenames/letters, and exact order; do NOT replace '|' with ',' or space, do NOT add inner quotes or [...]). Unquoted ints/bools have no quotes."]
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
