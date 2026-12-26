#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-06 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sec-zfs-sanoid-syncoid": ('datasets', 'rpo_hr'),
    "ssl-cert-chain-order": ('issuers', 'subjects', 'expired_n'),
    "systemd-timer-gen": ('job', 'on_cal', 'delay_s'),
    "terraform-vars-sync": ('used_vars', 'decl_vars'),
    "tls-cert-san-audit": ('days_left', 'san_list', 'weak_sig'),
    "dim-weight-shipping": ('l_in', 'w_in', 'h_in', 'actual_lb'),
    "gtin-barcode-validate": ('code',),
    "marketplace-csv-normalize": ('sku', 'title_len', 'price_c'),
    "supplier-price-diff": ('old_c', 'new_c', 'map_c'),
    "vat-invoice-reconcile": ('net_c', 'vat_c', 'gross_c'),
    "warehouse-cycle-count": ('sys_qty', 'phys_qty', 'unit_c'),
    "gov-edu-concept-graph-dag-check": ('edges',),
    "gov-edu-conf-abstract-blind-lint": ('words_n', 'max_words', 'has_leak'),
    "gov-edu-consortium-aid-disburse": ('coa', 'host_bill', 'aid'),
    "gov-edu-effort-par-100pct-audit": ('pcts',),
    "gov-edu-export-control-travel-log": ('country', 'sanctioned', 'loaner'),
    "gov-edu-fafsa-sai-coa-need-math": ('coa', 'sai', 'efa'),
    "gov-edu-fcoi-5k-disclosure-audit": ('days_old', 'amt', 'equity_pct'),
    "gov-edu-ferpa-dir-optout-filter": ('ids', 'optout'),
    "gov-edu-ferpa-disclosure-log-qa": ('has_req', 'has_code', 'has_date'),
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



def _r_zfs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, rp = _plist(f["datasets"]), f["rpo_hr"]
    if not ds or type(rp) is not int or rp <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "dataset_n": len(ds), "hourly": 24 if rp <= 1 else 6}

def _r_ssl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    iss, sub, ex = _plist(f["issuers"]), _plist(f["subjects"]), f["expired_n"]
    if not iss or not sub or type(ex) is not int or ex < 0 or len(iss) != len(sub):
        return _inv(wf)
    link_ok = all(iss[i] == sub[i + 1] for i in range(len(iss) - 1))
    return {"task_id": wf, "status": "valid", "chain_ok": link_ok and ex == 0}

def _r_sysd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    jb, oc, dl = f["job"], f["on_cal"], f["delay_s"]
    if not _ok_text(jb) or not _ok_text(oc) or type(dl) is not int or dl < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "job": jb.strip(), "jitter_ok": dl > 0}

def _r_tf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uv, dv = _plist(f["used_vars"]), _plist(f["decl_vars"])
    if not uv or dv is None:
        return _inv(wf)
    undef = len(set(uv) - set(dv))
    unused = len(set(dv) - set(uv))
    return {"task_id": wf, "status": "valid", "undef_n": undef, "unused_n": unused}

def _r_tls(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl, sn, ws = f["days_left"], _plist(f["san_list"]), f["weak_sig"]
    if type(dl) is not int or not sn or type(ws) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "san_n": len(sn), "healthy": dl > 14 and not ws}

