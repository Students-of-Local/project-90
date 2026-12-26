#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Plain-text bank statement to balance-reconciled CSV": "bank-statement-csv",
    "Dirty CSV cleanup & schema normalization": "csv-normalize",
    "Duplicate row cluster plan from JSON/CSV": "dedupe-records",
    "Conference/attendee email text to badge & dietary CSV": "event-badge-extract",
    "BAI2 bank cash-management statement (01/02/03/16/49/98/99) to CSV": "std-bai2-bank-cash-extract",
    "Engineering BOM text dump to hierarchical ref-des-verified BOM JSON": "std-bill-of-materials-csv-extract",
    "CVE 5.0 / OSV / GHSA JSON advisories to normalized vulnerability CSV": "std-cve-nvd-advisory-extract",
    "ExifTool metadata dump to ISO UTC, decimal GPS & IPTC rights JSON": "std-exif-xmp-iptc-photo-extract",
    "ffprobe JSON dump to codec, rational FPS, DAR/SAR & bitrate summary": "std-ffprobe-media-stream-extract",
    "git log --numstat output to per-author & directory churn summary JSON": "std-git-blame-commit-stats-extract",
    ".ics VEVENT export to attendee PARTSTAT RSVP & organizer JSON": "std-ical-ics-attendee-rsvp-extract",
    "ID3v2 / VorbisComment / MP4 audio tag dumps to ISRC discography JSON": "std-id3v2-flac-vorbis-tag-extract",
    "PubMed Central JATS XML article to ORCID, affiliation & ref JSON": "std-jats-xml-article-extract",
    "Kubernetes API audit JSONL to verb, user, RBAC & 4xx/5xx summary": "std-k8s-audit-event-extract",
    "KiCad schematic netlist & pos file to grouped BOM + CPL centroid CSV": "std-kicad-bom-cpl-extract",
    "Markdown docs with YAML/TOML frontmatter & pipe tables to JSON": "std-markdown-frontmatter-table-extract",
    "Recorded property deed & assessor text to APN, legal & price JSON": "std-municipal-parcel-deed-extract",
    "Nginx nginx.conf server & location blocks to structured routing JSON": "std-nginx-server-block-extract",
    "NMEA-0183 GPS sentences ($GPGGA/$GPRMC) to XOR-checked WGS84 JSONL": "std-nmea0183-ais-sentence-extract",
    "package-lock.json / Cargo.lock / poetry.lock to PURL & hash inventory": "std-package-lock-purl-extract",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "bank-statement-csv": ('opening_cents', 'delta_cents', 'closing_cents'),
    "csv-normalize": ('cols', 'date_fmt'),
    "dedupe-records": ('keys', 'merge_rule'),
    "event-badge-extract": ('full_name', 'tier', 'diet'),
    "std-bai2-bank-cash-extract": ('rec_codes', 'ctrl_sum', 'tx_sum'),
    "std-bill-of-materials-csv-extract": ('mpn', 'qty', 'refs'),
    "std-cve-nvd-advisory-extract": ('cve_id', 'cvss_x10', 'fixed_ver'),
    "std-exif-xmp-iptc-photo-extract": ('lat_milli', 'hemi', 'offset_min'),
    "std-ffprobe-media-stream-extract": ('fps_num', 'fps_den', 'width'),
    "std-git-blame-commit-stats-extract": ('added', 'deleted', 'bin_cnt'),
    "std-ical-ics-attendee-rsvp-extract": ('uid', 'rsvps'),
    "std-id3v2-flac-vorbis-tag-extract": ('isrc', 'track_no', 'gain_db10'),
    "std-jats-xml-article-extract": ('pmid', 'orcid_ok', 'ref_cnt'),
    "std-k8s-audit-event-extract": ('verb', 'resource', 'http_code'),
    "std-kicad-bom-cpl-extract": ('footprint', 'refs', 'side'),
    "std-markdown-frontmatter-table-extract": ('fm_fmt', 'cols', 'row_cnt'),
    "std-municipal-parcel-deed-extract": ('apn', 'price_usd', 'acres_x100'),
    "std-nginx-server-block-extract": ('server_name', 'listen_port', 'tls_on'),
    "std-nmea0183-ais-sentence-extract": ('talker', 'xor_ok', 'fix_q'),
    "std-package-lock-purl-extract": ('eco', 'pkg', 'ver'),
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



