#!/usr/bin/env python3
"""Deterministic domain renderer for n92-prop-gov-02."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SPEC_KEYS: dict[str, tuple[str, ...]] = {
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

_DATE_PAT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def _bad_text(s: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in s)


def _is_txt(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not _bad_text(v)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_bool(v: Any) -> bool:
    return type(v) is bool


def _rows(raw: Any, arity: int) -> list[tuple[str, ...]] | None:
    if not _is_txt(raw):
        return None
    out: list[tuple[str, ...]] = []
    for part in raw.split("|"):
        p = part.strip()
        if not p:
            return None
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != arity or any(not c for c in cols):
            return None
        out.append(tuple(cols))
    return out if out else None


def _csv_items(raw: Any) -> list[str] | None:
    if not _is_txt(raw):
        return None
    parts = [p.strip() for p in raw.split(",")]
    if not parts or any(not p for p in parts):
        return None
    return parts


def _date_ord(raw: Any) -> int | None:
    if not _is_txt(raw):
        return None
    m = _DATE_PAT.fullmatch(raw.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _fail(wf: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"error": reason, "status": "invalid", "task_id": wf}



def render_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not payload:
        raise ValueError("FIX: input must be a non-empty JSON object")
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPEC_KEYS or not isinstance(fields, dict):
        return _fail("unknown" if type(wf) is not str else wf, "bad_shape")
    allowed = SPEC_KEYS[wf]
    for k in fields:
        if k not in allowed:
            return _fail(wf, "bad_input")
    missing = sorted(k for k in allowed if k not in fields or fields[k] is None)
    if missing:
        return {"missing": missing, "status": "needs_more_data", "task_id": wf}

    if wf == "gov-pub-official-gift-ban-check":
        gs, cp = _csv_items(fields["gifts_csv"]), fields["cap_usd"]
        if not gs or not _is_int(cp) or cp <= 0:
            return _fail(wf)
        over = 0
        for g in gs:
            if not re.fullmatch(r"[0-9]+", g):
                return _fail(wf)
            if int(g) > cp:
                over += 1
        return {"gift_ok": over == 0, "over_cap_cnt": over, "status": "valid", "task_id": wf}
    if wf == "gov-pub-mail-ballot-cure-clock":
        bo, cd = fields["ballot_ord"], fields["cure_days"]
        if not _is_int(bo) or not _is_int(cd) or cd <= 0:
            return _fail(wf)
        return {"cure_due_ord": bo + cd, "status": "valid", "task_id": wf, "window_days": cd}
    if wf == "gov-pub-sefa-single-audit-tie":
        gs = _rows(fields["grants_csv"], 2)
        if not gs:
            return _fail(wf)
        tot = 0
        for _, amt in gs:
            if not re.fullmatch(r"[0-9]+", amt):
                return _fail(wf)
            tot += int(amt)
        return {"grant_total": tot, "status": "valid", "task_id": wf, "type_a_flag": tot >= 750000}
    if wf == "gov-pub-local-lodging-tax-audit":
        gr, bp = fields["gross_cents"], fields["rate_bps"]
        if not _is_int(gr) or not _is_int(bp) or gr < 0 or bp < 0:
            return _fail(wf)
        return {"rate_seen": bp, "status": "valid", "task_id": wf, "tax_cents": (gr * bp) // 10000}
    if wf == "gov-pub-muni-court-fine-split":
        fc, cp = fields["fine_cents"], fields["city_pct"]
        if not _is_int(fc) or not _is_int(cp) or fc < 0 or cp < 0 or cp > 100:
            return _fail(wf)
        ct = (fc * cp) // 100
        return {"city_cents": ct, "state_cents": fc - ct, "status": "valid", "task_id": wf}
    if wf == "gov-pub-sidewalk-frontage-assess":
        tc, ff, tf = fields["total_cost"], fields["front_ft"], fields["total_ft"]
        if not all(_is_int(x) for x in (tc, ff, tf)) or tc < 0 or ff < 0 or tf <= 0 or ff > tf:
            return _fail(wf)
        return {"ft_billed": ff, "parcel_cost": (tc * ff) // tf, "status": "valid", "task_id": wf}
    if wf == "gov-pub-ntd-transit-vrm-vrh-tie":
        vm, vh = _csv_items(fields["vrm_csv"]), fields["vrh_cnt"]
        if not vm or not _is_int(vh) or vh <= 0:
            return _fail(wf)
        tot = 0
        for x in vm:
            if not re.fullmatch(r"[0-9]+", x):
                return _fail(wf)
            tot += int(x)
        return {"avg_mph": tot // vh, "status": "valid", "task_id": wf, "total_vrm": tot}
    if wf == "gov-pub-library-marc21-ill-fine":
        ib, dl = fields["isbn"], fields["days_late"]
        if not _is_txt(ib) or not _is_int(dl) or dl < 0:
            return _fail(wf)
        cl = ib.replace("-", "")
        ok = len(cl) in (10, 13) and bool(re.fullmatch(r"[0-9]+", cl))
        return {"fine_cents": dl * 25, "isbn_len_ok": ok, "status": "valid", "task_id": wf}
    if wf == "gov-pub-nspire-hqs-cure-clock":
        sv, do = fields["severity"], fields["days_open"]
        if not _is_txt(sv) or sv not in ("life_threat", "standard") or not _is_int(do) or do < 0:
            return _fail(wf)
        sla = 24 if sv == "life_threat" else 720
        return {"overdue": (do * 24) > sla, "sla_hrs": sla, "status": "valid", "task_id": wf}
    if wf == "gov-pub-snap-wic-liheap-fpl":
        inc, cap = fields["income_usd"], fields["fpl_cap_usd"]
        if not _is_int(inc) or not _is_int(cap) or inc < 0 or cap <= 0:
            return _fail(wf)
        return {"eligible": inc <= cap, "margin_usd": cap - inc, "status": "valid", "task_id": wf}
    if wf == "gov-pub-ui-baseperiod-wba-calc":
        qs = _csv_items(fields["qtrs_csv"])
        if not qs or len(qs) != 4:
            return _fail(wf)
        vals = []
        for q in qs:
            if not re.fullmatch(r"[0-9]+", q):
                return _fail(wf)
            vals.append(int(q))
        return {"base_wages": sum(vals), "high_qtr": max(vals), "status": "valid", "task_id": wf}
    if wf == "gov-pub-va-claim-packet-audit":
        rq, gt = _csv_items(fields["req_docs"]), _csv_items(fields["got_docs"])
        if not rq or not gt:
            return _fail(wf)
        ms = len(set(rq) - set(gt))
        return {"miss_docs": ms, "packet_ok": ms == 0, "status": "valid", "task_id": wf}
    if wf == "gov-trv-str-owner-payout-stmt":
        gr, fp, rp = fields["gross_cents"], fields["fee_pct"], fields["repair_cents"]
        if not all(_is_int(x) for x in (gr, fp, rp)) or gr < 0 or fp < 0 or fp > 50 or rp < 0:
            return _fail(wf)
        mf = (gr * fp) // 100
        return {"mgmt_fee": mf, "net_payout": gr - mf - rp, "status": "valid", "task_id": wf}
    if wf == "gov-trv-str-dynamic-rate-gap-audit":
        rs, fl = _csv_items(fields["rates_csv"]), fields["floor_usd"]
        if not rs or not _is_int(fl) or fl <= 0:
            return _fail(wf)
        bl = 0
        for r in rs:
            if not re.fullmatch(r"[0-9]+", r):
                return _fail(wf)
            if int(r) < fl:
                bl += 1
        return {"below_floor": bl, "rate_ok": bl == 0, "status": "valid", "task_id": wf}
    if wf == "gov-trv-tmc-unused-ticket-ics":
        ts = _rows(fields["tickets_csv"], 2)
        if not ts:
            return _fail(wf)
        sm = 0
        for _, v in ts:
            if not re.fullmatch(r"[0-9]+", v):
                return _fail(wf)
            sm += int(v)
        return {"credit_sum": sm, "status": "valid", "task_id": wf, "ticket_cnt": len(ts)}
    if wf == "gov-trv-tour-operator-git-fit-price":
        nc, mp = fields["net_cents"], fields["markup_pct"]
        if not _is_int(nc) or not _is_int(mp) or nc < 0 or mp < 0:
            return _fail(wf)
        mk = (nc * mp) // 100
        return {"markup_cents": mk, "quote_cents": nc + mk, "status": "valid", "task_id": wf}
    if wf == "gov-trv-visa-entry-health-matrix":
        ml, vr, hv = fields["months_left"], fields["visa_req"], fields["has_visa"]
        if not _is_int(ml) or ml < 0 or not _is_bool(vr) or not _is_bool(hv):
            return _fail(wf)
        po = ml >= 6
        return {"gate_open": po and ((not vr) or hv), "passport_ok": po, "status": "valid", "task_id": wf}
    if wf == "gov-trv-stageplot-channel-patch":
        ip, cc = _csv_items(fields["inputs_csv"]), fields["console_ch"]
        if not ip or not _is_int(cc) or cc <= 0:
            return _fail(wf)
        return {"need_ch": len(ip), "patch_ok": len(ip) <= cc, "status": "valid", "task_id": wf}
    if wf == "gov-trv-vip-greenroom-wave-slots":
        gc, rc = fields["guests_cnt"], fields["room_cap"]
        if not _is_int(gc) or not _is_int(rc) or gc < 0 or rc <= 0:
            return _fail(wf)
        wv = (gc + rc - 1) // rc if gc > 0 else 0
        return {"cap_seen": rc, "status": "valid", "task_id": wf, "wave_cnt": wv}
    if wf == "gov-trv-table-turn-cover-pacing":
        cv, mx = _csv_items(fields["covers_csv"]), fields["max_15m"]
        if not cv or not _is_int(mx) or mx <= 0:
            return _fail(wf)
        ns = []
        for c in cv:
            if not re.fullmatch(r"[0-9]+", c):
                return _fail(wf)
            ns.append(int(c))
        pk = max(ns)
        return {"pacing_ok": pk <= mx, "peak_slot": pk, "status": "valid", "task_id": wf}

    return _fail(wf, "bad_shape")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    try:
        if len(args) >= 2 and args[0] == "--input":
            raw = Path(args[1]).read_text(encoding="utf-8")
        elif len(args) == 1 and args[0] != "-":
            raw = Path(args[0]).read_text(encoding="utf-8")
        else:
            raw = sys.stdin.read()
        if not raw.strip():
            raise ValueError("FIX: empty input")
        data = json.loads(raw)
        if not isinstance(data, dict) or not data:
            raise ValueError("FIX: input must be a non-empty JSON object")
        res = render_payload(data)
    except Exception as exc:
        msg = str(exc)
        if not msg.startswith("FIX:"):
            msg = f"FIX: invalid JSON input ({msg})"
        print(msg, file=sys.stderr)
        return 1
    print(json.dumps(res, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
