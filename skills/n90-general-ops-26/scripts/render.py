#!/usr/bin/env python3
"""Deterministic renderer for n90-general-ops-26 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

WF_MAP: dict[str, tuple[str, ...]] = {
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


def _clean(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _plist(v: Any) -> list[str] | None:
    if not _clean(v):
        return None
    ps = [x.strip() for x in v.split("|")]
    return ps if all(ps) else None


def _pnums(v: Any, signed: bool = False) -> list[int] | None:
    ps = _plist(v)
    if ps is None:
        return None
    out: list[int] = []
    for p in ps:
        body = p[1:] if (signed and p[:1] == "-") else p
        if not body or not all("0" <= c <= "9" for c in body):
            return None
        out.append(int(p))
    return out


def _bad(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _miss(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}


def _r_sla(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p95, p99, sla = f["p95_ms"], f["p99_ms"], f["sla_p95_ms"]
    if any(type(x) is not int or x <= 0 for x in (p95, p99, sla)) or p99 < p95:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "pass_p95": p95 <= sla}


def _r_rice(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, im, cf, ef = f["reach"], f["impact_x10"], f["conf_pct"], f["effort"]
    if any(type(x) is not int or x <= 0 for x in (rc, im, cf, ef)) or cf > 100:
        return _bad(wf)
    score = (rc * im * cf) // (1000 * ef)
    return {"task_id": wf, "status": "valid", "rice_score": score}


def _r_mrr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    o, n = f["old_mrr_c"], f["new_mrr_c"]
    if type(o) is not int or type(n) is not int or o < 0 or n < 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "delta_c": n - o, "expansion": n > o}


def _r_beta(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    qs, pk = _pnums(f["quotas"]), _pnums(f["picked"])
    if qs is None or pk is None or len(qs) != len(pk):
        return _bad(wf)
    over = sum(1 for a, b in zip(qs, pk) if b > a)
    return {"task_id": wf, "status": "valid", "over_quota": over, "balanced": over == 0}


def _r_tel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    evs = _plist(f["events"])
    if evs is None:
        return _bad(wf)
    bad = sorted(e for e in evs if re.fullmatch(r"[a-z][a-z0-9_]*", e) is None)
    return {"task_id": wf, "status": "valid", "bad_events": bad, "ok": not bad}


def _r_id3(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = _plist(f["tags_found"])
    if ts is None:
        return _bad(wf)
    req = {"title", "artist", "album"}
    lack = sorted(req - set(ts))
    return {"task_id": wf, "status": "valid", "missing_tags": lack, "clean": not lack}


def _r_notion(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = _plist(f["raw_tags"])
    if ts is None:
        return _bad(wf)
    norm = sorted({t.lower() for t in ts})
    return {"task_id": wf, "status": "valid", "tags": norm, "count": len(norm)}


def _r_vip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vp, hp = _plist(f["vips"]), _plist(f["high_prio"])
    if vp is None or hp is None:
        return _bad(wf)
    miss = sorted(set(vp) - set(hp))
    return {"task_id": wf, "status": "valid", "missed_vips": miss, "ok": not miss}


def _r_unsub(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sd, ok = _plist(f["senders"]), _plist(f["unsub_ok"])
    if sd is None or ok is None:
        return _bad(wf)
    ready = sorted(set(sd) & set(ok))
    return {"task_id": wf, "status": "valid", "actionable": ready, "count": len(ready)}


def _r_qpcr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sm, rp, wl = f["samples"], f["replicates"], f["wells"]
    if type(sm) is not int or type(rp) is not int or wl not in (96, 384) or sm <= 0 or rp <= 0:
        return _bad(wf)
    used = sm * rp
    return {"task_id": wf, "status": "valid", "wells_used": used, "fits": used <= wl}


def _r_prisma(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _plist(f["decisions"])
    if ds is None or any(d not in ("inc", "exc") for d in ds):
        return _bad(wf)
    inc = sum(1 for d in ds if d == "inc")
    return {"task_id": wf, "status": "valid", "included": inc, "excluded": len(ds) - inc}


def _r_sds(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _plist(f["ghs_codes"])
    if cs is None or any(re.fullmatch(r"H[0-9]{3}", c) is None for c in cs):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "hazard_count": len(set(cs)), "codes": sorted(set(cs))}


def _r_reag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl = _pnums(f["days_left"], signed=True)
    if dl is None:
        return _bad(wf)
    exp = sum(1 for d in dl if d < 0)
    soon = sum(1 for d in dl if 0 <= d <= 30)
    return {"task_id": wf, "status": "valid", "expired": exp, "due_30d": soon}


def _r_pto(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, rq = f["accrued_hrs"], f["req_hrs"]
    if type(ac) is not int or type(rq) is not int or ac < 0 or rq <= 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "approved": ac >= rq, "remaining_hrs": ac - rq}


def _r_shift(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh, mr = _pnums(f["shift_hrs"]), f["min_rest_hrs"]
    if sh is None or type(mr) is not int or mr < 0:
        return _bad(wf)
    tot = sum(sh)
    return {"task_id": wf, "status": "valid", "total_hrs": tot, "overtime": tot > 40}


def _r_cert(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd = _pnums(f["cert_days"], signed=True)
    if cd is None:
        return _bad(wf)
    ov = sum(1 for d in cd if d < 0)
    rn = sum(1 for d in cd if 0 <= d <= 60)
    return {"task_id": wf, "status": "valid", "overdue": ov, "renew_60d": rn}


def _r_rent(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us = _plist(f["unit_states"])
    if us is None or any(u not in ("occ", "vac", "del") for u in us):
        return _bad(wf)
    occ = sum(1 for u in us if u in ("occ", "del"))
    return {"task_id": wf, "status": "valid", "occupied": occ, "vacant": len(us) - occ}


def _r_code(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sv, ns = f["severity"], f["notice_sent"]
    if sv not in ("low", "med", "high") or type(ns) is not bool:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "escalate": (sv == "high" and not ns)}


def _r_perm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, dr = _plist(f["docs_seen"]), _plist(f["docs_req"])
    if ds is None or dr is None:
        return _bad(wf)
    lack = sorted(set(dr) - set(ds))
    return {"task_id": wf, "status": "valid", "missing_docs": lack, "compliant": not lack}


def _r_insp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ii = _plist(f["insp_ids"])
    if ii is None:
        return _bad(wf)
    uniq = sorted(set(ii))
    return {"task_id": wf, "status": "valid", "unique_insp": len(uniq), "dups": len(ii) - len(uniq)}


FUNCS = {
    "loadtest-sla-passfail": _r_sla,
    "rice-score-priority-rank": _r_rice,
    "pricing-migration-impact": _r_mrr,
    "beta-cohort-quota-track": _r_beta,
    "telemetry-event-spec-lint": _r_tel,
    "mp3-id3-normalize": _r_id3,
    "notion-csv-prop-clean": _r_notion,
    "email-vip-drift-check": _r_vip,
    "email-unsubscribe-manifest": _r_unsub,
    "qpcr-plate-layout": _r_qpcr,
    "pubmed-prisma-screen": _r_prisma,
    "sds-ghs-hazard-table": _r_sds,
    "reagent-expiry-audit": _r_reag,
    "pto-accrual-overlap": _r_pto,
    "shift-roster-constraints": _r_shift,
    "training-cert-expiry": _r_cert,
    "rent-roll-summary": _r_rent,
    "onet-10829-nature-code-violations-actions-taken": _r_code,
    "onet-10830-examine-permits-licenses-applications-records": _r_perm,
    "onet-10831-prepare-organize-maintain-inspection-records": _r_insp,
}


def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in FUNCS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(WF_MAP[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf)
    missing = [k for k in WF_MAP[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _miss(wf, missing)
    return FUNCS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
