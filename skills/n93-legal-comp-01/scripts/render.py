#!/usr/bin/env python3
"""Deterministic domain renderer for n93-legal-comp-01."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SPEC_KEYS: dict[str, tuple[str, ...]] = {
    'leg-sla-exclusion-parse': ('flags_csv', 'claim_days'),
    'leg-jda-ip-ownership-split': ('fg_owner', 'bg_owner'),
    'leg-force-majeure-trigger': ('events_csv', 'walk_days'),
    'leg-ai-training-optout-clause': ('train_allowed', 'optout_ok'),
    'leg-indemnity-reciprocity-diff': ('req_prongs', 'got_prongs'),
    'leg-silent-contract-diff': ('v1_secs', 'v2_secs'),
    'leg-insurance-clause-vs-coi': ('req_usd', 'coi_usd'),
    'leg-bpo-benchmarking-extract': ('trig_mo', 'fee_reset_pct'),
    'leg-accessibility-vpat-clause': ('wcag_lvl', 'vpat_days'),
    'leg-inline-definition-reconcile': ('def_terms', 'used_terms'),
    'leg-signature-block-audit': ('req_roles', 'signed_roles'),
    'leg-amendment-chain-rollup': ('base_term_mo', 'ext_mo'),
    'leg-affiliate-joinder-lineage': ('affs_csv', 'cap_usd'),
    'leg-franchise-fdd-fee-extract': ('init_fee_usd', 'royalty_bps'),
    'leg-aia-subcontract-retainage': ('billed_cents', 'ret_pct'),
    'leg-cyber-insurance-endorsement': ('sublimit_usd', 'min_usd'),
    'leg-vuln-remediation-sla-match': ('age_days', 'sla_days'),
    'leg-2cfr200-grant-cost-check': ('direct_usd', 'rate_pct'),
    'leg-davis-bacon-wage-audit': ('paid_cents', 'dol_cents'),
    'leg-buy-america-bom-pct': ('dom_cents', 'tot_cents'),
}

_DATE_PAT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def _bad_text(s: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in s)


def _is_txt(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not _bad_text(v)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_bool(v: Any) -> bool:
    return type(v) is bool


def _rows(raw: Any, arity: int) -> list[tuple[str, ...]] | None:
    if not _is_txt(raw):
        return None
    out: list[tuple[str, ...]] = []
    for part in raw.split("|"):
        p = part.strip()
        if not p:
            return None
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != arity or any(not c for c in cols):
            return None
        out.append(tuple(cols))
    return out if out else None


def _csv_items(raw: Any) -> list[str] | None:
    if not _is_txt(raw):
        return None
    parts = [p.strip() for p in raw.split(",")]
    if not parts or any(not p for p in parts):
        return None
    return parts


def _date_ord(raw: Any) -> int | None:
    if not _is_txt(raw):
        return None
    m = _DATE_PAT.fullmatch(raw.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _fail(wf: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"error": reason, "status": "invalid", "task_id": wf}


_WCAG_OK = {"AA", "AAA"}


def render_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not payload:
        raise ValueError("FIX: input must be a non-empty JSON object")
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPEC_KEYS or not isinstance(fields, dict):
        return _fail("unknown" if type(wf) is not str else wf, "bad_shape")
    allowed = SPEC_KEYS[wf]
    for k in fields:
        if k not in allowed:
            return _fail(wf, "bad_input")
    missing = sorted(k for k in allowed if k not in fields or fields[k] is None)
    if missing:
        return {"missing": missing, "status": "needs_more_data", "task_id": wf}

    if wf == "leg-sla-exclusion-parse":
        fs, cd = _csv_items(fields["flags_csv"]), fields["claim_days"]
        if not fs or not _is_int(cd) or cd <= 0:
            return _fail(wf)
        return {"excl_cnt": len(fs), "status": "valid", "task_id": wf, "window_val": cd}
    if wf == "leg-jda-ip-ownership-split":
        fg, bg = fields["fg_owner"], fields["bg_owner"]
        if not _is_txt(fg) or not _is_txt(bg):
            return _fail(wf)
        return {"bg_party": bg, "fg_party": fg, "status": "valid", "task_id": wf}
    if wf == "leg-force-majeure-trigger":
        es, wd = _csv_items(fields["events_csv"]), fields["walk_days"]
        if not es or not _is_int(wd) or wd <= 0:
            return _fail(wf)
        return {"event_cnt": len(es), "status": "valid", "task_id": wf, "walk_ok": wd <= 90}
    if wf == "leg-ai-training-optout-clause":
        ta, oo = fields["train_allowed"], fields["optout_ok"]
        if not _is_bool(ta) or not _is_bool(oo):
            return _fail(wf)
        return {"ai_safe": (not ta) or oo, "status": "valid", "task_id": wf, "train_flag": ta}
    if wf == "leg-indemnity-reciprocity-diff":
        rp, gp = _csv_items(fields["req_prongs"]), _csv_items(fields["got_prongs"])
        if not rp or not gp:
            return _fail(wf)
        ms = len(set(rp) - set(gp))
        return {"miss_prongs": ms, "recip_ok": ms == 0, "status": "valid", "task_id": wf}
    if wf == "leg-silent-contract-diff":
        v1, v2 = _csv_items(fields["v1_secs"]), _csv_items(fields["v2_secs"])
        if not v1 or not v2:
            return _fail(wf)
        s1, s2 = set(v1), set(v2)
        return {"added_secs": len(s2 - s1), "removed_secs": len(s1 - s2), "status": "valid", "task_id": wf}
    if wf == "leg-insurance-clause-vs-coi":
        rq, co = fields["req_usd"], fields["coi_usd"]
        if not _is_int(rq) or not _is_int(co) or rq <= 0 or co < 0:
            return _fail(wf)
        gp = max(0, rq - co)
        return {"cov_ok": gp == 0, "gap_usd": gp, "status": "valid", "task_id": wf}
    if wf == "leg-bpo-benchmarking-extract":
        tm, fr = fields["trig_mo"], fields["fee_reset_pct"]
        if not _is_int(tm) or not _is_int(fr) or tm <= 0 or fr < 0 or fr > 100:
            return _fail(wf)
        return {"reset_pct": fr, "status": "valid", "task_id": wf, "trigger_mo": tm}
    if wf == "leg-accessibility-vpat-clause":
        wl, vd = fields["wcag_lvl"], fields["vpat_days"]
        if not _is_txt(wl) or wl not in ("A", "AA", "AAA") or not _is_int(vd) or vd <= 0:
            return _fail(wf)
        return {"sla_d": vd, "status": "valid", "task_id": wf, "wcag_ok": wl in _WCAG_OK}
    if wf == "leg-inline-definition-reconcile":
        dt, ut = _csv_items(fields["def_terms"]), _csv_items(fields["used_terms"])
        if not dt or not ut:
            return _fail(wf)
        un = len(set(ut) - set(dt))
        return {"parity_ok": un == 0, "status": "valid", "task_id": wf, "undef_cnt": un}
    if wf == "leg-signature-block-audit":
        rq, sg = _csv_items(fields["req_roles"]), _csv_items(fields["signed_roles"])
        if not rq or not sg:
            return _fail(wf)
        ms = len(set(rq) - set(sg))
        return {"exec_ok": ms == 0, "miss_sigs": ms, "status": "valid", "task_id": wf}
    if wf == "leg-amendment-chain-rollup":
        bt, ex = fields["base_term_mo"], fields["ext_mo"]
        if not _is_int(bt) or not _is_int(ex) or bt <= 0 or ex < 0:
            return _fail(wf)
        return {"eff_months": bt + ex, "extended": ex > 0, "status": "valid", "task_id": wf}
    if wf == "leg-affiliate-joinder-lineage":
        af, cp = _csv_items(fields["affs_csv"]), fields["cap_usd"]
        if not af or not _is_int(cp) or cp <= 0:
            return _fail(wf)
        return {"aff_cnt": len(set(af)), "pool_cap": cp, "status": "valid", "task_id": wf}
    if wf == "leg-franchise-fdd-fee-extract":
        if_, rb = fields["init_fee_usd"], fields["royalty_bps"]
        if not _is_int(if_) or not _is_int(rb) or if_ < 0 or rb < 0 or rb > 10000:
            return _fail(wf)
        return {"fee_seen": if_, "royalty_seen": rb, "status": "valid", "task_id": wf}
    if wf == "leg-aia-subcontract-retainage":
        bc, rp = fields["billed_cents"], fields["ret_pct"]
        if not _is_int(bc) or not _is_int(rp) or bc < 0 or rp < 0 or rp > 50:
            return _fail(wf)
        rt = (bc * rp) // 100
        return {"net_cents": bc - rt, "ret_cents": rt, "status": "valid", "task_id": wf}
    if wf == "leg-cyber-insurance-endorsement":
        sl, mn = fields["sublimit_usd"], fields["min_usd"]
        if not _is_int(sl) or not _is_int(mn) or sl < 0 or mn <= 0:
            return _fail(wf)
        sh = max(0, mn - sl)
        return {"endorse_ok": sh == 0, "short_usd": sh, "status": "valid", "task_id": wf}
    if wf == "leg-vuln-remediation-sla-match":
        ag, sl = fields["age_days"], fields["sla_days"]
        if not _is_int(ag) or not _is_int(sl) or ag < 0 or sl <= 0:
            return _fail(wf)
        ov = max(0, ag - sl)
        return {"breached": ov > 0, "over_days": ov, "status": "valid", "task_id": wf}
    if wf == "leg-2cfr200-grant-cost-check":
        dr, rp = fields["direct_usd"], fields["rate_pct"]
        if not _is_int(dr) or not _is_int(rp) or dr < 0 or rp < 0 or rp > 100:
            return _fail(wf)
        return {"deminimis_ok": rp <= 15, "indirect_usd": (dr * rp) // 100, "status": "valid", "task_id": wf}
    if wf == "leg-davis-bacon-wage-audit":
        pd, dl = fields["paid_cents"], fields["dol_cents"]
        if not _is_int(pd) or not _is_int(dl) or pd < 0 or dl <= 0:
            return _fail(wf)
        sh = max(0, dl - pd)
        return {"shortfall_c": sh, "status": "valid", "task_id": wf, "wage_ok": sh == 0}
    if wf == "leg-buy-america-bom-pct":
        dm, tt = fields["dom_cents"], fields["tot_cents"]
        if not _is_int(dm) or not _is_int(tt) or tt <= 0 or dm < 0 or dm > tt:
            return _fail(wf)
        pct = (dm * 100) // tt
        return {"baa_pass": pct >= 65, "dom_pct": pct, "status": "valid", "task_id": wf}

    return _fail(wf, "bad_shape")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    try:
        if len(args) >= 2 and args[0] == "--input":
            raw = Path(args[1]).read_text(encoding="utf-8")
        elif len(args) == 1 and args[0] != "-":
            raw = Path(args[0]).read_text(encoding="utf-8")
        else:
            raw = sys.stdin.read()
        if not raw.strip():
            raise ValueError("FIX: empty input")
        data = json.loads(raw)
        if not isinstance(data, dict) or not data:
            raise ValueError("FIX: input must be a non-empty JSON object")
        res = render_payload(data)
    except Exception as exc:
        msg = str(exc)
        if not msg.startswith("FIX:"):
            msg = f"FIX: invalid JSON input ({msg})"
        print(msg, file=sys.stderr)
        return 1
    print(json.dumps(res, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
