#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-01 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "mfg-furrow-advance-cutback-eff": ('applied_gal', 'runoff_gal'),
    "mfg-gdd-crop-phenology-tracker": ('tmax_f', 'tmin_f', 'base_f', 'crop'),
    "mfg-grain-bin-cone-volume-shrink": ('radius_ft', 'height_ft', 'moist_pct'),
    "mfg-grain-elevator-dockage-settle": ('gross_lb', 'tare_lb', 'fm_pct'),
    "mfg-grassed-waterway-tractive-qa": ('vel_fps10', 'limit_fps10'),
    "mfg-greenhouse-dli-ppfd-hours": ('ppfd', 'hours', 'zone'),
    "mfg-greenhouse-vpd-kpa-bounds": ('vpd_kpa100', 'rh_pct', 'bay'),
    "mfg-tile-nitrate-leach-load-bal": ('flow_lps', 'no3_mgl'),
    "mfg-tissue-culture-media-molar": ('batch_ml', 'stock_x'),
    "mfg-windbreak-nrcs-costshare-tie": ('planted', 'alive'),
    "mfg-yield-monitor-moisture-bu": ('wet_bu', 'moist_pct', 'std_moist'),
    "cron-queue-worker-sizing": ('rps', 'lat_ms'),
    "db-connection-pool-calc": ('max_conn', 'replicas', 'reserve'),
    "grpc-proto-compat-check": ('field_num_chg', 'type_chg'),
    "idempotency-key-spec": ('method', 'ttl_hr'),
    "jwt-claims-audit": ('alg', 'has_exp', 'has_iss'),
    "openapi-pagination-lint": ('has_cursor', 'max_limit'),
    "postgres-index-advisor": ('tbl', 'cols'),
    "rate-limit-policy-json": ('tier', 'rpm', 'burst'),
    "redis-keyspace-ttl-audit": ('total_keys', 'no_ttl_keys'),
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



