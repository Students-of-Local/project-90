#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "USPTO / EPO patent text/XML to CPC classes, dates & claim tree JSON": "std-patent-biblio-claims-extract",
    "Payroll register report text to balanced gross-to-net employee CSV": "std-payroll-register-gross-net",
    "PDF outline / page-label text dump to monotonic TOC tree JSON": "std-pdf-bookmark-outline-extract",
    "MEDLINE/PubMed .nbib tagged text (PMID/TI/AU/MH) to citation JSON": "std-pubmed-medline-nbib-extract",
    "Podcast RSS XML (itunes:/podcast:) to episode duration & MP3 JSON": "std-rss-podcast-itunes-extract",
    "SEC EDGAR Form 13F informationTable XML to CUSIP-checked holdings CSV": "std-sec-13f-holdings-xml-extract",
    "10-K/10-Q balance sheet & cash flow text to balanced JSON": "std-sec-edgar-xbrl-table-extract",
    "STEP ISO-10303-21 / IFC BIM header & entity dump to unit & count JSON": "std-step-ifc-entity-count-extract",
    "ASCII/binary STL & OBJ 3D mesh dump to triangle count, bbox & edge check": "std-stl-obj-mesh-header-extract",
    "systemd Journal Export Format stream to typed structured JSONL": "std-systemd-journal-export-parse",
    "Unstructured text to Markdown/CSV/JSON table": "table-convert",
    "Raw METAR/sensor log text to SI-unit weather CSV": "weather-station-csv",
    "Messy CSV/JSONL folder to unified typed schema map": "dataset-schema-audit",
    "Photo EXIF metadata dump to chronological event-album plan": "exif-album-cluster",
    "Browser history JSONL rolled up by eTLD+1 domain & canonical URL": "std-browser-history-domain-rollup",
    "Ebook metadata.opf XML dump audited for ISBN-13, author_sort & series": "std-calibre-metadata-opf-lint",
    "Multi-host crontab & systemd timer inventory checked for herd overlap": "std-cron-crontab-inventory-audit",
    "Large CSV/JSONL dataset split spec into balanced hash/range shards": "std-csv-shard-split-recombine",
    "MLCommons Croissant croissant.json dataset metadata validator": "std-dataset-card-croissant-lint",
    "Container image layer file lists audited for .wh.* shadows & dupes": "std-docker-layer-tar-bloat-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "std-patent-biblio-claims-extract": ('pub_no', 'cpc_codes', 'claims_n'),
    "std-payroll-register-gross-net": ('gross', 'deduct', 'tax', 'net'),
    "std-pdf-bookmark-outline-extract": ('pages', 'depths'),
    "std-pubmed-medline-nbib-extract": ('pmid', 'authors', 'mesh_terms'),
    "std-rss-podcast-itunes-extract": ('guid', 'dur_str', 'bytes_len'),
    "std-sec-13f-holdings-xml-extract": ('cusip', 'shares', 'val_k'),
    "std-sec-edgar-xbrl-table-extract": ('assets', 'liab', 'equity'),
    "std-step-ifc-entity-count-extract": ('schema', 'unit', 'refs_n', 'dangling'),
    "std-stl-obj-mesh-header-extract": ('verts', 'tris', 'open_edges'),
    "std-systemd-journal-export-parse": ('unit', 'prio', 'msg'),
    "table-convert": ('headers', 'rows_n'),
    "weather-station-csv": ('station', 'temp_c', 'hpa'),
    "dataset-schema-audit": ('cols_a', 'cols_b'),
    "exif-album-cluster": ('dates', 'city'),
    "std-browser-history-domain-rollup": ('urls', 'visits'),
    "std-calibre-metadata-opf-lint": ('isbn13', 'author_sort'),
    "std-cron-crontab-inventory-audit": ('mins', 'hosts_n'),
    "std-csv-shard-split-recombine": ('total_rows', 'shards_n'),
    "std-dataset-card-croissant-lint": ('sha_ok', 'has_recordset'),
    "std-docker-layer-tar-bloat-audit": ('layer_kb', 'whiteout_n'),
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



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "std-patent-biblio-claims-extract":
        pn, cpc, cn = f["pub_no"], _tok_pipe(f["cpc_codes"]), f["claims_n"]
        if not _str_ok(pn) or not cpc or type(cn) is not int or cn <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pub_no": pn.strip(), "cpc_n": len(cpc), "claims_n": cn}
    if wf == "std-payroll-register-gross-net":
        g, d, t, n = f["gross"], f["deduct"], f["tax"], f["net"]
        if any(type(v) is not int or v < 0 for v in (g, d, t, n)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "calc_net": g - d - t, "balanced": (g - d - t) == n}
    if wf == "std-pdf-bookmark-outline-extract":
        ps, ds = _num_pipe(f["pages"]), _num_pipe(f["depths"])
        if not ps or not ds or len(ps) != len(ds):
            return _fail_rec(wf)
        ok_p = ps == sorted(ps) and all(v >= 1 for v in ps)
        ok_d = all(ds[i] - ds[i - 1] <= 1 for i in range(1, len(ds)))
        return {"task_id": wf, "status": "valid", "toc_ok": ok_p and ok_d, "entries": len(ps)}
    if wf == "std-pubmed-medline-nbib-extract":
        pm, au, mh = f["pmid"], _tok_pipe(f["authors"]), _tok_pipe(f["mesh_terms"])
        if not _str_ok(pm) or not _ascii_int(pm.strip()) or not au or not mh:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pmid": pm.strip(), "author_n": len(au), "mesh_n": len(mh)}
    if wf == "std-rss-podcast-itunes-extract":
        gu, dr, bl = f["guid"], f["dur_str"], f["bytes_len"]
        if not _str_ok(gu) or not _str_ok(dr) or type(bl) is not int or bl <= 0:
            return _fail_rec(wf)
        seg = dr.strip().split(":")
        if not all(_ascii_int(x) for x in seg):
            return _fail_rec(wf)
        tot = sum(int(x) * (60 ** i) for i, x in enumerate(reversed(seg)))
        return {"task_id": wf, "status": "valid", "guid": gu.strip(), "dur_sec": tot, "bytes_len": bl}
    if wf == "std-sec-13f-holdings-xml-extract":
        cu, sh, vk = f["cusip"], f["shares"], f["val_k"]
        if not _str_ok(cu) or type(sh) is not int or type(vk) is not int or sh < 0 or vk < 0:
            return _fail_rec(wf)
        c0 = cu.strip()
        return {"task_id": wf, "status": "valid", "cusip_len_ok": len(c0) == 9 and c0.isalnum(), "val_k": vk}
    if wf == "std-sec-edgar-xbrl-table-extract":
        a, l, e = f["assets"], f["liab"], f["equity"]
        if any(type(v) is not int for v in (a, l, e)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "diff": a - (l + e), "balanced": a == l + e}
    if wf == "std-step-ifc-entity-count-extract":
        sc, un, rn, dn = f["schema"], f["unit"], f["refs_n"], f["dangling"]
        if not _str_ok(sc) or not _str_ok(un) or type(rn) is not int or type(dn) is not int or rn < 0 or dn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "schema": sc.strip(), "unit": un.strip(), "clean": dn == 0}
    if wf == "std-stl-obj-mesh-header-extract":
        vs, ts, oe = f["verts"], f["tris"], f["open_edges"]
        if any(type(v) is not int or v < 0 for v in (vs, ts, oe)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "tris": ts, "watertight": oe == 0}
    if wf == "std-systemd-journal-export-parse":
        un, pr, ms = f["unit"], f["prio"], f["msg"]
        if not _str_ok(un) or type(pr) is not int or not (0 <= pr <= 7) or not _str_ok(ms):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unit": un.strip(), "prio": pr, "alert": pr <= 3}
    if wf == "table-convert":
        hs, rn = _tok_pipe(f["headers"]), f["rows_n"]
        if not hs or type(rn) is not int or rn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cols_n": len(hs), "rows_n": rn}
    if wf == "weather-station-csv":
        st, tc, hp = f["station"], f["temp_c"], f["hpa"]
        if not _str_ok(st) or type(tc) is not int or type(hp) is not int or not (-90 <= tc <= 65) or not (850 <= hp <= 1100):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "station": st.strip().upper(), "temp_c": tc, "hpa": hp}
    if wf == "dataset-schema-audit":
        a, b = _tok_pipe(f["cols_a"]), _tok_pipe(f["cols_b"])
        if not a or not b:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unified_n": len(set(a) | set(b)), "shared_n": len(set(a) & set(b))}
    if wf == "exif-album-cluster":
        ds, ct = _tok_pipe(f["dates"]), f["city"]
        if not ds or not _str_ok(ct):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "album_city": ct.strip(), "span_days": len(set(ds))}
    if wf == "std-browser-history-domain-rollup":
        us, vs = _tok_pipe(f["urls"]), f["visits"]
        if not us or type(vs) is not int or vs < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "domains_n": len({u.split("/")[0].lower() for u in us}), "visits": vs}
    if wf == "std-calibre-metadata-opf-lint":
        ib, aus = f["isbn13"], f["author_sort"]
        if not _str_ok(ib) or not _str_ok(aus):
            return _fail_rec(wf)
        dg = ib.replace("-", "").strip()
        return {"task_id": wf, "status": "valid", "isbn_fmt_ok": len(dg) == 13 and _ascii_int(dg), "sort_ok": "," in aus}
    if wf == "std-cron-crontab-inventory-audit":
        ms, hn = _num_pipe(f["mins"]), f["hosts_n"]
        if not ms or type(hn) is not int or hn <= 0 or any(not (0 <= v <= 59) for v in ms):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "herd_risk": (0 in ms) and hn >= 2, "jobs_n": len(ms)}
    if wf == "std-csv-shard-split-recombine":
        tr, sn = f["total_rows"], f["shards_n"]
        if type(tr) is not int or type(sn) is not int or tr < 0 or sn <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "per_shard": tr // sn, "remainder": tr % sn}
    if wf == "std-dataset-card-croissant-lint":
        so, hr = f["sha_ok"], f["has_recordset"]
        if type(so) is not bool or type(hr) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "croissant_ok": so and hr}
    if wf == "std-docker-layer-tar-bloat-audit":
        lk, wn = f["layer_kb"], f["whiteout_n"]
        if type(lk) is not int or type(wn) is not int or lk < 0 or wn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "layer_kb": lk, "bloat_flag": wn > 0}
    return _fail_rec(wf)

CHECKERS = {k: _expected for k in REQ_SCHEMA}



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
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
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
