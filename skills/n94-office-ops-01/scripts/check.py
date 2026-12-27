#!/usr/bin/env python3
"""Independent clean-room verifier for n94-office-ops-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "External backlink target 404 URLs + live sitemap to 301 reclamation match CSV": "cx-404-backlink-reclaim-map",
    "Baseline CVR, relative MDE %, alpha & 80% power to exact arm N & runtime days": "cx-ab-mde-sample-size-calc",
    "Monthly channel ad budgets + MTD daily spend CSV to linear pacing & run-rate": "cx-ad-budget-pacing-delta",
    "Paid social image/video metadata JSON to 1:1/4:5/9:16 aspect & safe-zone QA": "cx-ad-creative-spec-safezone",
    "Weekly paid social ad-set frequency, CPM & CTR CSV to creative fatigue alerts": "cx-ad-fatigue-ctr-decay-flag",
    "Ad manager platform daily spend CSVs vs monthly platform billing invoices tie": "cx-ad-invoice-spend-tieout",
    "Active paid ads final-URL & tracking-template CSV to 200-status & UTM check": "cx-ad-landing-url-200-utm",
    "Backlink monitor export CSV to lost DR>=50 links & anchor-toxicity audit": "cx-backlink-lost-refdom-audit",
    "Daily total store revenue + all-channel ad spend CSV to MER & aMER scorecard": "cx-blended-mer-ratio-tieout",
    "Customer case-study draft + approved interview quotes to metric grounding QA": "cx-casestudy-metric-grounded",
    "Multi-step signup/checkout funnel event counts CSV to step drop-off Pareto": "cx-cro-funnel-step-drop-calc",
    "Monthly content calendar CSV + writer/editor capacities to bottleneck alert": "cx-editorial-cal-cap-audit",
    "Klaviyo/HubSpot/Braze email templates to unclosed Liquid tags & missing default": "cx-email-liquid-fallback-lint",
    "ESP sending domains & DNS config JSON to transactional vs marketing isolation": "cx-email-stream-dkim-split",
    "Subscriber engagement log (opens/clicks/orders) to 180-day sunset suppression": "cx-email-sunset-180d-filter",
    "HTML document templates to valid BCP-47 html[lang], main landmark & skip-link": "cx-html-lang-landmark-seo-qa",
    "Page image crawl CSV (alt, bytes, width, height, loading) to media bloat QA": "cx-img-seo-weight-alt-audit",
    "Creator promo-code order log + flat-fee/rev-share terms to campaign ROAS tie": "cx-influencer-code-payout-tie",
    "HTML head meta tags dump to OpenGraph 1200x630 image & Twitter summary_large QA": "cx-og-twitter-card-meta-lint",
    "Google Shopping/PMax SKU-level ad spend & conversion CSV to wasted-spend Pareto": "cx-pmax-zero-conv-spend-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "cx-404-backlink-reclaim-map":
        du, rd, ht = f["dead_url"], f["ref_doms"], f["has_target"]
        if not _str_ok(du) or type(rd) is not int or rd < 0 or type(ht) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dead_url": du.strip(), "reclaim": rd > 0 and ht}
    if wf == "cx-ab-mde-sample-size-calc":
        an, dn = f["arm_n"], f["daily_n"]
        if type(an) is not int or type(dn) is not int or an <= 0 or dn <= 0:
            return _fail_rec(wf)
        tot = an * 2
        return {"task_id": wf, "status": "valid", "total_n": tot, "days": (tot + dn - 1) // dn}
    if wf == "cx-ad-budget-pacing-delta":
        ch, b, m, dp = f["channel"], f["budget"], f["mtd_spend"], f["day_pct"]
        if not _str_ok(ch) or any(type(v) is not int or v <= 0 for v in (b, dp)) or type(m) is not int or m < 0:
            return _fail_rec(wf)
        p = (m * 100) // b
        return {"task_id": wf, "status": "valid", "channel": ch.strip(), "spend_pct": p, "over_pace": p > dp}
    if wf == "cx-ad-creative-spec-safezone":
        rt, hs, so = f["ratio"], f["has_subs"], f["safe_ok"]
        if rt not in ("1:1", "4:5", "9:16") or type(hs) is not bool or type(so) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ratio": rt, "qa_ok": hs and so}
    if wf == "cx-ad-fatigue-ctr-decay-flag":
        ad, fx, cd = f["adset"], f["freq_x10"], f["ctr_drop_pct"]
        if not _str_ok(ad) or type(fx) is not int or type(cd) is not int or fx < 0 or cd < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "adset": ad.strip(), "rotate": fx > 35 and cd >= 25}
    if wf == "cx-ad-invoice-spend-tieout":
        mg, iv, cr = f["mgr_c"], f["inv_c"], f["credits_c"]
        if any(type(v) is not int or v < 0 for v in (mg, iv, cr)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "diff_c": (mg - cr) - iv, "tied": (mg - cr) == iv}
    if wf == "cx-ad-landing-url-200-utm":
        sc, hu, ih = f["status_code"], f["has_utm"], f["is_https"]
        if type(sc) is not int or not (100 <= sc <= 599) or type(hu) is not bool or type(ih) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "url_ok": sc == 200 and hu and ih}
    if wf == "cx-backlink-lost-refdom-audit":
        ds = _num_pipe(f["dr_list"])
        if not ds or any(not (0 <= v <= 100) for v in ds):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "high_dr_lost": sum(1 for v in ds if v >= 50)}
    if wf == "cx-blended-mer-ratio-tieout":
        rv, sp = f["rev_c"], f["spend_c"]
        if type(rv) is not int or type(sp) is not int or rv < 0 or sp <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "mer_x100": (rv * 100) // sp}
    if wf == "cx-casestudy-metric-grounded":
        ct, ap = _tok_pipe(f["cited"]), _tok_pipe(f["approved"])
        if not ct or ap is None:
            return _fail_rec(wf)
        u = len(set(ct) - set(ap))
        return {"task_id": wf, "status": "valid", "ungrounded_n": u, "grounded": u == 0}
    if wf == "cx-cro-funnel-step-drop-calc":
        st = _num_pipe(f["steps"])
        if not st or len(st) < 2 or any(v < 0 for v in st):
            return _fail_rec(wf)
        ok = all(st[i] >= st[i + 1] for i in range(len(st) - 1))
        md = max(st[i] - st[i + 1] for i in range(len(st) - 1))
        return {"task_id": wf, "status": "valid", "mono_ok": ok, "max_drop": md}
    if wf == "cx-editorial-cal-cap-audit":
        wr, a, c = f["writer"], f["assigned"], f["cap"]
        if not _str_ok(wr) or type(a) is not int or type(c) is not int or a < 0 or c <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "writer": wr.strip(), "overbooked": a > c, "delta": a - c}
    if wf == "cx-email-liquid-fallback-lint":
        io, ic, hd = f["if_open"], f["if_close"], f["has_default"]
        if type(io) is not int or type(ic) is not int or io < 0 or ic < 0 or type(hd) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "balanced": io == ic, "liquid_ok": io == ic and hd}
    if wf == "cx-email-stream-dkim-split":
        tx, mk = f["tx_dom"], f["mkt_dom"]
        if not _str_ok(tx) or not _str_ok(mk):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "isolated": tx.strip().lower() != mk.strip().lower()}
    if wf == "cx-email-sunset-180d-filter":
        cl, un = f["clicks"], f["unopened"]
        if type(cl) is not int or type(un) is not int or cl < 0 or un < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "suppress": cl == 0 and un >= 10}
    if wf == "cx-html-lang-landmark-seo-qa":
        hl, mn, hs = f["has_lang"], f["main_n"], f["has_skip"]
        if type(hl) is not bool or type(mn) is not int or mn < 0 or type(hs) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "a11y_seo_ok": hl and mn == 1 and hs}
    if wf == "cx-img-seo-weight-alt-audit":
        sk, ha, hd = f["size_kb"], f["has_alt"], f["has_dims"]
        if type(sk) is not int or sk < 0 or type(ha) is not bool or type(hd) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "bloat": sk > 200, "img_ok": sk <= 200 and ha and hd}
    if wf == "cx-influencer-code-payout-tie":
        nr, ff, sp = f["net_rev"], f["flat_fee"], f["share_pct"]
        if any(type(v) is not int or v < 0 for v in (nr, ff, sp)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "payout": ff + (nr * sp) // 100}
    if wf == "cx-og-twitter-card-meta-lint":
        ho, ih, ct = f["has_og_img"], f["is_https"], f["card_type"]
        if type(ho) is not bool or type(ih) is not bool or not _str_ok(ct):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "og_ok": ho and ih and ct.strip() == "summary_large_image"}
    if wf == "cx-pmax-zero-conv-spend-audit":
        sk, sp, cv, tc = f["sku"], f["spend_c"], f["convs"], f["target_cpa"]
        if not _str_ok(sk) or any(type(v) is not int or v < 0 for v in (sp, cv, tc)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sku": sk.strip(), "wasted": cv == 0 and sp > 2 * tc}
    return _fail_rec(wf)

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
