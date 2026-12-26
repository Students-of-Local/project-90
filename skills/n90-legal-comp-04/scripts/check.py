#!/usr/bin/env python3
"""Independent clean-room verifier for n90-legal-comp-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {
    "City council ordinance log CSV to 1st/2nd reading & effective-date audit": "leg-ordinance-reading-effective",
    "Court calendar hearings CSV + certified interpreter roster to conflict map": "leg-court-interpreter-roster",
    "Municipal/state injury incident dates CSV to statutory ante-litem .ics": "leg-ante-litem-tort-notice-ics",
    "Insurer NAIC Risk-Based Capital components CSV to ACL RBC ratio & tier": "leg-naic-stat-rbc-ratio-calc",
    "NEPA EIS / EA scoping comments & 45-day draft notice log to CEQ timing": "leg-nepa-eis-comment-window",
    "Occupational radiation dosimetry badge CSV to 10 CFR 20 5-rem TEDE audit": "leg-nrc-dose-limit-10cfr20",
    "Court clerk registry deposit & unclaimed funds CSV to 5yr Treasury sweep": "leg-court-trust-unclaimed-fund",
    "Regulated rep email/Slack/SMS user roster vs Smarsh/GlobalRelay capture": "leg-finra-comms-archive-gap",
    "Civil subpoena response export CSV to FRCP 45 third-party PII minimal": "leg-cyber-subpoena-pii-min",
    "Patent claim dependency specs to 35 USC 112(e) & cycle tree audit": "leg-patent-multidep-tree-audit",
    "Patent specification prose + drawing legend CSV to callout bijection": "leg-patent-spec-numeral-parity",
    "Licensed product sales CSV + tiered royalty schedule to quarterly report": "leg-patent-royalty-tier-tieout",
    "Patent Asset Purchase Agreement Exhibit A vs USPTO assignment CSV": "leg-patent-purchase-schedule",
    "Virtual patent-marking webpage HTML/JSON + active patent CSV to parity": "leg-patent-marking-35usc287",
    "Marketing/partner asset metadata JSON to TM/R symbol & brand-guideline QA": "leg-brand-usage-trademark-qa",
    "Down-round priced financing terms + prior preferred classes to BBWA math": "leg-antidilution-bbwa-calc",
    "Option/RSA grant CSV (4yr, 1yr cliff) to monthly integer vest ledger": "leg-equity-4yr-vesting-sched",
    "Bylaws notice/quorum rules + board meeting attendance to validity JSON": "leg-board-notice-quorum-audit",
    "Stockholder ballot CSV + record-date share ledger to Inspector report": "leg-agm-proxy-inspector-tally",
    "Global subsidiary org chart to missing intercompany IP & services map": "leg-intercompany-agreements"
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "leg-ordinance-reading-effective": ("eff_offset_days", "readings"),
    "leg-court-interpreter-roster": ("hearings",),
    "leg-ante-litem-tort-notice-ics": ("incident_day", "notice_days"),
    "leg-naic-stat-rbc-ratio-calc": ("acl_rbc", "total_adjusted_cap"),
    "leg-nepa-eis-comment-window": ("close_day", "pub_day"),
    "leg-nrc-dose-limit-10cfr20": ("badges",),
    "leg-court-trust-unclaimed-fund": ("deposits",),
    "leg-finra-comms-archive-gap": ("captured", "roster"),
    "leg-cyber-subpoena-pii-min": ("cols",),
    "leg-patent-multidep-tree-audit": ("claims",),
    "leg-patent-spec-numeral-parity": ("legend_nums", "spec_nums"),
    "leg-patent-royalty-tier-tieout": ("sales",),
    "leg-patent-purchase-schedule": ("exhibit_a", "uspto"),
    "leg-patent-marking-35usc287": ("active", "page"),
    "leg-brand-usage-trademark-qa": ("assets",),
    "leg-antidilution-bbwa-calc": ("new_price_cents", "old_price_cents"),
    "leg-equity-4yr-vesting-sched": ("months_elapsed", "total_shares"),
    "leg-board-notice-quorum-audit": ("notice_days", "present", "total_directors"),
    "leg-agm-proxy-inspector-tally": ("ballots",),
    "leg-intercompany-agreements": ("subs",),
}

ID_RX = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
DG_RX = re.compile(r"^[0-9]+$")
IN_RX = re.compile(r"^-?[0-9]+$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _tbl(v: Any, nc: int) -> list[list[str]] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    if not ps:
        return None
    rs = [[c.strip() for c in p.split(":")] for p in ps]
    return rs if all(len(r) == nc and ID_RX.fullmatch(r[0]) for r in rs) else None


def _id_list(v: Any) -> list[str] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps and all(ID_RX.fullmatch(p) for p in ps) else None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = TITLE_INDEX.get(s[len(tag):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad_res(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in NEED_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = NEED_KEYS[wf]
    for k in f:
        if k not in req:
            return _bad_res(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "leg-ordinance-reading-effective":
        tb, of = _tbl(f["readings"], 3), f["eff_offset_days"]
        if tb is None or type(of) is not int or of < 0 or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"effective_day": max(int(r[2]) for r in tb) + of, "reading_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "leg-court-interpreter-roster":
        tb = _tbl(f["hearings"], 3)
        if tb is None or any(r[2].lower() not in ("ok", "conflict") for r in tb):
            return _bad_res(wf)
        return {"conflict_ids": sorted(r[0] for r in tb if r[2].lower() == "conflict"), "hearing_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "leg-ante-litem-tort-notice-ics":
        ic, nd = f["incident_day"], f["notice_days"]
        if type(ic) is not int or ic < 0 or type(nd) is not int or nd <= 0:
            return _bad_res(wf)
        return {"deadline_day": ic + nd, "status": "valid", "task_id": wf}
    if wf == "leg-naic-stat-rbc-ratio-calc":
        tc, ac = f["total_adjusted_cap"], f["acl_rbc"]
        if type(tc) is not int or tc < 0 or type(ac) is not int or ac <= 0:
            return _bad_res(wf)
        pc = (tc * 100) // ac
        lv = "none" if pc >= 200 else ("company" if pc >= 150 else ("regulatory" if pc >= 100 else "mandatory"))
        return {"action_level": lv, "ratio_pct": pc, "status": "valid", "task_id": wf}
    if wf == "leg-nepa-eis-comment-window":
        pb, cl = f["pub_day"], f["close_day"]
        if type(pb) is not int or type(cl) is not int or pb < 0 or cl < pb:
            return _bad_res(wf)
        dy = cl - pb
        return {"compliant": dy >= 45, "days_open": dy, "status": "valid", "task_id": wf}
    if wf == "leg-nrc-dose-limit-10cfr20":
        tb = _tbl(f["badges"], 2)
        if tb is None or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"badge_count": len(tb), "exceed_ids": sorted(r[0] for r in tb if int(r[1]) > 5000), "status": "valid", "task_id": wf}
    if wf == "leg-court-trust-unclaimed-fund":
        tb = _tbl(f["deposits"], 2)
        if tb is None or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"deposit_count": len(tb), "status": "valid", "sweep_ids": sorted(r[0] for r in tb if int(r[1]) >= 5), "task_id": wf}
    if wf == "leg-finra-comms-archive-gap":
        ro, cp = _id_list(f["roster"]), _id_list(f["captured"])
        if ro is None or cp is None:
            return _bad_res(wf)
        ms2 = sorted(set(ro) - set(cp))
        return {"compliant": not ms2, "missing": ms2, "status": "valid", "task_id": wf}
    if wf == "leg-cyber-subpoena-pii-min":
        tb = _tbl(f["cols"], 2)
        if tb is None:
            return _bad_res(wf)
        return {"col_count": len(tb), "redact_ids": sorted(r[0] for r in tb if r[1].lower() in ("ssn", "dob", "mrn", "phone")), "status": "valid", "task_id": wf}
    if wf == "leg-patent-multidep-tree-audit":
        tb = _tbl(f["claims"], 2)
        if tb is None:
            return _bad_res(wf)
        mp = {r[0]: r[1] for r in tb}
        cy = False
        for nd2 in mp:
            sn: set[str] = set()
            cr = nd2
            while cr in mp and mp[cr].lower() != "none":
                if cr in sn:
                    cy = True
                    break
                sn.add(cr)
                cr = mp[cr]
            if cy:
                break
        return {"claim_count": len(tb), "has_cycle": cy, "status": "valid", "task_id": wf}
    if wf == "leg-patent-spec-numeral-parity":
        sn2, ln = _id_list(f["spec_nums"]), _id_list(f["legend_nums"])
        if sn2 is None or ln is None:
            return _bad_res(wf)
        ss, ls = set(sn2), set(ln)
        return {"extra_in_legend": sorted(ls - ss), "missing_in_legend": sorted(ss - ls), "parity": ss == ls, "status": "valid", "task_id": wf}
    if wf == "leg-patent-royalty-tier-tieout":
        tb = _tbl(f["sales"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"product_count": len(tb), "royalty_cents": sum((int(r[1]) * int(r[2])) // 10000 for r in tb), "status": "valid", "task_id": wf}
    if wf == "leg-patent-purchase-schedule":
        ea, us = _id_list(f["exhibit_a"]), _id_list(f["uspto"])
        if ea is None or us is None:
            return _bad_res(wf)
        es, u2 = set(ea), set(us)
        return {"extra_uspto": sorted(u2 - es), "matched": es == u2, "missing_uspto": sorted(es - u2), "status": "valid", "task_id": wf}
    if wf == "leg-patent-marking-35usc287":
        pg, ac = _id_list(f["page"]), _id_list(f["active"])
        if pg is None or ac is None:
            return _bad_res(wf)
        ps, a2 = set(pg), set(ac)
        return {"compliant": ps == a2, "expired_on_page": sorted(ps - a2), "status": "valid", "task_id": wf, "unmarked_active": sorted(a2 - ps)}
    if wf == "leg-brand-usage-trademark-qa":
        tb = _tbl(f["assets"], 2)
        if tb is None or any(r[1].lower() not in ("ok", "missing_sym", "bad_color") for r in tb):
            return _bad_res(wf)
        return {"asset_count": len(tb), "flagged_ids": sorted(r[0] for r in tb if r[1].lower() != "ok"), "status": "valid", "task_id": wf}
    if wf == "leg-antidilution-bbwa-calc":
        op, np2 = f["old_price_cents"], f["new_price_cents"]
        if type(op) is not int or op <= 0 or type(np2) is not int or np2 <= 0:
            return _bad_res(wf)
        return {"is_down_round": np2 < op, "status": "valid", "task_id": wf}
    if wf == "leg-equity-4yr-vesting-sched":
        tt, mo = f["total_shares"], f["months_elapsed"]
        if type(tt) is not int or tt <= 0 or type(mo) is not int or mo < 0:
            return _bad_res(wf)
        return {"status": "valid", "task_id": wf, "vested_shares": 0 if mo < 12 else min(tt, (tt * mo) // 48)}
    if wf == "leg-board-notice-quorum-audit":
        nd, pr, td = f["notice_days"], f["present"], f["total_directors"]
        if any(type(x) is not int for x in (nd, pr, td)) or nd < 0 or pr < 0 or td <= 0 or pr > td:
            return _bad_res(wf)
        qm = (pr * 2) >= td
        return {"quorum_met": qm, "status": "valid", "task_id": wf, "valid_meeting": qm and nd >= 2}
    if wf == "leg-agm-proxy-inspector-tally":
        tb = _tbl(f["ballots"], 3)
        if tb is None or any(r[1].lower() not in ("for", "against") or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        fs = sum(int(r[2]) for r in tb if r[1].lower() == "for")
        ag = sum(int(r[2]) for r in tb if r[1].lower() == "against")
        return {"against_shares": ag, "for_shares": fs, "passed": fs > ag, "status": "valid", "task_id": wf}
    if wf == "leg-intercompany-agreements":
        tb = _tbl(f["subs"], 2)
        if tb is None or any(r[1].lower() not in ("signed", "missing") for r in tb):
            return _bad_res(wf)
        return {"missing_ids": sorted(r[0] for r in tb if r[1].lower() == "missing"), "status": "valid", "sub_count": len(tb), "task_id": wf}
    return _bad_res(wf, "bad_shape")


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
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}] with exact JSON types (str -> ONE pair of JSON quotes only, int -> bare number, bool -> true/false)."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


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
