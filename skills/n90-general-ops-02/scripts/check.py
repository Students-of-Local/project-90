#!/usr/bin/env python3
"""Independent clean-room verifier for n90-general-ops-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

FX_MAP = {"USD": 100, "EUR": 108, "GBP": 127, "CAD": 73, "INR": 1}

TITLE_TO_SLUG: dict[str, str] = {
    "Employee Volunteer-Time-Off (VTO) hours + dollar-for-doer claims to cap": "hr-biz-corp-volunteer-pto-match",
    "Holiday swag/gift-basket shipment CSV to IRC §274(j) $25/$75 safety cap": "hr-biz-employee-gift-75-tax-cap",
    "Plant/clinic employee locker & keycard inventory CSV to term cleanup": "hr-biz-workplace-lockers-audit",
    "Global compensation band table USD/EUR/GBP/CAD/INR to quarterly FX lock": "hr-biz-salary-band-currency-fx",
    "Projected plant 2nd/3rd/weekend shift headcounts to annual diff budget": "hr-biz-shift-differential-budget",
    "Stale uncashed payroll checks (>90d) + state dormancy table to escheat": "hr-biz-unclaimed-paycheck-escheat",
    "Pre-upload HRIS bulk-load CSV (EIB/import) to ref-ID & date lint QA": "hr-biz-workday-hris-import-lint",
    "Active 1099/vendor consultants CSV to signed PIIA/IP & W-9 pre-pay QA": "hr-biz-contractor-ndas-ip-gate",
    "Employee direct-deposit routing+account hashes CSV to duplicate-bank": "hr-biz-shared-bank-acct-payroll",
    "Local bookmark archiver JSON + status codes to cleanup plan": "sec-karakeep-hoarder-export",
    "Homelab bare-metal recovery manifest to acyclic restore DAG": "sec-homelab-runbook-recovery",
    "IoT device MAC/IP/port matrix to minimal LAN-only firewall": "sec-home-iot-subnet-firewall",
    "Post-outage homelab host watt/boot table to staggered WoL plan": "sec-homelab-power-seq-boot",
    "Dairy mixer-wagon TMR ingredient weights & lab DM% to NDF, CP & NE_L ration": "mfg-dairy-tmr-ration-dm-nel-bal",
    "Bulk-tank milk pickups + lab fat/protein/SCC CSV to FMMO milk-check tie-out": "mfg-dairy-milk-check-component",
    "Swine barn inventory weights + feed specs to SID-lysine ratio & min CFM/head": "mfg-swine-phase-lysine-vent-cfm",
    "Forestry BAF prism / fixed-plot DBH & merchantable logs CSV to Scribner BF/ac": "mfg-timber-cruise-prism-bf-calc",
    "WWTP influent vs effluent BOD5 & TSS paired CSV to >=85% secondary removal QA": "mfg-wwtp-bod-tss-85pct-removal",
    "EPA MSGP quarterly stormwater outfall analytical CSV to 4-qtr benchmark avg": "mfg-msgp-stormwater-benchmark-qa",
    "Cooling-water intake pump GPM & traveling-screen open area to <=0.5 fps QA": "mfg-cwa-316b-intake-screen-fps",
}

SPEC_KEYS: dict[str, tuple[str, ...]] = {
    "hr-biz-corp-volunteer-pto-match": ("vto_hrs", "max_hrs"),
    "hr-biz-employee-gift-75-tax-cap": ("gift_cents",),
    "hr-biz-workplace-lockers-audit": ("term_ids", "assigned_ids"),
    "hr-biz-salary-band-currency-fx": ("currency", "amount_units"),
    "hr-biz-shift-differential-budget": ("headcount", "diff_cents_hr"),
    "hr-biz-unclaimed-paycheck-escheat": ("age_days", "dormancy_days"),
    "hr-biz-workday-hris-import-lint": ("ref_ids",),
    "hr-biz-contractor-ndas-ip-gate": ("has_piia", "has_w9"),
    "hr-biz-shared-bank-acct-payroll": ("acct_hashes",),
    "sec-karakeep-hoarder-export": ("status_codes",),
    "sec-homelab-runbook-recovery": ("edges",),
    "sec-home-iot-subnet-firewall": ("mac_addr", "port"),
    "sec-homelab-power-seq-boot": ("watts_list", "max_watts"),
    "mfg-dairy-tmr-ration-dm-nel-bal": ("as_fed_kg", "dm_pct"),
    "mfg-dairy-milk-check-component": ("lbs", "scc_k"),
    "mfg-swine-phase-lysine-vent-cfm": ("head_count", "cfm_each"),
    "mfg-timber-cruise-prism-bf-calc": ("dbh_in", "logs"),
    "mfg-wwtp-bod-tss-85pct-removal": ("inf_mg", "eff_mg"),
    "mfg-msgp-stormwater-benchmark-qa": ("qtr_vals", "limit_val"),
    "mfg-cwa-316b-intake-screen-fps": ("gpm", "open_sqft"),
}


def clean_str(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def split_items(v: Any) -> list[str] | None:
    if not clean_str(v): return None
    out = [x.strip() for x in v.split("|") if x.strip()]
    return out if out else None


def parse_nn_ints(v: Any) -> list[int] | None:
    raw = split_items(v)
    if raw is None: return None
    vals: list[int] = []
    for tok in raw:
        if re.fullmatch(r"[0-9]+", tok) is None: return None
        vals.append(int(tok))
    return vals


def err_out(slug: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": code}


def miss_out(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}


def v_vto(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    v, m = d.get("vto_hrs"), d.get("max_hrs")
    if type(v) is not int or v < 0 or type(m) is not int or m <= 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "eligible_hrs": v if v < m else m, "over_cap": v > m}


def v_gift(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    g = d.get("gift_cents")
    if type(g) is not int or g < 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "within_25": g <= 2500, "within_75": g <= 7500}


def v_lockers(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    t, a = split_items(d.get("term_ids")), split_items(d.get("assigned_ids"))
    if t is None or a is None: return err_out(slug)
    hit = sorted(set(t) & set(a))
    return {"task_id": slug, "status": "valid", "reclaim_ids": hit, "count": len(hit)}


def v_fx(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    c, u = d.get("currency"), d.get("amount_units")
    if not clean_str(c) or type(u) is not int or u < 0: return err_out(slug)
    cu = c.strip().upper()
    if cu not in FX_MAP: return err_out(slug)
    return {"task_id": slug, "status": "valid", "usd_cents": u * FX_MAP[cu]}


def v_shift_diff(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    hc, dc = d.get("headcount"), d.get("diff_cents_hr")
    if type(hc) is not int or hc < 0 or type(dc) is not int or dc < 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "annual_cents": hc * dc * 2080}


def v_escheat(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ag, dm = d.get("age_days"), d.get("dormancy_days")
    if type(ag) is not int or ag < 0 or type(dm) is not int or dm <= 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "stale_90d": ag > 90, "escheat_due": ag >= dm}


def v_eib(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    rs = split_items(d.get("ref_ids"))
    if rs is None: return err_out(slug)
    bad = 0
    for x in rs:
        if re.fullmatch(r"[A-Z]{2,4}-[0-9]+", x) is None: bad += 1
    return {"task_id": slug, "status": "valid", "count": len(rs), "bad_count": bad}


def v_piia(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    p, w = d.get("has_piia"), d.get("has_w9")
    if type(p) is not bool or type(w) is not bool: return err_out(slug)
    return {"task_id": slug, "status": "valid", "cleared": p and w}


def v_dup_bank(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    hs = split_items(d.get("acct_hashes"))
    if hs is None: return err_out(slug)
    df = len(hs) - len(set(hs))
    return {"task_id": slug, "status": "valid", "dup_count": df, "flagged": df > 0}


def v_karakeep(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    cs = parse_nn_ints(d.get("status_codes"))
    if cs is None: return err_out(slug)
    n = 0
    for c in cs:
        if c >= 400: n += 1
    return {"task_id": slug, "status": "valid", "total": len(cs), "dead_count": n}


def v_homelab_dag(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    es = split_items(d.get("edges"))
    if es is None: return err_out(slug)
    indeg: dict[str, int] = {}
    graph: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for row in es:
        ps = row.split(":")
        if len(ps) != 2 or not ps[0].strip() or not ps[1].strip(): return err_out(slug)
        u, v = ps[0].strip(), ps[1].strip()
        nodes.update((u, v))
        graph.setdefault(u, []).append(v)
        indeg[v] = indeg.get(v, 0) + 1
        indeg.setdefault(u, indeg.get(u, 0))
    q = [n for n in nodes if indeg[n] == 0]
    seen = 0
    while q:
        cur = q.pop()
        seen += 1
        for nxt in graph.get(cur, []):
            indeg[nxt] -= 1
            if indeg[nxt] == 0: q.append(nxt)
    return {"task_id": slug, "status": "valid", "edge_count": len(es), "has_cycle": seen != len(nodes)}


def v_iot_fw(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    mac, port = d.get("mac_addr"), d.get("port")
    if not clean_str(mac) or type(port) is not int or port <= 0 or port > 65535: return err_out(slug)
    s = mac.strip().lower()
    if re.fullmatch(r"([0-9a-f]{2}:){5}[0-9a-f]{2}", s) is None: return err_out(slug)
    return {"task_id": slug, "status": "valid", "mac": s, "port": port, "lan_only": True}


def v_power_seq(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ws, mx = parse_nn_ints(d.get("watts_list")), d.get("max_watts")
    if ws is None or type(mx) is not int or mx <= 0: return err_out(slug)
    sm = sum(ws)
    return {"task_id": slug, "status": "valid", "total_watts": sm, "stagger_needed": sm > mx}


def v_dairy_tmr(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    af, dm = d.get("as_fed_kg"), d.get("dm_pct")
    if type(af) is not int or af < 0 or type(dm) is not int or dm < 0 or dm > 100: return err_out(slug)
    return {"task_id": slug, "status": "valid", "dm_kg_x10": (af * dm) // 10}


def v_milk(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    lb, sc = d.get("lbs"), d.get("scc_k")
    if type(lb) is not int or lb < 0 or type(sc) is not int or sc < 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "cwt": lb // 100, "grade_a_ok": sc <= 750}


def v_swine(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    hc, ce = d.get("head_count"), d.get("cfm_each")
    if type(hc) is not int or hc < 0 or type(ce) is not int or ce <= 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "min_cfm": hc * ce}


def v_timber(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    db, lg = d.get("dbh_in"), d.get("logs")
    if type(db) is not int or db <= 0 or type(lg) is not int or lg <= 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "est_bf": (db * db * lg) // 4}


def v_wwtp(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    inf, eff = d.get("inf_mg"), d.get("eff_mg")
    if type(inf) is not int or inf <= 0 or type(eff) is not int or eff < 0 or eff > inf: return err_out(slug)
    pct = ((inf - eff) * 100) // inf
    return {"task_id": slug, "status": "valid", "removal_pct": pct, "compliant": pct >= 85}


def v_msgp(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    qv, lv = parse_nn_ints(d.get("qtr_vals")), d.get("limit_val")
    if qv is None or len(qv) != 4 or type(lv) is not int or lv <= 0: return err_out(slug)
    avg = sum(qv) // 4
    return {"task_id": slug, "status": "valid", "avg": avg, "exceeds": avg > lv}


def v_316b(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    gp, sq = d.get("gpm"), d.get("open_sqft")
    if type(gp) is not int or gp < 0 or type(sq) is not int or sq <= 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "compliant": (gp * 1000) <= (sq * 224415)}


VERIFIERS = {
    "hr-biz-corp-volunteer-pto-match": v_vto,
    "hr-biz-employee-gift-75-tax-cap": v_gift,
    "hr-biz-workplace-lockers-audit": v_lockers,
    "hr-biz-salary-band-currency-fx": v_fx,
    "hr-biz-shift-differential-budget": v_shift_diff,
    "hr-biz-unclaimed-paycheck-escheat": v_escheat,
    "hr-biz-workday-hris-import-lint": v_eib,
    "hr-biz-contractor-ndas-ip-gate": v_piia,
    "hr-biz-shared-bank-acct-payroll": v_dup_bank,
    "sec-karakeep-hoarder-export": v_karakeep,
    "sec-homelab-runbook-recovery": v_homelab_dag,
    "sec-home-iot-subnet-firewall": v_iot_fw,
    "sec-homelab-power-seq-boot": v_power_seq,
    "mfg-dairy-tmr-ration-dm-nel-bal": v_dairy_tmr,
    "mfg-dairy-milk-check-component": v_milk,
    "mfg-swine-phase-lysine-vent-cfm": v_swine,
    "mfg-timber-cruise-prism-bf-calc": v_timber,
    "mfg-wwtp-bod-tss-85pct-removal": v_wwtp,
    "mfg-msgp-stormwater-benchmark-qa": v_msgp,
    "mfg-cwa-316b-intake-screen-fps": v_316b,
}


def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in VERIFIERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return err_out(slug, "bad_shape")
    allowed = set(SPEC_KEYS[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return err_out(slug, "bad_input")
    absent = [key for key in SPEC_KEYS[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return miss_out(slug, absent)
    return VERIFIERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if wf is None:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    wf = TITLE_TO_SLUG.get(s[len(pfx):].strip())
                    break
        elif s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true": bullets[k] = True
            elif rv == "false": bullets[k] = False
            elif re.fullmatch(r"-?[0-9]+", rv): bullets[k] = int(rv)
            else: bullets[k] = rv
    return wf, bullets


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str): memo = ""
    raw = output_text.strip()
    if not raw: return ["FIX: empty output; return compact JSON only."]
    try: obj = json.loads(raw)
    except Exception: return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict: return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in SPEC_KEYS: return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is not None and slug != wf_exp: return [f"FIX: workflow must match the memo Subject row ({wf_exp})."]
        if type(fields) is not dict: return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        if wf_exp is not None:
            for k in bullets:
                if k not in fields: return [f"FIX: include explicit input bullet key {k}."]
            allowed = set(SPEC_KEYS[slug])
            for k in fields:
                if k not in allowed:
                    return [f"FIX: omit unknown key {k} not in the workflow schema."]
                if k not in bullets and not (fields[k] is None or fields[k] == ""):
                    pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
                    return [f"FIX: DELETE unrequested key \"{k}\" (not a bullet in the memo). Emit ONLY these keys: [{pkeys}]."]
            for k in bullets:
                if type(fields[k]) is not type(bullets[k]) or fields[k] != bullets[k]:
                    if type(bullets[k]) is str and type(fields[k]) is not str:
                        return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                    if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                        return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                    return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"): return ["FIX: unrecognized status value."]
        if wf_exp is not None and obj.get("task_id") != wf_exp: return ["FIX: task_id must match the memo Subject row."]
        if wf_exp is not None and obj != compute_expected({"workflow": wf_exp, "fields": bullets}):
            pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
            exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY these exact key(s) with exact JSON types: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: output exactly {\"workflow\":\"<slug>\",\"fields\":{...}}."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt: return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict: return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if got == exp else ["FIX: computed result does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade"); return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs: print(e)
        return 1
    print("PASS"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
