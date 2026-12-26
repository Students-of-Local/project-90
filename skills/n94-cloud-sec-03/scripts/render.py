#!/usr/bin/env python3
"""Deterministic renderer for n94-cloud-sec-03 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sec-homepage-dash-yaml-lint": ('urls', 'widget_key'),
    "sec-immich-photo-backup-cfg": ('tag', 'upload_vol', 'db_vol'),
    "sec-influxdb-iot-retention": ('pts_per_sec', 'days'),
    "sec-ipv6-pd-homelab-plan": ('prefix56', 'vlans'),
    "sec-isp-dual-wan-failover": ('ping_ip', 'cap_gb'),
    "sec-jellyfin-plex-hwaccel": ('has_dri', 'shm_mb', 'media_ro'),
    "sec-klipper-printer-cfg-lint": ('max_temp', 'run_ma', 'rated_ma'),
    "sec-local-immich-dup-frames": ('frames',),
    "solar-tariff-reconcile": ('kwh', 'rate_cents', 'fee_cents'),
    "docker-sbom-diff-report": ('old_pkgs', 'new_pkgs'),
    "leg-cap-table-pii-ssn-encrypt": ('cols', 'run_type'),
    "leg-cosign-image-attest-audit": ('images', 'verified'),
    "leg-forensic-e01-aff4-verify": ('src_hash', 'img_hash'),
    "leg-insider-mnpi-deal-room-qa": ('acl_users', 'insiders'),
    "leg-soc2-offboarding-24h-sla": ('term_hr', 'rev_hr'),
    "leg-watermark-leak-forensics": ('wm_id', 'bidder_map'),
    "onet-1016-review-evaluate-training-apprenticeship-programs": ('programs', 'compliant'),
    "onet-10833-prepare-written-oral-tabular-graphic": ('sections', 'custody_ok'),
    "onet-14691-perform-security-analyses-developed-packaged": ('findings', 'crit_n'),
    "onet-14723-monitor-security-performance-logs-identify": ('events', 'err_n'),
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



def _r_hp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us = _plist(f["urls"])
    wk = f["widget_key"]
    if not us or not _ok_text(wk): return _inv(wf)
    bad_u = sum(1 for u in us if not (u.startswith("http://") or u.startswith("https://")))
    ph = wk.strip().startswith("{{HOMEPAGE_VAR_") and wk.strip().endswith("}}")
    return {"task_id": wf, "status": "valid", "bad_urls": bad_u, "key_safe": ph}

def _r_im(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, uv, dv = f["tag"], f["upload_vol"], f["db_vol"]
    if not (_ok_text(tg) and _ok_text(uv) and _ok_text(dv)): return _inv(wf)
    pinned = tg.strip().lower() not in ("latest", "main", "release")
    sep = uv.strip() != dv.strip()
    return {"task_id": wf, "status": "valid", "tag_pinned": pinned, "vols_separate": sep}

def _r_inf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, d = f["pts_per_sec"], f["days"]
    if type(ps) is not int or type(d) is not int or ps <= 0 or d <= 0: return _inv(wf)
    pts_day = ps * 86400
    est_gb = max(1, (pts_day * d * 8) // 1_000_000_000)
    return {"task_id": wf, "status": "valid", "pts_day": pts_day, "est_gb": est_gb}

def _r_v6(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pf = f["prefix56"]
    vs = _pints(f["vlans"], allow_neg=False)
    if not _ok_text(pf) or not vs or any(v > 255 for v in vs): return _inv(wf)
    dup = len(vs) != len(set(vs))
    first = f"{pf.strip().rstrip(':')}{vs[0]:02x}::/64"
    return {"task_id": wf, "status": "valid", "subnet_count": len(set(vs)), "first_64": first, "has_collision": dup}

def _r_wan(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ip, cap = f["ping_ip"], f["cap_gb"]
    if not _ok_text(ip) or type(cap) is not int or cap < 0: return _inv(wf)
    parts = ip.strip().split(".")
    if len(parts) != 4 or any(not _is_digits(p) or int(p) > 255 for p in parts): return _inv(wf)
    local = ip.strip().startswith(("10.", "192.168.", "127."))
    return {"task_id": wf, "status": "valid", "external_probe": not local, "metered": cap > 0}

def _r_jf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dri, shm, ro = f["has_dri"], f["shm_mb"], f["media_ro"]
    if type(dri) is not bool or type(shm) is not int or shm < 0 or type(ro) is not bool: return _inv(wf)
    ok = dri and ro and shm >= 512
    return {"task_id": wf, "status": "valid", "hwaccel_ok": ok, "shm_mb": shm}

def _r_kl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, rm, rt = f["max_temp"], f["run_ma"], f["rated_ma"]
    if type(mt) is not int or type(rm) is not int or type(rt) is not int or rt <= 0 or rm < 0 or mt < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "temp_safe": mt <= 300, "current_safe": rm <= rt}

def _r_dup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fr = _plist(f["frames"])
    if not fr: return _inv(wf)
    best_id, best_mp = "", -1
    for item in fr:
        if ":" not in item: return _inv(wf)
        fid, mp = item.split(":", 1)
        if not fid.strip() or not _is_digits(mp.strip()): return _inv(wf)
        m = int(mp.strip())
        if m > best_mp:
            best_mp, best_id = m, fid.strip()
    return {"task_id": wf, "status": "valid", "keeper": best_id, "kept_count": 1, "drop_count": len(fr) - 1}

def _r_sol(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ks = _pints(f["kwh"], allow_neg=True)
    rs = _pints(f["rate_cents"], allow_neg=False)
    fee = f["fee_cents"]
    if not ks or not rs or len(ks) != len(rs) or type(fee) is not int or fee < 0: return _inv(wf)
    chg = sum(k * r for k, r in zip(ks, rs))
    return {"task_id": wf, "status": "valid", "energy_cents": chg, "net_bill_cents": chg + fee}

def _r_sb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, np = _plist(f["old_pkgs"]), _plist(f["new_pkgs"])
    if not op or not np: return _inv(wf)
    od, nd = {}, {}
    for x in op:
        if "@" not in x: return _inv(wf)
        n, v = x.split("@", 1)
        od[n.strip()] = v.strip()
    for x in np:
        if "@" not in x: return _inv(wf)
        n, v = x.split("@", 1)
        nd[n.strip()] = v.strip()
    added = sorted(set(nd) - set(od))
    removed = sorted(set(od) - set(nd))
    changed = sorted(k for k in (set(od) & set(nd)) if od[k] != nd[k])
    return {"task_id": wf, "status": "valid", "added_n": len(added), "removed_n": len(removed), "changed_n": len(changed)}

def _r_cap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, rt = _plist(f["cols"]), f["run_type"]
    if not cs or not _ok_text(rt): return _inv(wf)
    pii = [c for c in cs if c.lower() in ("ssn", "ein", "routing", "account_no")]
    allow = rt.strip().lower() == "treasury"
    return {"task_id": wf, "status": "valid", "pii_cols": len(pii), "exposure_flag": bool(pii) and not allow}

def _r_cos(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    imgs, ver = _plist(f["images"]), _plist(f["verified"])
    if not imgs or ver is None: return _inv(wf)
    uns = sorted(set(imgs) - set(ver))
    return {"task_id": wf, "status": "valid", "unsigned_n": len(uns), "compliant": not uns}

def _r_for(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh, ih = f["src_hash"], f["img_hash"]
    if not (_ok_text(sh) and _ok_text(ih)): return _inv(wf)
    a, b = sh.strip().lower(), ih.strip().lower()
    if any(c not in "0123456789abcdef" for c in a + b): return _inv(wf)
    return {"task_id": wf, "status": "valid", "bit_exact": a == b}

def _r_mn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, ins = _plist(f["acl_users"]), _plist(f["insiders"])
    if not ac or ins is None: return _inv(wf)
    gap = sorted(set(ac) - set(ins))
    return {"task_id": wf, "status": "valid", "unlogged_n": len(gap), "wall_ok": not gap}

def _r_sla(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    th, rh = f["term_hr"], f["rev_hr"]
    if type(th) is not int or type(rh) is not int or th < 0 or rh < th: return _inv(wf)
    delta = rh - th
    return {"task_id": wf, "status": "valid", "elapsed_hr": delta, "sla_breach": delta > 24}

def _r_wm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wid, bm = f["wm_id"], _plist(f["bidder_map"])
    if not _ok_text(wid) or not bm: return _inv(wf)
    mp: dict[str, str] = {}
    for pair in bm:
        if ":" not in pair: return _inv(wf)
        k, v = pair.split(":", 1)
        mp[k.strip()] = v.strip()
    hit = mp.get(wid.strip(), "unknown")
    return {"task_id": wf, "status": "valid", "bidder": hit, "matched": hit != "unknown"}

def _r_o1(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, cp = _plist(f["programs"]), _plist(f["compliant"])
    if not ps or cp is None: return _inv(wf)
    miss = len(set(ps) - set(cp))
    return {"task_id": wf, "status": "valid", "non_compliant_n": miss, "audit_pass": miss == 0}

def _r_o2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, ok = _plist(f["sections"]), f["custody_ok"]
    if not sc or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "section_count": len(sc), "ready": ok and len(sc) >= 2}

def _r_o3(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fd, cn = f["findings"], f["crit_n"]
    if type(fd) is not int or type(cn) is not int or fd < 0 or cn < 0 or cn > fd: return _inv(wf)
    return {"task_id": wf, "status": "valid", "non_crit_n": fd - cn, "release_block": cn > 0}

def _r_o4(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ev, er = f["events"], f["err_n"]
    if type(ev) is not int or type(er) is not int or ev <= 0 or er < 0 or er > ev: return _inv(wf)
    return {"task_id": wf, "status": "valid", "err_pct": (er * 100) // ev, "notify_sec": er > 0}

HANDLERS = {
    "sec-homepage-dash-yaml-lint": _r_hp,
    "sec-immich-photo-backup-cfg": _r_im,
    "sec-influxdb-iot-retention": _r_inf,
    "sec-ipv6-pd-homelab-plan": _r_v6,
    "sec-isp-dual-wan-failover": _r_wan,
    "sec-jellyfin-plex-hwaccel": _r_jf,
    "sec-klipper-printer-cfg-lint": _r_kl,
    "sec-local-immich-dup-frames": _r_dup,
    "solar-tariff-reconcile": _r_sol,
    "docker-sbom-diff-report": _r_sb,
    "leg-cap-table-pii-ssn-encrypt": _r_cap,
    "leg-cosign-image-attest-audit": _r_cos,
    "leg-forensic-e01-aff4-verify": _r_for,
    "leg-insider-mnpi-deal-room-qa": _r_mn,
    "leg-soc2-offboarding-24h-sla": _r_sla,
    "leg-watermark-leak-forensics": _r_wm,
    "onet-1016-review-evaluate-training-apprenticeship-programs": _r_o1,
    "onet-10833-prepare-written-oral-tabular-graphic": _r_o2,
    "onet-14691-perform-security-analyses-developed-packaged": _r_o3,
    "onet-14723-monitor-security-performance-logs-identify": _r_o4,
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
