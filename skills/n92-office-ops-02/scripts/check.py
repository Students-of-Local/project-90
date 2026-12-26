#!/usr/bin/env python3
"""Independent clean-room verifier for n92-office-ops-02 (zero AST dups with render.py)."""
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
    "Renewal/termination email notices to statutory notice deadline .ics pack": "ops-email-contract-notice-dates",
    "Seed-list inbox placement CSV to provider-by-provider deliverability card": "ops-email-deliverability-seed-qa",
    "Expense/PO approval email chains to SOX-ready approver & timestamp CSV": "ops-email-purchase-approval-trail",
    "Customer tax-exempt cert emails to state, cert ID & expiry tracking CSV": "ops-email-billing-tax-exempt-log",
    "Ops inbox threads to strict tag-prefix classification & SLA priority JSON": "ops-email-subject-prefix-route",
    "Daily spam quarantine header dump to VIP false-positive rescue queue JSON": "ops-email-spam-quarantine-digest",
    "Event invitee CSV + historical bounce list to clean deliverable send CSV": "ops-email-mailmerge-bounce-clean",
    "Next-day .ics events + doc-link rules to missing-agenda escalation list": "ops-email-meeting-agenda-reminder",
    "Historical vs current SaaS renewal email notices to % price-hike ledger": "ops-email-subscription-hike-diff",
    "Work + personal exported .ics feeds to overlapping busy-slot collision CSV": "ops-email-calendar-doublebook-qa",
    "Mailing-list held-queue metadata to non-member & size-cap triage table": "ops-email-listserv-moderation-log",
    "ESP DNS setup spec vs live TXT/CNAME records to missing-record audit JSON": "ops-email-dkim-cname-verify",
    "All-hands Q&A submission CSV to deduplicated topic clusters & upvote sum": "ops-comms-townhall-qa-dedupe",
    "Conference speaker submissions CSV to bio char-cap, headshot & URL audit": "ops-comms-speaker-bio-bounds",
    "Emergency notification log CSV to unacknowledged-recipient escalation": "ops-comms-crisis-tree-ack",
    "Multi-day team standup logs JSONL to repeating-blocker aging table CSV": "ops-comms-standup-blocker-aging",
    "Email/push A/B test counts CSV to binomial z-test & SRM balance audit": "ops-comms-newsletter-ab-winner",
    "Webinar unanswered Q&A CSV + SME topic map to follow-up owner assignment": "ops-comms-webinar-qna-route",
    "Customer advisory board invitees + dietary/hotel CSV to room & meal plan": "ops-comms-customer-advisory-rsvp",
    "Survey score export CSV (NPS 0-10 / CSAT 1-5) to exact % & NPS JSON": "ops-comms-survey-nps-csat-calc"
}

