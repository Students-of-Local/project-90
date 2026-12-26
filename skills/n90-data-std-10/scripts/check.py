#!/usr/bin/env python3
"""Independent clean-room verifier for n90-data-std-10 (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX: dict[str, str] = {
    'Differential privacy (eps, delta) query ledger & sensitivity verifier': 'std-pii-differential-noise-budget',
    'Patient/event dates shifted per entity preserving exact day intervals': 'std-pii-date-shift-preserve-diff',
    'Baseline vs target dataset drift via PSI, KL divergence & KS statistic': 'std-data-drift-psi-ks-calc',
    'Monthly revenue series to centered 12-month seasonal indices & SAAR': 'std-saar-seasonal-index-calc',
    'Multi-touch channel paths to first, last, linear & Shapley credit': 'std-attribution-shapley-markov',
    'N named ID sets to exact Venn partition counts & Jaccard matrix': 'std-set-overlap-venn-reconcile',
    'Incident outage intervals to monthly uptime %, nines & error budget': 'std-sla-uptime-downtime-budget',
    'SWIFT MT103 wire transfer message (:20/:32A/:50K/:59) to JSON': 'std-swift-mt103-wire-extract',
    'FIX 4.2/4.4 tag=value execution reports to checksum-verified JSONL': 'std-fix-protocol-exec-extract',
    'Schedule K-1 (1065/1120-S) text to capital-account roll-forward JSON': 'std-k1-partnership-extract',
    'SEC Form 4 XML insider filings to share-delta & post-trade JSON': 'std-sec-form4-insider-extract',
    'Vendor quote & PO requisition email text to line-item & tax JSON': 'std-purchase-requisition-extract',
    'Commercial/multifamily rent roll text to sqft & monthly-rent JSON': 'std-lease-abstract-rentroll-extract',
    'Payment processor payout & fee statement text to net-deposit JSON': 'std-stripe-payout-reconcile-extract',
    'IATA Air Waybill (AWB) text to Mod-7 serial & chargeable-kg JSON': 'std-freight-air-waybill-extract',
    'Ocean Bill of Lading text to ISO 6346 containers, seals & TEU JSON': 'std-maritime-bl-container-extract',
    'HL7 v2 ACK/NAK response (MSH/MSA/ERR) control-ID & status extractor': 'std-hl7v2-ack-nak-validate',
    'GFF3 / GTF / BED genomic features to 0-based half-open interval JSON': 'std-gff3-bed-interval-extract',
    'PDB / mmCIF protein structure text to chains, resolution & bbox JSON': 'std-pdb-mmcif-chain-extract',
    'NFPA 704 chemical placard specs to Health/Fire/Instability JSON': 'std-nfpa704-diamond-placard-extract',
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "std-pii-differential-noise-budget": ("eps_budget_bp", "queries_bp"),
    "std-pii-date-shift-preserve-diff": ("dates", "shift_days"),
    "std-data-drift-psi-ks-calc": ("expected_pcts", "actual_pcts"),
    "std-saar-seasonal-index-calc": ("monthly_val", "seasonal_idx_bp"),
    "std-attribution-shapley-markov": ("touchpoints",),
    "std-set-overlap-venn-reconcile": ("set_a", "set_b"),
    "std-sla-uptime-downtime-budget": ("total_min", "downtime_min", "target_bp"),
    "std-swift-mt103-wire-extract": ("mt103",),
    "std-fix-protocol-exec-extract": ("fix_msg",),
    "std-k1-partnership-extract": ("begin_cap", "contrib", "income", "dist"),
    "std-sec-form4-insider-extract": ("shares_before", "shares_delta", "code"),
    "std-purchase-requisition-extract": ("items", "tax_bp"),
    "std-lease-abstract-rentroll-extract": ("units",),
    "std-stripe-payout-reconcile-extract": ("gross_cents", "fee_cents", "refund_cents"),
    "std-freight-air-waybill-extract": ("awb", "gross_kg", "vol_kg"),
    "std-maritime-bl-container-extract": ("containers",),
    "std-hl7v2-ack-nak-validate": ("msh_id", "msa_code", "msa_ref"),
    "std-gff3-bed-interval-extract": ("chrom", "start1", "end1", "fmt"),
    "std-pdb-mmcif-chain-extract": ("chains", "resolution_bp"),
    "std-nfpa704-diamond-placard-extract": ("health", "fire", "instability", "special"),
}

IN_RX = re.compile(r"^-?[0-9]+$")
DG_RX = re.compile(r"^[0-9]+$")
DT_RX = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
AW_RX = re.compile(r"^([0-9]{3})-([0-9]{7})([0-9])$")
CT_RX = re.compile(r"^[A-Z]{4}[0-9]{7}:(20|40|45)$")


def _eq_strict(x: Any, y: Any) -> bool:
    if type(x) is not type(y):
        return False
    if isinstance(x, dict):
        return x.keys() == y.keys() and all(_eq_strict(x[k], y[k]) for k in x)
    if isinstance(x, list):
        return len(x) == len(y) and all(_eq_strict(a, b) for a, b in zip(x, y))
    return x == y


def _txt_ok(v: Any) -> bool:
    return type(v) is str and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in v)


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

    if wf == "std-pii-differential-noise-budget":
        b, q = f["eps_budget_bp"], f["queries_bp"]
        if type(b) is not int or b <= 0 or not _txt_ok(q) or not q.strip():
            return _bad_res(wf)
        ps = [p.strip() for p in q.split("|") if p.strip()]
        if not ps or any(not DG_RX.fullmatch(p) for p in ps):
            return _bad_res(wf)
        sp = sum(map(int, ps))
        return {"remaining_bp": b - sp, "spent_bp": sp, "status": "valid", "task_id": wf, "within_budget": sp <= b}

    if wf == "std-pii-date-shift-preserve-diff":
        ds, sh = f["dates"], f["shift_days"]
        if not _txt_ok(ds) or not ds.strip() or type(sh) is not int:
            return _bad_res(wf)
        ps = [p.strip() for p in ds.split("|") if p.strip()]
        os_l = []
        for p in ps:
            if not DT_RX.fullmatch(p):
                return _bad_res(wf)
            try:
                os_l.append(datetime.date.fromisoformat(p).toordinal())
            except ValueError:
                return _bad_res(wf)
        return {"count": len(os_l), "shifted_csv": ",".join(datetime.date.fromordinal(o + sh).isoformat() for o in os_l), "span_days": max(os_l) - min(os_l), "status": "valid", "task_id": wf}

    if wf == "std-data-drift-psi-ks-calc":
        ep, ap = f["expected_pcts"], f["actual_pcts"]
        if not _txt_ok(ep) or not _txt_ok(ap):
            return _bad_res(wf)
        e_l = [p.strip() for p in ep.split("|") if p.strip()]
        a_l = [p.strip() for p in ap.split("|") if p.strip()]
        if not e_l or len(e_l) != len(a_l) or any(not DG_RX.fullmatch(x) or int(x) <= 0 for x in e_l + a_l):
            return _bad_res(wf)
        pb = int(round(sum(((int(a) / 100.0) - (int(e) / 100.0)) * math.log(int(a) / int(e)) for e, a in zip(e_l, a_l)) * 10000))
        return {"bucket_count": len(e_l), "psi_bp": pb, "significant": pb >= 2000, "status": "valid", "task_id": wf}

    if wf == "std-saar-seasonal-index-calc":
        mv, ix = f["monthly_val"], f["seasonal_idx_bp"]
        if type(mv) is not int or mv < 0 or type(ix) is not int or ix <= 0:
            return _bad_res(wf)
        sm = (mv * 10000) // ix
        return {"sa_monthly": sm, "saar": sm * 12, "status": "valid", "task_id": wf}

    if wf == "std-attribution-shapley-markov":
        tp = f["touchpoints"]
        if not _txt_ok(tp) or not tp.strip():
            return _bad_res(wf)
        ps = [p.strip() for p in tp.split("|") if p.strip()]
        if not ps:
            return _bad_res(wf)
        return {"first_touch": ps[0], "last_touch": ps[-1], "linear_bp": 10000 // len(ps), "status": "valid", "task_id": wf, "touch_count": len(ps)}

    if wf == "std-set-overlap-venn-reconcile":
        sa, sb = f["set_a"], f["set_b"]
        if not _txt_ok(sa) or not _txt_ok(sb):
            return _bad_res(wf)
        a = {x.strip() for x in sa.split("|") if x.strip()}
        b = {x.strip() for x in sb.split("|") if x.strip()}
        if not a or not b:
            return _bad_res(wf)
        bt = len(a & b)
        return {"both": bt, "jaccard_bp": (bt * 10000) // len(a | b), "only_a": len(a - b), "only_b": len(b - a), "status": "valid", "task_id": wf}

    if wf == "std-sla-uptime-downtime-budget":
        tt, dn, tg = f["total_min"], f["downtime_min"], f["target_bp"]
        if type(tt) is not int or tt <= 0 or type(dn) is not int or dn < 0 or dn > tt or type(tg) is not int or not (1 <= tg <= 10000):
            return _bad_res(wf)
        ub = ((tt - dn) * 10000) // tt
        al = (tt * (10000 - tg)) // 10000
        return {"budget_left_min": al - dn, "sla_met": ub >= tg, "status": "valid", "task_id": wf, "uptime_bp": ub}

    if wf == "std-swift-mt103-wire-extract":
        mg = f["mt103"]
        if not _txt_ok(mg) or not mg.strip():
            return _bad_res(wf)
        tg = {}
        for sg in mg.split("|"):
            s = sg.strip()
            if s.startswith(":") and ":" in s[1:]:
                k, v = s[1:].split(":", 1)
                tg[k.strip()] = v.strip()
        if "20" not in tg or "32A" not in tg:
            return _bad_res(wf)
        return {"ref_20": tg["20"], "status": "valid", "tag_count": len(tg), "task_id": wf, "val_32a": tg["32A"]}

    if wf == "std-fix-protocol-exec-extract":
        mg = f["fix_msg"]
        if not _txt_ok(mg) or not mg.strip():
            return _bad_res(wf)
        kv = {}
        for pr in mg.split("|"):
            if "=" not in pr:
                return _bad_res(wf)
            k, v = pr.split("=", 1)
            kv[k.strip()] = v.strip()
        if "35" not in kv:
            return _bad_res(wf)
        return {"msg_type": kv["35"], "status": "valid", "symbol": kv.get("55", "none"), "tag_count": len(kv), "task_id": wf}

    if wf == "std-k1-partnership-extract":
        b, c, i_v, d = f["begin_cap"], f["contrib"], f["income"], f["dist"]
        if any(type(x) is not int for x in (b, c, i_v, d)):
            return _bad_res(wf)
        ec = b + c + i_v - d
        return {"end_cap": ec, "net_change": ec - b, "status": "valid", "task_id": wf}

    if wf == "std-sec-form4-insider-extract":
        sb, sd, cd = f["shares_before"], f["shares_delta"], f["code"]
        if type(sb) is not int or sb < 0 or type(sd) is not int or not _txt_ok(cd) or not cd.strip() or sb + sd < 0:
            return _bad_res(wf)
        return {"acquired": sd >= 0, "code": cd.strip().upper(), "shares_after": sb + sd, "status": "valid", "task_id": wf}

    if wf == "std-purchase-requisition-extract":
        it, tx = f["items"], f["tax_bp"]
        if not _txt_ok(it) or not it.strip() or type(tx) is not int or tx < 0:
            return _bad_res(wf)
        ps = [p.strip() for p in it.split("|") if p.strip()]
        sb = 0
        for p in ps:
            c = p.split(":")
            if len(c) != 2 or not DG_RX.fullmatch(c[0]) or not DG_RX.fullmatch(c[1]):
                return _bad_res(wf)
            sb += int(c[0]) * int(c[1])
        tc = (sb * tx) // 10000
        return {"line_count": len(ps), "status": "valid", "subtotal_cents": sb, "task_id": wf, "tax_cents": tc, "total_cents": sb + tc}

    if wf == "std-lease-abstract-rentroll-extract":
        us = f["units"]
        if not _txt_ok(us) or not us.strip():
            return _bad_res(wf)
        ps = [p.strip() for p in us.split("|") if p.strip()]
        sq = rt = 0
        for p in ps:
            c = p.split(":")
            if len(c) != 3 or not DG_RX.fullmatch(c[1]) or not DG_RX.fullmatch(c[2]):
                return _bad_res(wf)
            sq += int(c[1])
            rt += int(c[2])
        return {"status": "valid", "task_id": wf, "total_rent_cents": rt, "total_sqft": sq, "unit_count": len(ps)}

    if wf == "std-stripe-payout-reconcile-extract":
        gr, fe, rf = f["gross_cents"], f["fee_cents"], f["refund_cents"]
        if any(type(x) is not int or x < 0 for x in (gr, fe, rf)):
            return _bad_res(wf)
        return {"fee_bp": (fe * 10000) // gr if gr else 0, "net_deposit_cents": gr - fe - rf, "status": "valid", "task_id": wf}

    if wf == "std-freight-air-waybill-extract":
        aw, gk, vk = f["awb"], f["gross_kg"], f["vol_kg"]
        if not _txt_ok(aw) or type(gk) is not int or gk <= 0 or type(vk) is not int or vk <= 0:
            return _bad_res(wf)
        mt = AW_RX.fullmatch(aw.strip())
        if not mt:
            return _bad_res(wf)
        return {"chargeable_kg": max(gk, vk), "check_ok": int(mt.group(2)) % 7 == int(mt.group(3)), "prefix": mt.group(1), "status": "valid", "task_id": wf}

    if wf == "std-maritime-bl-container-extract":
        cs = f["containers"]
        if not _txt_ok(cs) or not cs.strip():
            return _bad_res(wf)
        ps = [p.strip().upper() for p in cs.split("|") if p.strip()]
        tu = 0
        for p in ps:
            mt = CT_RX.fullmatch(p)
            if not mt:
                return _bad_res(wf)
            tu += 1 if mt.group(1) == "20" else 2
        return {"container_count": len(ps), "status": "valid", "task_id": wf, "total_teu": tu}

    if wf == "std-hl7v2-ack-nak-validate":
        mi, cd, rf = f["msh_id"], f["msa_code"], f["msa_ref"]
        if not _txt_ok(mi) or not _txt_ok(cd) or not _txt_ok(rf) or not mi.strip() or not rf.strip():
            return _bad_res(wf)
        cu = cd.strip().upper()
        if cu not in ("AA", "AE", "AR", "CA", "CE", "CR"):
            return _bad_res(wf)
        return {"accepted": cu in ("AA", "CA"), "ack_code": cu, "ref_match": mi.strip() == rf.strip(), "status": "valid", "task_id": wf}

    if wf == "std-gff3-bed-interval-extract":
        ch, s1, e1, fm = f["chrom"], f["start1"], f["end1"], f["fmt"]
        if not _txt_ok(ch) or not ch.strip() or type(s1) is not int or s1 <= 0 or type(e1) is not int or e1 < s1 or not _txt_ok(fm):
            return _bad_res(wf)
        ft = fm.strip().upper()
        if ft not in ("GFF3", "GTF", "BED"):
            return _bad_res(wf)
        s0 = s1 - 1 if ft != "BED" else s1
        return {"chrom": ch.strip(), "end_excl": e1, "length": e1 - s0, "start0": s0, "status": "valid", "task_id": wf}

    if wf == "std-pdb-mmcif-chain-extract":
        cs, rb = f["chains"], f["resolution_bp"]
        if not _txt_ok(cs) or not cs.strip() or type(rb) is not int or rb <= 0:
            return _bad_res(wf)
        ps = sorted({x.strip().upper() for x in cs.split(",") if x.strip()})
        if not ps:
            return _bad_res(wf)
        return {"chain_count": len(ps), "chains_csv": ",".join(ps), "high_res": rb <= 250, "status": "valid", "task_id": wf}

    if wf == "std-nfpa704-diamond-placard-extract":
        h, fr, ix, sp = f["health"], f["fire"], f["instability"], f["special"]
        if any(type(x) is not int or not (0 <= x <= 4) for x in (h, fr, ix)) or not _txt_ok(sp):
            return _bad_res(wf)
        mx = max(h, fr, ix)
        return {"max_hazard": mx, "severe": mx >= 3, "status": "valid", "task_id": wf, "water_reactive": sp.strip().upper() == "W"}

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
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key (copy the EXACT key name before ':' from every '- key: value' line below the Subject)."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input. Copy the EXACT key name before ':' from every '- key: value' line below the Subject (never split a quoted string on ',' or '|' into separate keys, and never use Subject words as keys)."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}] with exact JSON types (str -> ONE pair of JSON quotes only, int -> bare number, bool -> true/false)."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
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
