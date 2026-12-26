#!/usr/bin/env python3
"""Deterministic renderer for n91-legal-comp-05."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any


def _is_int(v: Any) -> bool:
    return type(v) is int

def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _is_str(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _has_ctrl(v)

def _bad(tid: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": "bad_input"}

def _miss(tid: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

def _as_int(s: str) -> int | None:
    if not s:
        return None
    neg = s[0] == "-"
    body = s[1:] if neg else s
    if not body or not all("0" <= c <= "9" for c in body):
        return None
    return -int(body) if neg else int(body)

def _list(raw: str) -> list[str] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    return parts

def _rows(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _c_nice(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["classes"]
    if not _is_str(raw): return _bad("leg-nice-class-id-manual-map")
    cs = _list(raw)
    if cs is None: return _bad("leg-nice-class-id-manual-map")
    valid_c = 0
    for c_s in cs:
        c = _as_int(c_s)
        if c is None or not (1 <= c <= 45): return _bad("leg-nice-class-id-manual-map")
        valid_c += 1
    return {"task_id": "leg-nice-class-id-manual-map", "status": "valid", "class_count": valid_c}

def _c_990(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["directors"]
    if not _is_str(raw): return _bad("leg-nonprofit-990-indep-board")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-nonprofit-990-indep-board")
    indep = sum(1 for _, st in rs if st.lower() == "indep")
    return {"task_id": "leg-nonprofit-990-indep-board", "status": "valid", "independent_count": indep, "majority_indep": indep * 2 > len(rs)}

def _c_pbc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["kpis"]
    if not _is_str(raw): return _bad("leg-pbc-annual-benefit-report")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-pbc-annual-benefit-report")
    met = sum(1 for _, st in rs if st.lower() == "met")
    return {"task_id": "leg-pbc-annual-benefit-report", "status": "valid", "kpi_count": len(rs), "met_count": met}

def _c_vat(f: dict[str, Any]) -> dict[str, Any]:
    ein, vat = f["ein"], f["vat_id"]
    if not (_is_str(ein) and _is_str(vat)): return _bad("leg-vat-eori-ein-master-lint")
    ein_ok = len(ein.strip()) == 10 and ein.strip()[2] == "-"
    return {"task_id": "leg-vat-eori-ein-master-lint", "status": "valid", "ein_format_ok": ein_ok, "vat_len": len(vat.strip())}

def _c_ca(f: dict[str, Any]) -> dict[str, Any]:
    entity, overdue = f["entity_type"], f["days_overdue"]
    if not (_is_str(entity) and _is_int(overdue) and overdue >= 0): return _bad("leg-ca-statement-info-si550")
    el = entity.strip().upper()
    form = "SI-550" if el == "CORP" else "LLC-12"
    return {"task_id": "leg-ca-statement-info-si550", "status": "valid", "form_code": form, "penalty_risk": overdue > 0}

def _c_ny(f: dict[str, Any]) -> dict[str, Any]:
    days, weeks = f["elapsed_days"], f["pub_weeks"]
    if not (_is_int(days) and days >= 0 and _is_int(weeks) and weeks >= 0): return _bad("leg-ny-biennial-pub-llc-audit")
    return {"task_id": "leg-ny-biennial-pub-llc-audit", "status": "valid", "compliant": days <= 120 and weeks >= 6}

def _c_gi(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["labels"]
    if not _is_str(raw): return _bad("leg-tm-geographical-indication")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-tm-geographical-indication")
    prot = sum(1 for _, t in rs if t.upper() in ("PDO", "PGI"))
    return {"task_id": "leg-tm-geographical-indication", "status": "valid", "protected_count": prot, "label_count": len(rs)}

def _c_pct(f: dict[str, Any]) -> dict[str, Any]:
    pages, base_fee = f["page_count"], f["base_fee_usd"]
    if not (_is_int(pages) and pages >= 1 and _is_int(base_fee) and base_fee >= 0): return _bad("leg-patent-pct-ro-us-fee-split")
    excess = max(0, pages - 30)
    return {"task_id": "leg-patent-pct-ro-us-fee-split", "status": "valid", "excess_pages": excess, "total_fee_usd": base_fee + excess * 18}

def _c_wipo(f: dict[str, Any]) -> dict[str, Any]:
    ctry_s, cls_n = f["countries"], f["class_count"]
    if not (_is_str(ctry_s) and _is_int(cls_n) and cls_n >= 1): return _bad("leg-wipo-madrid-subseq-desig")
    cl = _list(ctry_s)
    if cl is None: return _bad("leg-wipo-madrid-subseq-desig")
    return {"task_id": "leg-wipo-madrid-subseq-desig", "status": "valid", "country_count": len(cl), "class_slots": len(cl) * cls_n}

def _c_oss(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["packages"]
    if not _is_str(raw): return _bad("leg-ma-oss-copyleft-remediate")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-ma-oss-copyleft-remediate")
    copy_n = sum(1 for _, lic in rs if lic.upper() in ("GPL", "AGPL"))
    return {"task_id": "leg-ma-oss-copyleft-remediate", "status": "valid", "copyleft_hits": copy_n, "remediate": copy_n > 0}

def _c_ts(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["users"]
    if not _is_str(raw): return _bad("leg-trade-secret-access-tier")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-trade-secret-access-tier")
    miss_nda = sum(1 for _, nda in rs if nda.lower() != "yes")
    return {"task_id": "leg-trade-secret-access-tier", "status": "valid", "missing_nda_count": miss_nda, "clean": miss_nda == 0}

def _c_dom(f: dict[str, Any]) -> dict[str, Any]:
    locked, dnssec, days = f["transfer_lock"], f["dnssec_on"], f["days_to_expiry"]
    if not (type(locked) is bool and type(dnssec) is bool and _is_int(days) and days >= 0): return _bad("leg-brand-domain-lock-dnssec")
    return {"task_id": "leg-brand-domain-lock-dnssec", "status": "valid", "hardened": locked and dnssec and days >= 30}

def _c_10b51(f: dict[str, Any]) -> dict[str, Any]:
    is_exec, cool_d = f["is_officer_dir"], f["cooling_days"]
    if not (type(is_exec) is bool and _is_int(cool_d) and cool_d >= 0): return _bad("leg-rule10b51-cooling-off-qa")
    req = 90 if is_exec else 30
    return {"task_id": "leg-rule10b51-cooling-off-qa", "status": "valid", "required_days": req, "compliant": cool_d >= req}

def _c_backdate(f: dict[str, Any]) -> dict[str, Any]:
    grant_d, board_d = f["grant_day"], f["board_day"]
    if not (_is_int(grant_d) and _is_int(board_d)): return _bad("leg-equity-grant-backdate-scan")
    return {"task_id": "leg-equity-grant-backdate-scan", "status": "valid", "anomaly": grant_d < board_d, "lag_days": grant_d - board_d}

def _c_vdr(f: dict[str, Any]) -> dict[str, Any]:
    inv_s, nda_s = f["invited"], f["nda_signed"]
    if not (_is_str(inv_s) and _is_str(nda_s)): return _bad("leg-vdr-watermark-nda-log-qa")
    il, nl = _list(inv_s), _list(nda_s)
    if il is None or nl is None: return _bad("leg-vdr-watermark-nda-log-qa")
    ungated = len(set(il) - set(nl))
    return {"task_id": "leg-vdr-watermark-nda-log-qa", "status": "valid", "ungated_count": ungated, "clean": ungated == 0}

def _c_avanci(f: dict[str, Any]) -> dict[str, Any]:
    units, rate_c = f["activations"], f["rate_cents"]
    if not (_is_int(units) and units >= 0 and _is_int(rate_c) and rate_c >= 0): return _bad("leg-patent-pool-avanci-royalty")
    return {"task_id": "leg-patent-pool-avanci-royalty", "status": "valid", "royalty_cents": units * rate_c}

def _c_carta(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["admins"]
    if not _is_str(raw): return _bad("leg-stock-admin-carta-rbac-qa")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-stock-admin-carta-rbac-qa")
    no2fa = sum(1 for _, st in rs if st.lower() != "2fa")
    return {"task_id": "leg-stock-admin-carta-rbac-qa", "status": "valid", "missing_2fa_count": no2fa, "compliant": no2fa == 0}

def _c_escrow(f: dict[str, Any]) -> dict[str, Any]:
    exp_h, got_h = f["expected_sha"], f["built_sha"]
    if not (_is_str(exp_h) and _is_str(got_h)): return _bad("leg-escrow-build-repro-verify")
    return {"task_id": "leg-escrow-build-repro-verify", "status": "valid", "reproducible": exp_h.strip().lower() == got_h.strip().lower()}

def _c_edgar(f: dict[str, Any]) -> dict[str, Any]:
    admins, tokens = f["admin_count"], f["active_tokens"]
    if not (_is_int(admins) and admins >= 0 and _is_int(tokens) and tokens >= 0): return _bad("leg-sec-edgar-filer-next-auth")
    return {"task_id": "leg-sec-edgar-filer-next-auth", "status": "valid", "dual_admin_ok": admins >= 2, "active_tokens": tokens}

def _c_print_dlp(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["jobs"]
    if not _is_str(raw): return _bad("leg-trade-secret-print-dlp-qa")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-trade-secret-print-dlp-qa")
    uncoll = sum(1 for _, st in rs if st.lower() == "uncollected")
    return {"task_id": "leg-trade-secret-print-dlp-qa", "status": "valid", "uncollected_count": uncoll, "alert": uncoll > 0}

SPECS = {
    "leg-nice-class-id-manual-map": (("classes",), _c_nice),
    "leg-nonprofit-990-indep-board": (("directors",), _c_990),
    "leg-pbc-annual-benefit-report": (("kpis",), _c_pbc),
    "leg-vat-eori-ein-master-lint": (("ein", "vat_id"), _c_vat),
    "leg-ca-statement-info-si550": (("days_overdue", "entity_type"), _c_ca),
    "leg-ny-biennial-pub-llc-audit": (("elapsed_days", "pub_weeks"), _c_ny),
    "leg-tm-geographical-indication": (("labels",), _c_gi),
    "leg-patent-pct-ro-us-fee-split": (("base_fee_usd", "page_count"), _c_pct),
    "leg-wipo-madrid-subseq-desig": (("class_count", "countries"), _c_wipo),
    "leg-ma-oss-copyleft-remediate": (("packages",), _c_oss),
    "leg-trade-secret-access-tier": (("users",), _c_ts),
    "leg-brand-domain-lock-dnssec": (("days_to_expiry", "dnssec_on", "transfer_lock"), _c_dom),
    "leg-rule10b51-cooling-off-qa": (("cooling_days", "is_officer_dir"), _c_10b51),
    "leg-equity-grant-backdate-scan": (("board_day", "grant_day"), _c_backdate),
    "leg-vdr-watermark-nda-log-qa": (("invited", "nda_signed"), _c_vdr),
    "leg-patent-pool-avanci-royalty": (("activations", "rate_cents"), _c_avanci),
    "leg-stock-admin-carta-rbac-qa": (("admins",), _c_carta),
    "leg-escrow-build-repro-verify": (("built_sha", "expected_sha"), _c_escrow),
    "leg-sec-edgar-filer-next-auth": (("active_tokens", "admin_count"), _c_edgar),
    "leg-trade-secret-print-dlp-qa": (("jobs",), _c_print_dlp),
}

def _compute(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in SPECS:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = SPECS[wf]
    for k in fields:
        if k not in req:
            return _bad(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(fields)


def render_output(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_payload"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPECS:
        return {"task_id": str(wf) if wf is not None else "unknown", "status": "invalid", "error": "unknown_workflow"}
    if type(fields) is not dict:
        return _bad(wf)
    return _compute(wf, fields)

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--input" in args:
        idx = args.index("--input")
        if idx + 1 >= len(args):
            print("FIX: missing --input path", file=sys.stderr)
            return 1
        raw = Path(args[idx + 1]).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    raw = raw.strip()
    if not raw:
        print("FIX: empty input", file=sys.stderr)
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON", file=sys.stderr)
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object", file=sys.stderr)
        return 1
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
