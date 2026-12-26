#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-general-ops-03 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

_ID_PAT = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
_NUM_PAT = re.compile(r"^[0-9]+$")


def _inv(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _miss(wf: str, keys: list[str]) -> dict[str, Any]:
    return {"missing": sorted(keys), "status": "needs_more_data", "task_id": wf}


def _ok_str(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in val)


def _rows(val: Any, width: int) -> list[list[str]] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts:
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != width or not _ID_PAT.fullmatch(cols[0]):
            return None
        out.append(cols)
    return out


def _ids(val: Any) -> list[str] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts or any(not _ID_PAT.fullmatch(p) for p in parts):
        return None
    return parts


def _pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _nn(v: Any) -> bool:
    return type(v) is int and v >= 0


def _r_method9(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, lim = _rows(f["readings"], 2), f["limit_pct"]
    if rs is None or not _nn(lim) or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    avg = sum(int(r[1]) for r in rs) // len(rs)
    return {"avg_opacity_pct": avg, "compliant": avg <= lim, "reading_count": len(rs), "status": "valid", "task_id": wf}


def _r_gac(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    inp, outp, lim = f["inlet_ppm"], f["outlet_ppm"], f["limit_ppm"]
    if not _pos(inp) or not _nn(outp) or not _nn(lim) or outp > inp:
        return _inv(wf)
    return {"removal_pct": ((inp - outp) * 100) // inp, "status": "valid", "swap_needed": outp >= lim, "task_id": wf}


def _r_grad(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    up, dn, dm = f["up_elev_cm"], f["down_elev_cm"], f["dist_m"]
    if not _nn(up) or not _nn(dn) or not _pos(dm):
        return _inv(wf)
    drop = up - dn
    return {"gradient_bp": (drop * 100) // dm, "head_drop_cm": drop, "status": "valid", "task_id": wf}


def _r_pt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ip, op, gp = f["in_ppb"], f["out_ppb"], f["gpm"]
    if not _pos(ip) or not _nn(op) or not _pos(gp) or op > ip:
        return _inv(wf)
    return {"efficiency_pct": ((ip - op) * 100) // ip, "removed_ppb": ip - op, "status": "valid", "task_id": wf}


def _r_aba(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    np_v, ap_v = f["np_val"], f["ap_val"]
    if not _nn(np_v) or not _pos(ap_v):
        return _inv(wf)
    return {"non_acid": np_v >= 3 * ap_v, "np_ap_ratio_x100": (np_v * 100) // ap_v, "status": "valid", "task_id": wf}


def _r_dredge(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, cap = _rows(f["loads"], 2), f["cell_cap_cuyd"]
    if rs is None or not _pos(cap) or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    tot = sum(int(r[1]) for r in rs)
    return {"fits": tot <= cap, "load_count": len(rs), "status": "valid", "task_id": wf, "total_cuyd": tot}


def _r_mrf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ib, bl, rd = f["inbound_tons"], f["baled_tons"], f["residue_tons"]
    if not _nn(ib) or not _nn(bl) or not _nn(rd):
        return _inv(wf)
    var = ib - (bl + rd)
    return {"balanced": var == 0, "status": "valid", "task_id": wf, "variance_tons": var}


def _r_msw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["routes"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    return {"route_count": len(rs), "status": "valid", "task_id": wf, "total_lifts": sum(int(r[1]) for r in rs), "total_tons": sum(int(r[2]) for r in rs)}


def _r_tire(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    it, ct, st = f["in_tons"], f["crumb_tons"], f["steel_tons"]
    if not _pos(it) or not _nn(ct) or not _nn(st):
        return _inv(wf)
    return {"recovery_pct": ((ct + st) * 100) // it, "status": "valid", "task_id": wf}


def _r_csrd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["sites"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    return {"site_count": len(rs), "status": "valid", "task_id": wf, "total_waste_t": sum(int(r[2]) for r in rs), "total_water_m3": sum(int(r[1]) for r in rs)}


def _r_hreflang(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["pages"], 2)
    if rs is None or any(r[1].lower() not in ("ok", "missing_recip") for r in rs):
        return _inv(wf)
    br = sorted(r[0] for r in rs if r[1].lower() == "missing_recip")
    return {"broken_ids": br, "page_count": len(rs), "status": "valid", "task_id": wf}


def _r_og(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tl, dl, img = f["title_len"], f["desc_len"], f["has_image"]
    if not _nn(tl) or not _nn(dl) or type(img) is not bool:
        return _inv(wf)
    return {"status": "valid", "task_id": wf, "valid_card": tl <= 70 and dl <= 200 and img}


def _r_csp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["directives"], 2)
    if rs is None:
        return _inv(wf)
    un = sorted(r[0] for r in rs if "unsafe" in r[1].lower())
    return {"directive_count": len(rs), "status": "valid", "task_id": wf, "unsafe_ids": un}


def _r_ads(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ad, sl = _ids(f["ads"]), _ids(f["sellers"])
    if ad is None or sl is None:
        return _inv(wf)
    um = sorted(set(ad) - set(sl))
    return {"matched": not um, "status": "valid", "task_id": wf, "unmatched_ads": um}


def _r_gh_rel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["releases"], 2)
    if rs is None or any(r[1].lower() not in ("ok", "bad_sum") for r in rs):
        return _inv(wf)
    bd = sorted(r[0] for r in rs if r[1].lower() == "bad_sum")
    return {"bad_ids": bd, "release_count": len(rs), "status": "valid", "task_id": wf}


def _r_lic(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["pkgs"], 3)
    if rs is None or any(r[2].lower() not in ("ok", "deprecated") for r in rs):
        return _inv(wf)
    dp = sorted(r[0] for r in rs if r[2].lower() == "deprecated")
    return {"deprecated_ids": dp, "pkg_count": len(rs), "status": "valid", "task_id": wf}


def _r_990(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, ad, fn = f["prog_usd"], f["admin_usd"], f["fund_usd"]
    if not _nn(pr) or not _nn(ad) or not _nn(fn):
        return _inv(wf)
    tot = pr + ad + fn
    if tot == 0:
        return _inv(wf)
    return {"program_pct": (pr * 100) // tot, "status": "valid", "task_id": wf, "total_usd": tot}


def _r_uptime(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dn, tot = f["downtime_min"], f["total_min"]
    if not _nn(dn) or not _pos(tot) or dn > tot:
        return _inv(wf)
    return {"status": "valid", "task_id": wf, "uptime_bp": ((tot - dn) * 10000) // tot}


def _r_bib(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["refs"], 2)
    if rs is None or any(r[1].lower() not in ("ok", "bad_doi") for r in rs):
        return _inv(wf)
    bd = sorted(r[0] for r in rs if r[1].lower() == "bad_doi")
    return {"bad_doi_ids": bd, "ref_count": len(rs), "status": "valid", "task_id": wf}


def _r_cloud_px(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["skus"], 2)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    best = sorted(((int(r[1]), r[0]) for r in rs))[0][1]
    return {"cheapest_id": best, "sku_count": len(rs), "status": "valid", "task_id": wf}


SPECS: dict[str, tuple[tuple[str, ...], Any]] = {
    "mfg-method9-opacity-fugitive-dust": (("limit_pct", "readings"), _r_method9),
    "mfg-gac-vapor-canister-breakthru": (("inlet_ppm", "limit_ppm", "outlet_ppm"), _r_gac),
    "mfg-gw-potentiometric-gradient": (("dist_m", "down_elev_cm", "up_elev_cm"), _r_grad),
    "mfg-gw-pump-treat-mass-removal": (("gpm", "in_ppb", "out_ppb"), _r_pt),
    "mfg-mining-aba-acid-rock-ratio": (("ap_val", "np_val"), _r_aba),
    "mfg-dredge-scow-upland-cell-tie": (("cell_cap_cuyd", "loads"), _r_dredge),
    "mfg-mrf-bale-residue-mass-tie": (("baled_tons", "inbound_tons", "residue_tons"), _r_mrf),
    "mfg-msw-route-collection-tieout": (("routes",), _r_msw),
    "mfg-tire-crumb-steel-recovery": (("crumb_tons", "in_tons", "steel_tons"), _r_tire),
    "mfg-csrd-gri-water-waste-ledger": (("sites",), _r_csrd),
    "ops-web-canonical-hreflang-audit": (("pages",), _r_hreflang),
    "ops-web-opengraph-twitter-card-qa": (("desc_len", "has_image", "title_len"), _r_og),
    "ops-web-csp-policy-directive-lint": (("directives",), _r_csp),
    "ops-web-ads-txt-sellers-match": (("ads", "sellers"), _r_ads),
    "ops-web-github-release-semver-gap": (("releases",), _r_gh_rel),
    "ops-web-pypi-npm-license-tree": (("pkgs",), _r_lic),
    "ops-web-irs-990-nonprofit-ratios": (("admin_usd", "fund_usd", "prog_usd"), _r_990),
    "ops-web-saas-status-uptime-calc": (("downtime_min", "total_min"), _r_uptime),
    "ops-web-pdf-bibliography-verify": (("refs",), _r_bib),
    "ops-web-cloud-region-price-diff": (("skus",), _r_cloud_px),
}


def render_output(payload: dict[str, Any]) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        return _inv("unknown", "bad_shape")
    wf, f = payload.get("workflow"), payload.get("fields")
    if type(wf) is not str or wf not in SPECS or type(f) is not dict:
        return _inv("unknown", "bad_shape")
    req, fn = SPECS[wf]
    for k in f:
        if k not in req:
            return _inv(wf)
    missing = [k for k in req if k not in f or f[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(wf, f)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    raw = open(args[1], "r", encoding="utf-8").read() if (len(args) >= 2 and args[0] == "--input") else sys.stdin.read()
    raw = raw.strip()
    if not raw:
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
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
