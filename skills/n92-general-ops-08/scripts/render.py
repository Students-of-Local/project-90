#!/usr/bin/env python3
"""Deterministic renderer for n92-general-ops-08 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "territory-round-robin-map": ('leads', 'reps'),
    "mrr-waterfall-bridge": ('start_c', 'net_c'),
    "crm-account-dedupe-plan": ('domains',),
    "quota-attainment-rollup": ('won_c', 'quota_c'),
    "lead-email-domain-classify": ('email',),
    "renewal-expansion-forecast": ('arr_c', 'uplift_pct'),
    "partner-referral-payout": ('net_c', 'rate_pct'),
    "demo-no-show-metrics": ('booked', 'showed'),
    "utm-campaign-builder": ('source', 'medium'),
    "ad-spend-roas-rollup": ('spend_c', 'rev_c'),
    "search-ads-copy-lint": ('headline', 'desc'),
    "keyword-cannibal-audit": ('urls',),
    "hreflang-matrix-validate": ('locales',),
    "canonical-redirect-chain": ('hops',),
    "keyword-intent-cluster": ('query',),
    "email-deliverability-card": ('records',),
    "social-calendar-csv": ('posts', 'gap_h'),
    "press-mention-clip-log": ('outlets',),
    "onet-1268-conduct-trial-runs-programs-software": ('passed', 'total'),
    "onet-1273-write-analyze-review-rewrite-programs": ('lines_mod', 'reviewed'),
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



_FREE = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com"}

def _r_rr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls, rs = _plist(f["leads"]), _plist(f["reps"])
    if ls is None or rs is None: return _inv(wf)
    pairs = [ls[i] + ":" + rs[i % len(rs)] for i in range(len(ls))]
    return {"task_id": wf, "status": "valid", "routes": pairs}

def _r_mrr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, nt = f["start_c"], f["net_c"]
    if type(st) is not int or type(nt) is not int or st < 0: return _inv(wf)
    end = st + nt
    if end < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "end_c": end, "growing": nt > 0}

def _r_ddp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _plist(f["domains"])
    if ds is None: return _inv(wf)
    norm = [d.lower().removeprefix("www.") for d in ds]
    dups = sorted({d for d in norm if norm.count(d) > 1})
    return {"task_id": wf, "status": "valid", "unique": len(set(norm)), "dups": dups}

def _r_qt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, q = f["won_c"], f["quota_c"]
    if type(w) is not int or type(q) is not int or w < 0 or q <= 0: return _inv(wf)
    pct = (w * 100) // q
    return {"task_id": wf, "status": "valid", "att_pct": pct, "hit": w >= q}

def _r_em(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    em = f["email"]
    if type(em) is not str or em.count("@") != 1: return _inv(wf)
    loc, dom = em.lower().split("@", 1)
    if not loc or "." not in dom: return _inv(wf)
    cls = "EDU" if dom.endswith(".edu") else ("GOV" if dom.endswith(".gov") else ("FREE" if dom in _FREE else "CORP"))
    return {"task_id": wf, "status": "valid", "class": cls, "role": loc in ("info", "sales", "admin", "support")}

def _r_ren(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    arr, up = f["arr_c"], f["uplift_pct"]
    if type(arr) is not int or type(up) is not int or arr <= 0 or up < 0 or up > 100: return _inv(wf)
    new_arr = arr + (arr * up + 50) // 100
    return {"task_id": wf, "status": "valid", "new_arr_c": new_arr}

def _r_par(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nt, rt = f["net_c"], f["rate_pct"]
    if type(nt) is not int or type(rt) is not int or nt < 0 or rt < 0 or rt > 100: return _inv(wf)
    return {"task_id": wf, "status": "valid", "payout_c": (nt * rt + 50) // 100}

def _r_demo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bk, sh = f["booked"], f["showed"]
    if type(bk) is not int or type(sh) is not int or bk <= 0 or sh < 0 or sh > bk: return _inv(wf)
    return {"task_id": wf, "status": "valid", "show_pct": (sh * 100) // bk, "no_shows": bk - sh}

def _r_utm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, md = f["source"], f["medium"]
    if type(sc) is not str or not sc.strip() or type(md) is not str or not md.strip(): return _inv(wf)
    qs = "utm_source=" + sc.strip().lower().replace(" ", "_") + "&utm_medium=" + md.strip().lower().replace(" ", "_")
    return {"task_id": wf, "status": "valid", "query": qs}

def _r_roas(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, rv = f["spend_c"], f["rev_c"]
    if type(sp) is not int or type(rv) is not int or sp <= 0 or rv < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "roas_x100": (rv * 100) // sp, "profitable": rv > sp}

def _r_rsa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h, d = f["headline"], f["desc"]
    if type(h) is not str or not h or type(d) is not str or not d: return _inv(wf)
    return {"task_id": wf, "status": "valid", "h_ok": len(h) <= 30, "d_ok": len(d) <= 90}

def _r_can(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us = _plist(f["urls"])
    if us is None: return _inv(wf)
    u = len(set(us))
    return {"task_id": wf, "status": "valid", "unique_urls": u, "cannibal": u >= 2}

def _r_hfl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls = _plist(f["locales"])
    if ls is None: return _inv(wf)
    bad = [x for x in ls if len(x) not in (2, 5)]
    return {"task_id": wf, "status": "valid", "count": len(set(ls)), "ok": not bad}

def _r_red(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs = _plist(f["hops"])
    if hs is None: return _inv(wf)
    loop = len(hs) != len(set(hs))
    return {"task_id": wf, "status": "valid", "len": len(hs), "loop": loop, "chain": len(hs) > 2}

def _r_int(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    q = f["query"]
    if type(q) is not str or not q.strip(): return _inv(wf)
    ql = q.lower()
    if any(w in ql for w in ("buy", "pricing", "order")): it = "TRANS"
    elif any(w in ql for w in ("best", "review", "compare")): it = "COMM"
    else: it = "INFO"
    return {"task_id": wf, "status": "valid", "intent": it}

def _r_dlv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _plist(f["records"])
    if rs is None: return _inv(wf)
    rset = {r.upper() for r in rs}
    miss = sorted({"SPF", "DKIM", "DMARC"} - rset)
    return {"task_id": wf, "status": "valid", "missing": miss, "healthy": not miss}

def _r_cal(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, g = f["posts"], f["gap_h"]
    if type(p) is not int or type(g) is not int or p <= 0 or g <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "span_h": (p - 1) * g}

def _r_prs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    os_ = _plist(f["outlets"])
    if os_ is None: return _inv(wf)
    norm = sorted({o.lower() for o in os_})
    return {"task_id": wf, "status": "valid", "unique": len(norm), "outlets": norm}

def _r_tr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, tot = f["passed"], f["total"]
    if type(ps) is not int or type(tot) is not int or tot <= 0 or ps < 0 or ps > tot: return _inv(wf)
    return {"task_id": wf, "status": "valid", "failed": tot - ps, "green": ps == tot}

def _r_rw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lm, rv = f["lines_mod"], f["reviewed"]
    if type(lm) is not int or type(rv) is not bool or lm < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ready": rv and lm <= 400}

HANDLERS = {
    "territory-round-robin-map": _r_rr, "mrr-waterfall-bridge": _r_mrr,
    "crm-account-dedupe-plan": _r_ddp, "quota-attainment-rollup": _r_qt,
    "lead-email-domain-classify": _r_em, "renewal-expansion-forecast": _r_ren,
    "partner-referral-payout": _r_par, "demo-no-show-metrics": _r_demo,
    "utm-campaign-builder": _r_utm, "ad-spend-roas-rollup": _r_roas,
    "search-ads-copy-lint": _r_rsa, "keyword-cannibal-audit": _r_can,
    "hreflang-matrix-validate": _r_hfl, "canonical-redirect-chain": _r_red,
    "keyword-intent-cluster": _r_int, "email-deliverability-card": _r_dlv,
    "social-calendar-csv": _r_cal, "press-mention-clip-log": _r_prs,
    "onet-1268-conduct-trial-runs-programs-software": _r_tr,
    "onet-1273-write-analyze-review-rewrite-programs": _r_rw,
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
