#!/usr/bin/env python3
"""Independent clean-room verifier for n93-legal-comp-01 (zero AST dups with render.py)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_TO_WF: dict[str, str] = {
    "SLA maintenance & credit text to exclusion flags & claim-window JSON": "leg-sla-exclusion-parse",
    "Joint Development Agreement text to foreground vs background IP JSON": "leg-jda-ip-ownership-split",
    "Force Majeure clause text to covered events, payment & walkaway JSON": "leg-force-majeure-trigger",
    "AI/Data clause text to input/output ownership & training restriction JSON": "leg-ai-training-optout-clause",
    "Counterparty indemnity clause vs standard template to missing-prong JSON": "leg-indemnity-reciprocity-diff",
    "Baseline v1 text vs clean v2 contract text to untracked section diff JSON": "leg-silent-contract-diff",
    "Contract insurance section + ACORD COI fields to coverage gap matrix JSON": "leg-insurance-clause-vs-coi",
    "Outsourcing agreement benchmarking text to trigger, panel & fee-reset JSON": "leg-bpo-benchmarking-extract",
    "Software procurement accessibility text to WCAG level & VPAT SLA JSON": "leg-accessibility-vpat-clause",
    "Contract body parenthetical definitions to usage-vs-definition parity JSON": "leg-inline-definition-reconcile",
    "Execution page text + entity table to signature-block completeness JSON": "leg-signature-block-audit",
    "Base MSA + Amendments 1..N text to current consolidated effective terms": "leg-amendment-chain-rollup",
    "Global MSA + local affiliate joinders to entity hierarchy & cap-pool JSON": "leg-affiliate-joinder-lineage",
    "Franchise agreement & FDD Items 5-7 text to fees, royalty & radius JSON": "leg-franchise-fdd-fee-extract",
    "Construction subcontract text to progress billing, retainage % & lien JSON": "leg-aia-subcontract-retainage",
    "Cyber policy schedule + MSA minimums to sublimit & retro-date audit JSON": "leg-cyber-insurance-endorsement",
    "Contractual vuln SLA table + open CVE aging CSV to breach-flag report": "leg-vuln-remediation-sla-match",
    "Federal grant subaward text + budget CSV to 2 CFR 200 de minimis tie-out": "leg-2cfr200-grant-cost-check",
    "Certified payroll CSV + DOL wage determination to Davis-Bacon compliance": "leg-davis-bacon-wage-audit",
    "Contract BOM component CSV to Buy American Act domestic-content % JSON": "leg-buy-america-bom-pct"
}

WF_REQ: dict[str, tuple[str, ...]] = {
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

_HEAD_RX = re.compile(r"^(?:Subject:|Ticket:|Work Request:|Example Intake:|Memo\s*-)\s*(.+)$")
_INT_RX = re.compile(r"^-?[0-9]+$")
_DT_RX = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")


def _strict_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)


def _split_records(val: Any, width: int) -> list[tuple[str, ...]] | None:
    if type(val) is not str or not val.strip() or _has_ctrl(val):
        return None
    acc: list[tuple[str, ...]] = []
    for seg in val.split("|"):
        item = seg.strip()
        if not item:
            return None
        toks = [z.strip() for z in item.split(":")]
        if len(toks) != width or any(not z for z in toks):
            return None
        acc.append(tuple(toks))
    return acc if acc else None


def _split_csv(val: Any) -> list[str] | None:
    if type(val) is not str or not val.strip() or _has_ctrl(val):
        return None
    items = [z.strip() for z in val.split(",")]
    if not items or any(not z for z in items):
        return None
    return items


def _to_ordinal(val: Any) -> int | None:
    if type(val) is not str or _has_ctrl(val):
        return None
    m = _DT_RX.fullmatch(val.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _parse_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        hm = _HEAD_RX.match(line)
        if hm:
            if not header_seen:
                wf = TITLE_TO_WF.get(hm.group(1).strip())
                header_seen = True
            continue
        if not header_seen:
            continue
        if line.startswith("- ") and ":" in line[2:]:
            k, rv = line[2:].split(":", 1)
            k = k.strip()
            v = rv.strip()
            if not k:
                continue
            if v == "":
                bullets[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                bullets[k] = v[1:-1]
            elif v in ("true", "false"):
                bullets[k] = (v == "true")
            elif v == "null":
                bullets[k] = None
            elif _INT_RX.fullmatch(v):
                bullets[k] = int(v)
            else:
                bullets[k] = v
    return wf, bullets


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


_AA_SET = frozenset(("AA", "AAA"))


def _verify_compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in WF_REQ:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    need = WF_REQ[wf]
    if any(k not in need for k in f):
        return _inv(wf)
    miss = sorted(k for k in need if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "leg-sla-exclusion-parse":
        fs, cd = _split_csv(f["flags_csv"]), f["claim_days"]
        if not fs or type(cd) is not int or cd <= 0:
            return _inv(wf)
        return {"excl_cnt": len(fs), "status": "valid", "task_id": wf, "window_val": cd}
    if wf == "leg-jda-ip-ownership-split":
        fg, bg = f["fg_owner"], f["bg_owner"]
        if type(fg) is not str or not fg.strip() or _has_ctrl(fg) or type(bg) is not str or not bg.strip() or _has_ctrl(bg):
            return _inv(wf)
        return {"bg_party": bg, "fg_party": fg, "status": "valid", "task_id": wf}
    if wf == "leg-force-majeure-trigger":
        es, wd = _split_csv(f["events_csv"]), f["walk_days"]
        if not es or type(wd) is not int or wd <= 0:
            return _inv(wf)
        return {"event_cnt": len(es), "status": "valid", "task_id": wf, "walk_ok": wd <= 90}
    if wf == "leg-ai-training-optout-clause":
        ta, oo = f["train_allowed"], f["optout_ok"]
        if type(ta) is not bool or type(oo) is not bool:
            return _inv(wf)
        return {"ai_safe": (not ta) or oo, "status": "valid", "task_id": wf, "train_flag": ta}
    if wf == "leg-indemnity-reciprocity-diff":
        rp, gp = _split_csv(f["req_prongs"]), _split_csv(f["got_prongs"])
        if not rp or not gp:
            return _inv(wf)
        ms = len(set(rp) - set(gp))
        return {"miss_prongs": ms, "recip_ok": ms == 0, "status": "valid", "task_id": wf}
    if wf == "leg-silent-contract-diff":
        v1, v2 = _split_csv(f["v1_secs"]), _split_csv(f["v2_secs"])
        if not v1 or not v2:
            return _inv(wf)
        s1, s2 = set(v1), set(v2)
        return {"added_secs": len(s2 - s1), "removed_secs": len(s1 - s2), "status": "valid", "task_id": wf}
    if wf == "leg-insurance-clause-vs-coi":
        rq, co = f["req_usd"], f["coi_usd"]
        if type(rq) is not int or type(co) is not int or rq <= 0 or co < 0:
            return _inv(wf)
        gp = 0 if co >= rq else rq - co
        return {"cov_ok": gp == 0, "gap_usd": gp, "status": "valid", "task_id": wf}
    if wf == "leg-bpo-benchmarking-extract":
        tm, fr = f["trig_mo"], f["fee_reset_pct"]
        if type(tm) is not int or type(fr) is not int or tm <= 0 or fr < 0 or fr > 100:
            return _inv(wf)
        return {"reset_pct": fr, "status": "valid", "task_id": wf, "trigger_mo": tm}
    if wf == "leg-accessibility-vpat-clause":
        wl, vd = f["wcag_lvl"], f["vpat_days"]
        if type(wl) is not str or wl not in ("A", "AA", "AAA") or type(vd) is not int or vd <= 0:
            return _inv(wf)
        return {"sla_d": vd, "status": "valid", "task_id": wf, "wcag_ok": wl in _AA_SET}
    if wf == "leg-inline-definition-reconcile":
        dt, ut = _split_csv(f["def_terms"]), _split_csv(f["used_terms"])
        if not dt or not ut:
            return _inv(wf)
        un = len(set(ut) - set(dt))
        return {"parity_ok": un == 0, "status": "valid", "task_id": wf, "undef_cnt": un}
    if wf == "leg-signature-block-audit":
        rq, sg = _split_csv(f["req_roles"]), _split_csv(f["signed_roles"])
        if not rq or not sg:
            return _inv(wf)
        ms = len(set(rq) - set(sg))
        return {"exec_ok": ms == 0, "miss_sigs": ms, "status": "valid", "task_id": wf}
    if wf == "leg-amendment-chain-rollup":
        bt, ex = f["base_term_mo"], f["ext_mo"]
        if type(bt) is not int or type(ex) is not int or bt <= 0 or ex < 0:
            return _inv(wf)
        return {"eff_months": bt + ex, "extended": ex > 0, "status": "valid", "task_id": wf}
    if wf == "leg-affiliate-joinder-lineage":
        af, cp = _split_csv(f["affs_csv"]), f["cap_usd"]
        if not af or type(cp) is not int or cp <= 0:
            return _inv(wf)
        return {"aff_cnt": len(set(af)), "pool_cap": cp, "status": "valid", "task_id": wf}
    if wf == "leg-franchise-fdd-fee-extract":
        if_, rb = f["init_fee_usd"], f["royalty_bps"]
        if type(if_) is not int or type(rb) is not int or if_ < 0 or rb < 0 or rb > 10000:
            return _inv(wf)
        return {"fee_seen": if_, "royalty_seen": rb, "status": "valid", "task_id": wf}
    if wf == "leg-aia-subcontract-retainage":
        bc, rp = f["billed_cents"], f["ret_pct"]
        if type(bc) is not int or type(rp) is not int or bc < 0 or rp < 0 or rp > 50:
            return _inv(wf)
        rt = (bc * rp) // 100
        return {"net_cents": bc - rt, "ret_cents": rt, "status": "valid", "task_id": wf}
    if wf == "leg-cyber-insurance-endorsement":
        sl, mn = f["sublimit_usd"], f["min_usd"]
        if type(sl) is not int or type(mn) is not int or sl < 0 or mn <= 0:
            return _inv(wf)
        sh = 0 if sl >= mn else mn - sl
        return {"endorse_ok": sh == 0, "short_usd": sh, "status": "valid", "task_id": wf}
    if wf == "leg-vuln-remediation-sla-match":
        ag, sl = f["age_days"], f["sla_days"]
        if type(ag) is not int or type(sl) is not int or ag < 0 or sl <= 0:
            return _inv(wf)
        ov = 0 if ag <= sl else ag - sl
        return {"breached": ov > 0, "over_days": ov, "status": "valid", "task_id": wf}
    if wf == "leg-2cfr200-grant-cost-check":
        dr, rp = f["direct_usd"], f["rate_pct"]
        if type(dr) is not int or type(rp) is not int or dr < 0 or rp < 0 or rp > 100:
            return _inv(wf)
        return {"deminimis_ok": rp <= 15, "indirect_usd": (dr * rp) // 100, "status": "valid", "task_id": wf}
    if wf == "leg-davis-bacon-wage-audit":
        pd, dl = f["paid_cents"], f["dol_cents"]
        if type(pd) is not int or type(dl) is not int or pd < 0 or dl <= 0:
            return _inv(wf)
        sh = 0 if pd >= dl else dl - pd
        return {"shortfall_c": sh, "status": "valid", "task_id": wf, "wage_ok": sh == 0}
    if wf == "leg-buy-america-bom-pct":
        dm, tt = f["dom_cents"], f["tot_cents"]
        if type(dm) is not int or type(tt) is not int or tt <= 0 or dm < 0 or dm > tt:
            return _inv(wf)
        pct = (dm * 100) // tt
        return {"baa_pass": pct >= 65, "dom_pct": pct, "status": "valid", "task_id": wf}

    return _inv(wf, "bad_shape")


def _extract_input(case: Any) -> str:
    if isinstance(case, dict):
        return str(case.get("input", ""))
    return str(case or "")


def _format_pkeys(bullets: dict[str, Any]) -> str:
    return ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets))


def check_runtime(case: Any, output_text: str) -> list[str]:
    try:
        obj = json.loads(output_text)
    except Exception:
        return ["FIX: Output is not valid JSON. Emit one minified JSON object starting with { and ending with }."]
    if not isinstance(obj, dict) or not obj:
        return ["FIX: Output must be a non-empty JSON object matching SKILL.md."]
    memo = _extract_input(case)
    wf_exp, bullets = _parse_memo(memo)
    if wf_exp is None:
        return ["FIX: Memo header did not match any known workflow title."]

    if "workflow" in obj or "fields" in obj:
        if set(obj.keys()) != {"workflow", "fields"}:
            return ["FIX: Emit ONLY the two keys workflow and fields."]
        wf = obj.get("workflow")
        f = obj.get("fields")
        if wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if not isinstance(f, dict):
            return ["FIX: fields must be a JSON object."]
        extras = sorted(k for k in f if k not in bullets)
        if extras:
            return [
                f"FIX: EXTRA HALLUCINATED KEY! Remove {extras}. "
                f"Emit ONLY bullet key(s): [{_format_pkeys(bullets)}] verbatim."
            ]
        missing = sorted(k for k in bullets if k not in f)
        if missing:
            return [
                f"FIX: Missing bullet key(s): {missing}. "
                f"Emit ALL bullet key(s): [{_format_pkeys(bullets)}] verbatim "
                "(str -> ONE pair of JSON quotes even if digits-only, int -> bare number, bool -> true/false)."
            ]
        for k in sorted(bullets):
            if not _strict_equal(f[k], bullets[k]):
                if type(bullets[k]) is str:
                    return [
                        f"FIX: Wrong string value for key '{k}'. Copy the EXACT characters inside quotes verbatim "
                        "(do NOT split on :, |, or ,, keep punctuation unchanged, ONE pair of JSON quotes only)."
                    ]
                return [
                    f"FIX: Wrong value or JSON type for key '{k}'. "
                    f"Expected {type(bullets[k]).__name__} matching bullet literally (bare JSON number or true/false, NO quotes)."
                ]
        return []

    if "status" in obj and "task_id" in obj:
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        expected = _verify_compute(wf_exp, bullets)
        if not _strict_equal(obj, expected):
            return [
                f"FIX: Do NOT compute, rename, or add extra keys. "
                f"Emit extraction JSON with ONLY bullet key(s): [{_format_pkeys(bullets)}] verbatim."
            ]
        return []

    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case, output_text)
    if rt_errs:
        return rt_errs
    if not isinstance(case, dict):
        return ["FIX: case must be a dict."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: case.expected missing."]
    obj = json.loads(output_text)
    if "workflow" in obj and "fields" in obj:
        computed = _verify_compute(obj["workflow"], obj["fields"])
    else:
        computed = obj
    if not _strict_equal(computed, expected):
        return [f"FIX: Computed result mismatch: got {computed!r}, expected {expected!r}."]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", default="")
    ap.add_argument("--output", default="")
    args = ap.parse_args(argv)
    phase = args.mode or args.phase or "grade"
    out = Path(args.output).read_text(encoding="utf-8") if args.output else sys.stdin.read()
    case_obj: Any = json.loads(Path(args.case).read_text(encoding="utf-8")) if args.case else {}
    errs = check_runtime(case_obj, out) if phase == "runtime" else check_grade(case_obj, out)
    if errs:
        for e in errs:
            print(e, file=sys.stderr)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
