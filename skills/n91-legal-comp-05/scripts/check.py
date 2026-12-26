#!/usr/bin/env python3
"""Independent checker for n91-legal-comp-05."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'product/service descriptions csv + uspto id manual to nice 1-45 json': 'leg-nice-class-id-manual-map', 'nonprofit director questionnaire & comp csv to irs 990 part vi governance': 'leg-nonprofit-990-indep-board', 'public benefit corp charter purpose + annual kpi csv to dgcl 366(b) audit': 'leg-pbc-annual-benefit-report', 'global subsidiary tax/trade id csv to ein, eu vat & eori syntax audit': 'leg-vat-eori-ein-master-lint', 'california corporate registration csv to biennial/annual si-550/llc-12': 'leg-ca-statement-info-si550', 'new york llc formation log to 120-day section 206 newspaper pub audit': 'leg-ny-biennial-pub-llc-audit', 'food/wine sku labels & product specs csv to eu pdo/pgi & cert-mark audit': 'leg-tm-geographical-indication', 'pct chapter i ro/us filing metadata + page count to transmittal/search fee': 'leg-patent-pct-ro-us-fee-split', 'madrid ir portfolio + target expansion countries csv to mm4 fee & class': 'leg-wipo-madrid-subseq-desig', 'm&a fossid/blackduck code-scan csv to agpl/gpl contamination remediation': 'leg-ma-oss-copyleft-remediate', 'crown-jewel trade-secret repo/vault acl csv to need-to-know & nda audit': 'leg-trade-secret-access-tier', 'corporate registrar domain csv + rdap json to lock, dnssec & expiry qa': 'leg-brand-domain-lock-dnssec', 'executive rule 10b5-1 trading plans csv to 90d/120d cooling-off audit': 'leg-rule10b51-cooling-off-qa', 'option grant ledger csv + board uwc timestamps + 409a dates to anomaly qa': 'leg-equity-grant-backdate-scan', 'm&a/diligence vdr invite csv + nda registry to ungated-access audit': 'leg-vdr-watermark-nda-log-qa', 'iot/telematics device activation telemetry csv to sep patent-pool report': 'leg-patent-pool-avanci-royalty', 'equity platform (carta/pulley) admin permissions csv to least-priv & 2fa': 'leg-stock-admin-carta-rbac-qa', 'source escrow deposit tarball + deterministic build log to binary hash qa': 'leg-escrow-build-repro-verify', 'sec edgar next user account & login.gov api token csv to delegation qa': 'leg-sec-edgar-filer-next-auth', 'r&d facility print-spooler & badge logs csv to uncollected m&a print alert': 'leg-trade-secret-print-dlp-qa'}
_HEAD_RX = re.compile(r"^(?:Subject|Ticket|Memo\s*-|Work Request):\s*(.+?)\s*$", re.IGNORECASE)
_BUL_RX = re.compile(r"^-\s*([a-z][a-z0-9_]*):\s*(.*?)\s*$")
_INT_RX = re.compile(r"^-?[0-9]+$")


def _ok_i(v: Any) -> bool:
    return type(v) is int

def _ctrl_hit(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _ctrl_hit(v)

def _err(tid: str) -> dict[str, Any]:
    out = {"status": "invalid", "error": "bad_input", "task_id": tid}
    return out

def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    out = {"missing": sorted(missing), "status": "needs_more_data", "task_id": tid}
    return out

def _to_int(s: str) -> int | None:
    neg = s.startswith("-")
    dg = s[1:] if neg else s
    if len(dg) == 0:
        return None
    for ch in dg:
        if ch < "0" or ch > "9":
            return None
    val = int(dg)
    return -val if neg else val

def _items(raw: str) -> list[str] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    return parts

def _tbl(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _v_nice(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["classes"]
    if not _ok_s(raw): return _err("leg-nice-class-id-manual-map")
    cs = _items(raw)
    if cs is None: return _err("leg-nice-class-id-manual-map")
    valid_c = 0
    for c_s in cs:
        c = _to_int(c_s)
        if c is None or not (1 <= c <= 45): return _err("leg-nice-class-id-manual-map")
        valid_c += 1
    return {"task_id": "leg-nice-class-id-manual-map", "status": "valid", "class_count": valid_c}

def _v_990(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["directors"]
    if not _ok_s(raw): return _err("leg-nonprofit-990-indep-board")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-nonprofit-990-indep-board")
    indep = sum(1 for _, st in rs if st.lower() == "indep")
    return {"task_id": "leg-nonprofit-990-indep-board", "status": "valid", "independent_count": indep, "majority_indep": indep * 2 > len(rs)}

def _v_pbc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["kpis"]
    if not _ok_s(raw): return _err("leg-pbc-annual-benefit-report")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-pbc-annual-benefit-report")
    met = sum(1 for _, st in rs if st.lower() == "met")
    return {"task_id": "leg-pbc-annual-benefit-report", "status": "valid", "kpi_count": len(rs), "met_count": met}

def _v_vat(f: dict[str, Any]) -> dict[str, Any]:
    ein, vat = f["ein"], f["vat_id"]
    if not bool(_ok_s(ein) and _ok_s(vat)): return _err("leg-vat-eori-ein-master-lint")
    ein_ok = len(ein.strip()) == 10 and ein.strip()[2] == "-"
    return {"task_id": "leg-vat-eori-ein-master-lint", "status": "valid", "ein_format_ok": ein_ok, "vat_len": len(vat.strip())}

def _v_ca(f: dict[str, Any]) -> dict[str, Any]:
    entity, overdue = f["entity_type"], f["days_overdue"]
    if not bool(_ok_s(entity) and _ok_i(overdue) and overdue >= 0): return _err("leg-ca-statement-info-si550")
    el = entity.strip().upper()
    form = "SI-550" if el == "CORP" else "LLC-12"
    return {"task_id": "leg-ca-statement-info-si550", "status": "valid", "form_code": form, "penalty_risk": overdue > 0}

def _v_ny(f: dict[str, Any]) -> dict[str, Any]:
    days, weeks = f["elapsed_days"], f["pub_weeks"]
    if not bool(_ok_i(days) and days >= 0 and _ok_i(weeks) and weeks >= 0): return _err("leg-ny-biennial-pub-llc-audit")
    return {"task_id": "leg-ny-biennial-pub-llc-audit", "status": "valid", "compliant": days <= 120 and weeks >= 6}

def _v_gi(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["labels"]
    if not _ok_s(raw): return _err("leg-tm-geographical-indication")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-tm-geographical-indication")
    prot = sum(1 for _, t in rs if t.upper() in ("PDO", "PGI"))
    return {"task_id": "leg-tm-geographical-indication", "status": "valid", "protected_count": prot, "label_count": len(rs)}

def _v_pct(f: dict[str, Any]) -> dict[str, Any]:
    pages, base_fee = f["page_count"], f["base_fee_usd"]
    if not bool(_ok_i(pages) and pages >= 1 and _ok_i(base_fee) and base_fee >= 0): return _err("leg-patent-pct-ro-us-fee-split")
    excess = max(0, pages - 30)
    return {"task_id": "leg-patent-pct-ro-us-fee-split", "status": "valid", "excess_pages": excess, "total_fee_usd": base_fee + excess * 18}

def _v_wipo(f: dict[str, Any]) -> dict[str, Any]:
    ctry_s, cls_n = f["countries"], f["class_count"]
    if not bool(_ok_s(ctry_s) and _ok_i(cls_n) and cls_n >= 1): return _err("leg-wipo-madrid-subseq-desig")
    cl = _items(ctry_s)
    if cl is None: return _err("leg-wipo-madrid-subseq-desig")
    return {"task_id": "leg-wipo-madrid-subseq-desig", "status": "valid", "country_count": len(cl), "class_slots": len(cl) * cls_n}

def _v_oss(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["packages"]
    if not _ok_s(raw): return _err("leg-ma-oss-copyleft-remediate")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-ma-oss-copyleft-remediate")
    copy_n = sum(1 for _, lic in rs if lic.upper() in ("GPL", "AGPL"))
    return {"task_id": "leg-ma-oss-copyleft-remediate", "status": "valid", "copyleft_hits": copy_n, "remediate": copy_n > 0}

def _v_ts(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["users"]
    if not _ok_s(raw): return _err("leg-trade-secret-access-tier")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-trade-secret-access-tier")
    miss_nda = sum(1 for _, nda in rs if nda.lower() != "yes")
    return {"task_id": "leg-trade-secret-access-tier", "status": "valid", "missing_nda_count": miss_nda, "clean": miss_nda == 0}

def _v_dom(f: dict[str, Any]) -> dict[str, Any]:
    locked, dnssec, days = f["transfer_lock"], f["dnssec_on"], f["days_to_expiry"]
    if not bool(type(locked) is bool and type(dnssec) is bool and _ok_i(days) and days >= 0): return _err("leg-brand-domain-lock-dnssec")
    return {"task_id": "leg-brand-domain-lock-dnssec", "status": "valid", "hardened": locked and dnssec and days >= 30}

def _v_10b51(f: dict[str, Any]) -> dict[str, Any]:
    is_exec, cool_d = f["is_officer_dir"], f["cooling_days"]
    if not bool(type(is_exec) is bool and _ok_i(cool_d) and cool_d >= 0): return _err("leg-rule10b51-cooling-off-qa")
    req = 90 if is_exec else 30
    return {"task_id": "leg-rule10b51-cooling-off-qa", "status": "valid", "required_days": req, "compliant": cool_d >= req}

def _v_backdate(f: dict[str, Any]) -> dict[str, Any]:
    grant_d, board_d = f["grant_day"], f["board_day"]
    if not bool(_ok_i(grant_d) and _ok_i(board_d)): return _err("leg-equity-grant-backdate-scan")
    return {"task_id": "leg-equity-grant-backdate-scan", "status": "valid", "anomaly": grant_d < board_d, "lag_days": grant_d - board_d}

def _v_vdr(f: dict[str, Any]) -> dict[str, Any]:
    inv_s, nda_s = f["invited"], f["nda_signed"]
    if not bool(_ok_s(inv_s) and _ok_s(nda_s)): return _err("leg-vdr-watermark-nda-log-qa")
    il, nl = _items(inv_s), _items(nda_s)
    if il is None or nl is None: return _err("leg-vdr-watermark-nda-log-qa")
    ungated = len(set(il) - set(nl))
    return {"task_id": "leg-vdr-watermark-nda-log-qa", "status": "valid", "ungated_count": ungated, "clean": ungated == 0}

def _v_avanci(f: dict[str, Any]) -> dict[str, Any]:
    units, rate_c = f["activations"], f["rate_cents"]
    if not bool(_ok_i(units) and units >= 0 and _ok_i(rate_c) and rate_c >= 0): return _err("leg-patent-pool-avanci-royalty")
    return {"task_id": "leg-patent-pool-avanci-royalty", "status": "valid", "royalty_cents": units * rate_c}

def _v_carta(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["admins"]
    if not _ok_s(raw): return _err("leg-stock-admin-carta-rbac-qa")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-stock-admin-carta-rbac-qa")
    no2fa = sum(1 for _, st in rs if st.lower() != "2fa")
    return {"task_id": "leg-stock-admin-carta-rbac-qa", "status": "valid", "missing_2fa_count": no2fa, "compliant": no2fa == 0}

def _v_escrow(f: dict[str, Any]) -> dict[str, Any]:
    exp_h, got_h = f["expected_sha"], f["built_sha"]
    if not bool(_ok_s(exp_h) and _ok_s(got_h)): return _err("leg-escrow-build-repro-verify")
    return {"task_id": "leg-escrow-build-repro-verify", "status": "valid", "reproducible": exp_h.strip().lower() == got_h.strip().lower()}

def _v_edgar(f: dict[str, Any]) -> dict[str, Any]:
    admins, tokens = f["admin_count"], f["active_tokens"]
    if not bool(_ok_i(admins) and admins >= 0 and _ok_i(tokens) and tokens >= 0): return _err("leg-sec-edgar-filer-next-auth")
    return {"task_id": "leg-sec-edgar-filer-next-auth", "status": "valid", "dual_admin_ok": admins >= 2, "active_tokens": tokens}

def _v_print_dlp(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["jobs"]
    if not _ok_s(raw): return _err("leg-trade-secret-print-dlp-qa")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-trade-secret-print-dlp-qa")
    uncoll = sum(1 for _, st in rs if st.lower() == "uncollected")
    return {"task_id": "leg-trade-secret-print-dlp-qa", "status": "valid", "uncollected_count": uncoll, "alert": uncoll > 0}

DISPATCH = {
    "leg-nice-class-id-manual-map": (("classes",), _v_nice),
    "leg-nonprofit-990-indep-board": (("directors",), _v_990),
    "leg-pbc-annual-benefit-report": (("kpis",), _v_pbc),
    "leg-vat-eori-ein-master-lint": (("ein", "vat_id"), _v_vat),
    "leg-ca-statement-info-si550": (("days_overdue", "entity_type"), _v_ca),
    "leg-ny-biennial-pub-llc-audit": (("elapsed_days", "pub_weeks"), _v_ny),
    "leg-tm-geographical-indication": (("labels",), _v_gi),
    "leg-patent-pct-ro-us-fee-split": (("base_fee_usd", "page_count"), _v_pct),
    "leg-wipo-madrid-subseq-desig": (("class_count", "countries"), _v_wipo),
    "leg-ma-oss-copyleft-remediate": (("packages",), _v_oss),
    "leg-trade-secret-access-tier": (("users",), _v_ts),
    "leg-brand-domain-lock-dnssec": (("days_to_expiry", "dnssec_on", "transfer_lock"), _v_dom),
    "leg-rule10b51-cooling-off-qa": (("cooling_days", "is_officer_dir"), _v_10b51),
    "leg-equity-grant-backdate-scan": (("board_day", "grant_day"), _v_backdate),
    "leg-vdr-watermark-nda-log-qa": (("invited", "nda_signed"), _v_vdr),
    "leg-patent-pool-avanci-royalty": (("activations", "rate_cents"), _v_avanci),
    "leg-stock-admin-carta-rbac-qa": (("admins",), _v_carta),
    "leg-escrow-build-repro-verify": (("built_sha", "expected_sha"), _v_escrow),
    "leg-sec-edgar-filer-next-auth": (("active_tokens", "admin_count"), _v_edgar),
    "leg-trade-secret-print-dlp-qa": (("jobs",), _v_print_dlp),
}

def _eval_wf(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in DISPATCH:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = DISPATCH[wf]
    for k in tuple(fields.keys()):
        if k not in req:
            return _err(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return fn(fields)

def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b

def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf = None
    header_seen = False
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        s = line.strip()
        if not header_seen:
            m = _HEAD_RX.match(s)
            if m:
                header_seen = True
                wf = TITLE_INDEX.get(m.group(1).strip().lower())
                continue
        mb = _BUL_RX.match(s)
        if mb:
            k, rv = mb.group(1), mb.group(2)
            if rv in ("true", "false"):
                fields[k] = (rv == "true")
            elif _INT_RX.match(rv):
                fields[k] = int(rv)
            elif len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                fields[k] = rv[1:-1]
            else:
                fields[k] = rv
    return wf, fields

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
    pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        if not bullets and fields:
            return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key(s). Emit ONLY: [{pkeys}] with exact JSON types."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _eval_wf(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]

def check_grade(case_or_input: Any, output_text: str) -> list[str]:
    try:
        obj = json.loads(output_text.strip())
    except Exception:
        return ["FIX: output is not valid JSON."]
    exp = case_or_input.get("expected") if isinstance(case_or_input, dict) else None
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"} and type(obj.get("workflow")) is str and type(obj.get("fields")) is dict:
        return [] if _eq_strict(_eval_wf(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("runtime", "grade"):
        print("FIX: specify runtime or grade", file=sys.stderr)
        return 1
    mode = args[0]
    cp = Path(args[args.index("--case") + 1])
    op = Path(args[args.index("--output") + 1])
    case = json.loads(cp.read_text(encoding="utf-8"))
    out = op.read_text(encoding="utf-8")
    errs = check_runtime(case, out) if mode == "runtime" else check_grade(case, out)
    for e in errs:
        print(e)
    return 0 if not errs else 1

if __name__ == "__main__":
    raise SystemExit(main())
