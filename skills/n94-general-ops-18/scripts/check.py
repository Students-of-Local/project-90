#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-18 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Prepare and distribute health education materials": "onet-20236-prepare-distribute-health-education-reports",
    "Design and administer training programs for new employees and continuing education for existing employees": "onet-20237-design-administer-training-programs-new",
    "Organize or engage in interfaith, community, civic, educational": "onet-20749-organize-engage-interfaith-community-civic",
    "Maintain case history records and prepare reports": "onet-237-maintain-case-history-records-prepare",
    "Stage audio/lighting gear watt list to 20A circuit allocation plan": "event-av-power-load-check",
    "Rafting/zipline/guided-tour daily bookings CSV to guide ratio & waiver gate": "gov-trv-tour-guide-ratio-waiver",
    "Wedding/gala vendor contracts (florist, DJ, baker, photo) to load-in & pay .ics": "gov-trv-wedding-vendor-loadin-ics",
    "Restaurant wine-cellar bin-count CSV + POS bottle sales to par reorder & audit": "gov-trv-wine-cellar-par-corkage",
    "Guest list + table caps + keep-together/apart rules to valid seating CSV": "seating-table-assign-check",
    "Airbnb/VRBO payout CSV to gross, host-fee, cleaning & occupancy-tax tie": "str-airbnb-payout-tax",
    "Short-term rental booking CSV to same-day turnover cleaning .ics pack": "str-cleaner-turnover-ics",
    "Paper/blog benchmark text to normalized CSV": "benchmark-table-parse",
    "HTTP status check CSV to broken/redirected link repair plan": "bookmark-link-rot-triage",
    "GitHub repo API JSON to structured adoption & maintenance scorecard": "github-repo-health-card",
    "Raw HTML head to SEO/OG/JSON-LD audit JSON": "html-metadata-extract",
    "HTML JSON-LD blocks to Schema.org required-property audit": "jsonld-schema-validate",
    "Raw DOI list + CrossRef JSON payloads to valid, deduplicated BibTeX": "ops-web-doi-crossref-bibtex-sync",
    "Exported HN/Lobsters bookmark JSONL to deduplicated topic archive MD": "ops-web-hackernews-archive-index",
    "Municipal CKAN/Socrata metadata JSON to stale-refresh & license audit": "ops-web-open-data-ckan-catalog",
    "OSM GeoJSON feature export to winding order, WGS84 bounds & tag audit": "ops-web-osm-geojson-bbox-clip",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "onet-20236-prepare-distribute-health-education-reports": ('topic', 'copies_n'),
    "onet-20237-design-administer-training-programs-new": ('modules_n', 'hours_ea'),
    "onet-20749-organize-engage-interfaith-community-civic": ('event_name', 'guests_n'),
    "onet-237-maintain-case-history-records-prepare": ('case_id', 'entries_n'),
    "event-av-power-load-check": ('watts',),
    "gov-trv-tour-guide-ratio-waiver": ('guests', 'guides', 'max_ratio'),
    "gov-trv-wedding-vendor-loadin-ics": ('vendors', 'overlaps'),
    "gov-trv-wine-cellar-par-corkage": ('beg', 'recv', 'sold', 'brk', 'end'),
    "seating-table-assign-check": ('seated', 'cap'),
    "str-airbnb-payout-tax": ('gross', 'clean', 'fee', 'tax'),
    "str-cleaner-turnover-ics": ('gap_hr', 'overlap'),
    "benchmark-table-parse": ('models', 'best_idx'),
    "bookmark-link-rot-triage": ('code',),
    "github-repo-health-card": ('open_i', 'closed_i', 'days_push'),
    "html-metadata-extract": ('has_title', 'has_og', 'has_canon'),
    "jsonld-schema-validate": ('schema_type', 'has_name'),
    "ops-web-doi-crossref-bibtex-sync": ('dois',),
    "ops-web-hackernews-archive-index": ('urls', 'points'),
    "ops-web-open-data-ckan-catalog": ('has_lic', 'age_days'),
    "ops-web-osm-geojson-bbox-clip": ('lon', 'lat', 'closed'),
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
    if wf == "onet-20236-prepare-distribute-health-education-reports":
        tp, cn = f["topic"], f["copies_n"]
        if not _str_ok(tp) or type(cn) is not int or cn <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "topic": tp.strip(), "copies_n": cn}
    if wf == "onet-20237-design-administer-training-programs-new":
        mn, hr = f["modules_n"], f["hours_ea"]
        if type(mn) is not int or type(hr) is not int or mn <= 0 or hr <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "total_hr": mn * hr}
    if wf == "onet-20749-organize-engage-interfaith-community-civic":
        ev, gn = f["event_name"], f["guests_n"]
        if not _str_ok(ev) or type(gn) is not int or gn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "event_name": ev.strip(), "guests_n": gn}
    if wf == "onet-237-maintain-case-history-records-prepare":
        ci, en = f["case_id"], f["entries_n"]
        if not _str_ok(ci) or type(en) is not int or en < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "case_id": ci.strip(), "entries_n": en}
    if wf == "event-av-power-load-check":
        ws = _num_pipe(f["watts"])
        if not ws or any(v <= 0 for v in ws):
            return _fail_rec(wf)
        t = sum(ws)
        return {"task_id": wf, "status": "valid", "total_w": t, "circuits_n": (t + 1919) // 1920}
    if wf == "gov-trv-tour-guide-ratio-waiver":
        gs, gd, mr = f["guests"], f["guides"], f["max_ratio"]
        if any(type(v) is not int or v <= 0 for v in (gs, gd, mr)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ratio_ok": gs <= gd * mr}
    if wf == "gov-trv-wedding-vendor-loadin-ics":
        vs, ov = _tok_pipe(f["vendors"]), f["overlaps"]
        if not vs or type(ov) is not int or ov < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "vendor_n": len(vs), "schedule_ok": ov == 0}
    if wf == "gov-trv-wine-cellar-par-corkage":
        b, r, s, k, e = f["beg"], f["recv"], f["sold"], f["brk"], f["end"]
        if any(type(v) is not int or v < 0 for v in (b, r, s, k, e)):
            return _fail_rec(wf)
        c = b + r - s - k
        return {"task_id": wf, "status": "valid", "calc_end": c, "balanced": c == e}
    if wf == "seating-table-assign-check":
        st, cp = f["seated"], f["cap"]
        if type(st) is not int or type(cp) is not int or st < 0 or cp <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "seats_ok": st <= cp, "open_seats": max(0, cp - st)}
    if wf == "str-airbnb-payout-tax":
        gr, cl, fe, tx = f["gross"], f["clean"], f["fee"], f["tax"]
        if any(type(v) is not int or v < 0 for v in (gr, cl, fe, tx)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "payout": gr + cl - fe - tx}
    if wf == "str-cleaner-turnover-ics":
        gh, ov = f["gap_hr"], f["overlap"]
        if type(gh) is not int or gh < 0 or type(ov) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "tight": gh < 4, "valid_gap": not ov}
    if wf == "benchmark-table-parse":
        ms, bi = _tok_pipe(f["models"]), f["best_idx"]
        if not ms or type(bi) is not int or not (0 <= bi < len(ms)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "best_model": ms[bi], "models_n": len(ms)}
    if wf == "bookmark-link-rot-triage":
        cd = f["code"]
        if type(cd) is not int or not (100 <= cd <= 599):
            return _fail_rec(wf)
        a = "redirect" if cd in (301, 308) else ("dead" if cd in (404, 410) else ("retry" if cd in (429, 500, 502, 503) else "ok"))
        return {"task_id": wf, "status": "valid", "action": a}
    if wf == "github-repo-health-card":
        oi, ci, dp = f["open_i"], f["closed_i"], f["days_push"]
        if any(type(v) is not int or v < 0 for v in (oi, ci, dp)):
            return _fail_rec(wf)
        tt = oi + ci
        return {"task_id": wf, "status": "valid", "close_pct": (ci * 100) // tt if tt > 0 else 0, "active": dp <= 90}
    if wf == "html-metadata-extract":
        t, o, c = f["has_title"], f["has_og"], f["has_canon"]
        if any(type(v) is not bool for v in (t, o, c)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "seo_score": int(t) + int(o) + int(c)}
    if wf == "jsonld-schema-validate":
        st, hn = f["schema_type"], f["has_name"]
        if st not in ("Article", "Product", "FAQPage") or type(hn) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "schema_type": st, "req_ok": hn}
    if wf == "ops-web-doi-crossref-bibtex-sync":
        ds = _tok_pipe(f["dois"])
        if not ds:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "uniq_dois": len({d.lower() for d in ds})}
    if wf == "ops-web-hackernews-archive-index":
        us, pt = _tok_pipe(f["urls"]), f["points"]
        if not us or type(pt) is not int or pt < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "uniq_links": len(set(us)), "points": pt}
    if wf == "ops-web-open-data-ckan-catalog":
        hl, ad = f["has_lic"], f["age_days"]
        if type(hl) is not bool or type(ad) is not int or ad < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "stale": ad > 365, "ckan_ok": hl and ad <= 365}
    if wf == "ops-web-osm-geojson-bbox-clip":
        ln, lt, cl = f["lon"], f["lat"], f["closed"]
        if type(ln) is not int or type(lt) is not int or type(cl) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "wgs84_ok": (-180 <= ln <= 180) and (-90 <= lt <= 90), "closed": cl}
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
            if any(type(v) is str and '"' in v for v in obj.values()) and not any(type(v) is str and '"' in v for v in bullets.values()):
                return [f"FIX: Remove stray double-quote characters inside string values (NO backslash-escaped quotes). Emit ONLY bullet key(s): [{pkeys}]."]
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
