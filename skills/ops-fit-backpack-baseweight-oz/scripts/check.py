#!/usr/bin/env python3
"""Independent clean-room verifier for ops-fit-backpack-baseweight-oz (3 fitness/sports standards)."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
import json
import math
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "pack": "ops-fit-backpack-baseweight-oz",
    "shots": "ops-fit-soccer-xg-shot-rollup",
    "shoes": "ops-fit-strava-shoe-mileage-log",
}

LB_GRAMS_NUM = 45359237
LB_GRAMS_DEN = 100000
MAX_NUM = 1000000


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(tok)


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_const, parse_int=_parse_int)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _name_ok(v: Any) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= 64):
        return None
    if v != v.strip():
        return None
    return v


def _int_exact(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _num_dec(v: Any, lo: Decimal, hi: Decimal) -> Decimal | None:
    if type(v) not in (int, float):
        return None
    if type(v) is float and not math.isfinite(v):
        return None
    with localcontext() as ctx:
        ctx.prec = 400
        d = Decimal(str(v))
        if not (lo <= d <= hi):
            return None
        return d


def _round6_num(d: Decimal) -> float:
    with localcontext() as ctx:
        ctx.prec = 400
        ctx.rounding = ROUND_HALF_EVEN
        q = d.quantize(Decimal("0.000001"))
        v = float(q)
        return 0.0 if v == 0 else v


def _parse_strict_csv(text: str, expected_header: list[str], allow_empty: bool) -> list[dict[str, str]] | None:
    """Strict RFC 4180 CSV parser preserving quoted LF/CRLF, rejecting stray quotes & unquoted bare CR."""
    if type(text) is not str or not text or len(text) > 100000:
        return None
    rows: list[list[str]] = []
    cur_row: list[str] = []
    i = 0
    n = len(text)
    ncols = len(expected_header)
    while i < n:
        if text[i] == '"':
            i += 1
            buf: list[str] = []
            closed = False
            while i < n:
                ch = text[i]
                if ch == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        buf.append('"')
                        i += 2
                    else:
                        i += 1
                        closed = True
                        break
                else:
                    buf.append(ch)
                    i += 1
            if not closed:
                return None
            cur_row.append("".join(buf))
            if i == n:
                rows.append(cur_row)
                cur_row = []
                break
            if text[i] == ",":
                i += 1
                if i == n:
                    cur_row.append("")
                    rows.append(cur_row)
                    cur_row = []
            elif text[i] == "\n":
                rows.append(cur_row)
                cur_row = []
                i += 1
            elif text[i] == "\r":
                if i + 1 < n and text[i + 1] == "\n":
                    rows.append(cur_row)
                    cur_row = []
                    i += 2
                else:
                    return None
            else:
                return None
        else:
            start = i
            while i < n and text[i] not in (",", "\n", "\r", '"'):
                i += 1
            if i < n and text[i] == '"':
                return None
            cur_row.append(text[start:i])
            if i == n:
                rows.append(cur_row)
                cur_row = []
                break
            if text[i] == ",":
                i += 1
                if i == n:
                    cur_row.append("")
                    rows.append(cur_row)
                    cur_row = []
            elif text[i] == "\n":
                rows.append(cur_row)
                cur_row = []
                i += 1
            elif text[i] == "\r":
                if i + 1 < n and text[i + 1] == "\n":
                    rows.append(cur_row)
                    cur_row = []
                    i += 2
                else:
                    return None
            else:
                return None
    if not rows or rows[0] != expected_header:
        return None
    data = rows[1:]
    if not allow_empty and len(data) == 0:
        return None
    if len(data) > 200:
        return None
    out: list[dict[str, str]] = []
    for r in data:
        if len(r) != ncols:
            return None
        out.append(dict(zip(expected_header, r)))
    return out


def _csv_int(s: str, lo: int, hi: int) -> int | None:
    if not s or not s.isascii() or not s.isdigit() or (len(s) > 1 and s[0] == "0") or len(s) > 10:
        return None
    v = int(s)
    return v if lo <= v <= hi else None


def _csv_dec(s: str, lo: Decimal, hi: Decimal) -> Decimal | None:
    if not s or s != s.strip() or len(s) > 32:
        return None
    if s[0] in ("+", "-"):
        return None
    ps = s.split(".")
    if len(ps) > 2 or not all(p.isascii() and p.isdigit() for p in ps if p != ""):
        return None
    if len(ps) == 1 and not ps[0]:
        return None
    if len(ps) == 2 and (not ps[0] or not ps[1]):
        return None
    with localcontext() as ctx:
        ctx.prec = 400
        d = Decimal(s)
        if not (lo <= d <= hi):
            return None
        fv = float(s)
        if not math.isfinite(fv) or Decimal(str(fv)) != d:
            return None
        return d


def _csv_bool(s: str) -> bool | None:
    if s == "true":
        return True
    if s == "false":
        return False
    return None


def _frac_str(f: Fraction) -> str:
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


def _mass_obj(g: int) -> dict[str, Any]:
    lb = Fraction(g * LB_GRAMS_DEN, LB_GRAMS_NUM)
    oz = lb * 16
    return {"grams": g, "oz": _frac_str(oz), "lb": _frac_str(lb)}


def _v_pack(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["items"]}
    if type(payload) is not dict:
        return _bad(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks or not ks.issubset({"items", "items_csv"}) or ks == {"items", "items_csv"}:
        if not ks:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["items"]}
        return _bad(tid, "bad_shape")
    if "items" in payload:
        raw_items = payload["items"]
        if raw_items is None:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["items"]}
        if type(raw_items) is not list:
            return _bad(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "grams", "group"} for r in raw_items):
            return _bad(tid, "bad_shape")
        if not (1 <= len(raw_items) <= 200):
            return _bad(tid, "bad_value")
        items = raw_items
    else:
        raw_csv = payload["items_csv"]
        if raw_csv is None:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["items_csv"]}
        parsed = _parse_strict_csv(raw_csv, ["id", "grams", "group"], allow_empty=False)
        if parsed is None:
            return _bad(tid, "bad_value")
        items = []
        for r in parsed:
            gv = _csv_int(r["grams"], 0, MAX_NUM)
            if gv is None:
                return _bad(tid, "bad_value")
            items.append({"id": r["id"], "grams": gv, "group": r["group"]})

    seen: set[str] = set()
    sums = {"pack": 0, "worn": 0, "consumable": 0}
    tot_g = 0
    for it in items:
        iid = _name_ok(it["id"])
        g = _int_exact(it["grams"], 0, MAX_NUM)
        grp = it["group"]
        if iid is None or iid in seen or g is None or type(grp) is not str or grp not in sums:
            return _bad(tid, "bad_value")
        seen.add(iid)
        sums[grp] += g
        tot_g += g

    g_cons = (sums["pack"] + sums["worn"] + sums["consumable"]) == tot_g
    lb_p = Fraction(sums["pack"] * LB_GRAMS_DEN, LB_GRAMS_NUM)
    lb_w = Fraction(sums["worn"] * LB_GRAMS_DEN, LB_GRAMS_NUM)
    lb_c = Fraction(sums["consumable"] * LB_GRAMS_DEN, LB_GRAMS_NUM)
    lb_t = Fraction(tot_g * LB_GRAMS_DEN, LB_GRAMS_NUM)
    cons = g_cons and ((lb_p + lb_w + lb_c) == lb_t) and ((lb_p * 16 + lb_w * 16 + lb_c * 16) == (lb_t * 16))
    return {
        "task_id": tid, "status": "valid",
        "pack": _mass_obj(sums["pack"]),
        "worn": _mass_obj(sums["worn"]),
        "consumable": _mass_obj(sums["consumable"]),
        "total": _mass_obj(tot_g),
        "conserved": cons,
    }


def _v_shots(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["shots", "teams"]}
    if type(payload) is not dict:
        return _bad(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset({"teams", "shots", "shots_csv"}) or ("shots" in ks and "shots_csv" in ks):
        return _bad(tid, "bad_shape")
    missing = []
    if "teams" not in payload or payload["teams"] is None:
        missing.append("teams")
    if ("shots" not in payload and "shots_csv" not in payload):
        missing.append("shots")
    elif "shots" in payload and payload["shots"] is None:
        missing.append("shots")
    elif "shots_csv" in payload and payload["shots_csv"] is None:
        missing.append("shots_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    teams = payload["teams"]
    if type(teams) is not list or len(teams) != 2:
        return _bad(tid, "bad_value")
    t0, t1 = _name_ok(teams[0]), _name_ok(teams[1])
    if t0 is None or t1 is None or t0 == t1:
        return _bad(tid, "bad_value")
    team_set = {t0, t1}

    if "shots" in payload:
        raw_s = payload["shots"]
        if type(raw_s) is not list:
            return _bad(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "team", "xg", "on_target", "goal"} for r in raw_s):
            return _bad(tid, "bad_shape")
        if len(raw_s) > 200:
            return _bad(tid, "bad_value")
        shots = []
        for r in raw_s:
            sid, tm = _name_ok(r["id"]), _name_ok(r["team"])
            xg = _num_dec(r["xg"], Decimal(0), Decimal(1))
            ot, gl = r["on_target"], r["goal"]
            if sid is None or tm is None or xg is None or type(ot) is not bool or type(gl) is not bool:
                return _bad(tid, "bad_value")
            shots.append((sid, tm, xg, ot, gl))
    else:
        parsed = _parse_strict_csv(payload["shots_csv"], ["id", "team", "xg", "on_target", "goal"], allow_empty=True)
        if parsed is None:
            return _bad(tid, "bad_value")
        shots = []
        for r in parsed:
            sid, tm = _name_ok(r["id"]), _name_ok(r["team"])
            xg = _csv_dec(r["xg"], Decimal(0), Decimal(1))
            ot, gl = _csv_bool(r["on_target"]), _csv_bool(r["goal"])
            if sid is None or tm is None or xg is None or ot is None or gl is None:
                return _bad(tid, "bad_value")
            shots.append((sid, tm, xg, ot, gl))

    seen: set[str] = set()
    by_t: dict[str, list[Any]] = {t: [0, 0, 0, Decimal(0)] for t in sorted(team_set)}
    m_sh = m_ot = m_gl = 0
    m_xg = Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 400
        for sid, tm, xg, ot, gl in shots:
            if sid in seen or tm not in team_set or (gl and not ot):
                return _bad(tid, "bad_value")
            seen.add(sid)
            rec = by_t[tm]
            rec[0] += 1
            rec[1] += int(ot)
            rec[2] += int(gl)
            rec[3] += xg
            m_sh += 1
            m_ot += int(ot)
            m_gl += int(gl)
            m_xg += xg

        out_t = []
        sum_sh = sum_ot = sum_gl = 0
        sum_xg = Decimal(0)
        order_ok = True
        for tm in sorted(team_set):
            sh, ot_c, gl_c, xgv = by_t[tm]
            sum_sh += sh; sum_ot += ot_c; sum_gl += gl_c; sum_xg += xgv
            if not (gl_c <= ot_c <= sh):
                order_ok = False
            conv = None if sh == 0 else _round6_num(Decimal(gl_c) / Decimal(sh))
            out_t.append({
                "team": tm, "shots": sh, "on_target": ot_c, "goals": gl_c,
                "xg": _round6_num(xgv), "conversion": conv,
            })
        cons = order_ok and (m_gl <= m_ot <= m_sh) and (sum_sh == m_sh) and (sum_ot == m_ot) and (sum_gl == m_gl) and (sum_xg == m_xg)
        return {
            "task_id": tid, "status": "valid",
            "teams": out_t,
            "match": {"shots": m_sh, "on_target": m_ot, "goals": m_gl, "xg": _round6_num(m_xg)},
            "conserved": cons,
        }


def _v_shoes(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["activities", "shoes"]}
    if type(payload) is not dict:
        return _bad(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset({"shoes", "shoes_csv", "activities", "activities_csv"}) or ("shoes" in ks and "shoes_csv" in ks) or ("activities" in ks and "activities_csv" in ks):
        return _bad(tid, "bad_shape")
    missing = []
    if "shoes" not in ks and "shoes_csv" not in ks:
        missing.append("shoes")
    elif "shoes" in ks and payload["shoes"] is None:
        missing.append("shoes")
    elif "shoes_csv" in ks and payload["shoes_csv"] is None:
        missing.append("shoes_csv")
    if "activities" not in ks and "activities_csv" not in ks:
        missing.append("activities")
    elif "activities" in ks and payload["activities"] is None:
        missing.append("activities")
    elif "activities_csv" in ks and payload["activities_csv"] is None:
        missing.append("activities_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    # Deterministic table order: shoes first, then activities (shape-first!)
    if "shoes" in payload:
        raw_sh = payload["shoes"]
        if type(raw_sh) is not list:
            return _bad(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "threshold_km"} for r in raw_sh):
            return _bad(tid, "bad_shape")
    if "activities" in payload:
        raw_ac = payload["activities"]
        if type(raw_ac) is not list:
            return _bad(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "shoe_id", "km"} for r in raw_ac):
            return _bad(tid, "bad_shape")

    shoe_thr: dict[str, int] = {}
    if "shoes" in payload:
        raw_sh = payload["shoes"]
        if not (1 <= len(raw_sh) <= 200):
            return _bad(tid, "bad_value")
        for r in raw_sh:
            sid, thr = _name_ok(r["id"]), _int_exact(r["threshold_km"], 600, 800)
            if sid is None or sid in shoe_thr or thr is None:
                return _bad(tid, "bad_value")
            shoe_thr[sid] = thr
    else:
        parsed = _parse_strict_csv(payload["shoes_csv"], ["id", "threshold_km"], allow_empty=False)
        if parsed is None:
            return _bad(tid, "bad_value")
        for r in parsed:
            sid, thr = _name_ok(r["id"]), _csv_int(r["threshold_km"], 600, 800)
            if sid is None or sid in shoe_thr or thr is None:
                return _bad(tid, "bad_value")
            shoe_thr[sid] = thr

    acts: list[tuple[str, str, Decimal]] = []
    if "activities" in payload:
        raw_ac = payload["activities"]
        if len(raw_ac) > 200:
            return _bad(tid, "bad_value")
        for r in raw_ac:
            aid, sid, km = _name_ok(r["id"]), _name_ok(r["shoe_id"]), _num_dec(r["km"], Decimal(0), Decimal(MAX_NUM))
            if aid is None or sid is None or km is None:
                return _bad(tid, "bad_value")
            acts.append((aid, sid, km))
    else:
        parsed = _parse_strict_csv(payload["activities_csv"], ["id", "shoe_id", "km"], allow_empty=True)
        if parsed is None:
            return _bad(tid, "bad_value")
        for r in parsed:
            aid, sid, km = _name_ok(r["id"]), _name_ok(r["shoe_id"]), _csv_dec(r["km"], Decimal(0), Decimal(MAX_NUM))
            if aid is None or sid is None or km is None:
                return _bad(tid, "bad_value")
            acts.append((aid, sid, km))

    seen_a: set[str] = set()
    cum: dict[str, Decimal] = {k: Decimal(0) for k in shoe_thr}
    crossed: dict[str, str | None] = {k: None for k in shoe_thr}
    tot_km = Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 400
        for aid, sid, km in acts:
            if aid in seen_a or sid not in shoe_thr:
                return _bad(tid, "bad_value")
            seen_a.add(aid)
            cum[sid] += km
            tot_km += km
            if crossed[sid] is None and cum[sid] >= Decimal(shoe_thr[sid]):
                crossed[sid] = aid
        rows = []
        retire_ids = []
        for sid in sorted(shoe_thr):
            ret = cum[sid] >= Decimal(shoe_thr[sid])
            if ret:
                retire_ids.append(sid)
            rows.append({
                "id": sid, "km": _round6_num(cum[sid]), "retire": ret, "crossed_on": crossed[sid],
            })
        return {
            "task_id": tid, "status": "valid",
            "shoes": rows, "retire_ids": retire_ids, "total_km": _round6_num(tot_km),
        }


VERIFIERS = {
    "ops-fit-backpack-baseweight-oz": _v_pack,
    "ops-fit-soccer-xg-shot-rollup": _v_shots,
    "ops-fit-strava-shoe-mileage-log": _v_shoes,
}


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input)
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    key = next(iter(doc))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        return None, None
    return tid, VERIFIERS[tid](tid, doc[key])


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or not in the 3 supported standards."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match the input route tag; check the routing table."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification; copy the entire input verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify ops-fit-backpack-baseweight-oz output")
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
