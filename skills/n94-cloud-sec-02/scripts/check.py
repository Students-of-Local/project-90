#!/usr/bin/env python3
"""Independent clean-room verifier for n94-cloud-sec-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "macOS TCC / PPPC permissions CSV to risky privacy-grant audit": "sec-macos-tcc-audit-report",
    "Windows System EventLog CSV (41/6008/1001) to BSOD & crash card": "sec-win-eventlog-bsod-parse",
    "Get-NetFirewallRule CSV export to open-port & profile audit": "sec-win-firewall-profile-csv",
    "Windows Scheduled Tasks XML/CSV to writable-path & SYSTEM lint": "sec-win-schtasks-unquoted-audit",
    "Windows Get-Service & WMI PathName CSV to unquoted-path audit": "sec-win-services-autostart",
    "Password vault metadata export (domain/user/totp/age) to audit": "sec-xplat-keepass-csv-hygiene",
    "3D print job log + spool weights to remaining-gram & part-cost CSV": "filament-spool-ledger",
    "PoE camera/AP watt specs + switch PoE budget to port & headroom table": "home-network-poe-budget",
    "Video library ffprobe dump to safe HEVC/AV1 batch transcode plan": "media-transcode-manifest",
    "Roof catchment sqft + monthly rainfall CSV to runoff gallons & tank days": "rainwater-cistern-sizing",
    "Home critical circuit Watts & surge table to L1/L2 leg balance": "sec-generator-transfer-plan",
    "Forgejo / Gitea app.ini to registration, SSH & LFS path lint": "sec-gitea-forgejo-appini",
    "Home Assistant Lovelace dashboard YAML to card & entity check": "sec-ha-dashboard-lovelace",
    "Home Assistant automations.yaml + entity registry to orphan map": "sec-ha-entity-orphan-audit",
    "Home Assistant Jinja2 templates to default-filter & state lint": "sec-ha-template-jinja-lint",
    "Hourly solar PV kWh, home load kWh & LFP kWh battery to SoC sim": "sec-home-solar-battery-sim",
    "Homebridge config.json to MAC username, PIN & port check": "sec-homebridge-config-lint",
    "Homelab rack watt/PF table + UPS VA spec to load & runtime": "sec-homelab-rack-power-va",
    "Homelab rack Watts + closet delta-T spec to BTU/hr & CFM fan": "sec-homelab-thermal-btu-calc",
    "Watchtower / Diun Compose config to DB/proxy auto-update lock": "sec-homelab-watchtower-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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



def _expected(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    if slug == "sec-macos-tcc-audit-report":
        items, av = _tok_pipe(data["grants"]), data["auth_val"]
        if not items or type(av) is not int or av < 0 or av > 2: return _fail_rec(slug)
        rc = len([x for x in items if x.lower() in {"fda", "screen", "mic", "cam"}])
        return {"task_id": slug, "status": "valid", "grant_cnt": len(items), "risky_cnt": rc, "allowed": av == 2}
    if slug == "sec-win-eventlog-bsod-parse":
        nums, bc = _num_pipe(data["event_ids"]), data["bugcheck"]
        if not nums or not _str_ok(bc): return _fail_rec(slug)
        cnt = len([n for n in nums if n in {41, 1001, 6008}])
        return {"task_id": slug, "status": "valid", "bsod_cnt": cnt, "bugcheck": bc.strip().upper()}
    if slug == "sec-win-firewall-profile-csv":
        pf, prts = data["profile"], _num_pipe(data["ports"])
        if pf not in {"Domain", "Private", "Public", "Any"} or not prts: return _fail_rec(slug)
        if any(not (1 <= p <= 65535) for p in prts): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "open_ports": len(prts), "public_risk": pf in {"Public", "Any"}}
    if slug == "sec-win-schtasks-unquoted-audit":
        who, act = data["principal"], data["action_path"]
        if not _str_ok(who) or not _str_ok(act): return _fail_rec(slug)
        s = act.strip()
        return {"task_id": slug, "status": "valid", "is_system": who.strip().upper() == "SYSTEM", "unquoted": (" " in s) and not (s.startswith('"') and s.endswith('"'))}
    if slug == "sec-win-services-autostart":
        mode, bp = data["start_mode"], data["bin_path"]
        if mode not in {"Auto", "Manual", "Disabled"} or not _str_ok(bp): return _fail_rec(slug)
        txt = bp.strip()
        return {"task_id": slug, "status": "valid", "autostart": mode == "Auto", "unquoted_path": (mode == "Auto") and (" " in txt) and not txt.startswith('"')}
    if slug == "sec-xplat-keepass-csv-hygiene":
        totp, age = data["has_totp"], data["age_days"]
        if type(totp) is not bool or type(age) is not int or age < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "mfa_ok": totp, "stale": age > 365}
    if slug == "filament-spool-ledger":
        cap, use = data["spool_g"], data["used_g"]
        if type(cap) is not int or type(use) is not int or cap <= 0 or use < 0 or use > cap: return _fail_rec(slug)
        left = cap - use
        return {"task_id": slug, "status": "valid", "remain_g": left, "low_spool": left < 150}
    if slug == "home-network-poe-budget":
        bud, watts = data["budget_w"], _num_pipe(data["draw_list"])
        if type(bud) is not int or bud <= 0 or not watts: return _fail_rec(slug)
        s = sum(watts)
        return {"task_id": slug, "status": "valid", "used_w": s, "headroom_w": bud - s, "over_budget": s > bud}
    if slug == "media-transcode-manifest":
        c, h = data["codec"], data["height_px"]
        if not _str_ok(c) or type(h) is not int or h <= 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "transcode": c.strip().lower() not in {"hevc", "av1"}, "is_4k": h >= 2160}
    if slug == "rainwater-cistern-sizing":
        area, inches = data["sqft"], data["rain_in"]
        if type(area) is not int or type(inches) is not int or area <= 0 or inches < 0: return _fail_rec(slug)
        g = (area * inches * 62) // 100
        return {"task_id": slug, "status": "valid", "runoff_gal": g, "tank_days": g // 50}
    if slug == "sec-generator-transfer-plan":
        a, b = data["l1_watts"], data["l2_watts"]
        if type(a) is not int or type(b) is not int or a < 0 or b < 0: return _fail_rec(slug)
        d = abs(a - b)
        return {"task_id": slug, "status": "valid", "imbalance_w": d, "balanced": d <= 500}
    if slug == "sec-gitea-forgejo-appini":
        reg, lfs = data["reg_open"], data["lfs_enabled"]
        if type(reg) is not bool or type(lfs) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "lock_reg": reg, "lfs_ready": lfs}
    if slug == "sec-ha-dashboard-lovelace":
        cs, es = _tok_pipe(data["cards"]), _tok_pipe(data["entities"])
        if not cs or not es: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "card_cnt": len(cs), "entity_cnt": len(es)}
    if slug == "sec-ha-entity-orphan-audit":
        ae, re_ = _tok_pipe(data["auto_ents"]), _tok_pipe(data["reg_ents"])
        if not ae or not re_: return _fail_rec(slug)
        known = {z.lower() for z in re_}
        missing = [z for z in ae if z.lower() not in known]
        return {"task_id": slug, "status": "valid", "orphan_cnt": len({m.lower() for m in missing}), "has_orphan": len(missing) > 0}
    if slug == "sec-ha-template-jinja-lint":
        ex, hd = data["expr"], data["has_default"]
        if not _str_ok(ex) or type(hd) is not bool: return _fail_rec(slug)
        low = ex.strip().lower()
        return {"task_id": slug, "status": "valid", "jinja_safe": hd or ("|default" in low), "uses_states": "states(" in low}
    if slug == "sec-home-solar-battery-sim":
        pv, ld = data["pv_kwh"], data["load_kwh"]
        if type(pv) is not int or type(ld) is not int or pv < 0 or ld < 0: return _fail_rec(slug)
        bal = pv - ld
        return {"task_id": slug, "status": "valid", "net_kwh": bal, "charging": bal > 0}
    if slug == "sec-homebridge-config-lint":
        m, pt = data["mac_addr"], data["port"]
        if not _str_ok(m) or type(pt) is not int or not (1 <= pt <= 65535): return _fail_rec(slug)
        segs = m.strip().split(":")
        hx = "0123456789abcdefABCDEF"
        valid_m = len(segs) == 6 and all(len(sg) == 2 and all(ch in hx for ch in sg) for sg in segs)
        return {"task_id": slug, "status": "valid", "mac_ok": valid_m, "port": pt}
    if slug == "sec-homelab-rack-power-va":
        w, va = data["watts"], data["ups_va"]
        if type(w) is not int or type(va) is not int or w < 0 or va <= 0: return _fail_rec(slug)
        load = (w * 100) // va
        return {"task_id": slug, "status": "valid", "load_pct": load, "overload": load >= 80}
    if slug == "sec-homelab-thermal-btu-calc":
        rw, df = data["rack_w"], data["delta_f"]
        if type(rw) is not int or type(df) is not int or rw < 0 or df <= 0: return _fail_rec(slug)
        btu = (rw * 341) // 100
        return {"task_id": slug, "status": "valid", "btu_hr": btu, "cfm_min": max(1, (btu * 10) // (108 * df))}
    if slug == "sec-homelab-watchtower-audit":
        imgs, wm = _tok_pipe(data["images"]), data["watch_mode"]
        if not imgs or wm not in {"auto", "monitor", "labeled"}: return _fail_rec(slug)
        hit = any(x.lower() in {"postgres", "mysql", "mariadb", "redis", "nginx", "traefik"} for x in imgs)
        return {"task_id": slug, "status": "valid", "db_in_scope": hit, "risky_auto": hit and wm == "auto"}
    return _fail_rec(slug)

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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction for bullet key(s): [{pkeys}]. Match each type strictly: :str = JSON string in quotes, :int = bare integer without quotes, :bool = bare true/false without quotes. Copy characters inside quotes verbatim (NO array [...], NO autocorrect/renaming)."]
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
