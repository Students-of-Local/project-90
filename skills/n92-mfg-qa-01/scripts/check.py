#!/usr/bin/env python3
"""Independent clean-room verifier for n92-mfg-qa-01 (zero AST dups with render.py)."""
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
    "Freight broker AR customer bills vs AP carrier pay to net margin & quick-pay tie": "mfg-brokerage-load-margin-tie",
    "Damaged cargo claim CSV to Carmack, Warsaw/Montreal 22-SDR & COGSA $500 cap": "mfg-carmack-sdr-claim-cap-calc",
    "Driver Qualification File CSV to DOT med-card, MVR & Clearinghouse expiry log": "mfg-cdl-dqf-medical-expiry",
    "Heavy truck VIN & taxable gross weight CSV to IRS Form 2290 prorated tax": "mfg-irs-2290-hvut-weight-tax",
    "Carrier onboarding MC/DOT + COI + CSA BASIC CSV to dispatch-approved gate": "mfg-carrier-coi-csa-vetting",
    "3PL WMS receipt/ship/label logs vs VAS invoice to tick-count variance JSON": "mfg-3pl-vas-handling-tieout",
    "Outbound serial/IMEI/UDI scan CSV vs shipment manifest to dup/checkdigit QA": "mfg-serial-imei-udi-scan-qa",
    "SKU bin allocations + VLM/ASRS tray weight/height limits to safe slotting map": "mfg-asrs-vlm-tray-balance",
    "Blanket PO releases & receipts CSV to volume-rebate tier & open balance tie": "mfg-blanket-po-rebate-tieout",
    "Indented multi-level BOM CSV to flattened leaf-part extended quantity list": "mfg-multilevel-bom-flatten-qty",
    "Raw heat/lot receipts + assembly scan logs to forward/backward recall graph": "mfg-lot-genealogy-trace-graph",
    "Configurable product feature matrix + option rules to invalid BOM trap": "mfg-variant-bom-option-rules",
    "Timeclock actuals vs standard routing hours to rate & efficiency variance": "mfg-labor-rate-efficiency-var",
    "Open work orders + stock + inbound PO dates to kitting shortage pegging CSV": "mfg-wo-kit-shortage-pegging",
    "Press/CNC cycle logs + tool regrind limits to preventive tool-change plan": "mfg-tool-life-shot-counter",
    "Medical-device assembly batch records to FDA 21 CFR 820 DHR completeness QA": "mfg-medical-dhr-udi-completeness",
    "Defense CAD/BOM metadata dump to ITAR/CUI technical-data marking audit": "mfg-itar-tdp-marking-audit",
    "KiCad/EDIF netlist dump to single-pin net, power-flag & pin-conflict lint": "mfg-kicad-netlist-erc-lint",
    "SMT pad aperture WxL & stencil thickness to IPC-7525 area-ratio audit": "mfg-stencil-area-ratio-dfm",
    "Reel dry-pack unseal logs + MSL 2..5a levels to exposure & bake-out clock": "mfg-msl-floorlife-bake-clock"
}

