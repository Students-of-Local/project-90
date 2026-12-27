#!/usr/bin/env python3
"""Deterministic renderer for n94-mixed-03 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-sop-markdown-to-checklist": ('steps',),
    "ops-spreadsheet-dup-fuzzy-rows": ('names',),
    "ops-vendor-w9-tin-format-qa": ('payout', 'has_w9'),
    "parking-permit-roster-qa": ('plates', 'cap'),
    "project-risk-register-csv": ('like', 'impact'),
    "quarterly-holiday-bizdays": ('weekdays', 'holidays'),
    "slide-chart-number-audit": ('slide_n', 'csv_n'),
    "spreadsheet-subtotal-verify": ('parts', 'reported'),
    "survey-open-text-dedupe": ('vals', 'known'),
    "table-unit-column-norm": ('val', 'unit'),
    "travel-expense-policy-qa": ('amt', 'cap'),
    "vendor-contact-matrix": ('vendor', 'email'),
    "onet-14734-monitor-intrusions-denial-service-attacks": ('rps', 'limit'),
    "onet-14750-test-issues-integration-performance-security": ('tests_n', 'pass_n'),
    "onet-15374-review-sustainability-program-objectives-progress": ('target_pct', 'actual_pct'),
    "sec-docker-cosign-verify": ('digest', 'issuer'),
    "fleet-pm-maintenance-due": ('odo', 'last_pm', 'interval'),
    "onet-15681-diagram-supply-chain-models-help": ('nodes',),
    "onet-8645-prepare-graphs-charts-diagrams-aids": ('series',),
    "sw-ui-css-data-uri-bloat-scan": ('uri_kb', 'cap_kb'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_sop(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st = _plist(f["steps"])
    if not st: return _inv(wf)
    return {"task_id": wf, "status": "valid", "check_items": len(st)}

def _r_dup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ns = _plist(f["names"])
    if not ns: return _inv(wf)
    norm = [x.lower().replace(" ", "") for x in ns]
    return {"task_id": wf, "status": "valid", "dup_count": len(norm) - len(set(norm))}

def _r_w9(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    py, w9 = f["payout"], f["has_w9"]
    if type(py) is not int or py < 0 or type(w9) is not bool: return _inv(wf)
    need = py >= 600
    return {"task_id": wf, "status": "valid", "needs_1099": need, "w9_gap": need and not w9}

def _r_pk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pl, cp = _plist(f["plates"]), f["cap"]
    if not pl or type(cp) is not int or cp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dup_plates": len(pl) - len(set(pl)), "over_cap": len(pl) > cp}

def _r_rk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lk, im = f["like"], f["impact"]
    if type(lk) is not int or type(im) is not int or not (1 <= lk <= 5 and 1 <= im <= 5): return _inv(wf)
    sc = lk * im
    return {"task_id": wf, "status": "valid", "score": sc, "tier": "high" if sc >= 15 else ("med" if sc >= 6 else "low")}

def _r_bd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wd, ho = f["weekdays"], f["holidays"]
    if type(wd) is not int or type(ho) is not int or wd < 0 or ho < 0 or ho > wd: return _inv(wf)
    return {"task_id": wf, "status": "valid", "biz_days": wd - ho}

def _r_sl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, cn = f["slide_n"], f["csv_n"]
    if type(sn) is not int or type(cn) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta": sn - cn, "parity_ok": sn == cn}

def _r_st(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, rp = _pints(f["parts"], allow_neg=True), f["reported"]
    if not ps or type(rp) is not int: return _inv(wf)
    s = sum(ps)
    return {"task_id": wf, "status": "valid", "calc_total": s, "tieout_ok": s == rp}

def _r_sv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vl, kn = _plist(f["vals"]), _plist(f["known"])
    if not vl or kn is None: return _inv(wf)
    kset = {x.lower() for x in kn}
    oth = sum(1 for v in vl if v.lower() not in kset)
    return {"task_id": wf, "status": "valid", "other_count": oth, "total_resp": len(vl)}

def _r_un(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, u = f["val"], f["unit"]
    if type(v) is not int or v < 0 or not _ok_text(u): return _inv(wf)
    ul = u.strip().lower()
    if ul == "gb": return {"task_id": wf, "status": "valid", "mb_val": v * 1024}
    if ul == "mb": return {"task_id": wf, "status": "valid", "mb_val": v}
    return _inv(wf)

def _r_ex(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    am, cp = f["amt"], f["cap"]
    if type(am) is not int or type(cp) is not int or am < 0 or cp < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "over_policy": am > cp, "excess": max(0, am - cp)}

def _r_vc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vn, em = f["vendor"], f["email"]
    if not (_ok_text(vn) and _ok_text(em)) or "@" not in em: return _inv(wf)
    return {"task_id": wf, "status": "valid", "vendor": vn.strip(), "domain": em.strip().split("@", 1)[1].lower()}

def _r_o1(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rp, lm = f["rps"], f["limit"]
    if type(rp) is not int or type(lm) is not int or rp < 0 or lm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ddos_alert": rp > lm}

def _r_o2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tn, pn = f["tests_n"], f["pass_n"]
    if type(tn) is not int or type(pn) is not int or tn <= 0 or pn < 0 or pn > tn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fail_n": tn - pn, "pass_pct": (pn * 100) // tn}

def _r_o3(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, ap = f["target_pct"], f["actual_pct"]
    if type(tp) is not int or type(ap) is not int or min(tp, ap) < 0 or max(tp, ap) > 100: return _inv(wf)
    return {"task_id": wf, "status": "valid", "on_track": ap >= tp, "gap_pp": tp - ap}

def _r_co(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dg, is_ = f["digest"], f["issuer"]
    if not (_ok_text(dg) and _ok_text(is_)): return _inv(wf)
    return {"task_id": wf, "status": "valid", "pinned": dg.strip().startswith("sha256:"), "issuer": is_.strip()}

def _r_pm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    od, lp, iv = f["odo"], f["last_pm"], f["interval"]
    if any(type(x) is not int or x < 0 for x in (od, lp, iv)) or iv == 0 or od < lp: return _inv(wf)
    due = (od - lp) >= iv
    return {"task_id": wf, "status": "valid", "miles_since": od - lp, "pm_due": due}

def _r_sc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nd = _plist(f["nodes"])
    if not nd: return _inv(wf)
    return {"task_id": wf, "status": "valid", "node_count": len(nd), "edge_count": max(0, len(nd) - 1)}

def _r_gr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sr = _pints(f["series"], allow_neg=True)
    if not sr: return _inv(wf)
    return {"task_id": wf, "status": "valid", "min_v": min(sr), "max_v": max(sr)}

def _r_du(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uk, ck = f["uri_kb"], f["cap_kb"]
    if type(uk) is not int or type(ck) is not int or uk < 0 or ck <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bloat_flag": uk > ck, "excess_kb": max(0, uk - ck)}

HANDLERS = {
    "ops-sop-markdown-to-checklist": _r_sop,
    "ops-spreadsheet-dup-fuzzy-rows": _r_dup,
    "ops-vendor-w9-tin-format-qa": _r_w9,
    "parking-permit-roster-qa": _r_pk,
    "project-risk-register-csv": _r_rk,
    "quarterly-holiday-bizdays": _r_bd,
    "slide-chart-number-audit": _r_sl,
    "spreadsheet-subtotal-verify": _r_st,
    "survey-open-text-dedupe": _r_sv,
    "table-unit-column-norm": _r_un,
    "travel-expense-policy-qa": _r_ex,
    "vendor-contact-matrix": _r_vc,
    "onet-14734-monitor-intrusions-denial-service-attacks": _r_o1,
    "onet-14750-test-issues-integration-performance-security": _r_o2,
    "onet-15374-review-sustainability-program-objectives-progress": _r_o3,
    "sec-docker-cosign-verify": _r_co,
    "fleet-pm-maintenance-due": _r_pm,
    "onet-15681-diagram-supply-chain-models-help": _r_sc,
    "onet-8645-prepare-graphs-charts-diagrams-aids": _r_gr,
    "sw-ui-css-data-uri-bloat-scan": _r_du,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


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
