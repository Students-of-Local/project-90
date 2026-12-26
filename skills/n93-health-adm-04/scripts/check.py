#!/usr/bin/env python3
"""Independent clean-room verifier for n93-health-adm-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Bioanalyzer / TapeStation fragment-size & RIN/DIN CSV to library nM calc": "med-tapestation-fragment-library-qc",
    "BCA/Bradford protein assay 96-well OD562 CSV to ug/uL & gel-load table": "med-bca-bradford-std-curve-norm",
    "Dose-response assay %-inhibition CSV to 4PL IC50/EC50 & Hill slope JSON": "med-mic-ic50-ec50-hill-curve-fit",
    "UV-Vis absorbance CSV + pathlength + extinction coeff to molar conc": "med-lab-spectrometer-beer-lambert",
    "Amplicon-seq CRISPResso2 / TIDE allele-table TSV to NHEJ/HDR % summary": "med-lab-crispr-editing-indel-summary",
    "USP <711> tablet dissolution timepoint % CSV to f1/f2 similarity factor": "med-lab-dissolution-usp-711-f2",
    "Multi-FASTA DNA/RNA/Protein file to IUPAC alphabet, duplicate-ID & GC%": "med-fasta-iupac-gc-wrap-lint",
    "BED3/BED6/BED12 genomic intervals to 0-based bounds & chromosome size check": "med-bed-0based-halfopen-lint",
    "Sanger trace quality CSV + FASTA reads to Mott Q20 trim & vector clip": "med-sanger-ab1-trim-primer-align",
    "RNA-seq gene count matrix TSV + sample colData to bijection & lib-size QC": "med-rnaseq-count-matrix-design-tie",
    "Kraken2/Bracken/MetaPhlAn taxonomic report to rank-sum 100% & tree check": "med-kraken2-metagenomics-sum-check",
    "Clinical genomics variant table ACMG evidence codes to Bayesian point tier": "med-acmg-variant-points-tier-calc",
    "Targeted NGS panel per-exon depth BED table to % bases >= 20x/100x/250x": "med-bam-bedcov-target-panel-qc",
    "Pre/post-trimming FASTQ QC JSON comparison to read/base retention bounds": "med-fastp-adapter-trim-retention",
    "Gene-set enrichment GMT/GMX library files to deduplicated set & size lint": "med-bioconductor-gsea-gmt-parse",
    "nf-core RNA-seq/DNA-seq pipeline samplesheet CSV to FASTQ path & MD5 check": "med-bio-nextflow-nfcore-samplesheet",
    "CDISC ODM v1.3.2 XML StudyEvent/Form/ItemGroup/ItemDef OID ref audit": "med-cdisc-odm-xml-oid-ref-audit",
    "CDISC SDTM domain CSVs (DM/AE/CM/LB/VS/EX) --DY study-day & ISO8601 check": "med-cdisc-sdtm-dm-ae-dy-calc",
    "CDISC Define-XML v2.1 ItemGroupDef/ItemDef vs submission dataset headers": "med-cdisc-definexml-v21-xpt-parity",
    "REDCap / EDC Data Dictionary CSV branching logic & min/max check compiler": "med-edc-redcap-datadict-branch-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



_C_ACMG = {"PVS1": 8, "PS1": 4, "PM1": 2, "PP1": 1, "BA1": -8, "BS1": -4, "BP1": -1}

def _expected_render(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "med-tapestation-fragment-library-qc":
        ng, bp = f["ng_ul"], f["bp"]
        if type(ng) is not int or type(bp) is not int or ng <= 0 or bp <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "nm": (ng * 1000000) // (660 * bp)}
    if wf == "med-bca-bradford-std-curve-norm":
        xs = _num_pipe(f["od_vals"])
        if xs is None or any(x < 0 for x in xs): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "mean": sum(xs) // len(xs), "count": len(xs)}
    if wf == "med-mic-ic50-ec50-hill-curve-fit":
        xs = _num_pipe(f["inh_pcts"])
        if xs is None or any(x < 0 or x > 100 for x in xs): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "max_inh": max(xs), "active": max(xs) >= 50}
    if wf == "med-lab-spectrometer-beer-lambert":
        ab, ep = f["abs_x100"], f["eps"]
        if type(ab) is not int or type(ep) is not int or ab < 0 or ep <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "conc_um": (ab * 10000) // ep}
    if wf == "med-lab-crispr-editing-indel-summary":
        nh, hd, tt = f["nhej"], f["hdr"], f["total"]
        if any(type(x) is not int or x < 0 for x in (nh, hd, tt)) or tt <= 0 or nh + hd > tt: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "edit_pct": ((nh + hd) * 100) // tt}
    if wf == "med-lab-dissolution-usp-711-f2":
        rf, ts = _num_pipe(f["ref_pct"]), _num_pipe(f["test_pct"])
        if rf is None or ts is None or len(rf) != len(ts): return _fail_rec(wf)
        df = sum(abs(a - b) for a, b in zip(rf, ts))
        return {"task_id": wf, "status": "valid", "abs_diff": df, "close": df <= 30}
    if wf == "med-fasta-iupac-gc-wrap-lint":
        sq = f["seq"]
        if type(sq) is not str or not sq.strip(): return _fail_rec(wf)
        su = sq.strip().upper()
        if any(c not in "ACGTUN" for c in su): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "len": len(su), "gc_pct": (sum(1 for c in su if c in "GC") * 100) // len(su)}
    if wf == "med-bed-0based-halfopen-lint":
        st, en, cl = f["start"], f["end"], f["chr_len"]
        if any(type(x) is not int for x in (st, en, cl)) or st < 0 or cl <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ok": st < en and en <= cl, "span": max(0, en - st)}
    if wf == "med-sanger-ab1-trim-primer-align":
        qs = _num_pipe(f["quals"])
        if qs is None or any(q < 0 or q > 60 for q in qs): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "q20_n": sum(1 for q in qs if q >= 20), "count": len(qs)}
    if wf == "med-rnaseq-count-matrix-design-tie":
        mi, md = _tok_pipe(f["mat_ids"]), _tok_pipe(f["meta_ids"])
        if mi is None or md is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "matched": set(mi) == set(md), "diff": sorted(set(mi) ^ set(md))}
    if wf == "med-kraken2-metagenomics-sum-check":
        ps = _num_pipe(f["pcts"])
        if ps is None or any(x < 0 for x in ps): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sum_pct": sum(ps), "ok": sum(ps) == 100}
    if wf == "med-acmg-variant-points-tier-calc":
        cs = _tok_pipe(f["codes"])
        if cs is None or any(c not in _C_ACMG for c in cs): return _fail_rec(wf)
        pt = sum(_C_ACMG[c] for c in cs)
        tr = "P" if pt >= 10 else ("LP" if pt >= 6 else ("VUS" if pt >= 0 else "B"))
        return {"task_id": wf, "status": "valid", "points": pt, "tier": tr}
    if wf == "med-bam-bedcov-target-panel-qc":
        ds = _num_pipe(f["depths"])
        if ds is None or any(x < 0 for x in ds): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pct_20x": (sum(1 for x in ds if x >= 20) * 100) // len(ds)}
    if wf == "med-fastp-adapter-trim-retention":
        pr, po = f["pre_n"], f["post_n"]
        if type(pr) is not int or type(po) is not int or pr <= 0 or po < 0 or po > pr: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ret_pct": (po * 100) // pr}
    if wf == "med-bioconductor-gsea-gmt-parse":
        gs = _tok_pipe(f["genes"])
        if gs is None: return _fail_rec(wf)
        u = sorted({g.upper() for g in gs})
        return {"task_id": wf, "status": "valid", "unique": len(u), "dups": len(gs) - len(u)}
    if wf == "med-bio-nextflow-nfcore-samplesheet":
        sm, ok = _tok_pipe(f["samples"]), f["md5_ok"]
        if sm is None or type(ok) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "count": len(set(sm)), "ready": ok and len(sm) == len(set(sm))}
    if wf == "med-cdisc-odm-xml-oid-ref-audit":
        df, rf = _tok_pipe(f["defs"]), _tok_pipe(f["refs"])
        if df is None or rf is None: return _fail_rec(wf)
        ms = sorted(set(rf) - set(df))
        return {"task_id": wf, "status": "valid", "dangling": ms, "ok": not ms}
    if wf == "med-cdisc-sdtm-dm-ae-dy-calc":
        ev, rf = f["ev_day"], f["rf_day"]
        if type(ev) is not int or type(rf) is not int: return _fail_rec(wf)
        d = ev - rf
        return {"task_id": wf, "status": "valid", "study_day": (d + 1 if d >= 0 else d)}
    if wf == "med-cdisc-definexml-v21-xpt-parity":
        xv, tv = _tok_pipe(f["xml_vars"]), _tok_pipe(f["xpt_vars"])
        if xv is None or tv is None: return _fail_rec(wf)
        dr = sorted(set(xv) ^ set(tv))
        return {"task_id": wf, "status": "valid", "drift": dr, "ok": not dr}
    if wf == "med-edc-redcap-datadict-branch-lint":
        vd, vr = _tok_pipe(f["vars_def"]), _tok_pipe(f["vars_ref"])
        if vd is None or vr is None: return _fail_rec(wf)
        ms = sorted(set(vr) - set(vd))
        return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}
    return _fail_rec(wf)

CHECKERS = {k: _expected_render for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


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
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: workflow must match the memo Subject row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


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
