#!/usr/bin/env python3
"""Deterministic renderer for n93-health-adm-04 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "med-tapestation-fragment-library-qc": ('ng_ul', 'bp'),
    "med-bca-bradford-std-curve-norm": ('od_vals',),
    "med-mic-ic50-ec50-hill-curve-fit": ('inh_pcts',),
    "med-lab-spectrometer-beer-lambert": ('abs_x100', 'eps'),
    "med-lab-crispr-editing-indel-summary": ('nhej', 'hdr', 'total'),
    "med-lab-dissolution-usp-711-f2": ('ref_pct', 'test_pct'),
    "med-fasta-iupac-gc-wrap-lint": ('seq',),
    "med-bed-0based-halfopen-lint": ('start', 'end', 'chr_len'),
    "med-sanger-ab1-trim-primer-align": ('quals',),
    "med-rnaseq-count-matrix-design-tie": ('mat_ids', 'meta_ids'),
    "med-kraken2-metagenomics-sum-check": ('pcts',),
    "med-acmg-variant-points-tier-calc": ('codes',),
    "med-bam-bedcov-target-panel-qc": ('depths',),
    "med-fastp-adapter-trim-retention": ('pre_n', 'post_n'),
    "med-bioconductor-gsea-gmt-parse": ('genes',),
    "med-bio-nextflow-nfcore-samplesheet": ('samples', 'md5_ok'),
    "med-cdisc-odm-xml-oid-ref-audit": ('defs', 'refs'),
    "med-cdisc-sdtm-dm-ae-dy-calc": ('ev_day', 'rf_day'),
    "med-cdisc-definexml-v21-xpt-parity": ('xml_vars', 'xpt_vars'),
    "med-edc-redcap-datadict-branch-lint": ('vars_def', 'vars_ref'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



_ACMG = {"PVS1": 8, "PS1": 4, "PM1": 2, "PP1": 1, "BA1": -8, "BS1": -4, "BP1": -1}

def _r_lib(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ng, bp = f["ng_ul"], f["bp"]
    if type(ng) is not int or type(bp) is not int or ng <= 0 or bp <= 0: return _inv(wf)
    nm = (ng * 1000000) // (660 * bp)
    return {"task_id": wf, "status": "valid", "nm": nm}

def _r_bca(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    xs = _pints(f["od_vals"])
    if xs is None or any(x < 0 for x in xs): return _inv(wf)
    return {"task_id": wf, "status": "valid", "mean": sum(xs) // len(xs), "count": len(xs)}

def _r_ic50(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    xs = _pints(f["inh_pcts"])
    if xs is None or any(x < 0 or x > 100 for x in xs): return _inv(wf)
    return {"task_id": wf, "status": "valid", "max_inh": max(xs), "active": max(xs) >= 50}

def _r_beer(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ab, ep = f["abs_x100"], f["eps"]
    if type(ab) is not int or type(ep) is not int or ab < 0 or ep <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "conc_um": (ab * 10000) // ep}

def _r_crsp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nh, hd, tt = f["nhej"], f["hdr"], f["total"]
    if any(type(x) is not int or x < 0 for x in (nh, hd, tt)) or tt <= 0 or nh + hd > tt: return _inv(wf)
    return {"task_id": wf, "status": "valid", "edit_pct": ((nh + hd) * 100) // tt}

def _r_usp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rf, ts = _pints(f["ref_pct"]), _pints(f["test_pct"])
    if rf is None or ts is None or len(rf) != len(ts): return _inv(wf)
    diff = sum(abs(a - b) for a, b in zip(rf, ts))
    return {"task_id": wf, "status": "valid", "abs_diff": diff, "close": diff <= 30}

def _r_fa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sq = f["seq"]
    if type(sq) is not str or not sq.strip(): return _inv(wf)
    su = sq.strip().upper()
    if any(c not in "ACGTUN" for c in su): return _inv(wf)
    gc = sum(1 for c in su if c in "GC")
    return {"task_id": wf, "status": "valid", "len": len(su), "gc_pct": (gc * 100) // len(su)}

def _r_bed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, en, cl = f["start"], f["end"], f["chr_len"]
    if any(type(x) is not int for x in (st, en, cl)) or st < 0 or cl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ok": st < en and en <= cl, "span": max(0, en - st)}

def _r_sng(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    qs = _pints(f["quals"])
    if qs is None or any(q < 0 or q > 60 for q in qs): return _inv(wf)
    return {"task_id": wf, "status": "valid", "q20_n": sum(1 for q in qs if q >= 20), "count": len(qs)}

def _r_rna(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mi, md = _plist(f["mat_ids"]), _plist(f["meta_ids"])
    if mi is None or md is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "matched": set(mi) == set(md), "diff": sorted(set(mi) ^ set(md))}

def _r_krk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _pints(f["pcts"])
    if ps is None or any(x < 0 for x in ps): return _inv(wf)
    return {"task_id": wf, "status": "valid", "sum_pct": sum(ps), "ok": sum(ps) == 100}

def _r_acmg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _plist(f["codes"])
    if cs is None or any(c not in _ACMG for c in cs): return _inv(wf)
    pts = sum(_ACMG[c] for c in cs)
    tier = "P" if pts >= 10 else ("LP" if pts >= 6 else ("VUS" if pts >= 0 else "B"))
    return {"task_id": wf, "status": "valid", "points": pts, "tier": tier}

def _r_bam(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _pints(f["depths"])
    if ds is None or any(x < 0 for x in ds): return _inv(wf)
    n = len(ds)
    return {"task_id": wf, "status": "valid", "pct_20x": (sum(1 for x in ds if x >= 20) * 100) // n}

def _r_fst(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, po = f["pre_n"], f["post_n"]
    if type(pr) is not int or type(po) is not int or pr <= 0 or po < 0 or po > pr: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ret_pct": (po * 100) // pr}

def _r_gmt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gs = _plist(f["genes"])
    if gs is None: return _inv(wf)
    u = sorted({g.upper() for g in gs})
    return {"task_id": wf, "status": "valid", "unique": len(u), "dups": len(gs) - len(u)}

def _r_nf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sm, ok = _plist(f["samples"]), f["md5_ok"]
    if sm is None or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "count": len(set(sm)), "ready": ok and len(sm) == len(set(sm))}

def _r_odm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    df, rf = _plist(f["defs"]), _plist(f["refs"])
    if df is None or rf is None: return _inv(wf)
    ms = sorted(set(rf) - set(df))
    return {"task_id": wf, "status": "valid", "dangling": ms, "ok": not ms}

def _r_dy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ev, rf = f["ev_day"], f["rf_day"]
    if type(ev) is not int or type(rf) is not int: return _inv(wf)
    d = ev - rf
    sdy = d + 1 if d >= 0 else d
    return {"task_id": wf, "status": "valid", "study_day": sdy}

def _r_dfx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    xv, tv = _plist(f["xml_vars"]), _plist(f["xpt_vars"])
    if xv is None or tv is None: return _inv(wf)
    dr = sorted(set(xv) ^ set(tv))
    return {"task_id": wf, "status": "valid", "drift": dr, "ok": not dr}

def _r_rcp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vd, vr = _plist(f["vars_def"]), _plist(f["vars_ref"])
    if vd is None or vr is None: return _inv(wf)
    ms = sorted(set(vr) - set(vd))
    return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}

HANDLERS = {
    "med-tapestation-fragment-library-qc": _r_lib, "med-bca-bradford-std-curve-norm": _r_bca,
    "med-mic-ic50-ec50-hill-curve-fit": _r_ic50, "med-lab-spectrometer-beer-lambert": _r_beer,
    "med-lab-crispr-editing-indel-summary": _r_crsp, "med-lab-dissolution-usp-711-f2": _r_usp,
    "med-fasta-iupac-gc-wrap-lint": _r_fa, "med-bed-0based-halfopen-lint": _r_bed,
    "med-sanger-ab1-trim-primer-align": _r_sng, "med-rnaseq-count-matrix-design-tie": _r_rna,
    "med-kraken2-metagenomics-sum-check": _r_krk, "med-acmg-variant-points-tier-calc": _r_acmg,
    "med-bam-bedcov-target-panel-qc": _r_bam, "med-fastp-adapter-trim-retention": _r_fst,
    "med-bioconductor-gsea-gmt-parse": _r_gmt, "med-bio-nextflow-nfcore-samplesheet": _r_nf,
    "med-cdisc-odm-xml-oid-ref-audit": _r_odm, "med-cdisc-sdtm-dm-ae-dy-calc": _r_dy,
    "med-cdisc-definexml-v21-xpt-parity": _r_dfx, "med-edc-redcap-datadict-branch-lint": _r_rcp,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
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
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
