#!/usr/bin/env python3
"""Deterministic renderer for n94-office-ops-01 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "cx-404-backlink-reclaim-map": ('dead_url', 'ref_doms', 'has_target'),
    "cx-ab-mde-sample-size-calc": ('arm_n', 'daily_n'),
    "cx-ad-budget-pacing-delta": ('channel', 'budget', 'mtd_spend', 'day_pct'),
    "cx-ad-creative-spec-safezone": ('ratio', 'has_subs', 'safe_ok'),
    "cx-ad-fatigue-ctr-decay-flag": ('adset', 'freq_x10', 'ctr_drop_pct'),
    "cx-ad-invoice-spend-tieout": ('mgr_c', 'inv_c', 'credits_c'),
    "cx-ad-landing-url-200-utm": ('status_code', 'has_utm', 'is_https'),
    "cx-backlink-lost-refdom-audit": ('dr_list',),
    "cx-blended-mer-ratio-tieout": ('rev_c', 'spend_c'),
    "cx-casestudy-metric-grounded": ('cited', 'approved'),
    "cx-cro-funnel-step-drop-calc": ('steps',),
    "cx-editorial-cal-cap-audit": ('writer', 'assigned', 'cap'),
    "cx-email-liquid-fallback-lint": ('if_open', 'if_close', 'has_default'),
    "cx-email-stream-dkim-split": ('tx_dom', 'mkt_dom'),
    "cx-email-sunset-180d-filter": ('clicks', 'unopened'),
    "cx-html-lang-landmark-seo-qa": ('has_lang', 'main_n', 'has_skip'),
    "cx-img-seo-weight-alt-audit": ('size_kb', 'has_alt', 'has_dims'),
    "cx-influencer-code-payout-tie": ('net_rev', 'flat_fee', 'share_pct'),
    "cx-og-twitter-card-meta-lint": ('has_og_img', 'is_https', 'card_type'),
    "cx-pmax-zero-conv-spend-audit": ('sku', 'spend_c', 'convs', 'target_cpa'),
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



def _r_404(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    du, rd, ht = f["dead_url"], f["ref_doms"], f["has_target"]
    if not _ok_text(du) or type(rd) is not int or rd < 0 or type(ht) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "dead_url": du.strip(), "reclaim": rd > 0 and ht}

def _r_ab(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    an, dn = f["arm_n"], f["daily_n"]
    if type(an) is not int or type(dn) is not int or an <= 0 or dn <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_n": an * 2, "days": (an * 2 + dn - 1) // dn}

def _r_pace(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ch, b, m, dp = f["channel"], f["budget"], f["mtd_spend"], f["day_pct"]
    if not _ok_text(ch) or any(type(x) is not int or x <= 0 for x in (b, dp)) or type(m) is not int or m < 0:
        return _inv(wf)
    sp = (m * 100) // b
    return {"task_id": wf, "status": "valid", "channel": ch.strip(), "spend_pct": sp, "over_pace": sp > dp}

def _r_cre(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, hs, so = f["ratio"], f["has_subs"], f["safe_ok"]
    if rt not in ("1:1", "4:5", "9:16") or type(hs) is not bool or type(so) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "ratio": rt, "qa_ok": hs and so}

def _r_fat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ad, fx, cd = f["adset"], f["freq_x10"], f["ctr_drop_pct"]
    if not _ok_text(ad) or type(fx) is not int or type(cd) is not int or fx < 0 or cd < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "adset": ad.strip(), "rotate": fx > 35 and cd >= 25}

def _r_adinv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mg, iv, cr = f["mgr_c"], f["inv_c"], f["credits_c"]
    if any(type(x) is not int or x < 0 for x in (mg, iv, cr)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "diff_c": (mg - cr) - iv, "tied": (mg - cr) == iv}

def _r_lnd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, hu, ih = f["status_code"], f["has_utm"], f["is_https"]
    if type(sc) is not int or not (100 <= sc <= 599) or type(hu) is not bool or type(ih) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "url_ok": sc == 200 and hu and ih}

def _r_bl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _pints(f["dr_list"])
    if not ds or any(not (0 <= d <= 100) for d in ds):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "high_dr_lost": sum(1 for d in ds if d >= 50)}

def _r_mer(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rv, sp = f["rev_c"], f["spend_c"]
    if type(rv) is not int or type(sp) is not int or rv < 0 or sp <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "mer_x100": (rv * 100) // sp}

def _r_cs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ct, ap = _plist(f["cited"]), _plist(f["approved"])
    if not ct or ap is None:
        return _inv(wf)
    miss = len(set(ct) - set(ap))
    return {"task_id": wf, "status": "valid", "ungrounded_n": miss, "grounded": miss == 0}

def _r_fun(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st = _pints(f["steps"])
    if not st or len(st) < 2 or any(x < 0 for x in st):
        return _inv(wf)
    mono = all(st[i] >= st[i + 1] for i in range(len(st) - 1))
    max_d = max(st[i] - st[i + 1] for i in range(len(st) - 1))
    return {"task_id": wf, "status": "valid", "mono_ok": mono, "max_drop": max_d}

def _r_ed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wr, a, c = f["writer"], f["assigned"], f["cap"]
    if not _ok_text(wr) or type(a) is not int or type(c) is not int or a < 0 or c <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "writer": wr.strip(), "overbooked": a > c, "delta": a - c}

def _r_liq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    io, ic, hd = f["if_open"], f["if_close"], f["has_default"]
    if type(io) is not int or type(ic) is not int or io < 0 or ic < 0 or type(hd) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "balanced": io == ic, "liquid_ok": io == ic and hd}

def _r_dkim(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tx, mk = f["tx_dom"], f["mkt_dom"]
    if not _ok_text(tx) or not _ok_text(mk):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "isolated": tx.strip().lower() != mk.strip().lower()}

def _r_sun(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cl, un = f["clicks"], f["unopened"]
    if type(cl) is not int or type(un) is not int or cl < 0 or un < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "suppress": cl == 0 and un >= 10}

def _r_lm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hl, mn, hs = f["has_lang"], f["main_n"], f["has_skip"]
    if type(hl) is not bool or type(mn) is not int or mn < 0 or type(hs) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "a11y_seo_ok": hl and mn == 1 and hs}

def _r_img(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sk, ha, hd = f["size_kb"], f["has_alt"], f["has_dims"]
    if type(sk) is not int or sk < 0 or type(ha) is not bool or type(hd) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "bloat": sk > 200, "img_ok": sk <= 200 and ha and hd}

def _r_inf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nr, ff, sp = f["net_rev"], f["flat_fee"], f["share_pct"]
    if any(type(x) is not int or x < 0 for x in (nr, ff, sp)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "payout": ff + (nr * sp) // 100}

def _r_og(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ho, ih, ct = f["has_og_img"], f["is_https"], f["card_type"]
    if type(ho) is not bool or type(ih) is not bool or not _ok_text(ct):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "og_ok": ho and ih and ct.strip() == "summary_large_image"}

def _r_pmax(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sk, sp, cv, tc = f["sku"], f["spend_c"], f["convs"], f["target_cpa"]
    if not _ok_text(sk) or any(type(x) is not int or x < 0 for x in (sp, cv, tc)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "sku": sk.strip(), "wasted": cv == 0 and sp > 2 * tc}

HANDLERS = {
    "cx-404-backlink-reclaim-map": _r_404,
    "cx-ab-mde-sample-size-calc": _r_ab,
    "cx-ad-budget-pacing-delta": _r_pace,
    "cx-ad-creative-spec-safezone": _r_cre,
    "cx-ad-fatigue-ctr-decay-flag": _r_fat,
    "cx-ad-invoice-spend-tieout": _r_adinv,
    "cx-ad-landing-url-200-utm": _r_lnd,
    "cx-backlink-lost-refdom-audit": _r_bl,
    "cx-blended-mer-ratio-tieout": _r_mer,
    "cx-casestudy-metric-grounded": _r_cs,
    "cx-cro-funnel-step-drop-calc": _r_fun,
    "cx-editorial-cal-cap-audit": _r_ed,
    "cx-email-liquid-fallback-lint": _r_liq,
    "cx-email-stream-dkim-split": _r_dkim,
    "cx-email-sunset-180d-filter": _r_sun,
    "cx-html-lang-landmark-seo-qa": _r_lm,
    "cx-img-seo-weight-alt-audit": _r_img,
    "cx-influencer-code-payout-tie": _r_inf,
    "cx-og-twitter-card-meta-lint": _r_og,
    "cx-pmax-zero-conv-spend-audit": _r_pmax,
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
