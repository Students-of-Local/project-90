#!/usr/bin/env python3
"""Deterministic domain renderer for n92-office-ops-02."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SPEC_KEYS: dict[str, tuple[str, ...]] = {
    'ops-email-contract-notice-dates': ('renew_date', 'notice_days'),
    'ops-email-deliverability-seed-qa': ('inbox_cnt', 'total_cnt'),
    'ops-email-purchase-approval-trail': ('approvers', 'po_cents'),
    'ops-email-billing-tax-exempt-log': ('state', 'expiry_date'),
    'ops-email-subject-prefix-route': ('tag', 'urgent'),
    'ops-email-spam-quarantine-digest': ('vip_hits', 'total_held'),
    'ops-email-mailmerge-bounce-clean': ('invitees', 'bounces'),
    'ops-email-meeting-agenda-reminder': ('events', 'linked'),
    'ops-email-subscription-hike-diff': ('old_cents', 'new_cents'),
    'ops-email-calendar-doublebook-qa': ('slots',),
    'ops-email-listserv-moderation-log': ('size_kb', 'cap_kb'),
    'ops-email-dkim-cname-verify': ('needed', 'live'),
    'ops-comms-townhall-qa-dedupe': ('items',),
    'ops-comms-speaker-bio-bounds': ('bio_len', 'max_len'),
    'ops-comms-crisis-tree-ack': ('sent_cnt', 'ack_cnt'),
    'ops-comms-standup-blocker-aging': ('open_days', 'sla_days'),
    'ops-comms-newsletter-ab-winner': ('a_conv', 'b_conv'),
    'ops-comms-webinar-qna-route': ('topic', 'sme_list'),
    'ops-comms-customer-advisory-rsvp': ('guests', 'rooms'),
    'ops-comms-survey-nps-csat-calc': ('promoters', 'detractors', 'total'),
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


_TAG_SLA = {"INC": ("incident", 1), "SEC": ("security", 2), "FIN": ("finance", 24), "OPS": ("ops", 8)}
_US_STATES = {"PA", "NY", "TX", "CA", "FL", "OH", "VA", "WA"}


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

    if wf == "ops-email-contract-notice-dates":
        ro, nd = _date_ord(fields["renew_date"]), fields["notice_days"]
        if ro is None or not _is_int(nd) or nd <= 0:
            return _fail(wf)
        return {"cutoff_ord": ro - nd, "notice_ok": nd >= 30, "status": "valid", "task_id": wf}
    if wf == "ops-email-deliverability-seed-qa":
        ic, tc = fields["inbox_cnt"], fields["total_cnt"]
        if not _is_int(ic) or not _is_int(tc) or tc <= 0 or ic < 0 or ic > tc:
            return _fail(wf)
        pct = (ic * 100) // tc
        return {"inbox_pct": pct, "pass_bar": pct >= 90, "status": "valid", "task_id": wf}
    if wf == "ops-email-purchase-approval-trail":
        ap, pc = _csv_items(fields["approvers"]), fields["po_cents"]
        if not ap or not _is_int(pc) or pc < 0:
            return _fail(wf)
        cnt = len(set(ap))
        return {"approver_cnt": cnt, "sox_dual": cnt >= 2, "status": "valid", "task_id": wf}
    if wf == "ops-email-billing-tax-exempt-log":
        st, eo = fields["state"], _date_ord(fields["expiry_date"])
        if not _is_txt(st) or st not in _US_STATES or eo is None:
            return _fail(wf)
        return {"exp_ord": eo, "state_code": st, "status": "valid", "task_id": wf}
    if wf == "ops-email-subject-prefix-route":
        tg, ug = fields["tag"], fields["urgent"]
        if not _is_txt(tg) or tg not in _TAG_SLA or not _is_bool(ug):
            return _fail(wf)
        q, sla = _TAG_SLA[tg]
        return {"queue": q, "sla_hours": 1 if ug else sla, "status": "valid", "task_id": wf}
    if wf == "ops-email-spam-quarantine-digest":
        vh, th = fields["vip_hits"], fields["total_held"]
        if not _is_int(vh) or not _is_int(th) or vh < 0 or th < 0 or vh > th:
            return _fail(wf)
        return {"rescue_cnt": vh, "spam_cnt": th - vh, "status": "valid", "task_id": wf}
    if wf == "ops-email-mailmerge-bounce-clean":
        iv, bn = _csv_items(fields["invitees"]), _csv_items(fields["bounces"])
        if not iv or not bn:
            return _fail(wf)
        bset = set(bn)
        keep = len([e for e in set(iv) if e not in bset])
        return {"drop_cnt": len(set(iv)) - keep, "send_cnt": keep, "status": "valid", "task_id": wf}
    if wf == "ops-email-meeting-agenda-reminder":
        ev, lk = _csv_items(fields["events"]), _csv_items(fields["linked"])
        if not ev or not lk:
            return _fail(wf)
        miss = len(set(ev) - set(lk))
        return {"all_ready": miss == 0, "missing_agenda": miss, "status": "valid", "task_id": wf}
    if wf == "ops-email-subscription-hike-diff":
        oc, nc = fields["old_cents"], fields["new_cents"]
        if not _is_int(oc) or not _is_int(nc) or oc <= 0 or nc < 0:
            return _fail(wf)
        diff = nc - oc
        return {"delta_cents": diff, "hike_pct": (diff * 100) // oc, "status": "valid", "task_id": wf}
    if wf == "ops-email-calendar-doublebook-qa":
        sl = _rows(fields["slots"], 2)
        if not sl:
            return _fail(wf)
        rngs = []
        for a, b in sl:
            if not re.fullmatch(r"[0-9]+", a) or not re.fullmatch(r"[0-9]+", b):
                return _fail(wf)
            s, e = int(a), int(b)
            if e <= s:
                return _fail(wf)
            rngs.append((s, e))
        rngs.sort()
        ov = 0
        max_end = rngs[0][1]
        for s_i, e_i in rngs[1:]:
            if s_i < max_end:
                ov += 1
            if e_i > max_end:
                max_end = e_i
        return {"clear_cal": ov == 0, "overlap_cnt": ov, "status": "valid", "task_id": wf}
    if wf == "ops-email-listserv-moderation-log":
        sk, ck = fields["size_kb"], fields["cap_kb"]
        if not _is_int(sk) or not _is_int(ck) or sk < 0 or ck <= 0:
            return _fail(wf)
        return {"excess_kb": max(0, sk - ck), "over_cap": sk > ck, "status": "valid", "task_id": wf}
    if wf == "ops-email-dkim-cname-verify":
        nd, lv = _csv_items(fields["needed"]), _csv_items(fields["live"])
        if not nd or not lv:
            return _fail(wf)
        m = len(set(nd) - set(lv))
        return {"dns_ok": m == 0, "missing_dns": m, "status": "valid", "task_id": wf}
    if wf == "ops-comms-townhall-qa-dedupe":
        it = _rows(fields["items"], 2)
        if not it:
            return _fail(wf)
        sums: dict[str, int] = {}
        for tp, vt in it:
            if not re.fullmatch(r"[0-9]+", vt):
                return _fail(wf)
            sums[tp] = sums.get(tp, 0) + int(vt)
        return {"status": "valid", "task_id": wf, "topic_cnt": len(sums), "upvote_sum": sum(sums.values())}
    if wf == "ops-comms-speaker-bio-bounds":
        bl, ml = fields["bio_len"], fields["max_len"]
        if not _is_int(bl) or not _is_int(ml) or bl < 0 or ml <= 0:
            return _fail(wf)
        return {"bio_ok": bl <= ml, "over_chars": max(0, bl - ml), "status": "valid", "task_id": wf}
    if wf == "ops-comms-crisis-tree-ack":
        sc, ac = fields["sent_cnt"], fields["ack_cnt"]
        if not _is_int(sc) or not _is_int(ac) or sc <= 0 or ac < 0 or ac > sc:
            return _fail(wf)
        u = sc - ac
        return {"escalate": u > 0, "status": "valid", "task_id": wf, "unack_cnt": u}
    if wf == "ops-comms-standup-blocker-aging":
        od, sd = fields["open_days"], fields["sla_days"]
        if not _is_int(od) or not _is_int(sd) or od < 0 or sd <= 0:
            return _fail(wf)
        return {"age_gap": od - sd, "breached": od > sd, "status": "valid", "task_id": wf}
    if wf == "ops-comms-newsletter-ab-winner":
        ac, bc = fields["a_conv"], fields["b_conv"]
        if not _is_int(ac) or not _is_int(bc) or ac < 0 or bc < 0:
            return _fail(wf)
        win = "A" if ac > bc else ("B" if bc > ac else "TIE")
        return {"lift_cnt": abs(ac - bc), "status": "valid", "task_id": wf, "winner": win}
    if wf == "ops-comms-webinar-qna-route":
        tp, sl = fields["topic"], _rows(fields["sme_list"], 2)
        if not _is_txt(tp) or not sl:
            return _fail(wf)
        mp = dict(sl)
        sme = mp.get(tp, "unassigned")
        return {"assigned_sme": sme, "routed": sme != "unassigned", "status": "valid", "task_id": wf}
    if wf == "ops-comms-customer-advisory-rsvp":
        gs, rm = fields["guests"], fields["rooms"]
        if not _is_int(gs) or not _is_int(rm) or gs < 0 or rm < 0:
            return _fail(wf)
        return {"room_gap": gs - rm, "rooms_ok": rm >= gs, "status": "valid", "task_id": wf}
    if wf == "ops-comms-survey-nps-csat-calc":
        pr, dt, tot = fields["promoters"], fields["detractors"], fields["total"]
        if not all(_is_int(x) for x in (pr, dt, tot)) or tot <= 0 or pr < 0 or dt < 0 or pr + dt > tot:
            return _fail(wf)
        nps = ((pr - dt) * 100) // tot
        return {"nps_score": nps, "resp_total": tot, "status": "valid", "task_id": wf}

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
