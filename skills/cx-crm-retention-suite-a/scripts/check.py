#!/usr/bin/env python3
"""Clean-room verifier for cx-crm-retention-suite-a."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

TITLE_TO_WF = {
    "Product review submissions + order history CSV to verified-buyer badge audit": "cx-verified-buyer-review-match",
    "Call-center ASR transcript + IVR DTMF path to verified wrap-up disposition CSV": "cx-voice-ivr-wrapup-code",
    "Call/chat timing CSV (talk, hold, after-call work) to AHT p50/p90 & outlier flag": "cx-aht-talk-hold-acw-audit",
    "Hourly forecasted vs actual inbound ticket arrivals CSV to WAPE & bias report": "cx-queue-arrival-forecast-diff",
    "NPS survey responses (0-10) + customer ARR CSV to logo vs ARR-weighted NPS JSON": "cx-nps-segment-weighted-calc",
    "Customer Effort Score (1-7) survey CSV by touchpoint to high-effort friction map": "cx-ces-friction-point-rollup",
    "Monthly closed tickets CSV to deterministic stratified QA audit sample batch": "cx-qa-stratified-sample-pick",
    "Dual-graded QA calibration ticket scores CSV to Cohen's kappa & rubric drift": "cx-qa-rater-kappa-variance",
    "Customer implementation milestones CSV to overdue kickoff/go-live lag report": "cx-onboard-milestone-lag-qa",
    "Customer onboarding data-migration CSV to type, FK-ref & encoding pre-import QA": "cx-onboard-csv-import-precheck",
    "Quarterly account usage, seat & ticket CSV to verified QBR executive stats JSON": "cx-qbr-adoption-deck-json",
    "Weekly active user & API call telemetry CSV to >40% WoW usage-cliff CSM queue": "cx-usage-drop-40pct-csm-flag",
    "Post-incident affected-tenant CSV + SLA formula to bulk Stripe credit-note batch": "cx-incident-credit-batch-tie",
    "Messy CRM account names & URLs to stripped legal-suffix root & domain CSV": "cx-crm-company-root-canon",
    "Prospect phone column CSV + country codes to E.164, area-code TZ & DNC check": "cx-phone-e164-tz-dnc-check",
    "Shared opportunity commission splits CSV to 100.00% credit conservation QA": "cx-split-comm-sum-100-check",
    "Open CPQ quotes CSV to expired-quote, quarter-cutoff & unapproved-draft audit": "cx-quote-expiry-close-audit",
    "Open quarter deals CSV to Closed/Commit/Best-Case/Pipeline category tie-out": "cx-forecast-category-rollup",
    "Opportunity stage-transition timestamps CSV to funnel conversion & median days": "cx-stage-conversion-days-calc",
    "Closed-won daily bookings CSV across Q1-Q4 to final-week hockey-stick %": "cx-quarter-end-skew-audit",
}

WF_LIST = list(TITLE_TO_WF.values())

MANDATORY = {
    "cx-verified-buyer-review-match": ["order_ids", "product_id", "purchase_day", "review_day", "review_id", "reviewer"],
    "cx-voice-ivr-wrapup-code": ["call_id", "callback_req", "dtmf_path", "intent", "resolved"],
    "cx-aht-talk-hold-acw-audit": ["acw_secs", "agent_id", "hold_secs", "outlier_threshold", "talk_secs"],
    "cx-queue-arrival-forecast-diff": ["actual", "forecast", "queue"],
    "cx-nps-segment-weighted-calc": ["arr_k", "scores", "segment"],
    "cx-ces-friction-point-rollup": ["scores", "touchpoint"],
    "cx-qa-stratified-sample-pick": ["month", "sample_size", "seed", "tickets"],
    "cx-qa-rater-kappa-variance": ["rater_a", "rater_b", "scale_max", "ticket_ids"],
    "cx-onboard-milestone-lag-qa": ["customer_id", "golive_actual_day", "golive_due_day", "kickoff_actual_day", "kickoff_due_day", "lag_threshold_days"],
    "cx-onboard-csv-import-precheck": ["bad_fk_count", "bad_type_count", "encoding_ok", "file_name", "missing_required", "row_count"],
    "cx-qbr-adoption-deck-json": ["account_id", "feature_events", "quarter", "seats_active", "seats_licensed", "tickets_opened", "tickets_resolved"],
    "cx-usage-drop-40pct-csm-flag": ["account_id", "api_curr", "api_prev", "drop_threshold_pct", "wau_curr", "wau_prev"],
    "cx-incident-credit-batch-tie": ["credit_rate_bps", "incident_id", "period_minutes", "sla_uptime_pct", "tenants"],
    "cx-crm-company-root-canon": ["legal_suffixes", "raw_name", "raw_url"],
    "cx-phone-e164-tz-dnc-check": ["country_code", "dnc_digits", "raw_phone", "tz_map"],
    "cx-split-comm-sum-100-check": ["opp_id", "splits"],
    "cx-quote-expiry-close-audit": ["approved", "close_day", "expiry_day", "quarter_end_day", "quote_id"],
    "cx-forecast-category-rollup": ["deals", "quarter"],
    "cx-stage-conversion-days-calc": ["opp_id", "stage_days", "won"],
    "cx-quarter-end-skew-audit": ["daily_bookings", "final_week_days", "quarter"],
}


def _reject_dupes(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    built: dict[str, Any] = {}
    for key, val in pairs:
        if key in built:
            raise ValueError("duplicate key")
        built[key] = val
    return built


def _strict_json_loads(text: str) -> Any:
    def _bad_const(token: str) -> Any:
        raise ValueError("bad_const:" + token)
    return json.loads(text, object_pairs_hook=_reject_dupes, parse_constant=_bad_const)


def _deep_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if a.keys() != b.keys():
            return False
        for k in a:
            if not _deep_equal(a[k], b[k]):
                return False
        return True
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        for i in range(len(a)):
            if not _deep_equal(a[i], b[i]):
                return False
        return True
    return a == b


def _is_num(x: Any) -> bool:
    return type(x) is int


def _is_txt(x: Any) -> bool:
    return type(x) is str


def _is_flag(x: Any) -> bool:
    return type(x) is bool


def _trimmed_text(x: Any) -> str | None:
    if not _is_txt(x):
        return None
    t = x.strip()
    return t if t else None


def _bounded_int(x: Any, lo: int, hi: int) -> int | None:
    if not _is_num(x):
        return None
    if x < lo or x > hi:
        return None
    return x


def _split_pipe(text: str) -> list[str]:
    if text == "":
        return []
    return text.split("|")


def _half_even_div(numer: int, denom: int) -> int:
    if denom == 0:
        raise ZeroDivisionError("zero denom")
    negative = (numer < 0) != (denom < 0)
    an = abs(numer)
    ad = abs(denom)
    q = an // ad
    rem = an % ad
    doubled = rem * 2
    if doubled > ad:
        q += 1
    elif doubled == ad and (q % 2 == 1):
        q += 1
    return -q if negative else q


def _median_val(nums: list[int]) -> int:
    if not nums:
        raise ValueError("empty")
    arr = sorted(nums)
    return arr[(len(arr) - 1) // 2]


def _pipe_ints(text: str, lo: int, hi: int, min_n: int = 1) -> list[int] | None:
    chunks = _split_pipe(text)
    if len(chunks) < min_n:
        return None
    vals: list[int] = []
    for ch in chunks:
        s = ch.strip()
        if s == "":
            return None
        if s[0] == "-":
            sign = -1
            body = s[1:]
        else:
            sign = 1
            body = s
        if body == "":
            return None
        ok = True
        for c in body:
            if c < "0" or c > "9":
                ok = False
                break
        if not ok:
            return None
        n = sign * int(body)
        if n < lo or n > hi:
            return None
        vals.append(n)
    return vals


def _no_extra(fields: dict[str, Any], allowed: list[str]) -> bool:
    for k in fields.keys():
        if k not in allowed:
            return False
    return True


def _missing(fields: dict[str, Any], req: list[str]) -> list[str]:
    out: list[str] = []
    for k in req:
        if k not in fields:
            out.append(k)
    return sorted(out)


def _err(task_id: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": task_id, "status": "invalid", "error": code}


def _need(task_id: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": task_id, "status": "needs_more_data", "missing": sorted(miss)}


def _calc_verified_buyer(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-verified-buyer-review-match"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    review_id = _trimmed_text(fields["review_id"])
    product_id = _trimmed_text(fields["product_id"])
    reviewer = _trimmed_text(fields["reviewer"])
    order_ids_raw = _trimmed_text(fields["order_ids"])
    purchase_day = _bounded_int(fields["purchase_day"], 0, 100000)
    review_day = _bounded_int(fields["review_day"], 0, 100000)
    if review_id is None or product_id is None or reviewer is None or order_ids_raw is None or purchase_day is None or review_day is None:
        return _err(tid)
    oid_parts = [p.strip() for p in str(order_ids_raw).split("|") if p.strip()]
    if not oid_parts:
        return _err(tid)
    for p in oid_parts:
        good = True
        for ch in p:
            if not (ch.isalnum() or ch in "-_"):
                good = False
                break
        if not good:
            return _err(tid)
    if review_day < purchase_day:
        return _err(tid)
    verified = review_id in oid_parts
    return {
        "task_id": tid,
        "status": "valid",
        "verified": verified,
        "match_order_id": review_id if verified else "",
        "days_since_purchase": review_day - purchase_day,
        "badge": "verified_buyer" if verified else "unverified",
    }


def _calc_voice_ivr(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-voice-ivr-wrapup-code"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    call_id = _trimmed_text(fields["call_id"])
    dtmf_path = _trimmed_text(fields["dtmf_path"])
    intent = _trimmed_text(fields["intent"])
    resolved = fields["resolved"]
    callback_req = fields["callback_req"]
    if call_id is None or dtmf_path is None or intent is None or not _is_flag(resolved) or not _is_flag(callback_req):
        return _err(tid)
    intent_l = intent.lower()
    if intent_l not in ("billing", "tech", "cancel", "general"):
        return _err(tid)
    for ch in dtmf_path:
        if ch not in "0123456789*#-":
            return _err(tid)
    up = intent_l.upper()
    if resolved:
        return {"task_id": tid, "status": "valid", "disposition_code": "RESOLVED_" + up, "priority": "low", "queue": "closed"}
    if callback_req:
        return {"task_id": tid, "status": "valid", "disposition_code": "CALLBACK_" + up, "priority": "high", "queue": "callback"}
    return {"task_id": tid, "status": "valid", "disposition_code": "PENDING_" + up, "priority": "normal", "queue": intent_l + "_queue"}


def _calc_aht(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-aht-talk-hold-acw-audit"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    agent_id = _trimmed_text(fields["agent_id"])
    talk_s = _trimmed_text(fields["talk_secs"])
    hold_s = _trimmed_text(fields["hold_secs"])
    acw_s = _trimmed_text(fields["acw_secs"])
    threshold = _bounded_int(fields["outlier_threshold"], 0, 100000)
    if agent_id is None or talk_s is None or hold_s is None or acw_s is None or threshold is None:
        return _err(tid)
    talk = _pipe_ints(str(talk_s), 0, 100000, 1)
    hold = _pipe_ints(str(hold_s), 0, 100000, 1)
    acw = _pipe_ints(str(acw_s), 0, 100000, 1)
    if talk is None or hold is None or acw is None or not (len(talk) == len(hold) == len(acw)):
        return _err(tid)
    ahts = [talk[i] + hold[i] + acw[i] for i in range(len(talk))]
    ordered = sorted(ahts)
    n = len(ordered)

    def nr(pct: int) -> int:
        rank = (pct * n + 99) // 100
        if rank < 1:
            rank = 1
        if rank > n:
            rank = n
        return ordered[rank - 1]

    return {"task_id": tid, "status": "valid", "aht_p50": nr(50), "aht_p90": nr(90), "outlier_count": sum(1 for x in ahts if x > threshold), "total_calls": n}


def _calc_queue_diff(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-queue-arrival-forecast-diff"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    queue = _trimmed_text(fields["queue"])
    f_raw = _trimmed_text(fields["forecast"])
    a_raw = _trimmed_text(fields["actual"])
    if queue is None or f_raw is None or a_raw is None:
        return _err(tid)
    f = _pipe_ints(str(f_raw), 0, 1000000, 1)
    a = _pipe_ints(str(a_raw), 0, 1000000, 1)
    if f is None or a is None or len(f) != len(a):
        return _err(tid)
    total_a = sum(a)
    if total_a == 0:
        return _err(tid)
    total_f = sum(f)
    abs_err = 0
    for i in range(len(a)):
        diff = a[i] - f[i]
        abs_err += diff if diff >= 0 else -diff
    return {
        "task_id": tid,
        "status": "valid",
        "wape_ppm": _half_even_div(1000000 * abs_err, total_a),
        "bias_pct": _half_even_div(100 * (total_f - total_a), total_a),
        "total_forecast": total_f,
        "total_actual": total_a,
    }


def _calc_nps(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-nps-segment-weighted-calc"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    segment = _trimmed_text(fields["segment"])
    scores_raw = _trimmed_text(fields["scores"])
    arr_raw = _trimmed_text(fields["arr_k"])
    if segment is None or scores_raw is None or arr_raw is None:
        return _err(tid)
    scores = _pipe_ints(str(scores_raw), 0, 10, 1)
    arr = _pipe_ints(str(arr_raw), 0, 100000000, 1)
    if scores is None or arr is None or len(scores) != len(arr):
        return _err(tid)
    promoters = 0
    detractors = 0
    p_arr = 0
    d_arr = 0
    t_arr = 0
    for i in range(len(scores)):
        t_arr += arr[i]
        if scores[i] >= 9:
            promoters += 1
            p_arr += arr[i]
        elif scores[i] <= 6:
            detractors += 1
            d_arr += arr[i]
    if t_arr == 0:
        return _err(tid)
    return {
        "task_id": tid,
        "status": "valid",
        "logo_nps": _half_even_div(100 * (promoters - detractors), len(scores)),
        "arr_weighted_nps": _half_even_div(100 * (p_arr - d_arr), t_arr),
        "promoters": promoters,
        "detractors": detractors,
        "respondents": len(scores),
    }


def _calc_ces(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-ces-friction-point-rollup"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    touchpoint = _trimmed_text(fields["touchpoint"])
    scores_raw = _trimmed_text(fields["scores"])
    if touchpoint is None or scores_raw is None:
        return _err(tid)
    scores = _pipe_ints(str(scores_raw), 1, 7, 1)
    if scores is None:
        return _err(tid)
    n = len(scores)
    high = 0
    for s in scores:
        if s >= 5:
            high += 1
    pct = _half_even_div(100 * high, n)
    return {
        "task_id": tid,
        "status": "valid",
        "avg_ces_x100": _half_even_div(100 * sum(scores), n),
        "high_effort_count": high,
        "high_effort_pct": pct,
        "flag": "high_friction" if pct >= 30 else "ok",
    }


def _calc_qa_sample(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-qa-stratified-sample-pick"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    month = _trimmed_text(fields["month"])
    tickets_raw = _trimmed_text(fields["tickets"])
    sample_size = _bounded_int(fields["sample_size"], 1, 1000)
    seed = _bounded_int(fields["seed"], 0, 1000000)
    if month is None or tickets_raw is None or sample_size is None or seed is None:
        return _err(tid)
    parts = [p.strip() for p in str(tickets_raw).split("|") if p.strip()]
    if not parts:
        return _err(tid)
    parsed: list[tuple[str, str]] = []
    seen: set[str] = set()
    for p in parts:
        if ":" not in p:
            return _err(tid)
        t_id, tier = p.rsplit(":", 1)
        t_id = t_id.strip()
        tier = tier.strip()
        if not t_id or tier not in ("A", "B", "C") or t_id in seen:
            return _err(tid)
        ok = True
        for ch in t_id:
            if not (ch.isalnum() or ch in "-_"):
                ok = False
                break
        if not ok:
            return _err(tid)
        seen.add(t_id)
        parsed.append((t_id, tier))
    ordered = sorted(parsed, key=lambda x: (x[1], x[0]))
    n = len(ordered)
    take = sample_size if sample_size <= n else n
    picked: list[str] = []
    used: set[int] = set()
    i = 0
    guard = 0
    while len(picked) < take and guard < (n * n + n):
        idx = (seed + i * 7) % n
        if idx not in used:
            used.add(idx)
            picked.append(ordered[idx][0])
        i += 1
        guard += 1
    if len(picked) < take:
        for idx in range(n):
            if idx not in used:
                used.add(idx)
                picked.append(ordered[idx][0])
                if len(picked) >= take:
                    break
    tier_lookup = {t: g for t, g in ordered}
    covered = set()
    for t in picked:
        covered.add(tier_lookup[t])
    return {"task_id": tid, "status": "valid", "sample": "|".join(picked), "sample_count": len(picked), "tiers_covered": len(covered)}


def _calc_kappa(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-qa-rater-kappa-variance"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    ticket_ids = _trimmed_text(fields["ticket_ids"])
    ra_raw = _trimmed_text(fields["rater_a"])
    rb_raw = _trimmed_text(fields["rater_b"])
    scale_max = _bounded_int(fields["scale_max"], 1, 20)
    if ticket_ids is None or ra_raw is None or rb_raw is None or scale_max is None:
        return _err(tid)
    ids = [p.strip() for p in str(ticket_ids).split("|") if p.strip()]
    ra = _pipe_ints(str(ra_raw), 0, scale_max, 2)
    rb = _pipe_ints(str(rb_raw), 0, scale_max, 2)
    if ra is None or rb is None or len(ids) != len(ra) or len(ids) != len(rb) or len(ids) < 2:
        return _err(tid)
    if len(set(ids)) != len(ids):
        return _err(tid)
    n = len(ids)
    agree = 0
    for i in range(n):
        if ra[i] == rb[i]:
            agree += 1
    pe_num = 0
    for k in range(scale_max + 1):
        ca = 0
        cb = 0
        for v in ra:
            if v == k:
                ca += 1
        for v in rb:
            if v == k:
                cb += 1
        pe_num += ca * cb
    denom = n * n - pe_num
    numer = agree * n - pe_num
    if denom == 0:
        kappa_ppm = 1000000 if numer == 0 else 0
    else:
        kappa_ppm = _half_even_div(1000000 * numer, denom)
    return {"task_id": tid, "status": "valid", "kappa_ppm": kappa_ppm, "agreement_pct": _half_even_div(100 * agree, n), "drift_count": n - agree, "items": n}


def _calc_milestone(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-onboard-milestone-lag-qa"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    customer_id = _trimmed_text(fields["customer_id"])
    k_due = _bounded_int(fields["kickoff_due_day"], 0, 100000)
    k_act = _bounded_int(fields["kickoff_actual_day"], 0, 100000)
    g_due = _bounded_int(fields["golive_due_day"], 0, 100000)
    g_act = _bounded_int(fields["golive_actual_day"], 0, 100000)
    th = _bounded_int(fields["lag_threshold_days"], 0, 10000)
    if customer_id is None or k_due is None or k_act is None or g_due is None or g_act is None or th is None:
        return _err(tid)
    k_lag = k_act - k_due
    g_lag = g_act - g_due
    overdue = (k_lag > th) or (g_lag > th)
    return {"task_id": tid, "status": "valid", "kickoff_lag_days": k_lag, "golive_lag_days": g_lag, "overdue": overdue, "status_label": "overdue" if overdue else "on_track"}


def _calc_import_precheck(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-onboard-csv-import-precheck"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    file_name = _trimmed_text(fields["file_name"])
    row_count = _bounded_int(fields["row_count"], 0, 10000000)
    miss_req = _bounded_int(fields["missing_required"], 0, 10000000)
    bad_type = _bounded_int(fields["bad_type_count"], 0, 10000000)
    bad_fk = _bounded_int(fields["bad_fk_count"], 0, 10000000)
    encoding_ok = fields["encoding_ok"]
    if file_name is None or row_count is None or miss_req is None or bad_type is None or bad_fk is None or not _is_flag(encoding_ok):
        return _err(tid)
    err_count = miss_req + bad_type + bad_fk + (0 if encoding_ok else 1)
    ready = (err_count == 0 and row_count > 0)
    return {"task_id": tid, "status": "valid", "ready": ready, "error_count": err_count, "action": "import" if ready else "fix_errors"}


def _calc_qbr(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-qbr-adoption-deck-json"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    account_id = _trimmed_text(fields["account_id"])
    quarter = _trimmed_text(fields["quarter"])
    seats_licensed = _bounded_int(fields["seats_licensed"], 0, 10000000)
    seats_active = _bounded_int(fields["seats_active"], 0, 10000000)
    tickets_opened = _bounded_int(fields["tickets_opened"], 0, 10000000)
    tickets_resolved = _bounded_int(fields["tickets_resolved"], 0, 10000000)
    feature_events = _bounded_int(fields["feature_events"], 0, 100000000)
    if account_id is None or quarter is None or seats_licensed is None or seats_active is None or tickets_opened is None or tickets_resolved is None or feature_events is None:
        return _err(tid)
    if seats_licensed == 0 or seats_active > seats_licensed or tickets_resolved > tickets_opened:
        return _err(tid)
    seat_util = _half_even_div(100 * seats_active, seats_licensed)
    resolution = 100 if tickets_opened == 0 else _half_even_div(100 * tickets_resolved, tickets_opened)
    health = _half_even_div(seat_util + resolution, 2)
    if health < 0:
        health = 0
    if health > 100:
        health = 100
    if health >= 80:
        tier = "green"
    elif health >= 50:
        tier = "yellow"
    else:
        tier = "red"
    return {"task_id": tid, "status": "valid", "seat_util_pct": seat_util, "resolution_pct": resolution, "health_score": health, "tier": tier}


def _calc_usage_drop(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-usage-drop-40pct-csm-flag"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    account_id = _trimmed_text(fields["account_id"])
    wau_prev = _bounded_int(fields["wau_prev"], 0, 100000000)
    wau_curr = _bounded_int(fields["wau_curr"], 0, 100000000)
    api_prev = _bounded_int(fields["api_prev"], 0, 1000000000)
    api_curr = _bounded_int(fields["api_curr"], 0, 1000000000)
    threshold = _bounded_int(fields["drop_threshold_pct"], 0, 100)
    if account_id is None or wau_prev is None or wau_curr is None or api_prev is None or api_curr is None or threshold is None:
        return _err(tid)
    wau_drop = 0 if wau_prev == 0 else _half_even_div(100 * (wau_prev - wau_curr), wau_prev)
    api_drop = 0 if api_prev == 0 else _half_even_div(100 * (api_prev - api_curr), api_prev)
    flagged = (wau_drop >= threshold) or (api_drop >= threshold)
    if flagged and (wau_drop >= 70 or api_drop >= 70):
        priority = "p1"
    elif flagged:
        priority = "p2"
    else:
        priority = "none"
    return {"task_id": tid, "status": "valid", "wau_drop_pct": wau_drop, "api_drop_pct": api_drop, "flagged": flagged, "priority": priority}


def _calc_incident_credit(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-incident-credit-batch-tie"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    incident_id = _trimmed_text(fields["incident_id"])
    tenants_raw = _trimmed_text(fields["tenants"])
    sla_uptime_pct = _bounded_int(fields["sla_uptime_pct"], 0, 100)
    period_minutes = _bounded_int(fields["period_minutes"], 1, 10000000)
    credit_rate_bps = _bounded_int(fields["credit_rate_bps"], 0, 1000000)
    if incident_id is None or tenants_raw is None or sla_uptime_pct is None or period_minutes is None or credit_rate_bps is None:
        return _err(tid)
    parts = [p.strip() for p in str(tenants_raw).split("|") if p.strip()]
    if not parts:
        return _err(tid)
    total = 0
    max_c = 0
    seen: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _err(tid)
        t_id = bits[0].strip()
        if not t_id or t_id in seen:
            return _err(tid)
        ok = True
        for ch in t_id:
            if not (ch.isalnum() or ch in "-_"):
                ok = False
                break
        if not ok:
            return _err(tid)
        seen.add(t_id)
        monthly = _pipe_ints(bits[1], 0, 1000000000, 1)
        downtime = _pipe_ints(bits[2], 0, 10000000, 1)
        if monthly is None or downtime is None or len(monthly) != 1 or len(downtime) != 1:
            return _err(tid)
        credit = _half_even_div(monthly[0] * downtime[0] * credit_rate_bps, period_minutes * 10000)
        if credit > monthly[0]:
            credit = monthly[0]
        if credit < 0:
            credit = 0
        total += credit
        if credit > max_c:
            max_c = credit
    return {"task_id": tid, "status": "valid", "total_credit_cents": total, "tenant_count": len(parts), "max_credit_cents": max_c}


def _calc_company_canon(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-crm-company-root-canon"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    raw_name = _trimmed_text(fields["raw_name"])
    raw_url = _trimmed_text(fields["raw_url"])
    suffixes_raw = fields["legal_suffixes"]
    if raw_name is None or raw_url is None or not _is_txt(suffixes_raw):
        return _err(tid)
    suffixes = set()
    for p in suffixes_raw.split("|"):
        t = p.strip().lower()
        if t:
            suffixes.add(t)
    lowered = raw_name.lower()
    cleaned: list[str] = []
    for ch in lowered:
        if ch in ",.":
            cleaned.append(" ")
        elif ch.isalnum() or ch.isspace() or ch in "-_&":
            cleaned.append(ch)
        else:
            cleaned.append(" ")
    tokens = "".join(cleaned).split()
    kept = [t for t in tokens if t not in suffixes]
    root = " ".join(kept).strip()
    if not root:
        root = " ".join(tokens).strip()
    if not root:
        return _err(tid)
    url = raw_url.strip().lower()
    if "://" in url:
        url = url.split("://", 1)[1]
    for sep in ["/", "?", "#"]:
        if sep in url:
            url = url.split(sep, 1)[0]
    if url.startswith("www."):
        url = url[4:]
    url = url.strip(".")
    if not url or " " in url:
        return _err(tid)
    canon = root.replace(" ", "-")
    canon_chars = []
    for ch in canon:
        if ch.isalnum() or ch in "-_":
            canon_chars.append(ch)
    canon = "".join(canon_chars).strip("-")
    if not canon:
        return _err(tid)
    return {"task_id": tid, "status": "valid", "root_name": root, "domain": url, "canonical_key": canon}


def _calc_phone(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-phone-e164-tz-dnc-check"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    country_code = _trimmed_text(fields["country_code"])
    raw_phone = _trimmed_text(fields["raw_phone"])
    dnc_raw = fields["dnc_digits"]
    tz_raw = fields["tz_map"]
    if country_code is None or raw_phone is None or not _is_txt(dnc_raw) or not _is_txt(tz_raw):
        return _err(tid)
    cc = "".join(ch for ch in country_code if "0" <= ch <= "9")
    if not cc or len(cc) > 4:
        return _err(tid)
    digits = "".join(ch for ch in raw_phone if "0" <= ch <= "9")
    if not digits:
        return _err(tid)
    national = digits[len(cc):] if digits.startswith(cc) else digits
    if len(national) < 7 or len(national) > 15:
        return _err(tid)
    e164 = "+" + cc + national
    area = national[:3] if len(national) >= 3 else national
    dnc_set = set()
    for p in dnc_raw.split("|"):
        t = p.strip()
        if t:
            dn = "".join(ch for ch in t if "0" <= ch <= "9")
            if dn:
                dnc_set.add(dn)
    on_dnc = (national in dnc_set) or ((cc + national) in dnc_set)
    tz = "unknown"
    for p in tz_raw.split("|"):
        t = p.strip()
        if not t:
            continue
        if ":" not in t:
            return _err(tid)
        prefix, zone = t.split(":", 1)
        prefix = prefix.strip()
        zone = zone.strip()
        if not prefix or not zone:
            return _err(tid)
        ok = True
        for ch in prefix:
            if ch < "0" or ch > "9":
                ok = False
                break
        if not ok:
            return _err(tid)
        if national.startswith(prefix):
            tz = zone
            break
    return {"task_id": tid, "status": "valid", "e164": e164, "area_code": area, "timezone": tz, "on_dnc": on_dnc}


def _calc_split_comm(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-split-comm-sum-100-check"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    opp_id = _trimmed_text(fields["opp_id"])
    splits_raw = _trimmed_text(fields["splits"])
    if opp_id is None or splits_raw is None:
        return _err(tid)
    parts = [p.strip() for p in str(splits_raw).split("|") if p.strip()]
    if not parts:
        return _err(tid)
    total = 0
    seen: set[str] = set()
    for p in parts:
        if ":" not in p:
            return _err(tid)
        rep, pct_s = p.rsplit(":", 1)
        rep = rep.strip()
        pct_s = pct_s.strip()
        if not rep or rep in seen:
            return _err(tid)
        seen.add(rep)
        vals = _pipe_ints(pct_s, 0, 10000, 1)
        if vals is None or len(vals) != 1:
            return _err(tid)
        total += vals[0]
    return {"task_id": tid, "status": "valid", "total_pct_x100": total, "balanced": total == 10000, "rep_count": len(parts)}


def _calc_quote_expiry(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-quote-expiry-close-audit"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    quote_id = _trimmed_text(fields["quote_id"])
    expiry_day = _bounded_int(fields["expiry_day"], 0, 1000000)
    close_day = _bounded_int(fields["close_day"], 0, 1000000)
    quarter_end_day = _bounded_int(fields["quarter_end_day"], 0, 1000000)
    approved = fields["approved"]
    if quote_id is None or expiry_day is None or close_day is None or quarter_end_day is None or not _is_flag(approved):
        return _err(tid)
    expired = close_day > expiry_day
    past_q = close_day > quarter_end_day
    unapproved = not approved
    status = "block" if (expired or past_q or unapproved) else "clear"
    return {"task_id": tid, "status": "valid", "expired": expired, "past_quarter_cutoff": past_q, "unapproved_draft": unapproved, "audit_status": status}


def _calc_forecast_rollup(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-forecast-category-rollup"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    quarter = _trimmed_text(fields["quarter"])
    deals_raw = _trimmed_text(fields["deals"])
    if quarter is None or deals_raw is None:
        return _err(tid)
    parts = [p.strip() for p in str(deals_raw).split("|") if p.strip()]
    if not parts:
        return _err(tid)
    closed = 0
    commit = 0
    best = 0
    pipe = 0
    seen: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _err(tid)
        did = bits[0].strip()
        cat = bits[1].strip()
        amt_s = bits[2].strip()
        if not did or did in seen or cat not in ("Closed", "Commit", "BestCase", "Pipeline"):
            return _err(tid)
        seen.add(did)
        vals = _pipe_ints(amt_s, 0, 100000000000, 1)
        if vals is None or len(vals) != 1:
            return _err(tid)
        amt = vals[0]
        if cat == "Closed":
            closed += amt
        elif cat == "Commit":
            commit += amt
        elif cat == "BestCase":
            best += amt
        else:
            pipe += amt
    return {"task_id": tid, "status": "valid", "closed_cents": closed, "commit_cents": commit, "best_case_cents": best, "pipeline_cents": pipe, "total_cents": closed + commit + best + pipe}


def _calc_stage_conversion(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-stage-conversion-days-calc"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    opp_id = _trimmed_text(fields["opp_id"])
    stage_days_raw = _trimmed_text(fields["stage_days"])
    won = fields["won"]
    if opp_id is None or stage_days_raw is None or not _is_flag(won):
        return _err(tid)
    parts = [p.strip() for p in str(stage_days_raw).split("|") if p.strip()]
    if not parts:
        return _err(tid)
    days: list[int] = []
    seen: set[str] = set()
    for p in parts:
        if ":" not in p:
            return _err(tid)
        stage, d_s = p.rsplit(":", 1)
        stage = stage.strip()
        d_s = d_s.strip()
        if not stage or stage in seen:
            return _err(tid)
        seen.add(stage)
        vals = _pipe_ints(d_s, 0, 100000, 1)
        if vals is None or len(vals) != 1:
            return _err(tid)
        days.append(vals[0])
    return {"task_id": tid, "status": "valid", "total_days": sum(days), "median_days": _median_val(days), "stage_count": len(days), "conversion_pct": 100 if won else 0}


def _calc_quarter_skew(fields: dict[str, Any]) -> dict[str, Any]:
    tid = "cx-quarter-end-skew-audit"
    req = MANDATORY[tid]
    if not _no_extra(fields, req):
        return _err(tid, "bad_shape")
    miss = _missing(fields, req)
    if miss:
        return _need(tid, miss)
    quarter = _trimmed_text(fields["quarter"])
    daily_raw = _trimmed_text(fields["daily_bookings"])
    final_week_days = _bounded_int(fields["final_week_days"], 1, 31)
    if quarter is None or daily_raw is None or final_week_days is None:
        return _err(tid)
    vals = _pipe_ints(str(daily_raw), 0, 1000000000, 1)
    if vals is None or final_week_days > len(vals):
        return _err(tid)
    total = sum(vals)
    final_week = sum(vals[-final_week_days:])
    pct = 0 if total == 0 else _half_even_div(100 * final_week, total)
    return {"task_id": tid, "status": "valid", "total_bookings": total, "final_week_bookings": final_week, "final_week_pct": pct, "skew_flag": "hockey_stick" if pct >= 40 else "normal"}


CALC = {
    "cx-verified-buyer-review-match": _calc_verified_buyer,
    "cx-voice-ivr-wrapup-code": _calc_voice_ivr,
    "cx-aht-talk-hold-acw-audit": _calc_aht,
    "cx-queue-arrival-forecast-diff": _calc_queue_diff,
    "cx-nps-segment-weighted-calc": _calc_nps,
    "cx-ces-friction-point-rollup": _calc_ces,
    "cx-qa-stratified-sample-pick": _calc_qa_sample,
    "cx-qa-rater-kappa-variance": _calc_kappa,
    "cx-onboard-milestone-lag-qa": _calc_milestone,
    "cx-onboard-csv-import-precheck": _calc_import_precheck,
    "cx-qbr-adoption-deck-json": _calc_qbr,
    "cx-usage-drop-40pct-csm-flag": _calc_usage_drop,
    "cx-incident-credit-batch-tie": _calc_incident_credit,
    "cx-crm-company-root-canon": _calc_company_canon,
    "cx-phone-e164-tz-dnc-check": _calc_phone,
    "cx-split-comm-sum-100-check": _calc_split_comm,
    "cx-quote-expiry-close-audit": _calc_quote_expiry,
    "cx-forecast-category-rollup": _calc_forecast_rollup,
    "cx-stage-conversion-days-calc": _calc_stage_conversion,
    "cx-quarter-end-skew-audit": _calc_quarter_skew,
}


def _parse_case_input(case_input: str) -> tuple[str | None, dict[str, Any] | None, list[str]]:
    # extract title and bullets
    title = None
    for line in case_input.splitlines():
        line = line.strip()
        for prefix in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
            if line.startswith(prefix):
                cand = line[len(prefix):].strip()
                if cand:
                    title = cand
                break
        if title:
            break
    if title is None or title not in TITLE_TO_WF:
        return None, None, ["FIX: could not match the request title to a supported workflow. Check the title row in SKILL.md."]
    wf = TITLE_TO_WF[title]

    if "(no details provided)" in case_input:
        return wf, None, []

    # parse bullets
    fields: dict[str, Any] = {}
    for raw_line in case_input.splitlines():
        line = raw_line.rstrip("\n")
        if not line.startswith("- "):
            continue
        body = line[2:]
        if ":" not in body:
            return wf, None, ["FIX: each input bullet must be '- key: value'."]
        key, val = body.split(":", 1)
        key = key.strip()
        val = val.strip()
        if key == "":
            return wf, None, ["FIX: an input bullet is missing a key name."]
        if key in fields:
            return wf, None, ["FIX: duplicate input bullet found."]
        # parse value
        if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
            # JSON string
            try:
                parsed = _strict_json_loads(val)
            except Exception:
                return wf, None, ["FIX: a quoted value is not valid JSON text."]
            if not isinstance(parsed, str):
                return wf, None, ["FIX: a quoted value must remain a JSON string."]
            fields[key] = parsed
        elif val == "true":
            fields[key] = True
        elif val == "false":
            fields[key] = False
        elif val == "null":
            fields[key] = None
        else:
            # integer or raw string number-like? only ints allowed unquoted
            if val == "":
                return wf, None, ["FIX: an input bullet is missing a value."]
            # integer check
            if val[0] == "-":
                digits = val[1:]
                sign = -1
            else:
                digits = val
                sign = 1
            is_int = digits != "" and all("0" <= c <= "9" for c in digits)
            if is_int:
                fields[key] = sign * int(digits)
            else:
                # try JSON literal (array/object/number) - but spec says ints/bools/null/strings/arrays/objects possible
                # arrays/objects would start with [ or { and be valid JSON
                if val[0] in "[{":
                    try:
                        parsed = _strict_json_loads(val)
                    except Exception:
                        return wf, None, ["FIX: a structured value is not valid JSON."]
                    fields[key] = parsed
                else:
                    # bare string token not allowed (should be quoted)
                    return wf, None, ["FIX: non-integer text values must be quoted JSON strings."]
    # empty submission marker
    if "(empty submission)" in case_input and not fields:
        return wf, {}, []
    return wf, fields, []


def check_runtime(case_input: str, output_text: str) -> list[str]:
    out_strip = output_text.strip()
    if not out_strip:
        return ["FIX: output is empty. Return one compact JSON object."]
    try:
        out_obj = _strict_json_loads(out_strip)
    except Exception:
        return ["FIX: output is not valid strict JSON. Return one compact JSON object."]
    if type(out_obj) is not dict:
        return ["FIX: output must be a JSON object."]

    wf, fields, parse_errs = _parse_case_input(case_input)
    if parse_errs:
        return parse_errs
    assert wf is not None

    # Accept rendered result object (positive reference) in runtime mode.
    if "task_id" in out_obj and "status" in out_obj and "workflow" not in out_obj:
        computed = _compute_expected({"input": case_input})
        if computed is None:
            return ["FIX: could not verify output against the request."]
        if _deep_equal(out_obj, computed):
            return []
        return ["FIX: workflow slug does not match the title row in SKILL.md (or a bullet value/type was altered). Do not repeat the previous slug; re-read the exact table row matching the full input title and copy every bullet verbatim."]

    if "workflow" not in out_obj or "fields" not in out_obj:
        return ["FIX: output must have exactly keys 'workflow' and 'fields' as the extraction object."]

    if set(out_obj.keys()) != {"workflow", "fields"}:
        return ["FIX: output must have exactly keys 'workflow' and 'fields'."]

    out_wf = out_obj.get("workflow")
    if not isinstance(out_wf, str):
        return ["FIX: 'workflow' must be a string matching the request title row in SKILL.md."]
    if out_wf != wf:
        return ["FIX: 'workflow' does not match the request title row in SKILL.md."]
    if out_wf not in WF_LIST:
        return ["FIX: 'workflow' is not a supported workflow slug."]

    out_fields = out_obj.get("fields")
    # fields can be null or dict
    if fields is None:
        if out_fields is not None:
            return ["FIX: when no details are provided, 'fields' must be null."]
        return []
    if isinstance(fields, dict) and len(fields) == 0 and "(empty submission)" in case_input:
        if type(out_fields) is not dict or len(out_fields) != 0:
            return ["FIX: for an empty submission, 'fields' must be an empty object."]
        return []

    if type(out_fields) is not dict:
        return ["FIX: 'fields' must be a JSON object containing the extracted input bullets."]

    expected_keys = list(fields.keys())
    out_keys = list(out_fields.keys())
    if set(out_keys) != set(expected_keys):
        return ["FIX: extracted fields do not match the input bullets. Copy every bullet key/value exactly."]
    if out_keys != expected_keys:
        return ["FIX: keep input bullet keys in the same order as the request."]
    for k in expected_keys:
        if not _deep_equal(out_fields[k], fields[k]):
            return ["FIX: a field value does not match the source bullet. Copy every quoted bullet value character-for-character as ONE single JSON string (do NOT split on '|', ':', or ',' or drop/swap any digit or character); keep unquoted integers as JSON numbers and ALREADY-QUOTED numeric strings as strings. Compact single-line JSON only."]
    allowed = MANDATORY[wf]
    for k in out_fields.keys():
        if k not in allowed:
            return ["FIX: an extracted field is not in the allowed schema for this workflow."]
    return []


def _compute_expected(case_obj: dict[str, Any]) -> dict[str, Any] | None:
    # derive from case input by parsing and running calc
    wf_name, flds, errs = _parse_case_input(case_obj.get("input",""))
    if errs or wf_name is None:
        return None
    if flds is None:
        return {"task_id": wf_name, "status": "needs_more_data", "missing": sorted(MANDATORY[wf_name])}
    return CALC[wf_name](flds)


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    out_strip = output_text.strip()
    if not out_strip:
        return ["FIX: output is empty."]
    try:
        out_obj = _strict_json_loads(out_strip)
    except Exception:
        return ["FIX: output is not valid strict JSON."]

    # support both raw extraction object and already-rendered result object
    if isinstance(out_obj, dict) and "workflow" in out_obj and "fields" in out_obj:
        # extraction mode: validate extraction then compute
        rt_errs = check_runtime(case_obj["input"], output_text)
        if rt_errs:
            return rt_errs
        wf = out_obj["workflow"]
        fields = out_obj["fields"]
        if fields is None:
            computed = {"task_id": wf, "status": "needs_more_data", "missing": sorted(MANDATORY[wf])}
        else:
            computed = CALC[wf](fields)
        expected = case_obj.get("expected")
        if not isinstance(expected, dict) or not _deep_equal(computed, expected):
            return [f"FAIL: computed result does not match expected for {case_obj.get('id')}"]
        # also accept if output was already the rendered result? no, this branch is extraction
        return []

    # rendered result mode
    if not isinstance(out_obj, dict):
        return ["FIX: output must be a JSON object."]
    expected = case_obj.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: test case missing expected object."]
    if not _deep_equal(out_obj, expected):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    # also verify via independent calc
    computed = _compute_expected(case_obj)
    if computed is None:
        return ["FIX: could not compute expected from case input."]
    if not _deep_equal(out_obj, computed):
        return [f"FAIL: output does not match independent recomputation for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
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
