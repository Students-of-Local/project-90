#!/usr/bin/env python3
"""Deterministic renderer for n94-cloud-sec-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sec-macos-tcc-audit-report": ('grants', 'auth_val'),
    "sec-win-eventlog-bsod-parse": ('event_ids', 'bugcheck'),
    "sec-win-firewall-profile-csv": ('profile', 'ports'),
    "sec-win-schtasks-unquoted-audit": ('principal', 'action_path'),
    "sec-win-services-autostart": ('start_mode', 'bin_path'),
    "sec-xplat-keepass-csv-hygiene": ('has_totp', 'age_days'),
    "filament-spool-ledger": ('spool_g', 'used_g'),
    "home-network-poe-budget": ('budget_w', 'draw_list'),
    "media-transcode-manifest": ('codec', 'height_px'),
    "rainwater-cistern-sizing": ('sqft', 'rain_in'),
    "sec-generator-transfer-plan": ('l1_watts', 'l2_watts'),
    "sec-gitea-forgejo-appini": ('reg_open', 'lfs_enabled'),
    "sec-ha-dashboard-lovelace": ('cards', 'entities'),
    "sec-ha-entity-orphan-audit": ('auto_ents', 'reg_ents'),
    "sec-ha-template-jinja-lint": ('expr', 'has_default'),
    "sec-home-solar-battery-sim": ('pv_kwh', 'load_kwh'),
    "sec-homebridge-config-lint": ('mac_addr', 'port'),
    "sec-homelab-rack-power-va": ('watts', 'ups_va'),
    "sec-homelab-thermal-btu-calc": ('rack_w', 'delta_f'),
    "sec-homelab-watchtower-audit": ('images', 'watch_mode'),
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



def _r_tcc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gs, av = _plist(f["grants"]), f["auth_val"]
    if not gs or type(av) is not int or not (0 <= av <= 2): return _inv(wf)
    risky = sum(1 for g in gs if g.lower() in ("fda", "screen", "mic", "cam"))
    return {"task_id": wf, "status": "valid", "grant_cnt": len(gs), "risky_cnt": risky, "allowed": av == 2}

def _r_ev(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ids, bc = _pints(f["event_ids"]), f["bugcheck"]
    if not ids or not _ok_text(bc): return _inv(wf)
    crit = sum(1 for i in ids if i in (41, 1001, 6008))
    return {"task_id": wf, "status": "valid", "bsod_cnt": crit, "bugcheck": bc.strip().upper()}

def _r_fw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    prof, ps = f["profile"], _pints(f["ports"])
    if prof not in ("Domain", "Private", "Public", "Any") or not ps: return _inv(wf)
    bad = any(p <= 0 or p > 65535 for p in ps)
    if bad: return _inv(wf)
    return {"task_id": wf, "status": "valid", "open_ports": len(ps), "public_risk": prof in ("Public", "Any")}

def _r_st(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, ap = f["principal"], f["action_path"]
    if not _ok_text(pr) or not _ok_text(ap): return _inv(wf)
    p = ap.strip()
    unq = (" " in p) and not (p.startswith('"') and p.endswith('"'))
    return {"task_id": wf, "status": "valid", "is_system": pr.strip().upper() == "SYSTEM", "unquoted": unq}

def _r_svc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sm, bp = f["start_mode"], f["bin_path"]
    if sm not in ("Auto", "Manual", "Disabled") or not _ok_text(bp): return _inv(wf)
    p = bp.strip()
    flag = sm == "Auto" and (" " in p) and not p.startswith('"')
    return {"task_id": wf, "status": "valid", "autostart": sm == "Auto", "unquoted_path": flag}

def _r_kp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ht, ad = f["has_totp"], f["age_days"]
    if type(ht) is not bool or type(ad) is not int or ad < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mfa_ok": ht, "stale": ad > 365}

def _r_fil(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sg, ug = f["spool_g"], f["used_g"]
    if type(sg) is not int or type(ug) is not int or sg <= 0 or ug < 0 or ug > sg: return _inv(wf)
    rem = sg - ug
    return {"task_id": wf, "status": "valid", "remain_g": rem, "low_spool": rem < 150}

def _r_poe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bw, dl = f["budget_w"], _pints(f["draw_list"])
    if type(bw) is not int or bw <= 0 or not dl: return _inv(wf)
    tot = sum(dl)
    return {"task_id": wf, "status": "valid", "used_w": tot, "headroom_w": bw - tot, "over_budget": tot > bw}

def _r_vid(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd, hp = f["codec"], f["height_px"]
    if not _ok_text(cd) or type(hp) is not int or hp <= 0: return _inv(wf)
    c = cd.strip().lower()
    return {"task_id": wf, "status": "valid", "transcode": c not in ("hevc", "av1"), "is_4k": hp >= 2160}

def _r_rain(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sf, ri = f["sqft"], f["rain_in"]
    if type(sf) is not int or type(ri) is not int or sf <= 0 or ri < 0: return _inv(wf)
    gal = (sf * ri * 62) // 100
    return {"task_id": wf, "status": "valid", "runoff_gal": gal, "tank_days": gal // 50}

def _r_gen(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    l1, l2 = f["l1_watts"], f["l2_watts"]
    if type(l1) is not int or type(l2) is not int or l1 < 0 or l2 < 0: return _inv(wf)
    diff = abs(l1 - l2)
    return {"task_id": wf, "status": "valid", "imbalance_w": diff, "balanced": diff <= 500}

def _r_git(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ro, lfs = f["reg_open"], f["lfs_enabled"]
    if type(ro) is not bool or type(lfs) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lock_reg": ro, "lfs_ready": lfs}

def _r_ha_d(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, es = _plist(f["cards"]), _plist(f["entities"])
    if not cs or not es: return _inv(wf)
    return {"task_id": wf, "status": "valid", "card_cnt": len(cs), "entity_cnt": len(es)}

def _r_ha_o(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ae, re_ = _plist(f["auto_ents"]), _plist(f["reg_ents"])
    if not ae or not re_: return _inv(wf)
    reg_set = {x.lower() for x in re_}
    orph = sorted({x.lower() for x in ae if x.lower() not in reg_set})
    return {"task_id": wf, "status": "valid", "orphan_cnt": len(orph), "has_orphan": bool(orph)}

def _r_ha_j(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ex, hd = f["expr"], f["has_default"]
    if not _ok_text(ex) or type(hd) is not bool: return _inv(wf)
    raw = ex.strip().lower()
    safe = hd or ("|default" in raw)
    return {"task_id": wf, "status": "valid", "jinja_safe": safe, "uses_states": "states(" in raw}

def _r_sol(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pv, ld = f["pv_kwh"], f["load_kwh"]
    if type(pv) is not int or type(ld) is not int or pv < 0 or ld < 0: return _inv(wf)
    net = pv - ld
    return {"task_id": wf, "status": "valid", "net_kwh": net, "charging": net > 0}

def _r_hb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mac, pt = f["mac_addr"], f["port"]
    if not _ok_text(mac) or type(pt) is not int or not (1 <= pt <= 65535): return _inv(wf)
    parts = mac.strip().split(":")
    ok_mac = len(parts) == 6 and all(len(p) == 2 and all(c in "0123456789abcdefABCDEF" for c in p) for p in parts)
    return {"task_id": wf, "status": "valid", "mac_ok": ok_mac, "port": pt}

def _r_rack(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, va = f["watts"], f["ups_va"]
    if type(w) is not int or type(va) is not int or w < 0 or va <= 0: return _inv(wf)
    pct = (w * 100) // va
    return {"task_id": wf, "status": "valid", "load_pct": pct, "overload": pct >= 80}

def _r_btu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rw, df = f["rack_w"], f["delta_f"]
    if type(rw) is not int or type(df) is not int or rw < 0 or df <= 0: return _inv(wf)
    btu = (rw * 341) // 100
    cfm = max(1, (btu * 10) // (108 * df))
    return {"task_id": wf, "status": "valid", "btu_hr": btu, "cfm_min": cfm}

def _r_wt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    imgs, wm = _plist(f["images"]), f["watch_mode"]
    if not imgs or wm not in ("auto", "monitor", "labeled"): return _inv(wf)
    db_lock = any(x.lower() in ("postgres", "mysql", "mariadb", "redis", "nginx", "traefik") for x in imgs)
    return {"task_id": wf, "status": "valid", "db_in_scope": db_lock, "risky_auto": db_lock and wm == "auto"}

HANDLERS = {
    "sec-macos-tcc-audit-report": _r_tcc,
    "sec-win-eventlog-bsod-parse": _r_ev,
    "sec-win-firewall-profile-csv": _r_fw,
    "sec-win-schtasks-unquoted-audit": _r_st,
    "sec-win-services-autostart": _r_svc,
    "sec-xplat-keepass-csv-hygiene": _r_kp,
    "filament-spool-ledger": _r_fil,
    "home-network-poe-budget": _r_poe,
    "media-transcode-manifest": _r_vid,
    "rainwater-cistern-sizing": _r_rain,
    "sec-generator-transfer-plan": _r_gen,
    "sec-gitea-forgejo-appini": _r_git,
    "sec-ha-dashboard-lovelace": _r_ha_d,
    "sec-ha-entity-orphan-audit": _r_ha_o,
    "sec-ha-template-jinja-lint": _r_ha_j,
    "sec-home-solar-battery-sim": _r_sol,
    "sec-homebridge-config-lint": _r_hb,
    "sec-homelab-rack-power-va": _r_rack,
    "sec-homelab-thermal-btu-calc": _r_btu,
    "sec-homelab-watchtower-audit": _r_wt,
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