WF_REQ: dict[str, tuple[str, ...]] = {
    'mfg-brokerage-load-margin-tie': ('ar_cents', 'ap_cents'),
    'mfg-carmack-sdr-claim-cap-calc': ('claim_usd', 'pkgs'),
    'mfg-cdl-dqf-medical-expiry': ('exp_ord', 'asof_ord'),
    'mfg-irs-2290-hvut-weight-tax': ('gross_lbs',),
    'mfg-carrier-coi-csa-vetting': ('coi_active', 'csa_score'),
    'mfg-3pl-vas-handling-tieout': ('wms_ticks', 'inv_ticks'),
    'mfg-serial-imei-udi-scan-qa': ('serials_csv',),
    'mfg-asrs-vlm-tray-balance': ('load_kg', 'max_kg'),
    'mfg-blanket-po-rebate-tieout': ('po_qty', 'recv_qty'),
    'mfg-multilevel-bom-flatten-qty': ('bom_pairs',),
    'mfg-lot-genealogy-trace-graph': ('links_csv', 'root_lot'),
    'mfg-variant-bom-option-rules': ('selected_csv', 'conflict_csv'),
    'mfg-labor-rate-efficiency-var': ('actual_hrs', 'std_hrs'),
    'mfg-wo-kit-shortage-pegging': ('need_qty', 'on_hand'),
    'mfg-tool-life-shot-counter': ('cycles', 'limit_cycles'),
    'mfg-medical-dhr-udi-completeness': ('req_docs', 'got_docs'),
    'mfg-itar-tdp-marking-audit': ('marking', 'export_ctrl'),
    'mfg-kicad-netlist-erc-lint': ('nets_csv',),
    'mfg-stencil-area-ratio-dfm': ('ap_w', 'ap_l', 'thick'),
    'mfg-msl-floorlife-bake-clock': ('msl_lvl', 'exp_hrs'),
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


_MSL_CAP = {2: 8760, 3: 168, 4: 72, 5: 48}
_CTRL_TAGS = frozenset(("ITAR", "CUI", "EAR99", "NOFORN"))


def _verify_compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in WF_REQ:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    need = WF_REQ[wf]
    if any(k not in need for k in f):
        return _inv(wf)
    miss = sorted(k for k in need if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "mfg-brokerage-load-margin-tie":
        ar, ap = f["ar_cents"], f["ap_cents"]
        if type(ar) is not int or type(ap) is not int or ar < 0 or ap < 0:
            return _inv(wf)
        mg = ar - ap
        return {"margin_cents": mg, "profitable": mg > 0, "status": "valid", "task_id": wf}
    if wf == "mfg-carmack-sdr-claim-cap-calc":
        cl, pk = f["claim_usd"], f["pkgs"]
        if type(cl) is not int or type(pk) is not int or cl < 0 or pk <= 0:
            return _inv(wf)
        cp = pk * 500
        return {"capped_usd": cl if cl < cp else cp, "cogsa_cap": cp, "status": "valid", "task_id": wf}
    if wf == "mfg-cdl-dqf-medical-expiry":
        ex, ao = f["exp_ord"], f["asof_ord"]
        if type(ex) is not int or type(ao) is not int:
            return _inv(wf)
        dr = ex - ao
        return {"days_rem": dr, "med_valid": dr >= 0, "status": "valid", "task_id": wf}
    if wf == "mfg-irs-2290-hvut-weight-tax":
        gw = f["gross_lbs"]
        if type(gw) is not int or gw <= 0:
            return _inv(wf)
        if gw < 55000:
            return {"annual_usd": 0, "status": "valid", "task_id": wf, "taxable_2290": False}
        tx = 100 + ((gw - 55000) // 1000) * 22
        return {"annual_usd": 550 if tx > 550 else tx, "status": "valid", "task_id": wf, "taxable_2290": True}
    if wf == "mfg-carrier-coi-csa-vetting":
        co, cs = f["coi_active"], f["csa_score"]
        if type(co) is not bool or type(cs) is not int or cs < 0 or cs > 100:
            return _inv(wf)
        ok = cs < 65
        return {"approved": co and ok, "csa_ok": ok, "status": "valid", "task_id": wf}
    if wf == "mfg-3pl-vas-handling-tieout":
        wm, iv = f["wms_ticks"], f["inv_ticks"]
        if type(wm) is not int or type(iv) is not int or wm < 0 or iv < 0:
            return _inv(wf)
        v = iv - wm
        return {"status": "valid", "task_id": wf, "tick_var": v, "tie_ok": v == 0}
    if wf == "mfg-serial-imei-udi-scan-qa":
        ss = _split_csv(f["serials_csv"])
        if not ss:
            return _inv(wf)
        dp = len(ss) - len(set(ss))
        return {"dup_cnt": dp, "scan_clean": dp == 0, "status": "valid", "task_id": wf}
    if wf == "mfg-asrs-vlm-tray-balance":
        ld, mx = f["load_kg"], f["max_kg"]
        if type(ld) is not int or type(mx) is not int or ld < 0 or mx <= 0:
            return _inv(wf)
        hr = mx - ld
        return {"headroom_kg": hr, "status": "valid", "task_id": wf, "tray_safe": hr >= 0}
    if wf == "mfg-blanket-po-rebate-tieout":
        pq, rq = f["po_qty"], f["recv_qty"]
        if type(pq) is not int or type(rq) is not int or pq <= 0 or rq < 0:
            return _inv(wf)
        op = 0 if rq >= pq else pq - rq
        return {"closed_po": op == 0, "open_qty": op, "status": "valid", "task_id": wf}
    if wf == "mfg-multilevel-bom-flatten-qty":
        ps = _split_records(f["bom_pairs"], 2)
        if not ps:
            return _inv(wf)
        t = 0
        for _, q in ps:
            if not re.fullmatch(r"[0-9]+", q):
                return _inv(wf)
            t += int(q)
        return {"leaf_qty": t, "part_cnt": len(ps), "status": "valid", "task_id": wf}
    if wf == "mfg-lot-genealogy-trace-graph":
        ls, rt = _split_records(f["links_csv"], 2), f["root_lot"]
        if not ls or type(rt) is not str or not rt.strip() or _has_ctrl(rt):
            return _inv(wf)
        kd = len({d for s, d in ls if s == rt})
        return {"child_cnt": kd, "has_trace": kd > 0, "status": "valid", "task_id": wf}
    if wf == "mfg-variant-bom-option-rules":
        sl, cf = _split_csv(f["selected_csv"]), _split_csv(f["conflict_csv"])
        if not sl or not cf:
            return _inv(wf)
        ht = len(set(sl) & set(cf))
        return {"bom_valid": ht == 0, "conflict_cnt": ht, "status": "valid", "task_id": wf}
    if wf == "mfg-labor-rate-efficiency-var":
        ac, st = f["actual_hrs"], f["std_hrs"]
        if type(ac) is not int or type(st) is not int or ac < 0 or st < 0:
            return _inv(wf)
        ev = ac - st
        return {"eff_var_hrs": ev, "on_std": ev <= 0, "status": "valid", "task_id": wf}
    if wf == "mfg-wo-kit-shortage-pegging":
        nd, oh = f["need_qty"], f["on_hand"]
        if type(nd) is not int or type(oh) is not int or nd < 0 or oh < 0:
            return _inv(wf)
        sh = 0 if oh >= nd else nd - oh
        return {"kit_ready": sh == 0, "short_qty": sh, "status": "valid", "task_id": wf}
    if wf == "mfg-tool-life-shot-counter":
        cy, lm = f["cycles"], f["limit_cycles"]
        if type(cy) is not int or type(lm) is not int or cy < 0 or lm <= 0:
            return _inv(wf)
        rm = 0 if cy >= lm else lm - cy
        return {"rem_cycles": rm, "replace_now": rm == 0, "status": "valid", "task_id": wf}
    if wf == "mfg-medical-dhr-udi-completeness":
        rq, gt = _split_csv(f["req_docs"]), _split_csv(f["got_docs"])
        if not rq or not gt:
            return _inv(wf)
        ms = len(set(rq) - set(gt))
        return {"dhr_ok": ms == 0, "miss_docs": ms, "status": "valid", "task_id": wf}
    if wf == "mfg-itar-tdp-marking-audit":
        mk, ec = f["marking"], f["export_ctrl"]
        if type(mk) is not str or mk not in _CTRL_TAGS or type(ec) is not bool:
            return _inv(wf)
        ok = (not ec) or (mk in ("ITAR", "CUI", "NOFORN"))
        return {"itar_tag": mk, "mark_ok": ok, "status": "valid", "task_id": wf}
    if wf == "mfg-kicad-netlist-erc-lint":
        ns = _split_records(f["nets_csv"], 2)
        if not ns:
            return _inv(wf)
        sp = 0
        for _, c in ns:
            if not re.fullmatch(r"[0-9]+", c):
                return _inv(wf)
            if int(c) < 2:
                sp += 1
        return {"erc_clean": sp == 0, "single_pin": sp, "status": "valid", "task_id": wf}
    if wf == "mfg-stencil-area-ratio-dfm":
        w, l, t = f["ap_w"], f["ap_l"], f["thick"]
        if not all(type(x) is int for x in (w, l, t)) or w <= 0 or l <= 0 or t <= 0:
            return _inv(wf)
        pct = (w * l * 100) // (2 * (w + l) * t)
        return {"dfm_ok": pct >= 66, "ratio_pct": pct, "status": "valid", "task_id": wf}
    if wf == "mfg-msl-floorlife-bake-clock":
        ml, eh = f["msl_lvl"], f["exp_hrs"]
        if type(ml) is not int or ml not in _MSL_CAP or type(eh) is not int or eh < 0:
            return _inv(wf)
        lm = _MSL_CAP[ml]
        return {"bake_req": eh > lm, "limit_hrs": lm, "status": "valid", "task_id": wf}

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
