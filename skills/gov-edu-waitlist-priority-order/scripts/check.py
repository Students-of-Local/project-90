#!/usr/bin/env python3
"""Independent verifier for gov-edu-waitlist-priority-order (4 education-study standards)."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
import io
import json
import math
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "waitlist_order": "gov-edu-waitlist-priority-order",
    "exam_credits": "gov-edu-ap-ib-clep-credit-map",
    "rubric_tally": "rubric-score-tally",
    "anki_leech": "gov-edu-anki-tag-leech-triage",
}

_TAG_ALNUM = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
_TAG_ALLOWED = _TAG_ALNUM | frozenset(" _-")


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_nan(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _safe_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_nan, parse_int=_safe_int)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return math.isfinite(a) and math.isfinite(b) and a == b
    return a == b


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _name(v: Any) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= 64) or v != v.strip():
        return None
    return v


def _ib(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _num_frac(v: Any, lo: int = -1_000_000, hi: int = 1_000_000) -> Fraction | None:
    if type(v) not in (int, float):
        return None
    if isinstance(v, float) and not math.isfinite(v):
        return None
    f = Fraction(str(v))
    if f < lo or f > hi:
        return None
    return f


def _round6(f: Fraction) -> float:
    with localcontext() as ctx:
        ctx.prec = 400
        d = (Decimal(f.numerator) / Decimal(f.denominator)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_EVEN)
    return 0.0 if d == 0 else float(d)


def _csv_strict_quotes(line: str) -> bool:
    # Independent RFC-4180 quote grammar check: every field is either
    # "..." (with only doubled "" inside) or contains zero double quotes.
    pos = 0
    n = len(line)
    while True:
        if pos < n and line[pos] == '"':
            pos += 1
            while pos < n:
                if line[pos] == '"':
                    if pos + 1 < n and line[pos + 1] == '"':
                        pos += 2
                        continue
                    pos += 1
                    break
                pos += 1
            else:
                return False
            if pos == n:
                return True
            if line[pos] != ",":
                return False
            pos += 1
        else:
            nxt = line.find(",", pos)
            seg = line[pos:] if nxt == -1 else line[pos:nxt]
            if '"' in seg:
                return False
            if nxt == -1:
                return True
            pos = nxt + 1


def _csv_rows(text: Any) -> tuple[list[str], list[list[str]]] | None:
    if type(text) is not str or not text or len(text) > 65536 or "\x00" in text:
        return None
    if "\r" in text and "\r\n" not in text:
        return None
    norm = text.replace("\r\n", "\n")
    if "\r" in norm:
        return None
    lines = norm.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if not (2 <= len(lines) <= 201):
        return None
    if not all(_csv_strict_quotes(ln) for ln in lines):
        return None
    try:
        parsed = list(csv.reader(io.StringIO("\n".join(lines)), strict=True))
    except csv.Error:
        return None
    if len(parsed) != len(lines) or not parsed:
        return None
    hdr = parsed[0]
    if not hdr or any(len(r) != len(hdr) for r in parsed[1:]):
        return None
    return hdr, parsed[1:]


def _csv_bool(s: str) -> bool | None:
    if s == "true":
        return True
    if s == "false":
        return False
    return None


def _csv_int(s: str, lo: int, hi: int) -> int | None:
    if not s or len(s) > 12 or not s.isascii():
        return None
    if s[0] == "-":
        if len(s) == 1 or not s[1:].isdigit() or (len(s) > 2 and s[1] == "0"):
            return None
    elif not s.isdigit() or (len(s) > 1 and s[0] == "0"):
        return None
    v = int(s)
    return v if lo <= v <= hi else None


def _v_waitlist(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    allowed = {"seats", "applicants", "applicants_csv"}
    if not set(d).issubset(allowed):
        return _bad(tid, "bad_shape")
    has_a = "applicants" in d and d["applicants"] is not None
    has_c = "applicants_csv" in d and d["applicants_csv"] is not None
    if "seats" not in d or d["seats"] is None:
        miss = ["seats"] + ([] if (has_a or has_c) else ["applicants"])
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}
    if not has_a and not has_c:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["applicants"]}
    if "applicants" in d and "applicants_csv" in d:
        return _bad(tid, "bad_shape")
    # Shape-first prepass across all applicant rows
    if has_a and type(d["applicants"]) is list:
        for a in d["applicants"]:
            if type(a) is not dict or not {"id", "senior", "major", "applied", "conflict", "eligible"}.issubset(a) or not set(a).issubset({"id", "senior", "major", "applied", "conflict", "eligible", "credit_hold"}):
                return _bad(tid, "bad_shape")
    seats = _ib(d["seats"], 0, 200)
    if seats is None:
        return _bad(tid, "bad_value")
    rows: list[dict[str, Any]] = []
    if has_a:
        raw_apps = d["applicants"]
        if type(raw_apps) is not list or not (1 <= len(raw_apps) <= 200):
            return _bad(tid, "bad_value")
        for a in raw_apps:
            aid = _name(a["id"])
            sen, maj, con, elg = a["senior"], a["major"], a["conflict"], a["eligible"]
            app = _ib(a["applied"], 0, 1_000_000)
            ch = a.get("credit_hold", False)
            if aid is None or app is None or any(type(x) is not bool for x in (sen, maj, con, elg, ch)):
                return _bad(tid, "bad_value")
            rows.append({"id": aid, "senior": sen, "major": maj, "applied": app, "conflict": con, "eligible": elg and (not ch)})
    else:
        parsed = _csv_rows(d["applicants_csv"])
        if parsed is None:
            return _bad(tid, "bad_value")
        hdr, body = parsed
        if hdr not in (["id", "senior", "major", "applied", "conflict", "eligible"], ["id", "senior", "major", "applied", "conflict", "eligible", "credit_hold"]):
            return _bad(tid, "bad_shape")
        for r in body:
            aid = _name(r[0])
            sen, maj = _csv_bool(r[1]), _csv_bool(r[2])
            app = _csv_int(r[3], 0, 1_000_000)
            con, elg = _csv_bool(r[4]), _csv_bool(r[5])
            ch = _csv_bool(r[6]) if len(r) == 7 else False
            if aid is None or app is None or None in (sen, maj, con, elg, ch):
                return _bad(tid, "bad_value")
            rows.append({"id": aid, "senior": sen, "major": maj, "applied": app, "conflict": con, "eligible": bool(elg) and (not bool(ch))})
    seen: set[str] = set()
    kept, skipped = [], []
    for r in rows:
        if r["id"] in seen:
            return _bad(tid, "bad_value")
        seen.add(r["id"])
        if r["conflict"] or not r["eligible"]:
            skipped.append(r["id"])
        else:
            kept.append(r)
    kept.sort(key=lambda r: (not r["senior"], not r["major"], r["applied"], r["id"]))
    ranked = [r["id"] for r in kept]
    offers = ranked[:seats]
    waiting = ranked[seats:]
    return {
        "task_id": tid, "status": "valid",
        "offers": offers, "waiting": waiting, "skipped": sorted(skipped),
        "unfilled": max(0, seats - len(offers)),
    }


def _exam_bounds(kind: str) -> tuple[int, int, int, int] | None:
    if kind == "AP":
        return (1, 5, 3, 5)
    if kind == "IB_HL":
        return (1, 7, 5, 7)
    if kind == "CLEP":
        return (20, 80, 20, 80)
    return None


def _v_exam(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"results", "results_csv", "rules", "rules_csv"}):
        return _bad(tid, "bad_shape")
    has_res = "results" in d and d["results"] is not None
    has_resc = "results_csv" in d and d["results_csv"] is not None
    has_rul = "rules" in d and d["rules"] is not None
    has_rulc = "rules_csv" in d and d["rules_csv"] is not None
    miss = []
    if not has_res and not has_resc:
        miss.append("results")
    if not has_rul and not has_rulc:
        miss.append("rules")
    if miss:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}
    if ("results" in d and "results_csv" in d) or ("rules" in d and "rules_csv" in d):
        return _bad(tid, "bad_shape")
    # Shape-first prepass across both results and rules
    if has_res and type(d["results"]) is list:
        for x in d["results"]:
            if type(x) is not dict or set(x) != {"kind", "exam", "score"}:
                return _bad(tid, "bad_shape")
    if has_rul and type(d["rules"]) is list:
        for x in d["rules"]:
            if type(x) is not dict or set(x) != {"kind", "exam", "minimum", "course", "credits"}:
                return _bad(tid, "bad_shape")
    results: list[tuple[str, str, int]] = []
    if has_res:
        rr = d["results"]
        if type(rr) is not list or not (1 <= len(rr) <= 200):
            return _bad(tid, "bad_value")
        for x in rr:
            k, ex, sc = x["kind"], _name(x["exam"]), x["score"]
            b = _exam_bounds(k) if type(k) is str else None
            if b is None or ex is None or _ib(sc, b[0], b[1]) is None:
                return _bad(tid, "bad_value")
            results.append((k, ex, int(sc)))
    else:
        pr = _csv_rows(d["results_csv"])
        if pr is None or pr[0] != ["kind", "exam", "score"]:
            return _bad(tid, "bad_value")
        for r in pr[1]:
            b = _exam_bounds(r[0])
            ex = _name(r[1])
            sc = _csv_int(r[2], b[0], b[1]) if b else None
            if b is None or ex is None or sc is None:
                return _bad(tid, "bad_value")
            results.append((r[0], ex, sc))
    rules: list[tuple[str, str, int, str, int]] = []
    if has_rul:
        rl = d["rules"]
        if type(rl) is not list or not (1 <= len(rl) <= 200):
            return _bad(tid, "bad_value")
        for x in rl:
            k, ex, mn, crs, cr = x["kind"], _name(x["exam"]), x["minimum"], _name(x["course"]), _ib(x["credits"], 1, 30)
            b = _exam_bounds(k) if type(k) is str else None
            if b is None or ex is None or crs is None or cr is None or _ib(mn, b[2], b[3]) is None:
                return _bad(tid, "bad_value")
            rules.append((k, ex, int(mn), crs, cr))
    else:
        pr = _csv_rows(d["rules_csv"])
        if pr is None or pr[0] != ["kind", "exam", "minimum", "course", "credits"]:
            return _bad(tid, "bad_value")
        for r in pr[1]:
            b = _exam_bounds(r[0])
            ex, crs = _name(r[1]), _name(r[3])
            mn = _csv_int(r[2], b[2], b[3]) if b else None
            cr = _csv_int(r[4], 1, 30)
            if b is None or ex is None or crs is None or mn is None or cr is None:
                return _bad(tid, "bad_value")
            rules.append((r[0], ex, mn, crs, cr))
    seen_rules: set[tuple[str, str, int, str]] = set()
    course_cr: dict[str, int] = {}
    for k, ex, mn, crs, cr in rules:
        rk = (k, ex, mn, crs)
        if rk in seen_rules:
            return _bad(tid, "bad_value")
        if crs in course_cr and course_cr[crs] != cr:
            return _bad(tid, "bad_value")
        seen_rules.add(rk)
        course_cr[crs] = cr
    awarded: dict[str, int] = {}
    for k, ex, sc in results:
        for rk, rex, rmn, crs, cr in rules:
            if rk == k and rex == ex and sc >= rmn:
                awarded[crs] = cr
    awards = [{"course": c, "credits": awarded[c]} for c in sorted(awarded)]
    return {"task_id": tid, "status": "valid", "awards": awards, "total_credits": sum(awarded.values())}


def _v_rubric(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    req = ("criteria", "penalty", "bands")
    if not set(d).issubset(req):
        return _bad(tid, "bad_shape")
    miss = sorted(k for k in req if k not in d or d[k] is None)
    if miss:
        return {"task_id": tid, "status": "needs_more_data", "missing": miss}
    crit_r, pen_r, bands_r = d["criteria"], d["penalty"], d["bands"]
    # Shape-first prepass across criteria and bands
    if type(crit_r) is list:
        for c in crit_r:
            if type(c) is not dict or set(c) != {"id", "score", "maximum"}:
                return _bad(tid, "bad_shape")
    if type(bands_r) is list:
        for b in bands_r:
            if type(b) is not dict or set(b) != {"grade", "floor"}:
                return _bad(tid, "bad_shape")
    pen = _num_frac(pen_r, 0, 100)
    if pen is None or type(crit_r) is not list or type(bands_r) is not list or not (1 <= len(crit_r) <= 200) or not (1 <= len(bands_r) <= 200):
        return _bad(tid, "bad_value")
    seen_c: set[str] = set()
    earned = Fraction(0)
    possible = Fraction(0)
    for c in crit_r:
        cid = _name(c["id"])
        sc = _num_frac(c["score"], 0, 1_000_000)
        mx = _num_frac(c["maximum"], 0, 1_000_000)
        if cid is None or cid in seen_c or sc is None or mx is None or mx <= 0 or sc > mx:
            return _bad(tid, "bad_value")
        seen_c.add(cid)
        earned += sc
        possible += mx
    seen_g: set[str] = set()
    seen_f: set[Fraction] = set()
    bands: list[tuple[Fraction, str]] = []
    has_zero = False
    for b in bands_r:
        gr = _name(b["grade"])
        fl = _num_frac(b["floor"], 0, 100)
        if gr is None or gr in seen_g or fl is None or fl in seen_f:
            return _bad(tid, "bad_value")
        seen_g.add(gr)
        seen_f.add(fl)
        if fl == 0:
            has_zero = True
        bands.append((fl, gr))
    if not has_zero:
        return _bad(tid, "bad_value")
    adjusted = earned * (Fraction(100) - pen) / Fraction(100)
    percent = Fraction(100) * adjusted / possible
    grade = max((b for b in bands if b[0] <= percent), key=lambda b: b[0])[1]
    return {
        "task_id": tid, "status": "valid",
        "earned": _round6(earned), "possible": _round6(possible),
        "adjusted": _round6(adjusted), "percent": _round6(percent), "grade": grade,
    }


def _canon_tag(raw: Any) -> str | None:
    if type(raw) is not str or not (1 <= len(raw) <= 128):
        return None
    comps = raw.split("::")
    out_c: list[str] = []
    for comp in comps:
        if not comp or not set(comp).issubset(_TAG_ALLOWED):
            return None
        if not any(ch in _TAG_ALNUM for ch in comp):
            return None
        buf: list[str] = []
        prev_sep = False
        for ch in comp.lower():
            if ch in _TAG_ALNUM:
                buf.append(ch)
                prev_sep = False
            else:
                if buf and not prev_sep:
                    buf.append("-")
                    prev_sep = True
        slug = "".join(buf).strip("-")
        if not slug:
            return None
        out_c.append(slug)
    return "::".join(out_c)


def _v_anki(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"threshold", "cards", "cards_csv"}):
        return _bad(tid, "bad_shape")
    has_c = "cards" in d and d["cards"] is not None
    has_csv = "cards_csv" in d and d["cards_csv"] is not None
    if not has_c and not has_csv:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["cards"]}
    if "cards" in d and "cards_csv" in d:
        return _bad(tid, "bad_shape")
    # Shape-first prepass across all cards
    if has_c and type(d["cards"]) is list:
        for x in d["cards"]:
            if type(x) is not dict or set(x) != {"id", "tags", "lapses", "mastered", "suspended"}:
                return _bad(tid, "bad_shape")
    thr = 7
    if "threshold" in d:
        t = _ib(d["threshold"], 0, 1_000_000)
        if t is None:
            return _bad(tid, "bad_value")
        thr = t
    cards: list[tuple[str, list[str], int, bool, bool]] = []
    if has_c:
        rc = d["cards"]
        if type(rc) is not list or not (1 <= len(rc) <= 200):
            return _bad(tid, "bad_value")
        for x in rc:
            cid = _name(x["id"])
            tgs = x["tags"]
            lap = _ib(x["lapses"], 0, 1_000_000)
            mst, sus = x["mastered"], x["suspended"]
            if cid is None or type(tgs) is not list or len(tgs) > 200 or lap is None or type(mst) is not bool or type(sus) is not bool:
                return _bad(tid, "bad_value")
            ctags = []
            for tg in tgs:
                ct = _canon_tag(tg)
                if ct is None:
                    return _bad(tid, "bad_value")
                ctags.append(ct)
            cards.append((cid, sorted(set(ctags)), lap, mst, sus))
    else:
        pr = _csv_rows(d["cards_csv"])
        if pr is None or pr[0] != ["id", "tags", "lapses", "mastered", "suspended"]:
            return _bad(tid, "bad_value")
        for r in pr[1]:
            cid = _name(r[0])
            raw_tg = r[1]
            lap = _csv_int(r[2], 0, 1_000_000)
            mst, sus = _csv_bool(r[3]), _csv_bool(r[4])
            if cid is None or lap is None or mst is None or sus is None:
                return _bad(tid, "bad_value")
            ctags = []
            if raw_tg != "":
                parts = raw_tg.split(";")
                if len(parts) > 200:
                    return _bad(tid, "bad_value")
                for part in parts:
                    trimmed = part.strip()
                    ct = _canon_tag(trimmed)
                    if ct is None:
                        return _bad(tid, "bad_value")
                    ctags.append(ct)
            cards.append((cid, sorted(set(ctags)), lap, mst, sus))
    seen: set[str] = set()
    tags_by_id: dict[str, list[str]] = {}
    leeches: list[str] = []
    m_cnt = s_cnt = 0
    for cid, ctags, lap, mst, sus in cards:
        if cid in seen:
            return _bad(tid, "bad_value")
        seen.add(cid)
        tags_by_id[cid] = ctags
        if lap > thr:
            leeches.append(cid)
        if mst:
            m_cnt += 1
        if sus:
            s_cnt += 1
    return {
        "task_id": tid, "status": "valid",
        "tags_by_id": dict(sorted(tags_by_id.items())),
        "leeches": sorted(leeches),
        "mastered_count": m_cnt, "suspended_count": s_cnt, "total": len(cards),
    }


VERIFIERS = {
    "gov-edu-waitlist-priority-order": _v_waitlist,
    "gov-edu-ap-ib-clep-credit-map": _v_exam,
    "rubric-score-tally": _v_rubric,
    "gov-edu-anki-tag-leech-triage": _v_anki,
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
    payload = doc[key]
    if payload is None:
        req = {
            "gov-edu-waitlist-priority-order": ["applicants", "seats"],
            "gov-edu-ap-ib-clep-credit-map": ["results", "rules"],
            "rubric-score-tally": ["bands", "criteria", "penalty"],
            "gov-edu-anki-tag-leech-triage": ["cards"],
        }[tid]
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": req}
    if type(payload) is not dict:
        return tid, _bad(tid, "bad_shape")
    return tid, VERIFIERS[tid](tid, payload)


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
        return ["FIX: task_id is missing or not in the 4 supported standards."]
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
    ap = argparse.ArgumentParser(description="Verify gov-edu-waitlist-priority-order output")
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
