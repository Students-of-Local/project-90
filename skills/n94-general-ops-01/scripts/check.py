#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Furrow inflow GPM, advance/recession clock & tailwater runoff to app eff %": "mfg-furrow-advance-cutback-eff",
    "Daily T_max/T_min weather CSV + planting dates to GDD & crop growth stage": "mfg-gdd-crop-phenology-tracker",
    "Cylindrical grain-bin dims, peak/cone angle & test weight to dry bushel stock": "mfg-grain-bin-cone-volume-shrink",
    "Elevator inbound scale tickets (gross/tare, H2O, FM%, damage) to net check": "mfg-grain-elevator-dockage-settle",
    "NRCS grassed waterway trapezoidal dims, slope & Q10 to velocity & stress QA": "mfg-grassed-waterway-tractive-qa",
    "Solar PAR sensor CSV + LED PPFD umol/m2/s to Daily Light Integral mol/m2/d": "mfg-greenhouse-dli-ppfd-hours",
    "Greenhouse air/leaf temp & RH % sensor CSV to VPD kPa & botrytis risk log": "mfg-greenhouse-vpd-kpa-bounds",
    "Drainage tile flow L/s & grab-sample NO3-N mg/L CSV to seasonal lbs N/acre": "mfg-tile-nitrate-leach-load-bal",
    "Micropropagation media recipe (MS salts, sucrose, PGR mg/L) to batch stock mL": "mfg-tissue-culture-media-molar",
    "NRCS EQIP shelterbelt rows, tree counts & survival survey to payment tie-out": "mfg-windbreak-nrcs-costshare-tie",
    "Combine harvest wet-weight & moisture % CSV to standard dry-bushel settlement": "mfg-yield-monitor-moisture-bu",
    "Job arrival rate + latency p95 to Little's Law worker-pool config": "cron-queue-worker-sizing",
    "Replica count + Postgres max_connections to safe pool-size table": "db-connection-pool-calc",
    "Old vs new .proto files to wire-breaking compatibility audit": "grpc-proto-compat-check",
    "Mutation endpoints list to idempotency-key header & TTL matrix": "idempotency-key-spec",
    "Decoded JWT header/payload (unsigned sample) to RFC 7519 security audit": "jwt-claims-audit",
    "OpenAPI spec to list-endpoint pagination & limit-cap audit": "openapi-pagination-lint",
    "SQL query set + table DDL to minimal composite B-tree index DDL": "postgres-index-advisor",
    "API tier limits prose to token-bucket / sliding-window config JSON": "rate-limit-policy-json",
    "Redis key-prefix sample stats to missing-TTL & memory-bloat report": "redis-keyspace-ttl-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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



