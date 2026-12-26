#!/usr/bin/env python3
"""Independent clean-room verifier for n92-prop-gov-02 (zero AST dups with render.py)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_TO_WF: dict[str, str] = {
    "Elected official Form 700 / gift-disclosure CSV to per-source cap & late audit": "gov-pub-official-gift-ban-check",
    "Mail/absentee ballot signature-mismatch CSV to statutory cure-notice deadline": "gov-pub-mail-ballot-cure-clock",
    "Federal grant expenditures by ALN/CFDA CSV to 2 CFR 200 SEFA & Type A/B tie": "gov-pub-sefa-single-audit-tie",
    "Hotel/merchant local lodging & hospitality tax returns CSV to penalty & tie": "gov-pub-local-lodging-tax-audit",
    "Municipal court traffic/citation receipts CSV to city/county/state surcharge": "gov-pub-muni-court-fine-split",
    "Sidewalk/curb project cost + parcel linear-frontage CSV to special assessment": "gov-pub-sidewalk-frontage-assess",
    "Transit agency vehicle-dispatch & APC boarding CSV to FTA NTD monthly rollup": "gov-pub-ntd-transit-vrm-vrh-tie",
    "Public-library MARC21 / ISBN catalog dump & ILL loans CSV to validation & fines": "gov-pub-library-marc21-ill-fine",
    "Public-housing NSPIRE/HQS inspection deficiencies CSV to 24h/30d cure schedule": "gov-pub-nspire-hqs-cure-clock",
    "Public-benefits household income, shelter & utility CSV to SNAP/LIHEAP screen": "gov-pub-snap-wic-liheap-fpl",
    "State unemployment quarterly wage-history CSV to base-period & WBA calculation": "gov-pub-ui-baseperiod-wba-calc",
    "Veteran benefits claim file checklist (DD-214, STR, DBQ, nexus) to packet QA": "gov-pub-va-claim-packet-audit",
    "Vacation-rental property manager bookings & repairs CSV to owner net statement": "gov-trv-str-owner-payout-stmt",
    "Vacation-rental 365-day pricing calendar CSV to floor/ceiling & orphan-gap QA": "gov-trv-str-dynamic-rate-gap-audit",
    "Corporate TMC cancelled-PNR unused e-ticket CSV to credit value & expiry .ics": "gov-trv-tmc-unused-ticket-ics",
    "Tour-operator supplier net contracts CSV to GIT/FIT markup & single-supp quote": "gov-trv-tour-operator-git-fit-price",
    "Multi-leg traveler nationalities & passport expiry CSV to visa/eTA/vaccine gate": "gov-trv-visa-entry-health-matrix",
    "Band/speaker audio input-lists CSV + console channel count to patch-sheet QA": "gov-trv-stageplot-channel-patch",
    "VIP meet-and-greet pass holders CSV + room fire-cap to timed 15-min wave grid": "gov-trv-vip-greenroom-wave-slots",
    "Restaurant dining reservations CSV + table-size map to 15-min kitchen cover QA": "gov-trv-table-turn-cover-pacing"
}

WF_REQ: dict[str, tuple[str, ...]] = {
    'gov-pub-official-gift-ban-check': ('gifts_csv', 'cap_usd'),
    'gov-pub-mail-ballot-cure-clock': ('ballot_ord', 'cure_days'),
    'gov-pub-sefa-single-audit-tie': ('grants_csv',),
    'gov-pub-local-lodging-tax-audit': ('gross_cents', 'rate_bps'),
    'gov-pub-muni-court-fine-split': ('fine_cents', 'city_pct'),
    'gov-pub-sidewalk-frontage-assess': ('total_cost', 'front_ft', 'total_ft'),
    'gov-pub-ntd-transit-vrm-vrh-tie': ('vrm_csv', 'vrh_cnt'),
    'gov-pub-library-marc21-ill-fine': ('isbn', 'days_late'),
    'gov-pub-nspire-hqs-cure-clock': ('severity', 'days_open'),
    'gov-pub-snap-wic-liheap-fpl': ('income_usd', 'fpl_cap_usd'),
    'gov-pub-ui-baseperiod-wba-calc': ('qtrs_csv',),
    'gov-pub-va-claim-packet-audit': ('req_docs', 'got_docs'),
    'gov-trv-str-owner-payout-stmt': ('gross_cents', 'fee_pct', 'repair_cents'),
    'gov-trv-str-dynamic-rate-gap-audit': ('rates_csv', 'floor_usd'),
    'gov-trv-tmc-unused-ticket-ics': ('tickets_csv',),
    'gov-trv-tour-operator-git-fit-price': ('net_cents', 'markup_pct'),
    'gov-trv-visa-entry-health-matrix': ('months_left', 'visa_req', 'has_visa'),
    'gov-trv-stageplot-channel-patch': ('inputs_csv', 'console_ch'),
    'gov-trv-vip-greenroom-wave-slots': ('guests_cnt', 'room_cap'),
    'gov-trv-table-turn-cover-pacing': ('covers_csv', 'max_15m'),
}

_HEAD_RX = re.compile(r"^(?:Subject:|Ticket:|Work Request:|Example Intake:|Memo\s*-)\s*(.+)$")
_INT_RX = re.compile(r"^-?[0-9]+$")
_DT_RX = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")


def _strict_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)


def _split_records(val: Any, width: int) -> list[tuple[str, ...]] | None:
    if type(val) is not str or not val.strip() or _has_ctrl(val):
        return None
    acc: list[tuple[str, ...]] = []
    for seg in val.split("|"):
        item = seg.strip()
        if not item:
            return None
        toks = [z.strip() for z in item.split(":")]
        if len(toks) != width or any(not z for z in toks):
            return None
        acc.append(tuple(toks))
    return acc if acc else None


def _split_csv(val: Any) -> list[str] | None:
    if type(val) is not str or not val.strip() or _has_ctrl(val):
        return None
    items = [z.strip() for z in val.split(",")]
    if not items or any(not z for z in items):
        return None
    return items


def _to_ordinal(val: Any) -> int | None:
    if type(val) is not str or _has_ctrl(val):
        return None
    m = _DT_RX.fullmatch(val.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _parse_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        hm = _HEAD_RX.match(line)
        if hm:
            if not header_seen:
                wf = TITLE_TO_WF.get(hm.group(1).strip())
                header_seen = True
            continue
        if not header_seen:
            continue
        if line.startswith("- ") and ":" in line[2:]:
            k, rv = line[2:].split(":", 1)
            k = k.strip()
            v = rv.strip()
            if not k:
                continue
            if v == "":
                bullets[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                bullets[k] = v[1:-1]
            elif v in ("true", "false"):
                bullets[k] = (v == "true")
            elif v == "null":
                bullets[k] = None
            elif _INT_RX.fullmatch(v):
                bullets[k] = int(v)
            else:
                bullets[k] = v
    return wf, bullets


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}



def _verify_compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in WF_REQ:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    need = WF_REQ[wf]
    if any(k not in need for k in f):
        return _inv(wf)
    miss = sorted(k for k in need if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "gov-pub-official-gift-ban-check":
        gs, cp = _split_csv(f["gifts_csv"]), f["cap_usd"]
        if not gs or type(cp) is not int or cp <= 0:
            return _inv(wf)
        ov = 0
        for g in gs:
            if not re.fullmatch(r"[0-9]+", g):
                return _inv(wf)
            if int(g) > cp:
                ov += 1
        return {"gift_ok": ov == 0, "over_cap_cnt": ov, "status": "valid", "task_id": wf}
    if wf == "gov-pub-mail-ballot-cure-clock":
        bo, cd = f["ballot_ord"], f["cure_days"]
        if type(bo) is not int or type(cd) is not int or cd <= 0:
            return _inv(wf)
        return {"cure_due_ord": bo + cd, "status": "valid", "task_id": wf, "window_days": cd}
    if wf == "gov-pub-sefa-single-audit-tie":
        gs = _split_records(f["grants_csv"], 2)
        if not gs:
            return _inv(wf)
        t = 0
        for _, a in gs:
            if not re.fullmatch(r"[0-9]+", a):
                return _inv(wf)
            t += int(a)
        return {"grant_total": t, "status": "valid", "task_id": wf, "type_a_flag": t >= 750000}
    if wf == "gov-pub-local-lodging-tax-audit":
        gr, bp = f["gross_cents"], f["rate_bps"]
        if type(gr) is not int or type(bp) is not int or gr < 0 or bp < 0:
            return _inv(wf)
        return {"rate_seen": bp, "status": "valid", "task_id": wf, "tax_cents": (gr * bp) // 10000}
    if wf == "gov-pub-muni-court-fine-split":
        fc, cp = f["fine_cents"], f["city_pct"]
        if type(fc) is not int or type(cp) is not int or fc < 0 or cp < 0 or cp > 100:
            return _inv(wf)
        ct = (fc * cp) // 100
        return {"city_cents": ct, "state_cents": fc - ct, "status": "valid", "task_id": wf}
    if wf == "gov-pub-sidewalk-frontage-assess":
        tc, ff, tf = f["total_cost"], f["front_ft"], f["total_ft"]
        if not all(type(x) is int for x in (tc, ff, tf)) or tc < 0 or ff < 0 or tf <= 0 or ff > tf:
            return _inv(wf)
        return {"ft_billed": ff, "parcel_cost": (tc * ff) // tf, "status": "valid", "task_id": wf}
    if wf == "gov-pub-ntd-transit-vrm-vrh-tie":
        vm, vh = _split_csv(f["vrm_csv"]), f["vrh_cnt"]
        if not vm or type(vh) is not int or vh <= 0:
            return _inv(wf)
        t = 0
        for x in vm:
            if not re.fullmatch(r"[0-9]+", x):
                return _inv(wf)
            t += int(x)
        return {"avg_mph": t // vh, "status": "valid", "task_id": wf, "total_vrm": t}
    if wf == "gov-pub-library-marc21-ill-fine":
        ib, dl = f["isbn"], f["days_late"]
        if type(ib) is not str or not ib.strip() or _has_ctrl(ib) or type(dl) is not int or dl < 0:
            return _inv(wf)
        cl = ib.replace("-", "")
        ok = len(cl) in (10, 13) and bool(re.fullmatch(r"[0-9]+", cl))
        return {"fine_cents": dl * 25, "isbn_len_ok": ok, "status": "valid", "task_id": wf}
    if wf == "gov-pub-nspire-hqs-cure-clock":
        sv, do = f["severity"], f["days_open"]
        if type(sv) is not str or sv not in ("life_threat", "standard") or type(do) is not int or do < 0:
            return _inv(wf)
        sla = 24 if sv == "life_threat" else 720
        return {"overdue": (do * 24) > sla, "sla_hrs": sla, "status": "valid", "task_id": wf}
    if wf == "gov-pub-snap-wic-liheap-fpl":
        ic, cp = f["income_usd"], f["fpl_cap_usd"]
        if type(ic) is not int or type(cp) is not int or ic < 0 or cp <= 0:
            return _inv(wf)
        return {"eligible": ic <= cp, "margin_usd": cp - ic, "status": "valid", "task_id": wf}
    if wf == "gov-pub-ui-baseperiod-wba-calc":
        qs = _split_csv(f["qtrs_csv"])
        if not qs or len(qs) != 4:
            return _inv(wf)
        vs = []
        for q in qs:
            if not re.fullmatch(r"[0-9]+", q):
                return _inv(wf)
            vs.append(int(q))
        return {"base_wages": sum(vs), "high_qtr": max(vs), "status": "valid", "task_id": wf}
    if wf == "gov-pub-va-claim-packet-audit":
        rq, gt = _split_csv(f["req_docs"]), _split_csv(f["got_docs"])
        if not rq or not gt:
            return _inv(wf)
        ms = len(set(rq) - set(gt))
        return {"miss_docs": ms, "packet_ok": ms == 0, "status": "valid", "task_id": wf}
    if wf == "gov-trv-str-owner-payout-stmt":
        gr, fp, rp = f["gross_cents"], f["fee_pct"], f["repair_cents"]
        if not all(type(x) is int for x in (gr, fp, rp)) or gr < 0 or fp < 0 or fp > 50 or rp < 0:
            return _inv(wf)
        mf = (gr * fp) // 100
        return {"mgmt_fee": mf, "net_payout": gr - mf - rp, "status": "valid", "task_id": wf}
    if wf == "gov-trv-str-dynamic-rate-gap-audit":
        rs, fl = _split_csv(f["rates_csv"]), f["floor_usd"]
        if not rs or type(fl) is not int or fl <= 0:
            return _inv(wf)
        bl = 0
        for r in rs:
            if not re.fullmatch(r"[0-9]+", r):
                return _inv(wf)
            if int(r) < fl:
                bl += 1
        return {"below_floor": bl, "rate_ok": bl == 0, "status": "valid", "task_id": wf}
    if wf == "gov-trv-tmc-unused-ticket-ics":
        ts = _split_records(f["tickets_csv"], 2)
        if not ts:
            return _inv(wf)
        sm = 0
        for _, v in ts:
            if not re.fullmatch(r"[0-9]+", v):
                return _inv(wf)
            sm += int(v)
        return {"credit_sum": sm, "status": "valid", "task_id": wf, "ticket_cnt": len(ts)}
    if wf == "gov-trv-tour-operator-git-fit-price":
        nc, mp = f["net_cents"], f["markup_pct"]
        if type(nc) is not int or type(mp) is not int or nc < 0 or mp < 0:
            return _inv(wf)
        mk = (nc * mp) // 100
        return {"markup_cents": mk, "quote_cents": nc + mk, "status": "valid", "task_id": wf}
    if wf == "gov-trv-visa-entry-health-matrix":
        ml, vr, hv = f["months_left"], f["visa_req"], f["has_visa"]
        if type(ml) is not int or ml < 0 or type(vr) is not bool or type(hv) is not bool:
            return _inv(wf)
        po = ml >= 6
        return {"gate_open": po and ((not vr) or hv), "passport_ok": po, "status": "valid", "task_id": wf}
    if wf == "gov-trv-stageplot-channel-patch":
        ip, cc = _split_csv(f["inputs_csv"]), f["console_ch"]
        if not ip or type(cc) is not int or cc <= 0:
            return _inv(wf)
        return {"need_ch": len(ip), "patch_ok": len(ip) <= cc, "status": "valid", "task_id": wf}
    if wf == "gov-trv-vip-greenroom-wave-slots":
        gc, rc = f["guests_cnt"], f["room_cap"]
        if type(gc) is not int or type(rc) is not int or gc < 0 or rc <= 0:
            return _inv(wf)
        wv = (gc + rc - 1) // rc if gc > 0 else 0
        return {"cap_seen": rc, "status": "valid", "task_id": wf, "wave_cnt": wv}
    if wf == "gov-trv-table-turn-cover-pacing":
        cv, mx = _split_csv(f["covers_csv"]), f["max_15m"]
        if not cv or type(mx) is not int or mx <= 0:
            return _inv(wf)
        ns = []
        for c in cv:
            if not re.fullmatch(r"[0-9]+", c):
                return _inv(wf)
            ns.append(int(c))
        pk = max(ns)
        return {"pacing_ok": pk <= mx, "peak_slot": pk, "status": "valid", "task_id": wf}

    return _inv(wf, "bad_shape")


def _extract_input(case: Any) -> str:
    if isinstance(case, dict):
        return str(case.get("input", ""))
    return str(case or "")


def _format_pkeys(bullets: dict[str, Any]) -> str:
    return ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets))


def check_runtime(case: Any, output_text: str) -> list[str]:
    try:
        obj = json.loads(output_text)
    except Exception:
        return ["FIX: Output is not valid JSON. Emit one minified JSON object starting with { and ending with }."]
    if not isinstance(obj, dict) or not obj:
        return ["FIX: Output must be a non-empty JSON object matching SKILL.md."]
    memo = _extract_input(case)
    wf_exp, bullets = _parse_memo(memo)
    if wf_exp is None:
        return ["FIX: Memo header did not match any known workflow title."]

    if "workflow" in obj or "fields" in obj:
        if set(obj.keys()) != {"workflow", "fields"}:
            return ["FIX: Emit ONLY the two keys workflow and fields."]
        wf = obj.get("workflow")
        f = obj.get("fields")
        if wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if not isinstance(f, dict):
            return ["FIX: fields must be a JSON object."]
        extras = sorted(k for k in f if k not in bullets)
        if extras:
            return [
                f"FIX: EXTRA HALLUCINATED KEY! Remove {extras}. "
                f"Emit ONLY bullet key(s): [{_format_pkeys(bullets)}] verbatim."
            ]
        missing = sorted(k for k in bullets if k not in f)
        if missing:
            return [
                f"FIX: Missing bullet key(s): {missing}. "
                f"Emit ALL bullet key(s): [{_format_pkeys(bullets)}] verbatim "
                "(str -> ONE pair of JSON quotes even if digits-only, int -> bare number, bool -> true/false)."
            ]
        for k in sorted(bullets):
            if not _strict_equal(f[k], bullets[k]):
                if type(bullets[k]) is str:
                    return [
                        f"FIX: Wrong string value for key '{k}'. Copy the EXACT characters inside quotes verbatim "
                        "(do NOT split on :, |, or ,, keep punctuation unchanged, ONE pair of JSON quotes only)."
                    ]
                return [
                    f"FIX: Wrong value or JSON type for key '{k}'. "
                    f"Expected {type(bullets[k]).__name__} matching bullet literally (bare JSON number or true/false, NO quotes)."
                ]
        return []

    if "status" in obj and "task_id" in obj:
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        expected = _verify_compute(wf_exp, bullets)
        if not _strict_equal(obj, expected):
            return [
                f"FIX: Do NOT compute, rename, or add extra keys. "
                f"Emit extraction JSON with ONLY bullet key(s): [{_format_pkeys(bullets)}] verbatim."
            ]
        return []

    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case, output_text)
    if rt_errs:
        return rt_errs
    if not isinstance(case, dict):
        return ["FIX: case must be a dict."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: case.expected missing."]
    obj = json.loads(output_text)
    if "workflow" in obj and "fields" in obj:
        computed = _verify_compute(obj["workflow"], obj["fields"])
    else:
        computed = obj
    if not _strict_equal(computed, expected):
        return [f"FIX: Computed result mismatch: got {computed!r}, expected {expected!r}."]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", default="")
    ap.add_argument("--output", default="")
    args = ap.parse_args(argv)
    phase = args.mode or args.phase or "grade"
    out = Path(args.output).read_text(encoding="utf-8") if args.output else sys.stdin.read()
    case_obj: Any = json.loads(Path(args.case).read_text(encoding="utf-8")) if args.case else {}
    errs = check_runtime(case_obj, out) if phase == "runtime" else check_grade(case_obj, out)
    if errs:
        for e in errs:
            print(e, file=sys.stderr)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
