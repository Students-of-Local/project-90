#!/usr/bin/env python3
"""Deterministic renderer for n91-general-ops-12 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "http-cache-header-gen": ('max_age_s', 'is_public'),
    "graphql-depth-cost-audit": ('depth', 'max_depth'),
    "api-deprecation-headers": ('days_left', 'has_link'),
    "sqlite-pragma-profile": ('profile',),
    "cloud-bill-anomaly-rollup": ('costs_c', 'cap_c'),
    "cloud-tag-compliance-audit": ('tags_seen',),
    "idle-cloud-resource-audit": ('item_costs_c',),
    "coord-dms-to-decimal": ('deg', 'min'),
    "rc-rlc-circuit-calc": ('r_ohm', 'c_uf'),
    "pipe-flow-reynolds-calc": ('re_num',),
    "water-quality-epa-audit": ('lead_ppb', 'limit_ppb'),
    "ghg-scope12-emissions": ('kwh', 'factor_g'),
    "spectroscopy-beer-lambert": ('abs_vals',),
    "privilege-log-table": ('doc_ids', 'priv_basis'),
    "legal-billing-utbms-audit": ('hrs_x10', 'rate_c'),
    "entity-annual-report-ics": ('states',),
    "foia-request-tracker": ('bus_days',),
    "hipaa-baa-clause-check": ('clauses',),
    "meeting-agenda-timebox": ('topic_mins', 'total_min'),
    "cohort-churn-table": ('start_n', 'end_n'),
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



def _r_cache(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ma, pb = f["max_age_s"], f["is_public"]
    if type(ma) is not int or ma < 0 or type(pb) is not bool: return _inv(wf)
    vis = "public" if pb else "private"
    return {"task_id": wf, "status": "valid", "header": f"{vis}, max-age={ma}"}

def _r_gql(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, md = f["depth"], f["max_depth"]
    if type(dp) is not int or type(md) is not int or dp < 0 or md <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "allowed": dp <= md}

def _r_dep(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl, hl = f["days_left"], f["has_link"]
    if type(dl) is not int or type(hl) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "compliant": (dl >= 0 and hl)}

def _r_sq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr = f["profile"]
    if pr not in ("read_heavy", "write_heavy", "embedded"): return _inv(wf)
    mode = "WAL" if pr != "embedded" else "DELETE"
    return {"task_id": wf, "status": "valid", "journal_mode": mode}

def _r_cur(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, cp = _pints(f["costs_c"]), f["cap_c"]
    if cs is None or type(cp) is not int or cp <= 0: return _inv(wf)
    sp = sum(1 for x in cs if x > cp)
    return {"task_id": wf, "status": "valid", "spikes": sp, "total_c": sum(cs)}

def _r_tag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = _plist(f["tags_seen"])
    if ts is None: return _inv(wf)
    req = {"owner", "env", "cost_center"}
    miss = sorted(req - set(ts))
    return {"task_id": wf, "status": "valid", "missing": miss, "ok": not miss}

def _r_idle(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ic = _pints(f["item_costs_c"])
    if ic is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "savings_c": sum(ic), "count": len(ic)}

def _r_dms(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dg, mn = f["deg"], f["min"]
    if type(dg) is not int or type(mn) is not int or not (0 <= dg <= 180) or not (0 <= mn < 60): return _inv(wf)
    return {"task_id": wf, "status": "valid", "dec_x100": dg * 100 + (mn * 100) // 60}

def _r_rc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    r, c = f["r_ohm"], f["c_uf"]
    if type(r) is not int or type(c) is not int or r <= 0 or c <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "tau_us": r * c}

def _r_re(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rn = f["re_num"]
    if type(rn) is not int or rn < 0: return _inv(wf)
    reg = "laminar" if rn < 2300 else ("transitional" if rn <= 4000 else "turbulent")
    return {"task_id": wf, "status": "valid", "regime": reg}

def _r_epa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pb, lm = f["lead_ppb"], f["limit_ppb"]
    if type(pb) is not int or type(lm) is not int or pb < 0 or lm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "compliant": pb <= lm}

def _r_ghg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kw, fg = f["kwh"], f["factor_g"]
    if type(kw) is not int or type(fg) is not int or kw < 0 or fg < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "kg_co2e": (kw * fg) // 1000}

def _r_beer(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    av = _pints(f["abs_vals"])
    if av is None: return _inv(wf)
    mono = all(av[i] <= av[i + 1] for i in range(len(av) - 1))
    return {"task_id": wf, "status": "valid", "monotonic": mono, "points": len(av)}

def _r_priv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    di, pb = _plist(f["doc_ids"]), f["priv_basis"]
    if di is None or pb not in ("ac", "wp", "jd"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "doc_count": len(set(di)), "basis": pb}

def _r_utb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hx, rc = f["hrs_x10"], f["rate_c"]
    if type(hx) is not int or type(rc) is not int or hx < 0 or rc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fee_c": (hx * rc) // 10}

def _r_ent(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st = _plist(f["states"])
    if st is None or any(len(x) != 2 or not x.isalpha() for x in st): return _inv(wf)
    return {"task_id": wf, "status": "valid", "filing_count": len(set(st))}

def _r_foia(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bd = _pints(f["bus_days"])
    if bd is None: return _inv(wf)
    ov = sum(1 for d in bd if d > 20)
    return {"task_id": wf, "status": "valid", "overdue": ov, "ok": ov == 0}

def _r_baa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cl = _plist(f["clauses"])
    if cl is None: return _inv(wf)
    req = {"permitted_uses", "safeguards", "breach_notice"}
    miss = sorted(req - set(cl))
    return {"task_id": wf, "status": "valid", "missing": miss, "compliant": not miss}

def _r_mtg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tm, tot = _pints(f["topic_mins"]), f["total_min"]
    if tm is None or type(tot) is not int or tot <= 0: return _inv(wf)
    s = sum(tm)
    return {"task_id": wf, "status": "valid", "scheduled_min": s, "fits": s <= tot}

def _r_churn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, en = f["start_n"], f["end_n"]
    if type(sn) is not int or type(en) is not int or sn <= 0 or en < 0 or en > sn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "retention_bps": (en * 10000) // sn}

HANDLERS = {
    "http-cache-header-gen": _r_cache,
    "graphql-depth-cost-audit": _r_gql,
    "api-deprecation-headers": _r_dep,
    "sqlite-pragma-profile": _r_sq,
    "cloud-bill-anomaly-rollup": _r_cur,
    "cloud-tag-compliance-audit": _r_tag,
    "idle-cloud-resource-audit": _r_idle,
    "coord-dms-to-decimal": _r_dms,
    "rc-rlc-circuit-calc": _r_rc,
    "pipe-flow-reynolds-calc": _r_re,
    "water-quality-epa-audit": _r_epa,
    "ghg-scope12-emissions": _r_ghg,
    "spectroscopy-beer-lambert": _r_beer,
    "privilege-log-table": _r_priv,
    "legal-billing-utbms-audit": _r_utb,
    "entity-annual-report-ics": _r_ent,
    "foia-request-tracker": _r_foia,
    "hipaa-baa-clause-check": _r_baa,
    "meeting-agenda-timebox": _r_mtg,
    "cohort-churn-table": _r_churn,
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
