#!/usr/bin/env python3
"""Independent clean-room verifier for n90-general-ops-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {
    "EPA Method 9 15-sec opacity readings + haul-road watering log to 6-min avg QA": "mfg-method9-opacity-fugitive-dust",
    "Soil-vapor / tank-vent carbon drum CFM, VOC ppm & FID readings to swap date": "mfg-gac-vapor-canister-breakthru",
    "Monitoring well TOC elevations, XYZ coords & DTW depths to gradient & flow dir": "mfg-gw-potentiometric-gradient",
    "Groundwater pump-and-treat influent/effluent ppb & GPM logs to lbs removed": "mfg-gw-pump-treat-mass-removal",
    "Mine waste-rock sulfur % & neutralization potential lab CSV to ABA NP/AP": "mfg-mining-aba-acid-rock-ratio",
    "Harbor dredging barge scow draft-volume logs + CDF cell capacity to fill tie": "mfg-dredge-scow-upland-cell-tie",
    "MRF inbound scale tickets vs baled OCC/PET/HDPE/Al sales & landfill residue": "mfg-mrf-bale-residue-mass-tie",
    "Refuse truck route lift counts, GPS stops & transfer-station weights to KPI": "mfg-msw-route-collection-tieout",
    "Scrap-tire shredder throughput tons vs crumb-rubber, steel & fiber output CSV": "mfg-tire-crumb-steel-recovery",
    "Multi-site utility water meters & waste manifests to CSRD E3/E5 disclosure": "mfg-csrd-gri-water-waste-ledger",
    "Multi-locale HTML canonical & hreflang tags to reciprocal link QA JSON": "ops-web-canonical-hreflang-audit",
    "HTML head og:* & twitter:* meta tags to required fields & char-cap QA": "ops-web-opengraph-twitter-card-qa",
    "HTTP Content-Security-Policy header string to unsafe & syntax audit": "ops-web-csp-policy-directive-lint",
    "Publisher ads.txt lines vs sellers.json dump to valid ID & TAG-ID QA": "ops-web-ads-txt-sellers-match",
    "GitHub Releases API JSON to SemVer sequence, date & asset checksum QA": "ops-web-github-release-semver-gap",
    "Package registry metadata JSON to SPDX license & deprecated-pkg audit": "ops-web-pypi-npm-license-tree",
    "IRS Form 990 XML/extracted summary to program/admin/fundraise % tie-out": "ops-web-irs-990-nonprofit-ratios",
    "Vendor status-page incident JSON history to monthly uptime % scorecard": "ops-web-saas-status-uptime-calc",
    "Extracted paper reference list vs CrossRef JSON to DOI & year audit": "ops-web-pdf-bibliography-verify",
    "AWS/GCP/Azure SKU pricing JSON exports to $/vCPU-hr & $/GB-mo comparison": "ops-web-cloud-region-price-diff"
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "mfg-method9-opacity-fugitive-dust": ("limit_pct", "readings"),
    "mfg-gac-vapor-canister-breakthru": ("inlet_ppm", "limit_ppm", "outlet_ppm"),
    "mfg-gw-potentiometric-gradient": ("dist_m", "down_elev_cm", "up_elev_cm"),
    "mfg-gw-pump-treat-mass-removal": ("gpm", "in_ppb", "out_ppb"),
    "mfg-mining-aba-acid-rock-ratio": ("ap_val", "np_val"),
    "mfg-dredge-scow-upland-cell-tie": ("cell_cap_cuyd", "loads"),
    "mfg-mrf-bale-residue-mass-tie": ("baled_tons", "inbound_tons", "residue_tons"),
    "mfg-msw-route-collection-tieout": ("routes",),
    "mfg-tire-crumb-steel-recovery": ("crumb_tons", "in_tons", "steel_tons"),
    "mfg-csrd-gri-water-waste-ledger": ("sites",),
    "ops-web-canonical-hreflang-audit": ("pages",),
    "ops-web-opengraph-twitter-card-qa": ("desc_len", "has_image", "title_len"),
    "ops-web-csp-policy-directive-lint": ("directives",),
    "ops-web-ads-txt-sellers-match": ("ads", "sellers"),
    "ops-web-github-release-semver-gap": ("releases",),
    "ops-web-pypi-npm-license-tree": ("pkgs",),
    "ops-web-irs-990-nonprofit-ratios": ("admin_usd", "fund_usd", "prog_usd"),
    "ops-web-saas-status-uptime-calc": ("downtime_min", "total_min"),
    "ops-web-pdf-bibliography-verify": ("refs",),
    "ops-web-cloud-region-price-diff": ("skus",),
}

ID_RX = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
DG_RX = re.compile(r"^[0-9]+$")
IN_RX = re.compile(r"^-?[0-9]+$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _tbl(v: Any, nc: int) -> list[list[str]] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    if not ps:
        return None
    rs = [[c.strip() for c in p.split(":")] for p in ps]
    return rs if all(len(r) == nc and ID_RX.fullmatch(r[0]) for r in rs) else None


def _id_list(v: Any) -> list[str] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps and all(ID_RX.fullmatch(p) for p in ps) else None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = TITLE_INDEX.get(s[len(tag):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad_res(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in NEED_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = NEED_KEYS[wf]
    for k in f:
        if k not in req:
            return _bad_res(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "mfg-method9-opacity-fugitive-dust":
        tb, lm = _tbl(f["readings"], 2), f["limit_pct"]
        if tb is None or type(lm) is not int or lm < 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        av = sum(int(r[1]) for r in tb) // len(tb)
        return {"avg_opacity_pct": av, "compliant": av <= lm, "reading_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "mfg-gac-vapor-canister-breakthru":
        ip, op, lm = f["inlet_ppm"], f["outlet_ppm"], f["limit_ppm"]
        if any(type(x) is not int for x in (ip, op, lm)) or ip <= 0 or op < 0 or lm < 0 or op > ip:
            return _bad_res(wf)
        return {"removal_pct": ((ip - op) * 100) // ip, "status": "valid", "swap_needed": op >= lm, "task_id": wf}
    if wf == "mfg-gw-potentiometric-gradient":
        up, dn, dm = f["up_elev_cm"], f["down_elev_cm"], f["dist_m"]
        if any(type(x) is not int for x in (up, dn, dm)) or up < 0 or dn < 0 or dm <= 0:
            return _bad_res(wf)
        dr = up - dn
        return {"gradient_bp": (dr * 100) // dm, "head_drop_cm": dr, "status": "valid", "task_id": wf}
    if wf == "mfg-gw-pump-treat-mass-removal":
        ip, op, gp = f["in_ppb"], f["out_ppb"], f["gpm"]
        if any(type(x) is not int for x in (ip, op, gp)) or ip <= 0 or op < 0 or gp <= 0 or op > ip:
            return _bad_res(wf)
        return {"efficiency_pct": ((ip - op) * 100) // ip, "removed_ppb": ip - op, "status": "valid", "task_id": wf}
    if wf == "mfg-mining-aba-acid-rock-ratio":
        nv, av2 = f["np_val"], f["ap_val"]
        if type(nv) is not int or nv < 0 or type(av2) is not int or av2 <= 0:
            return _bad_res(wf)
        return {"non_acid": nv >= 3 * av2, "np_ap_ratio_x100": (nv * 100) // av2, "status": "valid", "task_id": wf}
    if wf == "mfg-dredge-scow-upland-cell-tie":
        tb, cp = _tbl(f["loads"], 2), f["cell_cap_cuyd"]
        if tb is None or type(cp) is not int or cp <= 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        tt = sum(int(r[1]) for r in tb)
        return {"fits": tt <= cp, "load_count": len(tb), "status": "valid", "task_id": wf, "total_cuyd": tt}
    if wf == "mfg-mrf-bale-residue-mass-tie":
        ib, bl, rd = f["inbound_tons"], f["baled_tons"], f["residue_tons"]
        if any(type(x) is not int or x < 0 for x in (ib, bl, rd)):
            return _bad_res(wf)
        vr = ib - (bl + rd)
        return {"balanced": vr == 0, "status": "valid", "task_id": wf, "variance_tons": vr}
    if wf == "mfg-msw-route-collection-tieout":
        tb = _tbl(f["routes"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"route_count": len(tb), "status": "valid", "task_id": wf, "total_lifts": sum(int(r[1]) for r in tb), "total_tons": sum(int(r[2]) for r in tb)}
    if wf == "mfg-tire-crumb-steel-recovery":
        it, ct, st = f["in_tons"], f["crumb_tons"], f["steel_tons"]
        if any(type(x) is not int for x in (it, ct, st)) or it <= 0 or ct < 0 or st < 0:
            return _bad_res(wf)
        return {"recovery_pct": ((ct + st) * 100) // it, "status": "valid", "task_id": wf}
    if wf == "mfg-csrd-gri-water-waste-ledger":
        tb = _tbl(f["sites"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"site_count": len(tb), "status": "valid", "task_id": wf, "total_waste_t": sum(int(r[2]) for r in tb), "total_water_m3": sum(int(r[1]) for r in tb)}
    if wf == "ops-web-canonical-hreflang-audit":
        tb = _tbl(f["pages"], 2)
        if tb is None or any(r[1].lower() not in ("ok", "missing_recip") for r in tb):
            return _bad_res(wf)
        return {"broken_ids": sorted(r[0] for r in tb if r[1].lower() == "missing_recip"), "page_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "ops-web-opengraph-twitter-card-qa":
        tl, dl, im = f["title_len"], f["desc_len"], f["has_image"]
        if type(tl) is not int or tl < 0 or type(dl) is not int or dl < 0 or type(im) is not bool:
            return _bad_res(wf)
        return {"status": "valid", "task_id": wf, "valid_card": tl <= 70 and dl <= 200 and im}
    if wf == "ops-web-csp-policy-directive-lint":
        tb = _tbl(f["directives"], 2)
        if tb is None:
            return _bad_res(wf)
        return {"directive_count": len(tb), "status": "valid", "task_id": wf, "unsafe_ids": sorted(r[0] for r in tb if "unsafe" in r[1].lower())}
    if wf == "ops-web-ads-txt-sellers-match":
        ad, sl = _id_list(f["ads"]), _id_list(f["sellers"])
        if ad is None or sl is None:
            return _bad_res(wf)
        um = sorted(set(ad) - set(sl))
        return {"matched": not um, "status": "valid", "task_id": wf, "unmatched_ads": um}
    if wf == "ops-web-github-release-semver-gap":
        tb = _tbl(f["releases"], 2)
        if tb is None or any(r[1].lower() not in ("ok", "bad_sum") for r in tb):
            return _bad_res(wf)
        return {"bad_ids": sorted(r[0] for r in tb if r[1].lower() == "bad_sum"), "release_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "ops-web-pypi-npm-license-tree":
        tb = _tbl(f["pkgs"], 3)
        if tb is None or any(r[2].lower() not in ("ok", "deprecated") for r in tb):
            return _bad_res(wf)
        return {"deprecated_ids": sorted(r[0] for r in tb if r[2].lower() == "deprecated"), "pkg_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "ops-web-irs-990-nonprofit-ratios":
        pr, ad2, fn = f["prog_usd"], f["admin_usd"], f["fund_usd"]
        if any(type(x) is not int or x < 0 for x in (pr, ad2, fn)) or (pr + ad2 + fn) == 0:
            return _bad_res(wf)
        tt2 = pr + ad2 + fn
        return {"program_pct": (pr * 100) // tt2, "status": "valid", "task_id": wf, "total_usd": tt2}
    if wf == "ops-web-saas-status-uptime-calc":
        dn, tt3 = f["downtime_min"], f["total_min"]
        if type(dn) is not int or type(tt3) is not int or dn < 0 or tt3 <= 0 or dn > tt3:
            return _bad_res(wf)
        return {"status": "valid", "task_id": wf, "uptime_bp": ((tt3 - dn) * 10000) // tt3}
    if wf == "ops-web-pdf-bibliography-verify":
        tb = _tbl(f["refs"], 2)
        if tb is None or any(r[1].lower() not in ("ok", "bad_doi") for r in tb):
            return _bad_res(wf)
        return {"bad_doi_ids": sorted(r[0] for r in tb if r[1].lower() == "bad_doi"), "ref_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "ops-web-cloud-region-price-diff":
        tb = _tbl(f["skus"], 2)
        if tb is None or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"cheapest_id": sorted((int(r[1]), r[0]) for r in tb)[0][1], "sku_count": len(tb), "status": "valid", "task_id": wf}
    return _bad_res(wf, "bad_shape")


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
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                return [f"FIX: fields must contain ONLY the input bullet key(s): [{pkeys}]. Omit all other keys; never emit empty strings or guessed values."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{pkeys}]. Copy each listed bullet verbatim with exact JSON types (quoted -> ONE pair of JSON quotes only, unquoted digits -> bare number, true/false -> boolean)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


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
