#!/usr/bin/env python3
"""Deterministic renderer for n92-office-ops-07 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_gift(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, id_ = f["recipient"], f["idea"]
    if type(rc) is not str or not rc.strip() or type(id_) is not str or not id_.strip(): return _inv(wf)
    return {"task_id": wf, "status": "valid", "recipient": rc.strip(), "idea": id_.strip()}

def _r_wood(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    xs = _pints(f["inches_x16"])
    if xs is None or any(x <= 0 for x in xs): return _inv(wf)
    mm = [(x * 254 + 80) // 160 for x in xs]
    return {"task_id": wf, "status": "valid", "mm_list": mm, "count": len(mm)}

def _r_bird(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, ct = _plist(f["species"]), _pints(f["counts"])
    if sp is None or ct is None or len(sp) != len(ct) or any(x <= 0 for x in ct): return _inv(wf)
    return {"task_id": wf, "status": "valid", "species_n": len(sp), "total": sum(ct)}

def _r_astro(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tid, ep = f["target_id"], f["eyepiece_mm"]
    if type(tid) is not str or not tid.strip() or type(ep) is not int or ep <= 0: return _inv(wf)
    tu = tid.strip().upper()
    ok = tu.startswith("M") or tu.startswith("NGC")
    return {"task_id": wf, "status": "valid", "catalog_ok": ok, "target": tu}

def _r_ham(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, bd = f["callsign"], f["band"]
    if type(cs) is not str or not cs.strip() or type(bd) is not str or not bd.strip(): return _inv(wf)
    c = cs.strip().upper()
    b = bd.strip().lower()
    return {"task_id": wf, "status": "valid", "adif": f"<CALL:{len(c)}>{c}<BAND:{len(b)}>{b}<EOR>"}

def _r_anki(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fr, bk = f["front"], f["back"]
    if type(fr) is not str or not fr.strip() or type(bk) is not str or not bk.strip(): return _inv(wf)
    return {"task_id": wf, "status": "valid", "card": fr.strip() + " -> " + bk.strip()}

def _r_act(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, dn = _plist(f["open_ids"]), _plist(f["done_ids"])
    if op is None or dn is None: return _inv(wf)
    rem = sorted(set(op) - set(dn))
    return {"task_id": wf, "status": "valid", "remaining": rem, "closed": len(set(op) & set(dn))}

def _r_inc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ow, sv = f["owner"], f["sev"]
    if type(ow) is not str or not ow.strip() or type(sv) is not str or sv not in ("SEV1", "SEV2", "SEV3"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "page": sv == "SEV1", "owner": ow.strip()}

def _r_nm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    zn, hz = f["zone"], f["hazard"]
    if type(zn) is not str or not zn.strip() or type(hz) is not str or hz not in ("SLIP", "FALL", "ELEC", "BURN"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "zone": zn.strip().upper(), "hazard": hz}

def _r_dot(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    it, df = _plist(f["items"]), _plist(f["defects"])
    if it is None or df is None: return _inv(wf)
    bad = sorted({x for x in df if x.lower() != "none"})
    return {"task_id": wf, "status": "valid", "defect_n": len(bad), "pass": len(bad) == 0}

def _r_hvac(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, st = f["suction_f"], f["sat_f"]
    if type(sc) is not int or type(st) is not int: return _inv(wf)
    sh = sc - st
    return {"task_id": wf, "status": "valid", "superheat_f": sh, "ok": 8 <= sh <= 14}

def _r_scr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, rn = f["script_n"], f["read_n"]
    if type(sn) is not int or type(rn) is not int or sn <= 0 or rn < 0 or rn > sn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "skipped": sn - rn, "complete": rn == sn}

def _r_ess(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cl = _plist(f["claims"])
    if cl is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "count": len(cl), "needs_cite": len(cl) > 0}

def _r_hr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    e1, e2 = f["ef1"], f["ef2"]
    if type(e1) is not int or type(e2) is not int or e1 <= 0 or e2 <= 0: return _inv(wf)
    drift = ((e1 - e2) * 100) // e1
    return {"task_id": wf, "status": "valid", "drift_pct": drift, "coupled": drift <= 5}

def _r_1rm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, r = f["weight_lb"], f["reps"]
    if type(w) is not int or type(r) is not int or w <= 0 or not (1 <= r <= 12): return _inv(wf)
    epley = w if r == 1 else (w * (30 + r) + 15) // 30
    return {"task_id": wf, "status": "valid", "epley_lb": epley}

def _r_dl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, ld = f["sets"], f["load_lb"]
    if type(st) is not int or type(ld) is not int or st <= 0 or ld <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "deload_sets": max(1, (st * 6 + 5) // 10), "deload_lb": (ld * 9 + 5) // 10}

def _r_clm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gs = _pints(f["grades"])
    if gs is None or any(x < 0 for x in gs): return _inv(wf)
    return {"task_id": wf, "status": "valid", "max_v": max(gs), "sends": len(gs)}

def _r_bball(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fm, tp, fa = f["fgm"], f["tpm"], f["fga"]
    if any(type(x) is not int or x < 0 for x in (fm, tp, fa)) or fa <= 0 or tp > fm or fm > fa: return _inv(wf)
    efg = ((fm * 2 + tp) * 50) // fa
    return {"task_id": wf, "status": "valid", "efg_pct": efg}

def _r_bb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h, ab = f["hits"], f["ab"]
    if type(h) is not int or type(ab) is not int or ab <= 0 or h < 0 or h > ab: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ba_x1000": (h * 1000) // ab}

def _r_har(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, fp = _plist(f["hosts"]), f["first_party"]
    if hs is None or type(fp) is not str or not fp.strip(): return _inv(wf)
    fp_l = fp.strip().lower()
    tp = sorted({h.lower() for h in hs if h.lower() != fp_l})
    return {"task_id": wf, "status": "valid", "third_party": tp, "count": len(tp)}

HANDLERS = {
    "ops-omni-spoken-gift-idea-log": _r_gift, "ops-omni-spoken-woodshop-cuts": _r_wood,
    "ops-omni-spoken-birding-ebird": _r_bird, "ops-omni-spoken-astronomy-obs": _r_astro,
    "ops-omni-spoken-ham-qso-adif": _r_ham, "ops-omni-spoken-vocab-anki": _r_anki,
    "ops-omni-spoken-action-status": _r_act, "ops-omni-spoken-incident-bridge": _r_inc,
    "ops-omni-spoken-safety-nearmiss": _r_nm, "ops-omni-spoken-vehicle-precheck": _r_dot,
    "ops-omni-spoken-hvac-tech-log": _r_hvac, "ops-omni-spoken-script-sync": _r_scr,
    "ops-omni-spoken-essay-outline": _r_ess, "ops-fit-running-hr-drift-decouple": _r_hr,
    "ops-fit-1rm-epley-brzycki-table": _r_1rm, "ops-fit-microcycle-deload-scale": _r_dl,
    "ops-fit-climbing-grade-pyramid": _r_clm, "ops-fit-basketball-ts-efg-per": _r_bball,
    "ops-fit-baseball-woba-ops-calc": _r_bb, "ops-web-cookie-tracker-har-audit": _r_har,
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