def _r_furrow(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ap, ro = f["applied_gal"], f["runoff_gal"]
    if type(ap) is not int or type(ro) is not int or ap <= 0 or ro < 0 or ro > ap: return _inv(wf)
    eff = ((ap - ro) * 100) // ap
    return {"task_id": wf, "status": "valid", "app_eff_pct": eff, "retained_gal": ap - ro}

def _r_gdd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tx, tn, bs, cr = f["tmax_f"], f["tmin_f"], f["base_f"], f["crop"]
    if type(tx) is not int or type(tn) is not int or type(bs) is not int or tx < tn or not _ok_text(cr): return _inv(wf)
    gdd = max(0, ((tx + tn) // 2) - bs)
    return {"task_id": wf, "status": "valid", "crop": cr.strip().lower(), "gdd": gdd, "growing": gdd > 0}

def _r_bin(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    r, h, m = f["radius_ft"], f["height_ft"], f["moist_pct"]
    if type(r) is not int or type(h) is not int or type(m) is not int or r <= 0 or h <= 0 or not (0 <= m <= 40): return _inv(wf)
    vol = (314 * r * r * h) // 100
    return {"task_id": wf, "status": "valid", "cyl_cuft": vol, "needs_dry": m > 15}

def _r_elev(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gr, tr, fm = f["gross_lb"], f["tare_lb"], f["fm_pct"]
    if type(gr) is not int or type(tr) is not int or type(fm) is not int or gr <= tr or tr < 0 or not (0 <= fm <= 50): return _inv(wf)
    net = gr - tr
    dock = (net * fm) // 100
    return {"task_id": wf, "status": "valid", "net_lb": net, "pay_lb": net - dock}

def _r_grass(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, lm = f["vel_fps10"], f["limit_fps10"]
    if type(v) is not int or type(lm) is not int or v < 0 or lm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_velocity": v <= lm, "margin_fps10": lm - v}

def _r_dli(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pp, hr, zn = f["ppfd"], f["hours"], f["zone"]
    if type(pp) is not int or type(hr) is not int or pp <= 0 or not (1 <= hr <= 24) or not _ok_text(zn): return _inv(wf)
    dli10 = (pp * hr * 36) // 1000
    return {"task_id": wf, "status": "valid", "zone": zn.strip().upper(), "dli_x10": dli10, "high_light": dli10 >= 160}

def _r_vpd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vp, rh, by = f["vpd_kpa100"], f["rh_pct"], f["bay"]
    if type(vp) is not int or type(rh) is not int or vp < 0 or not (0 <= rh <= 100) or not _ok_text(by): return _inv(wf)
    return {"task_id": wf, "status": "valid", "bay": by.strip().upper(), "botrytis_risk": vp < 45 or rh > 85, "vpd_kpa100": vp}

def _r_tile(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fl, no = f["flow_lps"], f["no3_mgl"]
    if type(fl) is not int or type(no) is not int or fl < 0 or no < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "load_mg_s": fl * no, "exceeds_mcl": no > 10}

def _r_tc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bm, sx = f["batch_ml"], f["stock_x"]
    if type(bm) is not int or type(sx) is not int or bm <= 0 or sx <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "stock_ml": bm // sx, "water_ml": bm - (bm // sx)}

def _r_wind(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pl, al = f["planted"], f["alive"]
    if type(pl) is not int or type(al) is not int or pl <= 0 or al < 0 or al > pl: return _inv(wf)
    pct = (al * 100) // pl
    return {"task_id": wf, "status": "valid", "survival_pct": pct, "costshare_ok": pct >= 70}

def _r_yld(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wb, mp, sm = f["wet_bu"], f["moist_pct"], f["std_moist"]
    if type(wb) is not int or type(mp) is not int or type(sm) is not int or wb <= 0 or not (0 <= mp <= 45) or not (10 <= sm <= 20): return _inv(wf)
    dry = (wb * (100 - mp)) // (100 - sm)
    return {"task_id": wf, "status": "valid", "dry_bu": dry, "shrunk": mp > sm}

def _r_cron(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rp, lm = f["rps"], f["lat_ms"]
    if type(rp) is not int or type(lm) is not int or rp <= 0 or lm <= 0: return _inv(wf)
    conc = (rp * lm + 999) // 1000
    return {"task_id": wf, "status": "valid", "min_workers": max(1, conc)}

def _r_dbpool(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mc, rp, rv = f["max_conn"], f["replicas"], f["reserve"]
    if type(mc) is not int or type(rp) is not int or type(rv) is not int or mc <= rv or rp <= 0 or rv < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pool_per_replica": (mc - rv) // rp, "usable_conn": mc - rv}

def _r_grpc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn, tc = f["field_num_chg"], f["type_chg"]
    if type(fn) is not bool or type(tc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "wire_breaking": fn or tc}

def _r_idem(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, tl = f["method"], f["ttl_hr"]
    if mt not in ("POST", "PUT", "PATCH", "DELETE", "GET") or type(tl) is not int or tl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "needs_key": mt in ("POST", "PATCH"), "ttl_hr": tl}

def _r_jwt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, he, hi = f["alg"], f["has_exp"], f["has_iss"]
    if not _ok_text(ag) or type(he) is not bool or type(hi) is not bool: return _inv(wf)
    safe = ag.strip().lower() != "none" and he and hi
    return {"task_id": wf, "status": "valid", "alg": ag.strip(), "jwt_ok": safe}

def _r_oapi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hc, ml = f["has_cursor"], f["max_limit"]
    if type(hc) is not bool or type(ml) is not int or ml < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "paginated_ok": hc and 1 <= ml <= 1000}

def _r_pgidx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tb, cs = f["tbl"], _plist(f["cols"])
    if not _ok_text(tb) or not cs: return _inv(wf)
    t = tb.strip().lower()
    cl = [c.lower() for c in cs]
    return {"task_id": wf, "status": "valid", "index_name": f"idx_{t}_{'_'.join(cl)}", "col_cnt": len(cl)}

def _r_rl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tr, rm, br = f["tier"], f["rpm"], f["burst"]
    if tr not in ("free", "pro", "ent") or type(rm) is not int or type(br) is not int or rm <= 0 or br < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "tier": tr, "rps": max(1, rm // 60), "burst": br}

def _r_red(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tk, nt = f["total_keys"], f["no_ttl_keys"]
    if type(tk) is not int or type(nt) is not int or tk <= 0 or nt < 0 or nt > tk: return _inv(wf)
    pct = (nt * 100) // tk
    return {"task_id": wf, "status": "valid", "no_ttl_pct": pct, "bloat_warn": pct >= 25}

HANDLERS = {
    "mfg-furrow-advance-cutback-eff": _r_furrow, "mfg-gdd-crop-phenology-tracker": _r_gdd,
    "mfg-grain-bin-cone-volume-shrink": _r_bin, "mfg-grain-elevator-dockage-settle": _r_elev,
    "mfg-grassed-waterway-tractive-qa": _r_grass, "mfg-greenhouse-dli-ppfd-hours": _r_dli,
    "mfg-greenhouse-vpd-kpa-bounds": _r_vpd, "mfg-tile-nitrate-leach-load-bal": _r_tile,
    "mfg-tissue-culture-media-molar": _r_tc, "mfg-windbreak-nrcs-costshare-tie": _r_wind,
    "mfg-yield-monitor-moisture-bu": _r_yld, "cron-queue-worker-sizing": _r_cron,
    "db-connection-pool-calc": _r_dbpool, "grpc-proto-compat-check": _r_grpc,
    "idempotency-key-spec": _r_idem, "jwt-claims-audit": _r_jwt,
    "openapi-pagination-lint": _r_oapi, "postgres-index-advisor": _r_pgidx,
    "rate-limit-policy-json": _r_rl, "redis-keyspace-ttl-audit": _r_red,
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
