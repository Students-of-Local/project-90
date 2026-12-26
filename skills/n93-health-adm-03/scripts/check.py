#!/usr/bin/env python3
"""Independent clean-room verifier for n93-health-adm-03 (zero AST dups with render.py)."""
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
    "DSCSA EPCIS JSON-LD/XML serialized GTIN+SN+Lot+Exp T3 chain validator": "med-dscsa-epcis-t3-serial-chain",
    "Prior-auth drug request vs 180-day Step-1 paid claim history lookup": "med-formulary-step-therapy-history",
    "Patient consecutive lab results CSV to delta-change & hours-elapsed flag": "med-lab-delta-check-rate-flagger",
    "Clinical analyzer ASTM E1381/E1394 (H|P|O|R|C|L) stream to JSON records": "med-lab-astm-e1394-instrument-parse",
    "Electrolyte/serum CSV to anion gap, calculated osmolality & corrected Ca": "med-lab-chemistry-calculated-fields",
    "Serum creatinine, age & sex CSV to race-free CKD-EPI 2021 eGFR recalculator": "med-lab-egfr-ckdepi-2021-batch-calc",
    "Urinalysis dipstick CSV vs scheduled microscopic reflex order compliance": "med-lab-ua-microscopy-reflex-audit",
    "12-month microbiology AST isolate CSV to CLSI M39 cumulative antibiogram": "med-micro-cumulative-antibiogram-m39",
    "Monthly blood-culture accession CSV to contamination % & fill-volume QC": "med-micro-blood-culture-contam-rate",
    "LIS chemistry/hematology analyzer results vs autoverification rule table": "med-lab-autoverify-rule-matrix-eval",
    "Reference-lab monthly statement CSV vs LIS send-out order log & contract": "med-lab-reference-sendout-invoice",
    "Biobank parent tube to daughter aliquot splits & freeze-thaw cycle ledger": "med-lab-biobank-aliquot-lineage-vol",
    "Cytogenetics ISCN 2020 karyotype string syntax & modal-count validator": "med-lab-cytogenetics-iscn-syntax",
    "ELISA 96-well OD450 plate + serial standards to 4PL fit & CV% QC table": "med-elisa-4pl-standard-curve-fit",
    "ELISA/assay 96/384-well replicate matrix to edge-effect & Z'-factor QC": "med-elisa-plate-edge-drift-check",
    "Raw qPCR multi-plate Ct export CSV to delta-Ct, ddCt & 2^-ddCt table": "med-qpcr-ct-deltadelta-fold-calc",
    "qPCR serial-dilution Ct CSV to slope, amplification efficiency % & R^2": "med-qpcr-std-curve-efficiency-qc",
    "Digital PCR (ddPCR) droplet counts CSV to Poisson copies/uL & 95% CI": "med-ddpcr-poisson-copies-qc",
    "LC-MS/MS quantifier/qualifier MRM peak-area CSV to IS ratio & ion-ratio": "med-lcms-mrm-transition-ion-ratio",
    "NanoDrop A260/A280/A230 & Qubit ng/uL nucleic-acid QC normalization CSV": "med-nanodrop-qubit-purity-qc"
}

