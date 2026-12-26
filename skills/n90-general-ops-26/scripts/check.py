#!/usr/bin/env python3
"""Independent clean-room verifier for n90-general-ops-26 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TITLE_MAP: dict[str, str] = {
    "k6/Locust latency CSV + SLA targets to exact p50/p95/p99 pass/fail card": "loadtest-sla-passfail",
    "Feature backlog CSV (Reach/Impact/Conf/Effort) to exact RICE ranked table": "rice-score-priority-rank",
    "Active customer plans CSV + new price tiers to MRR & bill-delta table": "pricing-migration-impact",
    "Waitlist CSV + segment quotas to balanced beta invite batch CSV": "beta-cohort-quota-track",
    "Analytics tracking plan CSV to snake_case/Object_Action & PII-free lint": "telemetry-event-spec-lint",
    "Messy audio library metadata to clean ID3/Vorbis tag & path plan": "mp3-id3-normalize",
    "Exported Notion/Airtable CSV to normalized multi-select & date CSV": "notion-csv-prop-clean",
    "VIP sender list + inbox history to misrouted priority report": "email-vip-drift-check",
    "Bulk sender stats to reviewable List-Unsubscribe action manifest": "email-unsubscribe-manifest",
    "Sample/primer/replicate spec to collision-free 96/384-well plate CSV": "qpcr-plate-layout",
    "PubMed/RIS title-abstract batch to PRISMA inclusion/exclusion CSV": "pubmed-prisma-screen",
    "Chemical Safety Data Sheet (SDS) text to GHS hazard & storage CSV": "sds-ghs-hazard-table",
    "Lab chemical/reagent stock CSV to expired & 30/60/90d alert table": "reagent-expiry-audit",
    "Employee PTO ledger + requests to balance & team-coverage report": "pto-accrual-overlap",
    "Hourly shift roster CSV to overtime, rest-gap & coverage audit": "shift-roster-constraints",
    "Staff certification CSV (CPR/OSHA/HIPAA) to overdue & 60d renewal list": "training-cert-expiry",
    "Unit rent-roll CSV to occupancy, delinquency & lease-expiry summary": "rent-roll-summary",
    "Determine the nature of code violations and actions to be taken, and issue written notices of violation": "onet-10829-nature-code-violations-actions-taken",
    "Examine permits, licenses, applications, and records to ensure compliance with licensing requirements": "onet-10830-examine-permits-licenses-applications-records",
    "Prepare, organize, and maintain inspection records": "onet-10831-prepare-organize-maintain-inspection-records",
}

WF_REQ: dict[str, tuple[str, ...]] = {
    "loadtest-sla-passfail": ('p95_ms', 'p99_ms', 'sla_p95_ms'),
    "rice-score-priority-rank": ('reach', 'impact_x10', 'conf_pct', 'effort'),
    "pricing-migration-impact": ('old_mrr_c', 'new_mrr_c'),
    "beta-cohort-quota-track": ('quotas', 'picked'),
    "telemetry-event-spec-lint": ('events',),
    "mp3-id3-normalize": ('tags_found',),
    "notion-csv-prop-clean": ('raw_tags',),
    "email-vip-drift-check": ('vips', 'high_prio'),
    "email-unsubscribe-manifest": ('senders', 'unsub_ok'),
    "qpcr-plate-layout": ('samples', 'replicates', 'wells'),
    "pubmed-prisma-screen": ('decisions',),
    "sds-ghs-hazard-table": ('ghs_codes',),
    "reagent-expiry-audit": ('days_left',),
    "pto-accrual-overlap": ('accrued_hrs', 'req_hrs'),
    "shift-roster-constraints": ('shift_hrs', 'min_rest_hrs'),
    "training-cert-expiry": ('cert_days',),
    "rent-roll-summary": ('unit_states',),
    "onet-10829-nature-code-violations-actions-taken": ('severity', 'notice_sent'),
    "onet-10830-examine-permits-licenses-applications-records": ('docs_seen', 'docs_req'),
    "onet-10831-prepare-organize-maintain-inspection-records": ('insp_ids',),
}


def str_ok(x: Any) -> bool:
    return type(x) is str and len(x.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in x)


def pipe_s(x: Any) -> list[str] | None:
    if not str_ok(x):
        return None
    arr = [p.strip() for p in x.split("|")]
    return arr if all(arr) else None


def pipe_i(x: Any, signed: bool = False) -> list[int] | None:
    arr = pipe_s(x)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        digits = p[1:] if (signed and p[:1] == "-") else p
        if not digits or not all("0" <= c <= "9" for c in digits):
            return None
        res.append(int(p))
    return res


def fail_out(slug: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": code}


def need_out(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}


def k_sla(s: str, d: dict[str, Any]) -> dict[str, Any]:
    a, b, c = d["p95_ms"], d["p99_ms"], d["sla_p95_ms"]
    if type(a) is not int or type(b) is not int or type(c) is not int or a <= 0 or b <= 0 or c <= 0 or b < a:
        return fail_out(s)
    return {"task_id": s, "status": "valid", "pass_p95": a <= c}


def k_rice(s: str, d: dict[str, Any]) -> dict[str, Any]:
    rc, im, cf, ef = d["reach"], d["impact_x10"], d["conf_pct"], d["effort"]
    if type(rc) is not int or type(im) is not int or type(cf) is not int or type(ef) is not int or min(rc, im, cf, ef) <= 0 or cf > 100:
        return fail_out(s)
    return {"task_id": s, "status": "valid", "rice_score": (rc * im * cf) // (ef * 1000)}


def k_mrr(s: str, d: dict[str, Any]) -> dict[str, Any]:
    o, n = d["old_mrr_c"], d["new_mrr_c"]
    if type(o) is not int or type(n) is not int or o < 0 or n < 0:
        return fail_out(s)
    return {"task_id": s, "status": "valid", "delta_c": n - o, "expansion": n > o}


def k_beta(s: str, d: dict[str, Any]) -> dict[str, Any]:
    qs, pk = pipe_i(d["quotas"]), pipe_i(d["picked"])
    if qs is None or pk is None or len(qs) != len(pk):
        return fail_out(s)
    ov = len([1 for q, p in zip(qs, pk) if p > q])
    return {"task_id": s, "status": "valid", "over_quota": ov, "balanced": ov == 0}


def k_tel(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ev = pipe_s(d["events"])
    if ev is None:
        return fail_out(s)
    bd = sorted(e for e in ev if not re.fullmatch(r"[a-z][a-z0-9_]*", e))
    return {"task_id": s, "status": "valid", "bad_events": bd, "ok": len(bd) == 0}


def k_id3(s: str, d: dict[str, Any]) -> dict[str, Any]:
    t = pipe_s(d["tags_found"])
    if t is None:
        return fail_out(s)
    st = set(t)
    m = sorted(k for k in ("album", "artist", "title") if k not in st)
    return {"task_id": s, "status": "valid", "missing_tags": m, "clean": len(m) == 0}


def k_notion(s: str, d: dict[str, Any]) -> dict[str, Any]:
    t = pipe_s(d["raw_tags"])
    if t is None:
        return fail_out(s)
    nm = sorted(set(x.lower() for x in t))
    return {"task_id": s, "status": "valid", "tags": nm, "count": len(nm)}


def k_vip(s: str, d: dict[str, Any]) -> dict[str, Any]:
    vp, hp = pipe_s(d["vips"]), pipe_s(d["high_prio"])
    if vp is None or hp is None:
        return fail_out(s)
    m = sorted(set(vp).difference(hp))
    return {"task_id": s, "status": "valid", "missed_vips": m, "ok": len(m) == 0}


def k_unsub(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sd, ok = pipe_s(d["senders"]), pipe_s(d["unsub_ok"])
    if sd is None or ok is None:
        return fail_out(s)
    rd = sorted(set(sd).intersection(ok))
    return {"task_id": s, "status": "valid", "actionable": rd, "count": len(rd)}


def k_qpcr(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sm, rp, wl = d["samples"], d["replicates"], d["wells"]
    if type(sm) is not int or type(rp) is not int or wl not in (96, 384) or sm <= 0 or rp <= 0:
        return fail_out(s)
    u = sm * rp
    return {"task_id": s, "status": "valid", "wells_used": u, "fits": u <= wl}


def k_prisma(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ds = pipe_s(d["decisions"])
    if ds is None or any(x not in ("inc", "exc") for x in ds):
        return fail_out(s)
    ic = ds.count("inc")
    return {"task_id": s, "status": "valid", "included": ic, "excluded": len(ds) - ic}


def k_sds(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cs = pipe_s(d["ghs_codes"])
    if cs is None or any(not re.fullmatch(r"H[0-9]{3}", c) for c in cs):
        return fail_out(s)
    uk = sorted(set(cs))
    return {"task_id": s, "status": "valid", "hazard_count": len(uk), "codes": uk}


def k_reag(s: str, d: dict[str, Any]) -> dict[str, Any]:
    dl = pipe_i(d["days_left"], signed=True)
    if dl is None:
        return fail_out(s)
    return {"task_id": s, "status": "valid", "expired": len([x for x in dl if x < 0]), "due_30d": len([x for x in dl if 0 <= x <= 30])}


def k_pto(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ac, rq = d["accrued_hrs"], d["req_hrs"]
    if type(ac) is not int or type(rq) is not int or ac < 0 or rq <= 0:
        return fail_out(s)
    return {"task_id": s, "status": "valid", "approved": ac >= rq, "remaining_hrs": ac - rq}


def k_shift(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sh, mr = pipe_i(d["shift_hrs"]), d["min_rest_hrs"]
    if sh is None or type(mr) is not int or mr < 0:
        return fail_out(s)
    t = sum(sh)
    return {"task_id": s, "status": "valid", "total_hrs": t, "overtime": t > 40}


def k_cert(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cd = pipe_i(d["cert_days"], signed=True)
    if cd is None:
        return fail_out(s)
    return {"task_id": s, "status": "valid", "overdue": len([x for x in cd if x < 0]), "renew_60d": len([x for x in cd if 0 <= x <= 60])}


def k_rent(s: str, d: dict[str, Any]) -> dict[str, Any]:
    us = pipe_s(d["unit_states"])
    if us is None or any(x not in ("occ", "vac", "del") for x in us):
        return fail_out(s)
    vc = us.count("vac")
    return {"task_id": s, "status": "valid", "occupied": len(us) - vc, "vacant": vc}


def k_code(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sv, ns = d["severity"], d["notice_sent"]
    if sv not in ("low", "med", "high") or type(ns) is not bool:
        return fail_out(s)
    return {"task_id": s, "status": "valid", "escalate": (sv == "high" and not ns)}


def k_perm(s: str, d: dict[str, Any]) -> dict[str, Any]:
    a, b = pipe_s(d["docs_seen"]), pipe_s(d["docs_req"])
    if a is None or b is None:
        return fail_out(s)
    m = sorted(set(b).difference(a))
    return {"task_id": s, "status": "valid", "missing_docs": m, "compliant": len(m) == 0}


def k_insp(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ii = pipe_s(d["insp_ids"])
    if ii is None:
        return fail_out(s)
    u = len(set(ii))
    return {"task_id": s, "status": "valid", "unique_insp": u, "dups": len(ii) - u}


CHK = {
    "loadtest-sla-passfail": k_sla,
    "rice-score-priority-rank": k_rice,
    "pricing-migration-impact": k_mrr,
    "beta-cohort-quota-track": k_beta,
    "telemetry-event-spec-lint": k_tel,
    "mp3-id3-normalize": k_id3,
    "notion-csv-prop-clean": k_notion,
    "email-vip-drift-check": k_vip,
    "email-unsubscribe-manifest": k_unsub,
    "qpcr-plate-layout": k_qpcr,
    "pubmed-prisma-screen": k_prisma,
    "sds-ghs-hazard-table": k_sds,
    "reagent-expiry-audit": k_reag,
    "pto-accrual-overlap": k_pto,
    "shift-roster-constraints": k_shift,
    "training-cert-expiry": k_cert,
    "rent-roll-summary": k_rent,
    "onet-10829-nature-code-violations-actions-taken": k_code,
    "onet-10830-examine-permits-licenses-applications-records": k_perm,
    "onet-10831-prepare-organize-maintain-inspection-records": k_insp,
}


def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHK:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return fail_out(slug, "bad_shape")
    allowed = set(WF_REQ[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return fail_out(slug, "bad_input")
    absent = [key for key in WF_REQ[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return need_out(slug, absent)
    return CHK[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if wf is None:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    wf = TITLE_MAP.get(s[len(pfx):].strip())
                    break
        elif s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif re.fullmatch(r"-?[0-9]+", rv):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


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
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in WF_REQ:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None:
            return ["FIX: memo Subject line does not match any workflow row in SKILL.md."]
        if slug != wf_exp:
            return [f"FIX: workflow must match the memo Subject row ({wf_exp})."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        if wf_exp is not None:
            for k in bullets:
                if k not in fields:
                    return [f"FIX: include explicit input bullet key {k}."]
            allowed = set(WF_REQ[slug])
            for k in fields:
                if k not in allowed:
                    return [f"FIX: omit unknown key {k} not in the workflow schema."]
                if k not in bullets and not (fields[k] is None or fields[k] == ""):
                    pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
                    return [f"FIX: DELETE unrequested key \"{k}\" (not a bullet in the memo). Emit ONLY these keys: [{pkeys}]."]
            for k in bullets:
                if type(fields[k]) is not type(bullets[k]) or fields[k] != bullets[k]:
                    if type(bullets[k]) is str and type(fields[k]) is not str:
                        return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                    if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                        return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                    return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: memo Subject line does not match any workflow row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        if wf_exp is not None and obj != compute_expected({"workflow": wf_exp, "fields": bullets}):
            pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
            exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
            if exp_s.get("status") == "needs_more_data" and obj.get("status") == "valid":
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY these exact key(s) with exact JSON types: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: output disagrees with input bullet key(s): [{pkeys}]. Include ONLY these exact keys (do NOT add keys from the Subject line). Keep quoted text as ONE JSON string preserving '|' verbatim (never a JSON array [...]), unquoted integers as bare numbers, and true/false as booleans."]
        return []
    return ["FIX: output exactly {\"workflow\":\"<slug>\",\"fields\":{...}}."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if got == exp else ["FIX: computed result does not match expected."]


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