def _expected_render(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    def parts(v: Any) -> list[str] | None:
        if not ok(v): return None
        ps = [p.strip() for p in v.split("|")]
        return ps if ps and all(ps) else None
    def pos_digits(v: str) -> bool:
        return bool(v) and all("0" <= c <= "9" for c in v)
    if wf == "bank-statement-csv":
        if type(f["opening_cents"]) is not int or type(f["delta_cents"]) is not int or type(f["closing_cents"]) is not int: return bad
        ec = f["opening_cents"] + f["delta_cents"]
        return {"task_id": wf, "status": "valid", "expected_closing": ec, "balanced": ec == f["closing_cents"]}
    if wf == "csv-normalize":
        ps = parts(f["cols"])
        if not ps or f["date_fmt"] not in ("iso", "us", "eu"): return bad
        return {"task_id": wf, "status": "valid", "canon_cols": ",".join(p.lower().replace(" ", "_") for p in ps), "date_schema": f["date_fmt"]}
    if wf == "dedupe-records":
        ps = parts(f["keys"])
        if not ps or f["merge_rule"] not in ("first", "latest", "longest"): return bad
        return {"task_id": wf, "status": "valid", "match_keys": ",".join(sorted({p.lower() for p in ps})), "strategy": f["merge_rule"]}
    if wf == "event-badge-extract":
        if not ok(f["full_name"]) or f["tier"] not in ("vip", "speaker", "general") or f["diet"] not in ("none", "vegan", "gf", "halal"): return bad
        return {"task_id": wf, "status": "valid", "badge_name": f["full_name"].strip().title(), "tier": f["tier"], "diet": f["diet"]}
    if wf == "std-bai2-bank-cash-extract":
        ps = parts(f["rec_codes"])
        cs, ts = f["ctrl_sum"], f["tx_sum"]
        if not ps or type(cs) is not int or type(ts) is not int or cs < 0 or ts < 0: return bad
        return {"task_id": wf, "status": "valid", "has_trailer": "99" in ps, "ctrl_match": cs == ts}
    if wf == "std-bill-of-materials-csv-extract":
        ps = parts(f["refs"])
        if not ok(f["mpn"]) or type(f["qty"]) is not int or f["qty"] <= 0 or not ps: return bad
        return {"task_id": wf, "status": "valid", "mpn": f["mpn"].strip().upper(), "ref_count": len(ps), "qty_ok": len(ps) == f["qty"]}
    if wf == "std-cve-nvd-advisory-extract":
        cid, sc, fv = f["cve_id"], f["cvss_x10"], f["fixed_ver"]
        if not ok(cid) or not cid.upper().startswith(("CVE-", "GHSA-")) or type(sc) is not int or not (0 <= sc <= 100) or not ok(fv): return bad
        sv = "critical" if sc >= 90 else ("high" if sc >= 70 else ("medium" if sc >= 40 else "low"))
        return {"task_id": wf, "status": "valid", "advisory": cid.upper(), "severity": sv, "fixed_ver": fv.strip()}
    if wf == "std-exif-xmp-iptc-photo-extract":
        lt, hm, of = f["lat_milli"], f["hemi"], f["offset_min"]
        if type(lt) is not int or lt < 0 or lt > 90000 or hm not in ("N", "S") or type(of) is not int or abs(of) > 840: return bad
        return {"task_id": wf, "status": "valid", "signed_lat_milli": lt if hm == "N" else -lt, "utc_offset_min": of}
    if wf == "std-ffprobe-media-stream-extract":
        fn, fd, w = f["fps_num"], f["fps_den"], f["width"]
        if type(fn) is not int or type(fd) is not int or type(w) is not int or fn <= 0 or fd <= 0 or w <= 0: return bad
        return {"task_id": wf, "status": "valid", "fps_x10": (fn * 10) // fd, "is_uhd": w >= 3840}
    if wf == "std-git-blame-commit-stats-extract":
        ad, dl, bc = f["added"], f["deleted"], f["bin_cnt"]
        if type(ad) is not int or type(dl) is not int or type(bc) is not int or ad < 0 or dl < 0 or bc < 0: return bad
        return {"task_id": wf, "status": "valid", "net_loc": ad - dl, "has_binary": bc > 0}
    if wf == "std-ical-ics-attendee-rsvp-extract":
        ps = parts(f["rsvps"])
        if not ok(f["uid"]) or not ps: return bad
        up = [x.upper() for x in ps]
        if any(x not in ("ACCEPTED", "DECLINED", "TENTATIVE") for x in up): return bad
        return {"task_id": wf, "status": "valid", "uid": f["uid"].strip(), "accepted_cnt": up.count("ACCEPTED"), "declined_cnt": up.count("DECLINED")}
    if wf == "std-id3v2-flac-vorbis-tag-extract":
        ir, tn, gn = f["isrc"], f["track_no"], f["gain_db10"]
        if not ok(ir) or len(ir.replace("-", "")) != 12 or type(tn) is not int or tn <= 0 or type(gn) is not int: return bad
        return {"task_id": wf, "status": "valid", "isrc_norm": ir.replace("-", "").upper(), "track_no": tn, "attenuate": gn < 0}
    if wf == "std-jats-xml-article-extract":
        pm, oo, rc = f["pmid"], f["orcid_ok"], f["ref_cnt"]
        if not ok(pm) or not pos_digits(pm) or type(oo) is not bool or type(rc) is not int or rc < 0: return bad
        return {"task_id": wf, "status": "valid", "pmid": pm, "orcid_verified": oo, "ref_count": rc}
    if wf == "std-k8s-audit-event-extract":
        vb, rs, hc = f["verb"], f["resource"], f["http_code"]
        if not ok(vb) or not ok(rs) or type(hc) is not int or not (100 <= hc <= 599): return bad
        denied = hc in (401, 403)
        return {"task_id": wf, "status": "valid", "auth_denied": denied, "flag_secret_read": rs.strip().lower() == "secrets" and not denied}
    if wf == "std-kicad-bom-cpl-extract":
        ps = parts(f["refs"])
        if not ok(f["footprint"]) or not ps or f["side"] not in ("top", "bottom"): return bad
        return {"task_id": wf, "status": "valid", "footprint": f["footprint"].strip(), "grouped_qty": len(ps), "layer": f["side"]}
    if wf == "std-markdown-frontmatter-table-extract":
        ps = parts(f["cols"])
        if f["fm_fmt"] not in ("yaml", "toml", "none") or not ps or type(f["row_cnt"]) is not int or f["row_cnt"] < 0: return bad
        return {"task_id": wf, "status": "valid", "frontmatter": f["fm_fmt"], "col_count": len(ps), "row_count": f["row_cnt"]}
    if wf == "std-municipal-parcel-deed-extract":
        ap, pr, ac = f["apn"], f["price_usd"], f["acres_x100"]
        if not ok(ap) or type(pr) is not int or pr <= 0 or type(ac) is not int or ac <= 0: return bad
        return {"task_id": wf, "status": "valid", "apn": ap.strip().upper(), "usd_per_acre": (pr * 100) // ac}
    if wf == "std-nginx-server-block-extract":
        sn, lp, tl = f["server_name"], f["listen_port"], f["tls_on"]
        if not ok(sn) or type(lp) is not int or not (1 <= lp <= 65535) or type(tl) is not bool: return bad
        return {"task_id": wf, "status": "valid", "vhost": sn.strip().lower(), "scheme": "https" if tl else "http", "port": lp}
    if wf == "std-nmea0183-ais-sentence-extract":
        tk, xk, fq = f["talker"], f["xor_ok"], f["fix_q"]
        if tk not in ("GPGGA", "GPRMC", "GNGGA") or type(xk) is not bool or type(fq) is not int or not (0 <= fq <= 5): return bad
        return {"task_id": wf, "status": "valid", "sentence": tk, "usable_fix": xk and fq >= 1}
    if wf == "std-package-lock-purl-extract":
        ec, pk, vr = f["eco"], f["pkg"], f["ver"]
        if ec not in ("npm", "cargo", "pypi") or not ok(pk) or not ok(vr): return bad
        return {"task_id": wf, "status": "valid", "purl": f"pkg:{ec}/{pk.strip().lower()}@{vr.strip()}"}
    return bad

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
