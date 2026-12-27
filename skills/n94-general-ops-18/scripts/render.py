#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-18 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_he(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, cn = f["topic"], f["copies_n"]
    if not _ok_text(tp) or type(cn) is not int or cn <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "topic": tp.strip(), "copies_n": cn}

def _r_tr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mn, hr = f["modules_n"], f["hours_ea"]
    if type(mn) is not int or type(hr) is not int or mn <= 0 or hr <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_hr": mn * hr}

def _r_civ(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ev, gn = f["event_name"], f["guests_n"]
    if not _ok_text(ev) or type(gn) is not int or gn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "event_name": ev.strip(), "guests_n": gn}

def _r_case(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ci, en = f["case_id"], f["entries_n"]
    if not _ok_text(ci) or type(en) is not int or en < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "case_id": ci.strip(), "entries_n": en}

def _r_pwr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ws = _pints(f["watts"])
    if not ws or any(w <= 0 for w in ws):
        return _inv(wf)
    tot = sum(ws)
    return {"task_id": wf, "status": "valid", "total_w": tot, "circuits_n": (tot + 1919) // 1920}

def _r_tour(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gs, gd, mr = f["guests"], f["guides"], f["max_ratio"]
    if any(type(x) is not int or x <= 0 for x in (gs, gd, mr)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "ratio_ok": gs <= gd * mr}

def _r_wed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vs, ov = _plist(f["vendors"]), f["overlaps"]
    if not vs or type(ov) is not int or ov < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "vendor_n": len(vs), "schedule_ok": ov == 0}

def _r_wine(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b, r, s, k, e = f["beg"], f["recv"], f["sold"], f["brk"], f["end"]
    if any(type(x) is not int or x < 0 for x in (b, r, s, k, e)):
        return _inv(wf)
    exp = b + r - s - k
    return {"task_id": wf, "status": "valid", "calc_end": exp, "balanced": exp == e}

def _r_seat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, cp = f["seated"], f["cap"]
    if type(st) is not int or type(cp) is not int or st < 0 or cp <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "seats_ok": st <= cp, "open_seats": max(0, cp - st)}

def _r_str(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gr, cl, fe, tx = f["gross"], f["clean"], f["fee"], f["tax"]
    if any(type(x) is not int or x < 0 for x in (gr, cl, fe, tx)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "payout": gr + cl - fe - tx}

def _r_turn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gh, ov = f["gap_hr"], f["overlap"]
    if type(gh) is not int or gh < 0 or type(ov) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "tight": gh < 4, "valid_gap": not ov}

def _r_bench(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ms, bi = _plist(f["models"]), f["best_idx"]
    if not ms or type(bi) is not int or not (0 <= bi < len(ms)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "best_model": ms[bi], "models_n": len(ms)}

def _r_rot(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd = f["code"]
    if type(cd) is not int or not (100 <= cd <= 599):
        return _inv(wf)
    act = "redirect" if cd in (301, 308) else ("dead" if cd in (404, 410) else ("retry" if cd in (429, 500, 502, 503) else "ok"))
    return {"task_id": wf, "status": "valid", "action": act}

def _r_gh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    oi, ci, dp = f["open_i"], f["closed_i"], f["days_push"]
    if any(type(x) is not int or x < 0 for x in (oi, ci, dp)):
        return _inv(wf)
    tot = oi + ci
    pct = (ci * 100) // tot if tot > 0 else 0
    return {"task_id": wf, "status": "valid", "close_pct": pct, "active": dp <= 90}

def _r_seo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    t, o, c = f["has_title"], f["has_og"], f["has_canon"]
    if any(type(x) is not bool for x in (t, o, c)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "seo_score": int(t) + int(o) + int(c)}

def _r_jld(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, hn = f["schema_type"], f["has_name"]
    if st not in ("Article", "Product", "FAQPage") or type(hn) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "schema_type": st, "req_ok": hn}

def _r_doi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _plist(f["dois"])
    if not ds:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "uniq_dois": len({d.lower() for d in ds})}

def _r_hn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us, pt = _plist(f["urls"]), f["points"]
    if not us or type(pt) is not int or pt < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "uniq_links": len(set(us)), "points": pt}

def _r_ckan(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hl, ad = f["has_lic"], f["age_days"]
    if type(hl) is not bool or type(ad) is not int or ad < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "stale": ad > 365, "ckan_ok": hl and ad <= 365}

def _r_osm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ln, lt, cl = f["lon"], f["lat"], f["closed"]
    if type(ln) is not int or type(lt) is not int or type(cl) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "wgs84_ok": (-180 <= ln <= 180) and (-90 <= lt <= 90), "closed": cl}

HANDLERS = {
    "onet-20236-prepare-distribute-health-education-reports": _r_he,
    "onet-20237-design-administer-training-programs-new": _r_tr,
    "onet-20749-organize-engage-interfaith-community-civic": _r_civ,
    "onet-237-maintain-case-history-records-prepare": _r_case,
    "event-av-power-load-check": _r_pwr,
    "gov-trv-tour-guide-ratio-waiver": _r_tour,
    "gov-trv-wedding-vendor-loadin-ics": _r_wed,
    "gov-trv-wine-cellar-par-corkage": _r_wine,
    "seating-table-assign-check": _r_seat,
    "str-airbnb-payout-tax": _r_str,
    "str-cleaner-turnover-ics": _r_turn,
    "benchmark-table-parse": _r_bench,
    "bookmark-link-rot-triage": _r_rot,
    "github-repo-health-card": _r_gh,
    "html-metadata-extract": _r_seo,
    "jsonld-schema-validate": _r_jld,
    "ops-web-doi-crossref-bibtex-sync": _r_doi,
    "ops-web-hackernews-archive-index": _r_hn,
    "ops-web-open-data-ckan-catalog": _r_ckan,
    "ops-web-osm-geojson-bbox-clip": _r_osm,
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
