#!/usr/bin/env python3
"""Independent clean-room verifier for n92-office-ops-07 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Casual voice memo transcript to recipient-linked gift-idea ledger JSON": "ops-omni-spoken-gift-idea-log",
    "Woodshop voice measurements to fractional-inch & decimal-mm cutlist CSV": "ops-omni-spoken-woodshop-cuts",
    "Field birding voice memo to species count, trail & ISO-time eBird CSV": "ops-omni-spoken-birding-ebird",
    "Backyard telescope voice memo to Messier/NGC ID, eyepiece mm & log CSV": "ops-omni-spoken-astronomy-obs",
    "Portable ham-radio QSO voice recap to valid ADIF tag-length log file": "ops-omni-spoken-ham-qso-adif",
    "Bilingual study voice memo transcript to 3-col Anki TSV flashcards": "ops-omni-spoken-vocab-anki",
    "Follow-up meeting transcript vs open action CSV to Done/Blocked diff": "ops-omni-spoken-action-status",
    "Incident war-room voice transcript to UTC timeline & owner decision JSON": "ops-omni-spoken-incident-bridge",
    "Shop/site voice near-miss report to zone ID, hazard enum & action JSON": "ops-omni-spoken-safety-nearmiss",
    "Driver pre-trip walkaround voice log to DOT pass/defect checklist CSV": "ops-omni-spoken-vehicle-precheck",
    "HVAC field tech voice wrap-up to superheat/subcool F, amps & parts JSON": "ops-omni-spoken-hvac-tech-log",
    "Recorded narration ASR vs script cues to skipped-line & retake CSV": "ops-omni-spoken-script-sync",
    "Commute brainstorm voice memo to structured thesis & claim-check list": "ops-omni-spoken-essay-outline",
    "Second-by-second run pace/watt + HR CSV to Pa:Hr aerobic decoupling %": "ops-fit-running-hr-drift-decouple",
    "Submax weight & reps CSV (1..12 reps) to Epley/Brzycki 1RM & % grid": "ops-fit-1rm-epley-brzycki-table",
    "Peak training block CSV + deload rules (-40% sets/-10% load) to deload CSV": "ops-fit-microcycle-deload-scale",
    "Climbing send log CSV (V-scale/YDS/Font) to tick pyramid & max-grade CSV": "ops-fit-climbing-grade-pyramid",
    "Basketball box-score CSV (FGM/3PM/FTM/TOV) to eFG%, TS% & NetRtg audit": "ops-fit-basketball-ts-efg-per",
    "Baseball batting CSV + linear weights JSON to BA, OBP, SLG, OPS & wOBA": "ops-fit-baseball-woba-ops-calc",
    "Browser HAR capture JSON to third-party cookies & pre-consent beacon QA": "ops-web-cookie-tracker-har-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "ops-omni-spoken-gift-idea-log": ('recipient', 'idea'),
    "ops-omni-spoken-woodshop-cuts": ('inches_x16',),
    "ops-omni-spoken-birding-ebird": ('species', 'counts'),
    "ops-omni-spoken-astronomy-obs": ('target_id', 'eyepiece_mm'),
    "ops-omni-spoken-ham-qso-adif": ('callsign', 'band'),
    "ops-omni-spoken-vocab-anki": ('front', 'back'),
    "ops-omni-spoken-action-status": ('open_ids', 'done_ids'),
    "ops-omni-spoken-incident-bridge": ('owner', 'sev'),
    "ops-omni-spoken-safety-nearmiss": ('zone', 'hazard'),
    "ops-omni-spoken-vehicle-precheck": ('items', 'defects'),
    "ops-omni-spoken-hvac-tech-log": ('suction_f', 'sat_f'),
    "ops-omni-spoken-script-sync": ('script_n', 'read_n'),
    "ops-omni-spoken-essay-outline": ('claims',),
    "ops-fit-running-hr-drift-decouple": ('ef1', 'ef2'),
    "ops-fit-1rm-epley-brzycki-table": ('weight_lb', 'reps'),
    "ops-fit-microcycle-deload-scale": ('sets', 'load_lb'),
    "ops-fit-climbing-grade-pyramid": ('grades',),
    "ops-fit-basketball-ts-efg-per": ('fgm', 'tpm', 'fga'),
    "ops-fit-baseball-woba-ops-calc": ('hits', 'ab'),
    "ops-web-cookie-tracker-har-audit": ('hosts', 'first_party'),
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



def _expected_render(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "ops-omni-spoken-gift-idea-log":
        rc, id_ = f["recipient"], f["idea"]
        if type(rc) is not str or not rc.strip() or type(id_) is not str or not id_.strip(): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "recipient": rc.strip(), "idea": id_.strip()}
    if wf == "ops-omni-spoken-woodshop-cuts":
        xs = _num_pipe(f["inches_x16"])
        if xs is None or any(x <= 0 for x in xs): return _fail_rec(wf)
        mm = [(x * 254 + 80) // 160 for x in xs]
        return {"task_id": wf, "status": "valid", "mm_list": mm, "count": len(mm)}
    if wf == "ops-omni-spoken-birding-ebird":
        sp, ct = _tok_pipe(f["species"]), _num_pipe(f["counts"])
        if sp is None or ct is None or len(sp) != len(ct) or any(x <= 0 for x in ct): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "species_n": len(sp), "total": sum(ct)}
    if wf == "ops-omni-spoken-astronomy-obs":
        tid, ep = f["target_id"], f["eyepiece_mm"]
        if type(tid) is not str or not tid.strip() or type(ep) is not int or ep <= 0: return _fail_rec(wf)
        tu = tid.strip().upper()
        return {"task_id": wf, "status": "valid", "catalog_ok": tu.startswith("M") or tu.startswith("NGC"), "target": tu}
    if wf == "ops-omni-spoken-ham-qso-adif":
        cs, bd = f["callsign"], f["band"]
        if type(cs) is not str or not cs.strip() or type(bd) is not str or not bd.strip(): return _fail_rec(wf)
        c, b = cs.strip().upper(), bd.strip().lower()
        return {"task_id": wf, "status": "valid", "adif": f"<CALL:{len(c)}>{c}<BAND:{len(b)}>{b}<EOR>"}
    if wf == "ops-omni-spoken-vocab-anki":
        fr, bk = f["front"], f["back"]
        if type(fr) is not str or not fr.strip() or type(bk) is not str or not bk.strip(): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "card": fr.strip() + " -> " + bk.strip()}
    if wf == "ops-omni-spoken-action-status":
        op, dn = _tok_pipe(f["open_ids"]), _tok_pipe(f["done_ids"])
        if op is None or dn is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "remaining": sorted(set(op) - set(dn)), "closed": len(set(op) & set(dn))}
    if wf == "ops-omni-spoken-incident-bridge":
        ow, sv = f["owner"], f["sev"]
        if type(ow) is not str or not ow.strip() or type(sv) is not str or sv not in ("SEV1", "SEV2", "SEV3"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "page": sv == "SEV1", "owner": ow.strip()}
    if wf == "ops-omni-spoken-safety-nearmiss":
        zn, hz = f["zone"], f["hazard"]
        if type(zn) is not str or not zn.strip() or type(hz) is not str or hz not in ("SLIP", "FALL", "ELEC", "BURN"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "zone": zn.strip().upper(), "hazard": hz}
    if wf == "ops-omni-spoken-vehicle-precheck":
        it, df = _tok_pipe(f["items"]), _tok_pipe(f["defects"])
        if it is None or df is None: return _fail_rec(wf)
        issues = {x for x in df if x.lower() != "none"}
        return {"task_id": wf, "status": "valid", "defect_n": len(issues), "pass": len(issues) == 0}
    if wf == "ops-omni-spoken-hvac-tech-log":
        sc, st = f["suction_f"], f["sat_f"]
        if type(sc) is not int or type(st) is not int: return _fail_rec(wf)
        sh = sc - st
        return {"task_id": wf, "status": "valid", "superheat_f": sh, "ok": 8 <= sh <= 14}
    if wf == "ops-omni-spoken-script-sync":
        sn, rn = f["script_n"], f["read_n"]
        if type(sn) is not int or type(rn) is not int or sn <= 0 or rn < 0 or rn > sn: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "skipped": sn - rn, "complete": rn == sn}
    if wf == "ops-omni-spoken-essay-outline":
        cl = _tok_pipe(f["claims"])
        if cl is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "count": len(cl), "needs_cite": len(cl) > 0}
    if wf == "ops-fit-running-hr-drift-decouple":
        e1, e2 = f["ef1"], f["ef2"]
        if type(e1) is not int or type(e2) is not int or e1 <= 0 or e2 <= 0: return _fail_rec(wf)
        dr = ((e1 - e2) * 100) // e1
        return {"task_id": wf, "status": "valid", "drift_pct": dr, "coupled": dr <= 5}
    if wf == "ops-fit-1rm-epley-brzycki-table":
        w, r = f["weight_lb"], f["reps"]
        if type(w) is not int or type(r) is not int or w <= 0 or not (1 <= r <= 12): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "epley_lb": w if r == 1 else (w * (30 + r) + 15) // 30}
    if wf == "ops-fit-microcycle-deload-scale":
        st, ld = f["sets"], f["load_lb"]
        if type(st) is not int or type(ld) is not int or st <= 0 or ld <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "deload_sets": max(1, (st * 6 + 5) // 10), "deload_lb": (ld * 9 + 5) // 10}
    if wf == "ops-fit-climbing-grade-pyramid":
        gs = _num_pipe(f["grades"])
        if gs is None or any(x < 0 for x in gs): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "max_v": max(gs), "sends": len(gs)}
    if wf == "ops-fit-basketball-ts-efg-per":
        fm, tp, fa = f["fgm"], f["tpm"], f["fga"]
        if any(type(x) is not int or x < 0 for x in (fm, tp, fa)) or fa <= 0 or tp > fm or fm > fa: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "efg_pct": ((fm * 2 + tp) * 50) // fa}
    if wf == "ops-fit-baseball-woba-ops-calc":
        h, ab = f["hits"], f["ab"]
        if type(h) is not int or type(ab) is not int or ab <= 0 or h < 0 or h > ab: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ba_x1000": (h * 1000) // ab}
    if wf == "ops-web-cookie-tracker-har-audit":
        hs, fp = _tok_pipe(f["hosts"]), f["first_party"]
        if hs is None or type(fp) is not str or not fp.strip(): return _fail_rec(wf)
        fl = fp.strip().lower()
        tp = sorted({h.lower() for h in hs if h.lower() != fl})
        return {"task_id": wf, "status": "valid", "third_party": tp, "count": len(tp)}
    return _fail_rec(wf)

CHECKERS = {k: _expected_render for k in REQ_SCHEMA}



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
        if s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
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