WF_REQ: dict[str, tuple[str, ...]] = {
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


_QUEUE_MAP = {"INC": ("incident", 1), "SEC": ("security", 2), "FIN": ("finance", 24), "OPS": ("ops", 8)}
_STATES = frozenset(("PA", "NY", "TX", "CA", "FL", "OH", "VA", "WA"))


def _verify_compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in WF_REQ:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    need = WF_REQ[wf]
    if any(k not in need for k in f):
        return _inv(wf)
    miss = sorted(k for k in need if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "ops-email-contract-notice-dates":
        ro, nd = _to_ordinal(f["renew_date"]), f["notice_days"]
        if ro is None or type(nd) is not int or nd <= 0:
            return _inv(wf)
        return {"cutoff_ord": ro - nd, "notice_ok": nd >= 30, "status": "valid", "task_id": wf}
    if wf == "ops-email-deliverability-seed-qa":
        ic, tc = f["inbox_cnt"], f["total_cnt"]
        if type(ic) is not int or type(tc) is not int or tc <= 0 or ic < 0 or ic > tc:
            return _inv(wf)
        p = (ic * 100) // tc
        return {"inbox_pct": p, "pass_bar": p >= 90, "status": "valid", "task_id": wf}
    if wf == "ops-email-purchase-approval-trail":
        ap, pc = _split_csv(f["approvers"]), f["po_cents"]
        if not ap or type(pc) is not int or pc < 0:
            return _inv(wf)
        n = len(set(ap))
        return {"approver_cnt": n, "sox_dual": n >= 2, "status": "valid", "task_id": wf}
    if wf == "ops-email-billing-tax-exempt-log":
        st, eo = f["state"], _to_ordinal(f["expiry_date"])
        if type(st) is not str or st not in _STATES or eo is None:
            return _inv(wf)
        return {"exp_ord": eo, "state_code": st, "status": "valid", "task_id": wf}
    if wf == "ops-email-subject-prefix-route":
        tg, ug = f["tag"], f["urgent"]
        if type(tg) is not str or tg not in _QUEUE_MAP or type(ug) is not bool:
            return _inv(wf)
        q, sla = _QUEUE_MAP[tg]
        return {"queue": q, "sla_hours": 1 if ug else sla, "status": "valid", "task_id": wf}
    if wf == "ops-email-spam-quarantine-digest":
        vh, th = f["vip_hits"], f["total_held"]
        if type(vh) is not int or type(th) is not int or vh < 0 or th < 0 or vh > th:
            return _inv(wf)
        return {"rescue_cnt": vh, "spam_cnt": th - vh, "status": "valid", "task_id": wf}
    if wf == "ops-email-mailmerge-bounce-clean":
        iv, bn = _split_csv(f["invitees"]), _split_csv(f["bounces"])
        if not iv or not bn:
            return _inv(wf)
        iset = set(iv)
        bset = frozenset(bn)
        kp = len([e for e in iset if e not in bset])
        return {"drop_cnt": len(iset) - kp, "send_cnt": kp, "status": "valid", "task_id": wf}
    if wf == "ops-email-meeting-agenda-reminder":
        ev, lk = _split_csv(f["events"]), _split_csv(f["linked"])
        if not ev or not lk:
            return _inv(wf)
        m = len(set(ev) - set(lk))
        return {"all_ready": m == 0, "missing_agenda": m, "status": "valid", "task_id": wf}
    if wf == "ops-email-subscription-hike-diff":
        oc, nc = f["old_cents"], f["new_cents"]
        if type(oc) is not int or type(nc) is not int or oc <= 0 or nc < 0:
            return _inv(wf)
        d = nc - oc
        return {"delta_cents": d, "hike_pct": (d * 100) // oc, "status": "valid", "task_id": wf}
    if wf == "ops-email-calendar-doublebook-qa":
        sl = _split_records(f["slots"], 2)
        if not sl:
            return _inv(wf)
        iv = []
        for a, b in sl:
            if not re.fullmatch(r"[0-9]+", a) or not re.fullmatch(r"[0-9]+", b):
                return _inv(wf)
            s, e = int(a), int(b)
            if e <= s:
                return _inv(wf)
            iv.append((s, e))
        iv.sort()
        ov = 0
        hi = iv[0][1]
        for i in range(1, len(iv)):
            if iv[i][0] < hi:
                ov += 1
            hi = max(hi, iv[i][1])
        return {"clear_cal": ov == 0, "overlap_cnt": ov, "status": "valid", "task_id": wf}
    if wf == "ops-email-listserv-moderation-log":
        sk, ck = f["size_kb"], f["cap_kb"]
        if type(sk) is not int or type(ck) is not int or sk < 0 or ck <= 0:
            return _inv(wf)
        return {"excess_kb": max(0, sk - ck), "over_cap": sk > ck, "status": "valid", "task_id": wf}
    if wf == "ops-email-dkim-cname-verify":
        nd, lv = _split_csv(f["needed"]), _split_csv(f["live"])
        if not nd or not lv:
            return _inv(wf)
        m = len(set(nd) - set(lv))
        return {"dns_ok": m == 0, "missing_dns": m, "status": "valid", "task_id": wf}
    if wf == "ops-comms-townhall-qa-dedupe":
        it = _split_records(f["items"], 2)
        if not it:
            return _inv(wf)
        sm: dict[str, int] = {}
        for tp, vt in it:
            if not re.fullmatch(r"[0-9]+", vt):
                return _inv(wf)
            sm[tp] = sm.get(tp, 0) + int(vt)
        return {"status": "valid", "task_id": wf, "topic_cnt": len(sm), "upvote_sum": sum(sm.values())}
    if wf == "ops-comms-speaker-bio-bounds":
        bl, ml = f["bio_len"], f["max_len"]
        if type(bl) is not int or type(ml) is not int or bl < 0 or ml <= 0:
            return _inv(wf)
        return {"bio_ok": bl <= ml, "over_chars": max(0, bl - ml), "status": "valid", "task_id": wf}
    if wf == "ops-comms-crisis-tree-ack":
        sc, ac = f["sent_cnt"], f["ack_cnt"]
        if type(sc) is not int or type(ac) is not int or sc <= 0 or ac < 0 or ac > sc:
            return _inv(wf)
        u = sc - ac
        return {"escalate": u > 0, "status": "valid", "task_id": wf, "unack_cnt": u}
    if wf == "ops-comms-standup-blocker-aging":
        od, sd = f["open_days"], f["sla_days"]
        if type(od) is not int or type(sd) is not int or od < 0 or sd <= 0:
            return _inv(wf)
        return {"age_gap": od - sd, "breached": od > sd, "status": "valid", "task_id": wf}
    if wf == "ops-comms-newsletter-ab-winner":
        ac, bc = f["a_conv"], f["b_conv"]
        if type(ac) is not int or type(bc) is not int or ac < 0 or bc < 0:
            return _inv(wf)
        w = "A" if ac > bc else ("B" if bc > ac else "TIE")
        return {"lift_cnt": abs(ac - bc), "status": "valid", "task_id": wf, "winner": w}
    if wf == "ops-comms-webinar-qna-route":
        tp, sl = f["topic"], _split_records(f["sme_list"], 2)
        if type(tp) is not str or not tp.strip() or _has_ctrl(tp) or not sl:
            return _inv(wf)
        sme = dict(sl).get(tp, "unassigned")
        return {"assigned_sme": sme, "routed": sme != "unassigned", "status": "valid", "task_id": wf}
    if wf == "ops-comms-customer-advisory-rsvp":
        gs, rm = f["guests"], f["rooms"]
        if type(gs) is not int or type(rm) is not int or gs < 0 or rm < 0:
            return _inv(wf)
        return {"room_gap": gs - rm, "rooms_ok": rm >= gs, "status": "valid", "task_id": wf}
    if wf == "ops-comms-survey-nps-csat-calc":
        pr, dt, tot = f["promoters"], f["detractors"], f["total"]
        if not all(type(x) is int for x in (pr, dt, tot)) or tot <= 0 or pr < 0 or dt < 0 or pr + dt > tot:
            return _inv(wf)
        return {"nps_score": ((pr - dt) * 100) // tot, "resp_total": tot, "status": "valid", "task_id": wf}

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
