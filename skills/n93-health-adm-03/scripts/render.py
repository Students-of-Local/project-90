#!/usr/bin/env python3
"""Deterministic domain renderer for n93-health-adm-03."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SPEC_KEYS: dict[str, tuple[str, ...]] = {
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


_SEX_CHR = {"XX", "XY", "XXY", "X"}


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

    if wf == "med-dscsa-epcis-t3-serial-chain":
        gt, hl, he = fields["gtin"], fields["has_lot"], fields["has_exp"]
        if not _is_txt(gt) or not re.fullmatch(r"[0-9]{14}", gt) or not _is_bool(hl) or not _is_bool(he):
            return _fail(wf)
        return {"gtin_len": len(gt), "status": "valid", "t3_valid": hl and he, "task_id": wf}
    if wf == "med-formulary-step-therapy-history":
        sd, rd = fields["step1_days"], fields["req_days"]
        if not _is_int(sd) or not _is_int(rd) or sd < 0 or rd <= 0:
            return _fail(wf)
        sh = max(0, rd - sd)
        return {"days_short": sh, "status": "valid", "step_met": sh == 0, "task_id": wf}
    if wf == "med-lab-delta-check-rate-flagger":
        sr, md = _csv_items(fields["series_csv"]), fields["max_delta"]
        if not sr or len(sr) != 2 or not _is_int(md) or md < 0:
            return _fail(wf)
        if any(not re.fullmatch(r"-?[0-9]+", x) for x in sr):
            return _fail(wf)
        dl = abs(int(sr[1]) - int(sr[0]))
        return {"delta_val": dl, "flagged": dl > md, "status": "valid", "task_id": wf}
    if wf == "med-lab-astm-e1394-instrument-parse":
        rc = _csv_items(fields["records_csv"])
        if not rc or any(x not in ("H", "P", "O", "R", "C", "L") for x in rc):
            return _fail(wf)
        return {"has_header": rc[0] == "H", "rec_cnt": len(rc), "status": "valid", "task_id": wf}
    if wf == "med-lab-chemistry-calculated-fields":
        ps = _rows(fields["panel_csv"], 2)
        if not ps:
            return _fail(wf)
        mp = {}
        for k, v in ps:
            if not re.fullmatch(r"[0-9]+", v) or int(v) <= 0:
                return _fail(wf)
            mp[k] = int(v)
        if not all(k in mp for k in ("Na", "Cl", "HCO3")):
            return _fail(wf)
        ag = mp["Na"] - (mp["Cl"] + mp["HCO3"])
        return {"anion_gap": ag, "gap_high": ag > 12, "status": "valid", "task_id": wf}
    if wf == "med-lab-egfr-ckdepi-2021-batch-calc":
        ay, sc = fields["age_yrs"], fields["scr_x100"]
        if not _is_int(ay) or not _is_int(sc) or ay <= 0 or sc <= 0:
            return _fail(wf)
        return {"adult_ok": ay >= 18, "scr_high": sc > 130, "status": "valid", "task_id": wf}
    if wf == "med-lab-ua-microscopy-reflex-audit":
        dp, mc = _csv_items(fields["dip_csv"]), _csv_items(fields["micro_csv"])
        if not dp or not mc:
            return _fail(wf)
        ms = len(set(dp) - set(mc))
        return {"missed_reflex": ms, "reflex_ok": ms == 0, "status": "valid", "task_id": wf}
    if wf == "med-micro-cumulative-antibiogram-m39":
        ac = _csv_items(fields["ast_csv"])
        if not ac or any(x not in ("S", "I", "R") for x in ac):
            return _fail(wf)
        su = ac.count("S")
        return {"n_ok_m39": len(ac) >= 30, "status": "valid", "susc_pct": (su * 100) // len(ac), "task_id": wf}
    if wf == "med-micro-blood-culture-contam-rate":
        co, dr = fields["contam_cnt"], fields["draws_cnt"]
        if not _is_int(co) or not _is_int(dr) or dr <= 0 or co < 0 or co > dr:
            return _fail(wf)
        pct = (co * 100) // dr
        return {"contam_pct": pct, "status": "valid", "task_id": wf, "within_3pct": pct <= 3}
    if wf == "med-lab-autoverify-rule-matrix-eval":
        ir, qc = fields["in_range"], fields["qc_ok"]
        if not _is_bool(ir) or not _is_bool(qc):
            return _fail(wf)
        av = ir and qc
        return {"autoverify": av, "hold_flag": not av, "status": "valid", "task_id": wf}
    if wf == "med-lab-reference-sendout-invoice":
        li, ii = _csv_items(fields["lis_ids"]), _csv_items(fields["inv_ids"])
        if not li or not ii:
            return _fail(wf)
        ms = len(set(li) ^ set(ii))
        return {"inv_match": ms == 0, "missing_cnt": ms, "status": "valid", "task_id": wf}
    if wf == "med-lab-biobank-aliquot-lineage-vol":
        pu, su, sp = fields["parent_ul"], fields["split_ul"], fields["splits"]
        if not all(_is_int(x) for x in (pu, su, sp)) or pu < 0 or su <= 0 or sp < 0:
            return _fail(wf)
        used = su * sp
        if used > pu:
            return _fail(wf)
        return {"rem_ul": pu - used, "status": "valid", "task_id": wf, "used_ul": used}
    if wf == "med-lab-cytogenetics-iscn-syntax":
        mc, sc = fields["modal_cnt"], fields["sex_chr"]
        if not _is_int(mc) or mc <= 0 or not _is_txt(sc) or sc not in _SEX_CHR:
            return _fail(wf)
        return {"diploid_ok": mc == 46, "karyo_str": f"{mc},{sc}", "status": "valid", "task_id": wf}
    if wf == "med-elisa-4pl-standard-curve-fit":
        sn, cv = fields["std_cnt"], fields["cv_pct"]
        if not _is_int(sn) or not _is_int(cv) or sn <= 0 or cv < 0:
            return _fail(wf)
        co = cv <= 15
        return {"curve_ok": sn >= 6 and co, "cv_ok": co, "status": "valid", "task_id": wf}
    if wf == "med-elisa-plate-edge-drift-check":
        em, im = fields["edge_mean"], fields["inner_mean"]
        if not _is_int(em) or not _is_int(im) or em < 0 or im < 0:
            return _fail(wf)
        df = abs(em - im)
        return {"drift_abs": df, "edge_ok": df <= 10, "status": "valid", "task_id": wf}
    if wf == "med-qpcr-ct-deltadelta-fold-calc":
        ct, cr = fields["ct_target"], fields["ct_ref"]
        if not _is_int(ct) or not _is_int(cr) or ct <= 0 or cr <= 0:
            return _fail(wf)
        dct = ct - cr
        return {"delta_ct": dct, "status": "valid", "task_id": wf, "upregulated": dct < 0}
    if wf == "med-qpcr-std-curve-efficiency-qc":
        ef, r2 = fields["eff_pct"], fields["r2_pct"]
        if not _is_int(ef) or not _is_int(r2) or ef <= 0 or r2 < 0 or r2 > 100:
            return _fail(wf)
        return {"eff_ok": 90 <= ef <= 110, "r2_ok": r2 >= 98, "status": "valid", "task_id": wf}
    if wf == "med-ddpcr-poisson-copies-qc":
        pd, td = fields["pos_drops"], fields["total_drops"]
        if not _is_int(pd) or not _is_int(td) or td <= 0 or pd < 0 or pd > td:
            return _fail(wf)
        return {"droplets_ok": td >= 10000, "pos_pct": (pd * 100) // td, "status": "valid", "task_id": wf}
    if wf == "med-lcms-mrm-transition-ion-ratio":
        qn, ql = fields["quant_area"], fields["qual_area"]
        if not _is_int(qn) or not _is_int(ql) or qn <= 0 or ql < 0:
            return _fail(wf)
        rt = (ql * 100) // qn
        return {"ion_ratio_pct": rt, "ratio_ok": 20 <= rt <= 80, "status": "valid", "task_id": wf}
    if wf == "med-nanodrop-qubit-purity-qc":
        a8, a3 = fields["a260_280_x100"], fields["a260_230_x100"]
        if not _is_int(a8) or not _is_int(a3) or a8 <= 0 or a3 <= 0:
            return _fail(wf)
        return {"dna_pure": 170 <= a8 <= 190, "rna_pure": 190 <= a8 <= 210, "status": "valid", "task_id": wf}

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