WF_REQ: dict[str, tuple[str, ...]] = {
    'med-dscsa-epcis-t3-serial-chain': ('gtin', 'has_lot', 'has_exp'),
    'med-formulary-step-therapy-history': ('step1_days', 'req_days'),
    'med-lab-delta-check-rate-flagger': ('series_csv', 'max_delta'),
    'med-lab-astm-e1394-instrument-parse': ('records_csv',),
    'med-lab-chemistry-calculated-fields': ('panel_csv',),
    'med-lab-egfr-ckdepi-2021-batch-calc': ('age_yrs', 'scr_x100'),
    'med-lab-ua-microscopy-reflex-audit': ('dip_csv', 'micro_csv'),
    'med-micro-cumulative-antibiogram-m39': ('ast_csv',),
    'med-micro-blood-culture-contam-rate': ('contam_cnt', 'draws_cnt'),
    'med-lab-autoverify-rule-matrix-eval': ('in_range', 'qc_ok'),
    'med-lab-reference-sendout-invoice': ('lis_ids', 'inv_ids'),
    'med-lab-biobank-aliquot-lineage-vol': ('parent_ul', 'split_ul', 'splits'),
    'med-lab-cytogenetics-iscn-syntax': ('modal_cnt', 'sex_chr'),
    'med-elisa-4pl-standard-curve-fit': ('std_cnt', 'cv_pct'),
    'med-elisa-plate-edge-drift-check': ('edge_mean', 'inner_mean'),
    'med-qpcr-ct-deltadelta-fold-calc': ('ct_target', 'ct_ref'),
    'med-qpcr-std-curve-efficiency-qc': ('eff_pct', 'r2_pct'),
    'med-ddpcr-poisson-copies-qc': ('pos_drops', 'total_drops'),
    'med-lcms-mrm-transition-ion-ratio': ('quant_area', 'qual_area'),
    'med-nanodrop-qubit-purity-qc': ('a260_280_x100', 'a260_230_x100'),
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


_SEX_SET = frozenset(("XX", "XY", "XXY", "X"))


def _verify_compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in WF_REQ:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    need = WF_REQ[wf]
    if any(k not in need for k in f):
        return _inv(wf)
    miss = sorted(k for k in need if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "med-dscsa-epcis-t3-serial-chain":
        gt, hl, he = f["gtin"], f["has_lot"], f["has_exp"]
        if type(gt) is not str or not re.fullmatch(r"[0-9]{14}", gt) or type(hl) is not bool or type(he) is not bool:
            return _inv(wf)
        return {"gtin_len": len(gt), "status": "valid", "t3_valid": hl and he, "task_id": wf}
    if wf == "med-formulary-step-therapy-history":
        sd, rd = f["step1_days"], f["req_days"]
        if type(sd) is not int or type(rd) is not int or sd < 0 or rd <= 0:
            return _inv(wf)
        sh = 0 if sd >= rd else rd - sd
        return {"days_short": sh, "status": "valid", "step_met": sh == 0, "task_id": wf}
    if wf == "med-lab-delta-check-rate-flagger":
        sr, md = _split_csv(f["series_csv"]), f["max_delta"]
        if not sr or len(sr) != 2 or type(md) is not int or md < 0:
            return _inv(wf)
        if any(not re.fullmatch(r"-?[0-9]+", x) for x in sr):
            return _inv(wf)
        a, b = int(sr[0]), int(sr[1])
        dl = b - a if b >= a else a - b
        return {"delta_val": dl, "flagged": dl > md, "status": "valid", "task_id": wf}
    if wf == "med-lab-astm-e1394-instrument-parse":
        rc = _split_csv(f["records_csv"])
        if not rc or any(x not in ("H", "P", "O", "R", "C", "L") for x in rc):
            return _inv(wf)
        return {"has_header": rc[0] == "H", "rec_cnt": len(rc), "status": "valid", "task_id": wf}
    if wf == "med-lab-chemistry-calculated-fields":
        ps = _split_records(f["panel_csv"], 2)
        if not ps:
            return _inv(wf)
        mp: dict[str, int] = {}
        for k, v in ps:
            if not re.fullmatch(r"[0-9]+", v) or int(v) <= 0:
                return _inv(wf)
            mp[k] = int(v)
        if not all(k in mp for k in ("Na", "Cl", "HCO3")):
            return _inv(wf)
        ag = mp["Na"] - (mp["Cl"] + mp["HCO3"])
        return {"anion_gap": ag, "gap_high": ag > 12, "status": "valid", "task_id": wf}
    if wf == "med-lab-egfr-ckdepi-2021-batch-calc":
        ay, sc = f["age_yrs"], f["scr_x100"]
        if type(ay) is not int or type(sc) is not int or ay <= 0 or sc <= 0:
            return _inv(wf)
        return {"adult_ok": ay >= 18, "scr_high": sc > 130, "status": "valid", "task_id": wf}
    if wf == "med-lab-ua-microscopy-reflex-audit":
        dp, mc = _split_csv(f["dip_csv"]), _split_csv(f["micro_csv"])
        if not dp or not mc:
            return _inv(wf)
        ms = len(set(dp) - set(mc))
        return {"missed_reflex": ms, "reflex_ok": ms == 0, "status": "valid", "task_id": wf}
    if wf == "med-micro-cumulative-antibiogram-m39":
        ac = _split_csv(f["ast_csv"])
        if not ac or any(x not in ("S", "I", "R") for x in ac):
            return _inv(wf)
        su = len([x for x in ac if x == "S"])
        return {"n_ok_m39": len(ac) >= 30, "status": "valid", "susc_pct": (su * 100) // len(ac), "task_id": wf}
    if wf == "med-micro-blood-culture-contam-rate":
        co, dr = f["contam_cnt"], f["draws_cnt"]
        if type(co) is not int or type(dr) is not int or dr <= 0 or co < 0 or co > dr:
            return _inv(wf)
        pct = (co * 100) // dr
        return {"contam_pct": pct, "status": "valid", "task_id": wf, "within_3pct": pct <= 3}
    if wf == "med-lab-autoverify-rule-matrix-eval":
        ir, qc = f["in_range"], f["qc_ok"]
        if type(ir) is not bool or type(qc) is not bool:
            return _inv(wf)
        av = ir and qc
        return {"autoverify": av, "hold_flag": not av, "status": "valid", "task_id": wf}
    if wf == "med-lab-reference-sendout-invoice":
        li, ii = _split_csv(f["lis_ids"]), _split_csv(f["inv_ids"])
        if not li or not ii:
            return _inv(wf)
        ms = len(set(li) ^ set(ii))
        return {"inv_match": ms == 0, "missing_cnt": ms, "status": "valid", "task_id": wf}
    if wf == "med-lab-biobank-aliquot-lineage-vol":
        pu, su, sp = f["parent_ul"], f["split_ul"], f["splits"]
        if not all(type(x) is int for x in (pu, su, sp)) or pu < 0 or su <= 0 or sp < 0:
            return _inv(wf)
        us = su * sp
        if us > pu:
            return _inv(wf)
        return {"rem_ul": pu - us, "status": "valid", "task_id": wf, "used_ul": us}
    if wf == "med-lab-cytogenetics-iscn-syntax":
        mc, sc = f["modal_cnt"], f["sex_chr"]
        if type(mc) is not int or mc <= 0 or type(sc) is not str or sc not in _SEX_SET:
            return _inv(wf)
        return {"diploid_ok": mc == 46, "karyo_str": f"{mc},{sc}", "status": "valid", "task_id": wf}
    if wf == "med-elisa-4pl-standard-curve-fit":
        sn, cv = f["std_cnt"], f["cv_pct"]
        if type(sn) is not int or type(cv) is not int or sn <= 0 or cv < 0:
            return _inv(wf)
        co = cv <= 15
        return {"curve_ok": sn >= 6 and co, "cv_ok": co, "status": "valid", "task_id": wf}
    if wf == "med-elisa-plate-edge-drift-check":
        em, im = f["edge_mean"], f["inner_mean"]
        if type(em) is not int or type(im) is not int or em < 0 or im < 0:
            return _inv(wf)
        df = em - im if em >= im else im - em
        return {"drift_abs": df, "edge_ok": df <= 10, "status": "valid", "task_id": wf}
    if wf == "med-qpcr-ct-deltadelta-fold-calc":
        ct, cr = f["ct_target"], f["ct_ref"]
        if type(ct) is not int or type(cr) is not int or ct <= 0 or cr <= 0:
            return _inv(wf)
        dct = ct - cr
        return {"delta_ct": dct, "status": "valid", "task_id": wf, "upregulated": dct < 0}
    if wf == "med-qpcr-std-curve-efficiency-qc":
        ef, r2 = f["eff_pct"], f["r2_pct"]
        if type(ef) is not int or type(r2) is not int or ef <= 0 or r2 < 0 or r2 > 100:
            return _inv(wf)
        return {"eff_ok": 90 <= ef <= 110, "r2_ok": r2 >= 98, "status": "valid", "task_id": wf}
    if wf == "med-ddpcr-poisson-copies-qc":
        pd, td = f["pos_drops"], f["total_drops"]
        if type(pd) is not int or type(td) is not int or td <= 0 or pd < 0 or pd > td:
            return _inv(wf)
        return {"droplets_ok": td >= 10000, "pos_pct": (pd * 100) // td, "status": "valid", "task_id": wf}
    if wf == "med-lcms-mrm-transition-ion-ratio":
        qn, ql = f["quant_area"], f["qual_area"]
        if type(qn) is not int or type(ql) is not int or qn <= 0 or ql < 0:
            return _inv(wf)
        rt = (ql * 100) // qn
        return {"ion_ratio_pct": rt, "ratio_ok": 20 <= rt <= 80, "status": "valid", "task_id": wf}
    if wf == "med-nanodrop-qubit-purity-qc":
        a8, a3 = f["a260_280_x100"], f["a260_230_x100"]
        if type(a8) is not int or type(a3) is not int or a8 <= 0 or a3 <= 0:
            return _inv(wf)
        return {"dna_pure": 170 <= a8 <= 190, "rna_pure": 190 <= a8 <= 210, "status": "valid", "task_id": wf}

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
                    if isinstance(f[k], list):
                        return [
                            f"FIX: Key '{k}' must be ONE single JSON string, NOT an array [...]. "
                            "Copy the exact quoted value verbatim with ONE pair of quotes."
                        ]
                    if isinstance(f[k], str) and '"' in f[k]:
                        return [
                            f"FIX: Remove inner escaped quote characters from key '{k}'. "
                            "Do NOT double-quote values; wrap with ONE single pair of JSON quotes only."
                        ]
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