def _r_dim(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    l, w, h, a = f["l_in"], f["w_in"], f["h_in"], f["actual_lb"]
    if any(type(x) is not int or x <= 0 for x in (l, w, h, a)):
        return _inv(wf)
    dim = (l * w * h + 138) // 139
    return {"task_id": wf, "status": "valid", "dim_lb": dim, "bill_lb": max(a, dim)}

def _r_gtin(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd = f["code"]
    if not _ok_text(cd):
        return _inv(wf)
    s = cd.strip()
    ok = _is_digits(s) and len(s) in (12, 13, 14)
    return {"task_id": wf, "status": "valid", "len_ok": ok, "gtin14": s.zfill(14) if ok else "invalid"}

def _r_mkt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sk, tl, pc = f["sku"], f["title_len"], f["price_c"]
    if not _ok_text(sk) or type(tl) is not int or type(pc) is not int or tl < 0 or pc < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "sku": sk.strip(), "upload_ok": 1 <= tl <= 150 and pc > 0}

def _r_sup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    oc, nc, mc = f["old_c"], f["new_c"], f["map_c"]
    if any(type(x) is not int or x <= 0 for x in (oc, nc, mc)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta_c": nc - oc, "map_breach": nc > mc}

def _r_vat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    n, v, g = f["net_c"], f["vat_c"], f["gross_c"]
    if any(type(x) is not int or x < 0 for x in (n, v, g)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "diff_c": g - (n + v), "balanced": (n + v) == g}

def _r_wh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sq, pq, uc = f["sys_qty"], f["phys_qty"], f["unit_c"]
    if any(type(x) is not int or x < 0 for x in (sq, pq, uc)):
        return _inv(wf)
    var = pq - sq
    return {"task_id": wf, "status": "valid", "var_qty": var, "var_c": var * uc}

def _r_dag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es = _plist(f["edges"])
    if not es:
        return _inv(wf)
    g: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for e in es:
        if ">" not in e:
            return _inv(wf)
        u, v = e.split(">", 1)
        g.setdefault(u, []).append(v)
        nodes.add(u); nodes.add(v)
    indeg = {n: 0 for n in nodes}
    for vs in g.values():
        for v in vs:
            indeg[v] += 1
    q = sorted(n for n, d in indeg.items() if d == 0)
    seen = 0
    while q:
        cur = q.pop(0)
        seen += 1
        for nxt in g.get(cur, []):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                q.append(nxt)
    return {"task_id": wf, "status": "valid", "dag_ok": seen == len(nodes), "nodes_n": len(nodes)}

def _r_abs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wn, mw, hl = f["words_n"], f["max_words"], f["has_leak"]
    if type(wn) is not int or type(mw) is not int or wn < 0 or mw <= 0 or type(hl) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "abs_ok": (wn <= mw) and (not hl)}

def _r_cons(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    coa, hb, ad = f["coa"], f["host_bill"], f["aid"]
    if any(type(x) is not int or x < 0 for x in (coa, hb, ad)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "refund": max(0, ad - hb), "within_coa": hb <= coa}

def _r_par(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _pints(f["pcts"])
    if not ps or any(p < 0 for p in ps):
        return _inv(wf)
    tot = sum(ps)
    return {"task_id": wf, "status": "valid", "sum_pct": tot, "fte_ok": tot == 100}

def _r_exp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    co, sa, ln = f["country"], f["sanctioned"], f["loaner"]
    if not _ok_text(co) or type(sa) is not bool or type(ln) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "country": co.strip(), "cleared": (not sa) or ln}

def _r_fafsa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    coa, sai, efa = f["coa"], f["sai"], f["efa"]
    if any(type(x) is not int for x in (coa, sai, efa)) or coa < 0 or efa < 0:
        return _inv(wf)
    need = max(0, coa - max(0, sai) - efa)
    return {"task_id": wf, "status": "valid", "need_amt": need}

def _r_fcoi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    do, am, ep = f["days_old"], f["amt"], f["equity_pct"]
    if any(type(x) is not int or x < 0 for x in (do, am, ep)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "current": do < 365, "sfi_flag": am >= 5000 or ep > 5}

def _r_ferpa_d(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ids, oo = _plist(f["ids"]), _plist(f["optout"])
    if not ids or oo is None:
        return _inv(wf)
    keep = len(set(ids) - set(oo))
    return {"task_id": wf, "status": "valid", "kept_n": keep, "suppressed_n": len(set(ids) & set(oo))}

def _r_ferpa_l(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, cd, dt = f["has_req"], f["has_code"], f["has_date"]
    if any(type(x) is not bool for x in (rq, cd, dt)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "log_ok": rq and cd and dt}

HANDLERS = {
    "sec-zfs-sanoid-syncoid": _r_zfs,
    "ssl-cert-chain-order": _r_ssl,
    "systemd-timer-gen": _r_sysd,
    "terraform-vars-sync": _r_tf,
    "tls-cert-san-audit": _r_tls,
    "dim-weight-shipping": _r_dim,
    "gtin-barcode-validate": _r_gtin,
    "marketplace-csv-normalize": _r_mkt,
    "supplier-price-diff": _r_sup,
    "vat-invoice-reconcile": _r_vat,
    "warehouse-cycle-count": _r_wh,
    "gov-edu-concept-graph-dag-check": _r_dag,
    "gov-edu-conf-abstract-blind-lint": _r_abs,
    "gov-edu-consortium-aid-disburse": _r_cons,
    "gov-edu-effort-par-100pct-audit": _r_par,
    "gov-edu-export-control-travel-log": _r_exp,
    "gov-edu-fafsa-sai-coa-need-math": _r_fafsa,
    "gov-edu-fcoi-5k-disclosure-audit": _r_fcoi,
    "gov-edu-ferpa-dir-optout-filter": _r_ferpa_d,
    "gov-edu-ferpa-disclosure-log-qa": _r_ferpa_l,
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
