#!/usr/bin/env python3
"""Independent clean-room verifier for n94-cloud-sec-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Homepage services.yaml & widgets.yaml to URL & secret lint": "sec-homepage-dash-yaml-lint",
    "Immich docker-compose.yml + .env to volume & pgvector audit": "sec-immich-photo-backup-cfg",
    "IoT sensor write-rate specs to InfluxDB bucket & GB sizing": "sec-influxdb-iot-retention",
    "ISP IPv6 /56 PD + homelab VLAN IDs to deterministic /64 map": "sec-ipv6-pd-homelab-plan",
    "Primary + cellular/Starlink backup WAN specs to failover rules": "sec-isp-dual-wan-failover",
    "Media server Compose to /dev/dri VAAPI, shm & :ro media audit": "sec-jellyfin-plex-hwaccel",
    "Klipper 3D printer printer.cfg to temp limits & stepper lint": "sec-klipper-printer-cfg-lint",
    "Burst photo metadata JSON to best-resolution keeper plan": "sec-local-immich-dup-frames",
    "Hourly inverter kWh CSV + TOU utility rates to exact monthly bill JSON": "solar-tariff-reconcile",
    "Old vs new image Syft/SPDX SBOM JSON to added/upgraded/removed packages": "docker-sbom-diff-report",
    "Stockholder tax-ID / wire-routing CSV export to encryption & RBAC audit": "leg-cap-table-pii-ssn-encrypt",
    "Prod cluster image digests + Sigstore verification log to unsigned-pod diff": "leg-cosign-image-attest-audit",
    "Forensic disk image verification logs (E01/AFF4) to bit-exact hash audit": "leg-forensic-e01-aff4-verify",
    "M&A/earnings MNPI insider list CSV vs SharePoint/Slack project ACLs": "leg-insider-mnpi-deal-room-qa",
    "HRIS termination CSV + IdP/GitHub/AWS deprovision logs to 24h SLA audit": "leg-soc2-offboarding-24h-sla",
    "Leaked confidential PDF/image zero-width/stego watermark to VDR bidder": "leg-watermark-leak-forensics",
    "Review and evaluate training and apprenticeship programs for compliance with government standards": "onet-1016-review-evaluate-training-apprenticeship-programs",
    "Prepare written, oral, tabular, and graphic reports summarizing requirements and regulations": "onet-10833-prepare-written-oral-tabular-graphic",
    "Perform security analyses of developed or packaged software components": "onet-14691-perform-security-analyses-developed-packaged",
    "Monitor security system performance logs to identify problems and notify security specialists when problems occur": "onet-14723-monitor-security-performance-logs-identify",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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
    if wf == "sec-homepage-dash-yaml-lint":
        us, wk = _tok_pipe(f["urls"]), f["widget_key"]
        if not us or not _str_ok(wk): return _fail_rec(wf)
        bad_u = sum(1 for u in us if not (u.startswith("http://") or u.startswith("https://")))
        ph = wk.strip().startswith("{{HOMEPAGE_VAR_") and wk.strip().endswith("}}")
        return {"task_id": wf, "status": "valid", "bad_urls": bad_u, "key_safe": ph}
    if wf == "sec-immich-photo-backup-cfg":
        tg, uv, dv = f["tag"], f["upload_vol"], f["db_vol"]
        if not (_str_ok(tg) and _str_ok(uv) and _str_ok(dv)): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "tag_pinned": tg.strip().lower() not in ("latest", "main", "release"), "vols_separate": uv.strip() != dv.strip()}
    if wf == "sec-influxdb-iot-retention":
        ps, d = f["pts_per_sec"], f["days"]
        if type(ps) is not int or type(d) is not int or ps <= 0 or d <= 0: return _fail_rec(wf)
        pts_day = ps * 86400
        return {"task_id": wf, "status": "valid", "pts_day": pts_day, "est_gb": max(1, (pts_day * d * 8) // 1_000_000_000)}
    if wf == "sec-ipv6-pd-homelab-plan":
        pf, vs = f["prefix56"], _num_pipe(f["vlans"], signed=False)
        if not _str_ok(pf) or not vs or any(v > 255 for v in vs): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "subnet_count": len(set(vs)), "first_64": f"{pf.strip().rstrip(':')}{vs[0]:02x}::/64", "has_collision": len(vs) != len(set(vs))}
    if wf == "sec-isp-dual-wan-failover":
        ip, cap = f["ping_ip"], f["cap_gb"]
        if not _str_ok(ip) or type(cap) is not int or cap < 0: return _fail_rec(wf)
        parts = ip.strip().split(".")
        if len(parts) != 4 or any(not _ascii_int(p) or int(p) > 255 for p in parts): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "external_probe": not ip.strip().startswith(("10.", "192.168.", "127.")), "metered": cap > 0}
    if wf == "sec-jellyfin-plex-hwaccel":
        dri, shm, ro = f["has_dri"], f["shm_mb"], f["media_ro"]
        if type(dri) is not bool or type(shm) is not int or shm < 0 or type(ro) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "hwaccel_ok": dri and ro and shm >= 512, "shm_mb": shm}
    if wf == "sec-klipper-printer-cfg-lint":
        mt, rm, rt = f["max_temp"], f["run_ma"], f["rated_ma"]
        if type(mt) is not int or type(rm) is not int or type(rt) is not int or rt <= 0 or rm < 0 or mt < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "temp_safe": mt <= 300, "current_safe": rm <= rt}
    if wf == "sec-local-immich-dup-frames":
        fr = _tok_pipe(f["frames"])
        if not fr: return _fail_rec(wf)
        bid, bmp = "", -1
        for it in fr:
            if ":" not in it: return _fail_rec(wf)
            fi, mp = it.split(":", 1)
            if not fi.strip() or not _ascii_int(mp.strip()): return _fail_rec(wf)
            mv = int(mp.strip())
            if mv > bmp: bmp, bid = mv, fi.strip()
        return {"task_id": wf, "status": "valid", "keeper": bid, "kept_count": 1, "drop_count": len(fr) - 1}
    if wf == "solar-tariff-reconcile":
        ks, rs, fee = _num_pipe(f["kwh"], signed=True), _num_pipe(f["rate_cents"], signed=False), f["fee_cents"]
        if not ks or not rs or len(ks) != len(rs) or type(fee) is not int or fee < 0: return _fail_rec(wf)
        chg = sum(k * r for k, r in zip(ks, rs))
        return {"task_id": wf, "status": "valid", "energy_cents": chg, "net_bill_cents": chg + fee}
    if wf == "docker-sbom-diff-report":
        op, np = _tok_pipe(f["old_pkgs"]), _tok_pipe(f["new_pkgs"])
        if not op or not np: return _fail_rec(wf)
        od, nd = {}, {}
        for x in op:
            if "@" not in x: return _fail_rec(wf)
            n, v = x.split("@", 1); od[n.strip()] = v.strip()
        for x in np:
            if "@" not in x: return _fail_rec(wf)
            n, v = x.split("@", 1); nd[n.strip()] = v.strip()
        return {"task_id": wf, "status": "valid", "added_n": len(set(nd) - set(od)), "removed_n": len(set(od) - set(nd)), "changed_n": sum(1 for k in (set(od) & set(nd)) if od[k] != nd[k])}
    if wf == "leg-cap-table-pii-ssn-encrypt":
        cs, rt = _tok_pipe(f["cols"]), f["run_type"]
        if not cs or not _str_ok(rt): return _fail_rec(wf)
        pii = [c for c in cs if c.lower() in ("ssn", "ein", "routing", "account_no")]
        return {"task_id": wf, "status": "valid", "pii_cols": len(pii), "exposure_flag": bool(pii) and rt.strip().lower() != "treasury"}
    if wf == "leg-cosign-image-attest-audit":
        im, vr = _tok_pipe(f["images"]), _tok_pipe(f["verified"])
        if not im or vr is None: return _fail_rec(wf)
        uns = set(im) - set(vr)
        return {"task_id": wf, "status": "valid", "unsigned_n": len(uns), "compliant": not uns}
    if wf == "leg-forensic-e01-aff4-verify":
        sh, ih = f["src_hash"], f["img_hash"]
        if not (_str_ok(sh) and _str_ok(ih)): return _fail_rec(wf)
        a, b = sh.strip().lower(), ih.strip().lower()
        if any(c not in "0123456789abcdef" for c in a + b): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "bit_exact": a == b}
    if wf == "leg-insider-mnpi-deal-room-qa":
        ac, ins = _tok_pipe(f["acl_users"]), _tok_pipe(f["insiders"])
        if not ac or ins is None: return _fail_rec(wf)
        gap = set(ac) - set(ins)
        return {"task_id": wf, "status": "valid", "unlogged_n": len(gap), "wall_ok": not gap}
    if wf == "leg-soc2-offboarding-24h-sla":
        th, rh = f["term_hr"], f["rev_hr"]
        if type(th) is not int or type(rh) is not int or th < 0 or rh < th: return _fail_rec(wf)
        d = rh - th
        return {"task_id": wf, "status": "valid", "elapsed_hr": d, "sla_breach": d > 24}
    if wf == "leg-watermark-leak-forensics":
        wid, bm = f["wm_id"], _tok_pipe(f["bidder_map"])
        if not _str_ok(wid) or not bm: return _fail_rec(wf)
        mp = {}
        for p in bm:
            if ":" not in p: return _fail_rec(wf)
            k, v = p.split(":", 1); mp[k.strip()] = v.strip()
        h = mp.get(wid.strip(), "unknown")
        return {"task_id": wf, "status": "valid", "bidder": h, "matched": h != "unknown"}
    if wf == "onet-1016-review-evaluate-training-apprenticeship-programs":
        ps, cp = _tok_pipe(f["programs"]), _tok_pipe(f["compliant"])
        if not ps or cp is None: return _fail_rec(wf)
        ms = len(set(ps) - set(cp))
        return {"task_id": wf, "status": "valid", "non_compliant_n": ms, "audit_pass": ms == 0}
    if wf == "onet-10833-prepare-written-oral-tabular-graphic":
        sc, ok = _tok_pipe(f["sections"]), f["custody_ok"]
        if not sc or type(ok) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "section_count": len(sc), "ready": ok and len(sc) >= 2}
    if wf == "onet-14691-perform-security-analyses-developed-packaged":
        fd, cn = f["findings"], f["crit_n"]
        if type(fd) is not int or type(cn) is not int or fd < 0 or cn < 0 or cn > fd: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "non_crit_n": fd - cn, "release_block": cn > 0}
    ev, er = f["events"], f["err_n"]
    if type(ev) is not int or type(er) is not int or ev <= 0 or er < 0 or er > ev: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "err_pct": (er * 100) // ev, "notify_sec": er > 0}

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
