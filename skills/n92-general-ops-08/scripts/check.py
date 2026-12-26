#!/usr/bin/env python3
"""Independent clean-room verifier for n92-general-ops-08 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Inbound lead batch + rep territories/caps to deterministic routing CSV": "territory-round-robin-map",
    "Monthly customer MRR CSV to New/Expansion/Contraction/Churn bridge": "mrr-waterfall-bridge",
    "CRM accounts CSV to normalized-domain & fuzzy-name merge plan": "crm-account-dedupe-plan",
    "Rep closed-won CSV + quarterly quotas to attainment & leaderboard JSON": "quota-attainment-rollup",
    "Signup email list to freemail/edu/gov/corporate & role-address CSV": "lead-email-domain-classify",
    "Expiring contracts CSV to 90-day renewal pipeline & uplift schedule": "renewal-expansion-forecast",
    "Affiliate/partner referral CSV to net-of-refund commission statement": "partner-referral-payout",
    "Calendar booking & CRM attendance CSV to show-rate by source table": "demo-no-show-metrics",
    "Campaign brief table to normalized lowercase UTM URL manifest CSV": "utm-campaign-builder",
    "Multi-channel ad CSV (Google/Meta/LinkedIn) to CTR/CPC/CPA/ROAS table": "ad-spend-roas-rollup",
    "RSA ad headlines & descriptions to strict 30/90-char & policy lint": "search-ads-copy-lint",
    "Search Console query-by-URL CSV to keyword cannibalization report": "keyword-cannibal-audit",
    "Multilingual site URL map to reciprocal BCP-47 hreflang audit JSON": "hreflang-matrix-validate",
    "Crawl CSV (URL -> status -> redirect -> canonical) to chain & loop audit": "canonical-redirect-chain",
    "Keyword export CSV to Informational/Commercial/Transactional cluster map": "keyword-intent-cluster",
    "DNS TXT records (SPF/DKIM/DMARC/BIMI) to sending-domain health JSON": "email-deliverability-card",
    "Approved launch facts + publish dates to platform-validated schedule CSV": "social-calendar-csv",
    "Media/podcast mention alerts to deduplicated coverage ledger CSV": "press-mention-clip-log",
    "Conduct trial runs of programs and software applications": "onet-1268-conduct-trial-runs-programs-software",
    "Write, analyze, review, and rewrite programs": "onet-1273-write-analyze-review-rewrite-programs",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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



_C_FREE = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com"}

def _expected_render(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "territory-round-robin-map":
        ls, rs = _tok_pipe(f["leads"]), _tok_pipe(f["reps"])
        if ls is None or rs is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "routes": [ls[i] + ":" + rs[i % len(rs)] for i in range(len(ls))]}
    if wf == "mrr-waterfall-bridge":
        st, nt = f["start_c"], f["net_c"]
        if type(st) is not int or type(nt) is not int or st < 0 or st + nt < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "end_c": st + nt, "growing": nt > 0}
    if wf == "crm-account-dedupe-plan":
        ds = _tok_pipe(f["domains"])
        if ds is None: return _fail_rec(wf)
        nm = [d.lower().removeprefix("www.") for d in ds]
        return {"task_id": wf, "status": "valid", "unique": len(set(nm)), "dups": sorted({d for d in nm if nm.count(d) > 1})}
    if wf == "quota-attainment-rollup":
        w, q = f["won_c"], f["quota_c"]
        if type(w) is not int or type(q) is not int or w < 0 or q <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "att_pct": (w * 100) // q, "hit": w >= q}
    if wf == "lead-email-domain-classify":
        em = f["email"]
        if type(em) is not str or em.count("@") != 1: return _fail_rec(wf)
        lc, dm = em.lower().split("@", 1)
        if not lc or "." not in dm: return _fail_rec(wf)
        cl = "EDU" if dm.endswith(".edu") else ("GOV" if dm.endswith(".gov") else ("FREE" if dm in _C_FREE else "CORP"))
        return {"task_id": wf, "status": "valid", "class": cl, "role": lc in ("info", "sales", "admin", "support")}
    if wf == "renewal-expansion-forecast":
        a, u = f["arr_c"], f["uplift_pct"]
        if type(a) is not int or type(u) is not int or a <= 0 or u < 0 or u > 100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "new_arr_c": a + (a * u + 50) // 100}
    if wf == "partner-referral-payout":
        n, r = f["net_c"], f["rate_pct"]
        if type(n) is not int or type(r) is not int or n < 0 or r < 0 or r > 100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "payout_c": (n * r + 50) // 100}
    if wf == "demo-no-show-metrics":
        b, s = f["booked"], f["showed"]
        if type(b) is not int or type(s) is not int or b <= 0 or s < 0 or s > b: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "show_pct": (s * 100) // b, "no_shows": b - s}
    if wf == "utm-campaign-builder":
        sc, md = f["source"], f["medium"]
        if type(sc) is not str or not sc.strip() or type(md) is not str or not md.strip(): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "query": "utm_source=" + sc.strip().lower().replace(" ", "_") + "&utm_medium=" + md.strip().lower().replace(" ", "_")}
    if wf == "ad-spend-roas-rollup":
        sp, rv = f["spend_c"], f["rev_c"]
        if type(sp) is not int or type(rv) is not int or sp <= 0 or rv < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "roas_x100": (rv * 100) // sp, "profitable": rv > sp}
    if wf == "search-ads-copy-lint":
        h, d = f["headline"], f["desc"]
        if type(h) is not str or not h or type(d) is not str or not d: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "h_ok": len(h) <= 30, "d_ok": len(d) <= 90}
    if wf == "keyword-cannibal-audit":
        us = _tok_pipe(f["urls"])
        if us is None: return _fail_rec(wf)
        u = len(set(us))
        return {"task_id": wf, "status": "valid", "unique_urls": u, "cannibal": u >= 2}
    if wf == "hreflang-matrix-validate":
        ls = _tok_pipe(f["locales"])
        if ls is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "count": len(set(ls)), "ok": not [x for x in ls if len(x) not in (2, 5)]}
    if wf == "canonical-redirect-chain":
        hs = _tok_pipe(f["hops"])
        if hs is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "len": len(hs), "loop": len(hs) != len(set(hs)), "chain": len(hs) > 2}
    if wf == "keyword-intent-cluster":
        q = f["query"]
        if type(q) is not str or not q.strip(): return _fail_rec(wf)
        ql = q.lower()
        it = "TRANS" if any(w in ql for w in ("buy", "pricing", "order")) else ("COMM" if any(w in ql for w in ("best", "review", "compare")) else "INFO")
        return {"task_id": wf, "status": "valid", "intent": it}
    if wf == "email-deliverability-card":
        rs = _tok_pipe(f["records"])
        if rs is None: return _fail_rec(wf)
        ms = sorted({"SPF", "DKIM", "DMARC"} - {r.upper() for r in rs})
        return {"task_id": wf, "status": "valid", "missing": ms, "healthy": not ms}
    if wf == "social-calendar-csv":
        p, g = f["posts"], f["gap_h"]
        if type(p) is not int or type(g) is not int or p <= 0 or g <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "span_h": (p - 1) * g}
    if wf == "press-mention-clip-log":
        os_ = _tok_pipe(f["outlets"])
        if os_ is None: return _fail_rec(wf)
        nm = sorted({o.lower() for o in os_})
        return {"task_id": wf, "status": "valid", "unique": len(nm), "outlets": nm}
    if wf == "onet-1268-conduct-trial-runs-programs-software":
        ps, tot = f["passed"], f["total"]
        if type(ps) is not int or type(tot) is not int or tot <= 0 or ps < 0 or ps > tot: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "failed": tot - ps, "green": ps == tot}
    if wf == "onet-1273-write-analyze-review-rewrite-programs":
        lm, rv = f["lines_mod"], f["reviewed"]
        if type(lm) is not int or type(rv) is not bool or lm < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ready": rv and lm <= 400}
    return _fail_rec(wf)

CHECKERS = {k: _expected_render for k in REQ_SCHEMA}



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
        if s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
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