def _exp_go01(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    def parts(v: Any) -> list[str] | None:
        if not ok(v): return None
        ps = [p.strip() for p in v.split("|")]
        return ps if ps and all(ps) else None
    if wf == "mfg-furrow-advance-cutback-eff":
        ap, ro = f["applied_gal"], f["runoff_gal"]
        if type(ap) is not int or type(ro) is not int or ap <= 0 or ro < 0 or ro > ap: return bad
        return {"task_id": wf, "status": "valid", "app_eff_pct": ((ap - ro) * 100) // ap, "retained_gal": ap - ro}
    if wf == "mfg-gdd-crop-phenology-tracker":
        tx, tn, bs, cr = f["tmax_f"], f["tmin_f"], f["base_f"], f["crop"]
        if type(tx) is not int or type(tn) is not int or type(bs) is not int or tx < tn or not ok(cr): return bad
        g = max(0, ((tx + tn) // 2) - bs)
        return {"task_id": wf, "status": "valid", "crop": cr.strip().lower(), "gdd": g, "growing": g > 0}
    if wf == "mfg-grain-bin-cone-volume-shrink":
        r, h, m = f["radius_ft"], f["height_ft"], f["moist_pct"]
        if type(r) is not int or type(h) is not int or type(m) is not int or r <= 0 or h <= 0 or not (0 <= m <= 40): return bad
        return {"task_id": wf, "status": "valid", "cyl_cuft": (314 * r * r * h) // 100, "needs_dry": m > 15}
    if wf == "mfg-grain-elevator-dockage-settle":
        gr, tr, fm = f["gross_lb"], f["tare_lb"], f["fm_pct"]
        if type(gr) is not int or type(tr) is not int or type(fm) is not int or gr <= tr or tr < 0 or not (0 <= fm <= 50): return bad
        net = gr - tr
        return {"task_id": wf, "status": "valid", "net_lb": net, "pay_lb": net - (net * fm) // 100}
    if wf == "mfg-grassed-waterway-tractive-qa":
        v, lm = f["vel_fps10"], f["limit_fps10"]
        if type(v) is not int or type(lm) is not int or v < 0 or lm <= 0: return bad
        return {"task_id": wf, "status": "valid", "safe_velocity": v <= lm, "margin_fps10": lm - v}
    if wf == "mfg-greenhouse-dli-ppfd-hours":
        pp, hr, zn = f["ppfd"], f["hours"], f["zone"]
        if type(pp) is not int or type(hr) is not int or pp <= 0 or not (1 <= hr <= 24) or not ok(zn): return bad
        d = (pp * hr * 36) // 1000
        return {"task_id": wf, "status": "valid", "zone": zn.strip().upper(), "dli_x10": d, "high_light": d >= 160}
    if wf == "mfg-greenhouse-vpd-kpa-bounds":
        vp, rh, by = f["vpd_kpa100"], f["rh_pct"], f["bay"]
        if type(vp) is not int or type(rh) is not int or vp < 0 or not (0 <= rh <= 100) or not ok(by): return bad
        return {"task_id": wf, "status": "valid", "bay": by.strip().upper(), "botrytis_risk": vp < 45 or rh > 85, "vpd_kpa100": vp}
    if wf == "mfg-tile-nitrate-leach-load-bal":
        fl, no = f["flow_lps"], f["no3_mgl"]
        if type(fl) is not int or type(no) is not int or fl < 0 or no < 0: return bad
        return {"task_id": wf, "status": "valid", "load_mg_s": fl * no, "exceeds_mcl": no > 10}
    if wf == "mfg-tissue-culture-media-molar":
        bm, sx = f["batch_ml"], f["stock_x"]
        if type(bm) is not int or type(sx) is not int or bm <= 0 or sx <= 0: return bad
        return {"task_id": wf, "status": "valid", "stock_ml": bm // sx, "water_ml": bm - (bm // sx)}
    if wf == "mfg-windbreak-nrcs-costshare-tie":
        pl, al = f["planted"], f["alive"]
        if type(pl) is not int or type(al) is not int or pl <= 0 or al < 0 or al > pl: return bad
        p = (al * 100) // pl
        return {"task_id": wf, "status": "valid", "survival_pct": p, "costshare_ok": p >= 70}
    if wf == "mfg-yield-monitor-moisture-bu":
        wb, mp, sm = f["wet_bu"], f["moist_pct"], f["std_moist"]
        if type(wb) is not int or type(mp) is not int or type(sm) is not int or wb <= 0 or not (0 <= mp <= 45) or not (10 <= sm <= 20): return bad
        return {"task_id": wf, "status": "valid", "dry_bu": (wb * (100 - mp)) // (100 - sm), "shrunk": mp > sm}
    if wf == "cron-queue-worker-sizing":
        rp, lm = f["rps"], f["lat_ms"]
        if type(rp) is not int or type(lm) is not int or rp <= 0 or lm <= 0: return bad
        return {"task_id": wf, "status": "valid", "min_workers": max(1, (rp * lm + 999) // 1000)}
    if wf == "db-connection-pool-calc":
        mc, rp, rv = f["max_conn"], f["replicas"], f["reserve"]
        if type(mc) is not int or type(rp) is not int or type(rv) is not int or mc <= rv or rp <= 0 or rv < 0: return bad
        return {"task_id": wf, "status": "valid", "pool_per_replica": (mc - rv) // rp, "usable_conn": mc - rv}
    if wf == "grpc-proto-compat-check":
        if type(f["field_num_chg"]) is not bool or type(f["type_chg"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "wire_breaking": f["field_num_chg"] or f["type_chg"]}
    if wf == "idempotency-key-spec":
        if f["method"] not in ("POST", "PUT", "PATCH", "DELETE", "GET") or type(f["ttl_hr"]) is not int or f["ttl_hr"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "needs_key": f["method"] in ("POST", "PATCH"), "ttl_hr": f["ttl_hr"]}
    if wf == "jwt-claims-audit":
        if not ok(f["alg"]) or type(f["has_exp"]) is not bool or type(f["has_iss"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "alg": f["alg"].strip(), "jwt_ok": f["alg"].strip().lower() != "none" and f["has_exp"] and f["has_iss"]}
    if wf == "openapi-pagination-lint":
        if type(f["has_cursor"]) is not bool or type(f["max_limit"]) is not int or f["max_limit"] < 0: return bad
        return {"task_id": wf, "status": "valid", "paginated_ok": f["has_cursor"] and 1 <= f["max_limit"] <= 1000}
    if wf == "postgres-index-advisor":
        cs = parts(f["cols"])
        if not ok(f["tbl"]) or not cs: return bad
        t = f["tbl"].strip().lower()
        return {"task_id": wf, "status": "valid", "index_name": f"idx_{t}_{'_'.join(c.lower() for c in cs)}", "col_cnt": len(cs)}
    if wf == "rate-limit-policy-json":
        tr, rm, br = f["tier"], f["rpm"], f["burst"]
        if tr not in ("free", "pro", "ent") or type(rm) is not int or type(br) is not int or rm <= 0 or br < 0: return bad
        return {"task_id": wf, "status": "valid", "tier": tr, "rps": max(1, rm // 60), "burst": br}
    if wf == "redis-keyspace-ttl-audit":
        tk, nt = f["total_keys"], f["no_ttl_keys"]
        if type(tk) is not int or type(nt) is not int or tk <= 0 or nt < 0 or nt > tk: return bad
        p = (nt * 100) // tk
        return {"task_id": wf, "status": "valid", "no_ttl_pct": p, "bloat_warn": p >= 25}
    return bad

CHECKERS = {k: _exp_go01 for k in REQ_SCHEMA}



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
