#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-data-std-10 (20 workflows)."""
from __future__ import annotations

import datetime
import json
import math
import re
import sys
import unicodedata
from typing import Any

DIGITS_RE = re.compile(r"^[0-9]+$")
INT_RE = re.compile(r"^-?[0-9]+$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
AWB_RE = re.compile(r"^([0-9]{3})-([0-9]{7})([0-9])$")
ISO_CTN_RE = re.compile(r"^[A-Z]{4}[0-9]{7}:(20|40|45)$")
ISO_MAP = {c: v for c, v in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [10,12,13,14,15,16,17,18,19,20,21,23,24,25,26,27,28,29,30,31,32,34,35,36,37,38])}


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}


def _clean(v: Any) -> bool:
    return type(v) is str and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _r_dp_budget(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b, q = f.get("eps_budget_bp"), f.get("queries_bp")
    if not _is_int(b) or b <= 0 or not _clean(q) or not q.strip():
        return _bad(wf)
    parts = [p.strip() for p in q.split("|") if p.strip()]
    if not parts or any(not DIGITS_RE.fullmatch(p) for p in parts):
        return _bad(wf)
    spent = sum(int(p) for p in parts)
    return {"task_id": wf, "status": "valid", "spent_bp": spent, "remaining_bp": b - spent, "within_budget": spent <= b}


def _r_date_shift(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, sh = f.get("dates"), f.get("shift_days")
    if not _clean(ds) or not ds.strip() or not _is_int(sh):
        return _bad(wf)
    parts = [p.strip() for p in ds.split("|") if p.strip()]
    ords: list[int] = []
    for p in parts:
        if not DATE_RE.fullmatch(p):
            return _bad(wf)
        try:
            ords.append(datetime.date.fromisoformat(p).toordinal())
        except ValueError:
            return _bad(wf)
    shifted = [datetime.date.fromordinal(o + sh).isoformat() for o in ords]
    span = max(ords) - min(ords)
    return {"task_id": wf, "status": "valid", "shifted_csv": ",".join(shifted), "span_days": span, "count": len(ords)}


def _r_drift(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ep, ap = f.get("expected_pcts"), f.get("actual_pcts")
    if not _clean(ep) or not _clean(ap):
        return _bad(wf)
    e_ps = [p.strip() for p in ep.split("|") if p.strip()]
    a_ps = [p.strip() for p in ap.split("|") if p.strip()]
    if not e_ps or len(e_ps) != len(a_ps):
        return _bad(wf)
    if any(not DIGITS_RE.fullmatch(x) or int(x) <= 0 for x in e_ps + a_ps):
        return _bad(wf)
    ev = [int(x) / 100.0 for x in e_ps]
    av = [int(x) / 100.0 for x in a_ps]
    psi = sum((a - e) * math.log(a / e) for e, a in zip(ev, av))
    psi_bp = int(round(psi * 10000))
    return {"task_id": wf, "status": "valid", "bucket_count": len(ev), "psi_bp": psi_bp, "significant": psi_bp >= 2000}


def _r_saar(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mv, idx_bp = f.get("monthly_val"), f.get("seasonal_idx_bp")
    if not _is_int(mv) or mv < 0 or not _is_int(idx_bp) or idx_bp <= 0:
        return _bad(wf)
    sa_month = (mv * 10000) // idx_bp
    return {"task_id": wf, "status": "valid", "sa_monthly": sa_month, "saar": sa_month * 12}


def _r_attr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp = f.get("touchpoints")
    if not _clean(tp) or not tp.strip():
        return _bad(wf)
    parts = [p.strip() for p in tp.split("|") if p.strip()]
    if not parts:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "first_touch": parts[0], "last_touch": parts[-1], "touch_count": len(parts), "linear_bp": 10000 // len(parts)}


def _r_venn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sa, sb = f.get("set_a"), f.get("set_b")
    if not _clean(sa) or not _clean(sb):
        return _bad(wf)
    a = {x.strip() for x in sa.split("|") if x.strip()}
    b = {x.strip() for x in sb.split("|") if x.strip()}
    if not a or not b:
        return _bad(wf)
    inter = len(a & b)
    union = len(a | b)
    return {"task_id": wf, "status": "valid", "only_a": len(a - b), "only_b": len(b - a), "both": inter, "jaccard_bp": (inter * 10000) // union}


def _r_sla(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tot, dn, tgt = f.get("total_min"), f.get("downtime_min"), f.get("target_bp")
    if not _is_int(tot) or tot <= 0 or not _is_int(dn) or dn < 0 or dn > tot or not _is_int(tgt) or tgt <= 0 or tgt > 10000:
        return _bad(wf)
    up_bp = ((tot - dn) * 10000) // tot
    allowed_dn = (tot * (10000 - tgt)) // 10000
    return {"task_id": wf, "status": "valid", "uptime_bp": up_bp, "budget_left_min": allowed_dn - dn, "sla_met": up_bp >= tgt}


def _r_swift(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    msg = f.get("mt103")
    if not _clean(msg) or not msg.strip():
        return _bad(wf)
    tags: dict[str, str] = {}
    for seg in msg.split("|"):
        s = seg.strip()
        if s.startswith(":") and ":" in s[1:]:
            k, v = s[1:].split(":", 1)
            tags[k.strip()] = v.strip()
    if "20" not in tags or "32A" not in tags:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "ref_20": tags["20"], "val_32a": tags["32A"], "tag_count": len(tags)}


def _r_fix(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    msg = f.get("fix_msg")
    if not _clean(msg) or not msg.strip():
        return _bad(wf)
    kv: dict[str, str] = {}
    for pair in msg.split("|"):
        if "=" not in pair:
            return _bad(wf)
        k, v = pair.split("=", 1)
        kv[k.strip()] = v.strip()
    if "35" not in kv:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "msg_type": kv["35"], "symbol": kv.get("55", "none"), "tag_count": len(kv)}


def _r_k1(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b, c, inc, d = f.get("begin_cap"), f.get("contrib"), f.get("income"), f.get("dist")
    if any(not _is_int(x) for x in (b, c, inc, d)):
        return _bad(wf)
    end_c = b + c + inc - d
    return {"task_id": wf, "status": "valid", "end_cap": end_c, "net_change": end_c - b}


def _r_form4(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sb, sd, cd = f.get("shares_before"), f.get("shares_delta"), f.get("code")
    if not _is_int(sb) or sb < 0 or not _is_int(sd) or not _clean(cd) or not cd.strip():
        return _bad(wf)
    after = sb + sd
    if after < 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "shares_after": after, "code": cd.strip().upper(), "acquired": sd >= 0}


def _r_po_req(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    it, tax_bp = f.get("items"), f.get("tax_bp")
    if not _clean(it) or not it.strip() or not _is_int(tax_bp) or tax_bp < 0:
        return _bad(wf)
    sub = 0
    parts = [p.strip() for p in it.split("|") if p.strip()]
    for p in parts:
        c = p.split(":")
        if len(c) != 2 or not DIGITS_RE.fullmatch(c[0]) or not DIGITS_RE.fullmatch(c[1]):
            return _bad(wf)
        sub += int(c[0]) * int(c[1])
    tax = (sub * tax_bp) // 10000
    return {"task_id": wf, "status": "valid", "line_count": len(parts), "subtotal_cents": sub, "tax_cents": tax, "total_cents": sub + tax}


def _r_rentroll(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us = f.get("units")
    if not _clean(us) or not us.strip():
        return _bad(wf)
    parts = [p.strip() for p in us.split("|") if p.strip()]
    sq = rt = 0
    for p in parts:
        c = p.split(":")
        if len(c) != 3 or not DIGITS_RE.fullmatch(c[1]) or not DIGITS_RE.fullmatch(c[2]):
            return _bad(wf)
        sq += int(c[1])
        rt += int(c[2])
    return {"task_id": wf, "status": "valid", "unit_count": len(parts), "total_sqft": sq, "total_rent_cents": rt}


def _r_stripe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gr, fe, rf = f.get("gross_cents"), f.get("fee_cents"), f.get("refund_cents")
    if any(not _is_int(x) or x < 0 for x in (gr, fe, rf)):
        return _bad(wf)
    net = gr - fe - rf
    return {"task_id": wf, "status": "valid", "net_deposit_cents": net, "fee_bp": (fe * 10000) // gr if gr > 0 else 0}


def _r_awb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    awb, gk, vk = f.get("awb"), f.get("gross_kg"), f.get("vol_kg")
    if not _clean(awb) or not _is_int(gk) or gk <= 0 or not _is_int(vk) or vk <= 0:
        return _bad(wf)
    m = AWB_RE.fullmatch(awb.strip())
    if not m:
        return _bad(wf)
    mod_ok = (int(m.group(2)) % 7) == int(m.group(3))
    return {"task_id": wf, "status": "valid", "prefix": m.group(1), "check_ok": mod_ok, "chargeable_kg": max(gk, vk)}


def _r_bl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = f.get("containers")
    if not _clean(cs) or not cs.strip():
        return _bad(wf)
    parts = [p.strip().upper() for p in cs.split("|") if p.strip()]
    teu = 0
    for p in parts:
        m = ISO_CTN_RE.fullmatch(p)
        if not m:
            return _bad(wf)
        teu += 1 if m.group(1) == "20" else 2
    return {"task_id": wf, "status": "valid", "container_count": len(parts), "total_teu": teu}


def _r_hl7_ack(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mid, code, ref = f.get("msh_id"), f.get("msa_code"), f.get("msa_ref")
    if not _clean(mid) or not _clean(code) or not _clean(ref) or not mid.strip() or not ref.strip():
        return _bad(wf)
    cd = code.strip().upper()
    if cd not in ("AA", "AE", "AR", "CA", "CE", "CR"):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "ack_code": cd, "accepted": cd in ("AA", "CA"), "ref_match": mid.strip() == ref.strip()}


def _r_gff_bed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ch, s1, e1, fm = f.get("chrom"), f.get("start1"), f.get("end1"), f.get("fmt")
    if not _clean(ch) or not ch.strip() or not _is_int(s1) or s1 <= 0 or not _is_int(e1) or e1 < s1 or not _clean(fm):
        return _bad(wf)
    ft = fm.strip().upper()
    if ft not in ("GFF3", "GTF", "BED"):
        return _bad(wf)
    start0 = s1 - 1 if ft in ("GFF3", "GTF") else s1
    return {"task_id": wf, "status": "valid", "chrom": ch.strip(), "start0": start0, "end_excl": e1, "length": e1 - start0}


def _r_pdb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    chs, res_bp = f.get("chains"), f.get("resolution_bp")
    if not _clean(chs) or not chs.strip() or not _is_int(res_bp) or res_bp <= 0:
        return _bad(wf)
    ps = sorted({x.strip().upper() for x in chs.split(",") if x.strip()})
    if not ps:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "chain_count": len(ps), "chains_csv": ",".join(ps), "high_res": res_bp <= 250}


def _r_nfpa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h, fr, ins, sp = f.get("health"), f.get("fire"), f.get("instability"), f.get("special")
    if any(not _is_int(x) or x < 0 or x > 4 for x in (h, fr, ins)) or not _clean(sp):
        return _bad(wf)
    mx = max(h, fr, ins)
    return {"task_id": wf, "status": "valid", "max_hazard": mx, "severe": mx >= 3, "water_reactive": sp.strip().upper() == "W"}


REQUIRED: dict[str, list[str]] = {
    "std-pii-differential-noise-budget": ["eps_budget_bp", "queries_bp"],
    "std-pii-date-shift-preserve-diff": ["dates", "shift_days"],
    "std-data-drift-psi-ks-calc": ["expected_pcts", "actual_pcts"],
    "std-saar-seasonal-index-calc": ["monthly_val", "seasonal_idx_bp"],
    "std-attribution-shapley-markov": ["touchpoints"],
    "std-set-overlap-venn-reconcile": ["set_a", "set_b"],
    "std-sla-uptime-downtime-budget": ["total_min", "downtime_min", "target_bp"],
    "std-swift-mt103-wire-extract": ["mt103"],
    "std-fix-protocol-exec-extract": ["fix_msg"],
    "std-k1-partnership-extract": ["begin_cap", "contrib", "income", "dist"],
    "std-sec-form4-insider-extract": ["shares_before", "shares_delta", "code"],
    "std-purchase-requisition-extract": ["items", "tax_bp"],
    "std-lease-abstract-rentroll-extract": ["units"],
    "std-stripe-payout-reconcile-extract": ["gross_cents", "fee_cents", "refund_cents"],
    "std-freight-air-waybill-extract": ["awb", "gross_kg", "vol_kg"],
    "std-maritime-bl-container-extract": ["containers"],
    "std-hl7v2-ack-nak-validate": ["msh_id", "msa_code", "msa_ref"],
    "std-gff3-bed-interval-extract": ["chrom", "start1", "end1", "fmt"],
    "std-pdb-mmcif-chain-extract": ["chains", "resolution_bp"],
    "std-nfpa704-diamond-placard-extract": ["health", "fire", "instability", "special"],
}

HANDLERS = {
    "std-pii-differential-noise-budget": _r_dp_budget,
    "std-pii-date-shift-preserve-diff": _r_date_shift,
    "std-data-drift-psi-ks-calc": _r_drift,
    "std-saar-seasonal-index-calc": _r_saar,
    "std-attribution-shapley-markov": _r_attr,
    "std-set-overlap-venn-reconcile": _r_venn,
    "std-sla-uptime-downtime-budget": _r_sla,
    "std-swift-mt103-wire-extract": _r_swift,
    "std-fix-protocol-exec-extract": _r_fix,
    "std-k1-partnership-extract": _r_k1,
    "std-sec-form4-insider-extract": _r_form4,
    "std-purchase-requisition-extract": _r_po_req,
    "std-lease-abstract-rentroll-extract": _r_rentroll,
    "std-stripe-payout-reconcile-extract": _r_stripe,
    "std-freight-air-waybill-extract": _r_awb,
    "std-maritime-bl-container-extract": _r_bl,
    "std-hl7v2-ack-nak-validate": _r_hl7_ack,
    "std-gff3-bed-interval-extract": _r_gff_bed,
    "std-pdb-mmcif-chain-extract": _r_pdb,
    "std-nfpa704-diamond-placard-extract": _r_nfpa,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    raw = open(args[1], "r", encoding="utf-8").read() if (len(args) >= 2 and args[0] == "--input") else sys.stdin.read()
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
    print(json.dumps(render_payload(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
