#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Small Parquet object inventory grouped into 128-256MB compaction plan": "std-parquet-file-compaction-plan",
    "Redacted otpauth://totp metadata audited for issuer, alg & digits": "std-password-vault-totp-uri-lint",
    "Ungeotagged photo UTC times + GPX tracklog interpolated to EXIF GPS": "std-photo-burst-gps-geotag-join",
    "Podcast RSS episodes vs local MP3 tree to missing-download manifest": "std-podcast-feed-archive-plan",
    "Workspace file tree compared against canonical template manifest JSON": "std-project-scaffold-manifest-diff",
    "Receipt metadata + messy PDFs mapped to collision-free rename plan": "std-receipt-pdf-folder-renamer",
    "Research Object Crate ro-crate-metadata.json JSON-LD validator": "std-ro-crate-metadata-validate",
    "File SHA-1/CRC32 hash list matched against Logiqx No-Intro XML DAT": "std-rom-no-intro-dat-audit",
    "rsync --itemize-changes output summarized into add/update/delete plan": "std-rsync-dryrun-delta-summarize",
    "S3 object inventory CSV to lifecycle tiering & exact GB-month savings": "std-s3-lifecycle-storage-tier",
    "Kafka topic inventory + Schema Registry subjects audited for parity": "std-schema-registry-topic-map",
    "Spreadsheet formula & sheet metadata dump audited for #REF!/cycles": "std-spreadsheet-workbook-audit",
    "Timestamped backup filenames to GFS daily/weekly/monthly prune plan": "std-sqlite-backup-retention-plan",
    "POSIX symlink tree dump audited for dangling targets & cycles": "std-symlink-dangling-cycle-audit",
    "Code enum definitions vs data-dictionary Markdown table sync audit": "std-tabular-dictionary-code-sync",
    "POSIX ustar/PAX tar member dump audited for links, modes & byte sums": "std-tar-ustar-pax-header-audit",
    "Personal/business tax PDF metadata sorted into IRS form-year tree": "std-tax-year-document-index",
    "terraform.tfstate resources vs cloud inventory to drift & orphan plan": "std-terraform-state-orphan-audit",
    "Flat transaction CSV + pivot spec to verified crosstab table": "csv-pivot-crosstab",
    "Sensitive CSV to format-preserving anonymized CSV": "csv-synthetic-mask",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "std-parquet-file-compaction-plan": ('sizes_mb',),
    "std-password-vault-totp-uri-lint": ('alg', 'digits', 'has_issuer'),
    "std-photo-burst-gps-geotag-join": ('photo_ts', 'gpx_start', 'gpx_end'),
    "std-podcast-feed-archive-plan": ('rss_eps', 'local_eps'),
    "std-project-scaffold-manifest-diff": ('actual', 'template'),
    "std-receipt-pdf-folder-renamer": ('date', 'vendor', 'amount_c'),
    "std-ro-crate-metadata-validate": ('has_ctx', 'has_root', 'parts_n'),
    "std-rom-no-intro-dat-audit": ('file_crc', 'dat_crcs'),
    "std-rsync-dryrun-delta-summarize": ('flags',),
    "std-s3-lifecycle-storage-tier": ('gb', 'age_days'),
    "std-schema-registry-topic-map": ('topics', 'subjects'),
    "std-spreadsheet-workbook-audit": ('refs', 'has_cycle'),
    "std-sqlite-backup-retention-plan": ('backups', 'keep_n'),
    "std-symlink-dangling-cycle-audit": ('links',),
    "std-tabular-dictionary-code-sync": ('enums', 'dict_rows'),
    "std-tar-ustar-pax-header-audit": ('sizes', 'mode'),
    "std-tax-year-document-index": ('form', 'year'),
    "std-terraform-state-orphan-audit": ('state_ids', 'cloud_ids'),
    "csv-pivot-crosstab": ('rows',),
    "csv-synthetic-mask": ('vals',),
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
    if wf == "std-parquet-file-compaction-plan":
        sz = _num_pipe(f["sizes_mb"], signed=False)
        if not sz: return _fail_rec(wf)
        tot = sum(sz)
        return {"task_id": wf, "status": "valid", "small_files": sum(1 for x in sz if x < 128), "target_groups": max(1, (tot + 191) // 192), "total_mb": tot}
    if wf == "std-password-vault-totp-uri-lint":
        alg, dig, hi = f["alg"], f["digits"], f["has_issuer"]
        if not _str_ok(alg) or type(dig) is not int or type(hi) is not bool: return _fail_rec(wf)
        an = alg.strip().upper()
        return {"task_id": wf, "status": "valid", "alg_norm": an, "uri_ok": an in ("SHA1", "SHA256", "SHA512") and dig in (6, 8) and hi}
    if wf == "std-photo-burst-gps-geotag-join":
        pt, gs, ge = f["photo_ts"], f["gpx_start"], f["gpx_end"]
        if type(pt) is not int or type(gs) is not int or type(ge) is not int or ge < gs: return _fail_rec(wf)
        ir = gs <= pt <= ge
        return {"task_id": wf, "status": "valid", "matched": ir, "interp_pct": ((pt - gs) * 100) // (ge - gs) if (ir and ge > gs) else (100 if ir else -1)}
    if wf == "std-podcast-feed-archive-plan":
        rs, lc = _tok_pipe(f["rss_eps"]), _tok_pipe(f["local_eps"])
        if not rs or lc is None: return _fail_rec(wf)
        ms = sorted(set(rs) - set(lc))
        return {"task_id": wf, "status": "valid", "missing_n": len(ms), "first_miss": ms[0] if ms else "none"}
    if wf == "std-project-scaffold-manifest-diff":
        ac, tp = _tok_pipe(f["actual"]), _tok_pipe(f["template"])
        if not ac or not tp: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_paths": len(set(tp) - set(ac)), "extra_paths": len(set(ac) - set(tp))}
    if wf == "std-receipt-pdf-folder-renamer":
        dt, vn, am = f["date"], f["vendor"], f["amount_c"]
        if not _str_ok(dt) or not _str_ok(vn) or type(am) is not int or am < 0: return _fail_rec(wf)
        sl = "".join(c.lower() if c.isalnum() else "-" for c in vn.strip()).strip("-")
        return {"task_id": wf, "status": "valid", "filename": f"{dt.strip()}_{sl}_{am}.pdf"}
    if wf == "std-ro-crate-metadata-validate":
        hc, hr, pn = f["has_ctx"], f["has_root"], f["parts_n"]
        if type(hc) is not bool or type(hr) is not bool or type(pn) is not int or pn < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "crate_valid": hc and hr and pn > 0, "parts_n": pn}
    if wf == "std-rom-no-intro-dat-audit":
        fc, dc = f["file_crc"], _tok_pipe(f["dat_crcs"])
        if not _str_ok(fc) or not dc: return _fail_rec(wf)
        nm = fc.strip().lower()
        if len(nm) != 8 or any(c not in "0123456789abcdef" for c in nm): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "crc_match": nm in {x.lower() for x in dc}}
    if wf == "std-rsync-dryrun-delta-summarize":
        fl = _tok_pipe(f["flags"])
        if not fl: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "add_n": sum(1 for x in fl if x == "add"), "upd_n": sum(1 for x in fl if x == "upd"), "del_n": sum(1 for x in fl if x == "del")}
    if wf == "std-s3-lifecycle-storage-tier":
        gb, ag = f["gb"], f["age_days"]
        if type(gb) is not int or type(ag) is not int or gb < 0 or ag < 0: return _fail_rec(wf)
        tr = "deep" if ag >= 180 else ("glacier" if ag >= 90 else ("ia" if ag >= 30 else "standard"))
        return {"task_id": wf, "status": "valid", "tier": tr, "tier_gb": gb}
    if wf == "std-schema-registry-topic-map":
        tp, sb = _tok_pipe(f["topics"]), _tok_pipe(f["subjects"])
        if not tp or sb is None: return _fail_rec(wf)
        ms = [t for t in tp if f"{t}-value" not in sb]
        return {"task_id": wf, "status": "valid", "unmapped_n": len(ms), "parity_ok": not ms}
    if wf == "std-spreadsheet-workbook-audit":
        rf, cy = _tok_pipe(f["refs"]), f["has_cycle"]
        if not rf or type(cy) is not bool: return _fail_rec(wf)
        bad = sum(1 for x in rf if "#REF!" in x)
        return {"task_id": wf, "status": "valid", "ref_errors": bad, "workbook_ok": bad == 0 and not cy}
    if wf == "std-sqlite-backup-retention-plan":
        bks, kn = _tok_pipe(f["backups"]), f["keep_n"]
        if not bks or type(kn) is not int or kn < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "keep_count": min(len(bks), kn), "prune_count": max(0, len(bks) - kn)}
    if wf == "std-symlink-dangling-cycle-audit":
        ls = _tok_pipe(f["links"])
        if not ls: return _fail_rec(wf)
        mp = {}
        for p in ls:
            if ">" not in p: return _fail_rec(wf)
            a, b = p.split(">", 1); mp[a.strip()] = b.strip()
        cyc = False
        for st in mp:
            seen, cur = set(), st
            while cur in mp:
                if cur in seen: cyc = True; break
                seen.add(cur); cur = mp[cur]
        return {"task_id": wf, "status": "valid", "link_count": len(mp), "dangling_n": sum(1 for v in mp.values() if v.endswith("!")), "has_cycle": cyc}
    if wf == "std-tabular-dictionary-code-sync":
        en, dr = _tok_pipe(f["enums"]), _tok_pipe(f["dict_rows"])
        if not en or dr is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_docs": len(set(en) - set(dr)), "stale_docs": len(set(dr) - set(en))}
    if wf == "std-tar-ustar-pax-header-audit":
        sz, md = _num_pipe(f["sizes"], signed=False), f["mode"]
        if not sz or not _str_ok(md) or any(c not in "01234567" for c in md.strip()): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "total_bytes": sum(sz), "member_n": len(sz), "world_write": md.strip()[-1] in ("2", "3", "6", "7")}
    if wf == "std-tax-year-document-index":
        fm, yr = f["form"], f["year"]
        if not _str_ok(fm) or type(yr) is not int or yr < 1990 or yr > 2100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dest_path": f"{yr}/{fm.strip().upper()}"}
    if wf == "std-terraform-state-orphan-audit":
        st, cl = _tok_pipe(f["state_ids"]), _tok_pipe(f["cloud_ids"])
        if not st or cl is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "drift_missing": len(set(st) - set(cl)), "orphan_cloud": len(set(cl) - set(st))}
    if wf == "csv-pivot-crosstab":
        rs = _tok_pipe(f["rows"])
        if not rs: return _fail_rec(wf)
        acc = {}
        for r in rs:
            if ":" not in r: return _fail_rec(wf)
            k, v = r.split(":", 1)
            if not _ascii_int(v.strip(), signed=True): return _fail_rec(wf)
            acc[k.strip()] = acc.get(k.strip(), 0) + int(v.strip())
        return {"task_id": wf, "status": "valid", "buckets": len(acc), "grand_total": sum(acc.values())}
    vs = _tok_pipe(f["vals"])
    if not vs: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "masked_join": "|".join(f"***{v[-4:]}" if len(v) > 4 else "****" for v in vs)}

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
                return [f'FIX: The memo has ZERO "- " bullet lines! Delete "{k}" and emit empty fields: {{}}.'] if not bullets else [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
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
