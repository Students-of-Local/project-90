#!/usr/bin/env python3
"""Deterministic renderer for ops-office-comms-ext-c."""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

WF = {
    "ops-web-osv-cve-package-match",
    "ops-web-federal-register-docket",
    "ops-web-uspto-trademark-status",
    "ops-web-sec-form4-insider-csv",
    "ops-web-fec-campaign-filing-sum",
    "ops-web-public-bid-rfp-matrix",
    "ops-web-job-posting-salary-norm",
    "ops-web-real-estate-comp-table",
    "ops-web-flight-fare-calendar-csv",
    "ops-web-changelog-vendor-diff",
    "ops-web-wikidata-sparql-csv-qa",
    "ops-web-html-table-rowspan-norm",
    "ops-web-benchmark-leaderboard",
    "ops-web-hardware-spec-sheet-csv",
    "ops-web-llm-api-pricing-matrix",
    "ops-web-lighthouse-cwv-budget",
    "ops-web-robots-crawl-budget-map",
    "ops-web-feed-podcast-chart-diff",
    "ops-web-grant-database-eligibility",
    "ops-web-weather-climate-normals",
}


def _jload(text: str) -> Any:
    def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("dup:" + k)
            out[k] = v
        return out
    def _no_const(tok: str) -> Any:
        raise ValueError("const:" + tok)
    return json.loads(text, object_pairs_hook=_no_dup, parse_constant=_no_const)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_num_str(s: str) -> bool:
    if type(s) is not str or s == "":
        return False
    if s[0] == "-":
        s = s[1:]
    if s == "" or "." in s and s.count(".") != 1:
        # allow single dot
        pass
    if s.count(".") > 1:
        return False
    parts = s.split(".")
    for p in parts:
        if p == "" or not all("0" <= c <= "9" for c in p):
            return False
    return True


def _dec(s: Any) -> Decimal | None:
    if type(s) is not str or not _is_num_str(s):
        return None
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def _dec_str(d: Decimal) -> str:
    # normalize without exponent in simple cases
    q = d.normalize()
    # avoid scientific notation
    s = format(q, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s == "-0":
        s = "0"
    return s


def _str(v: Any) -> str | None:
    return v if type(v) is str else None


def _bool(v: Any) -> bool | None:
    return v if type(v) is bool else None


def _pos_int(v: Any) -> int | None:
    return v if _is_int(v) and v >= 0 else None


def _split_rows(s: str, row_sep: str = "|") -> list[str]:
    if s == "":
        return []
    return s.split(row_sep)


def _ver_tuple(v: str) -> tuple[int, ...] | None:
    if type(v) is not str or v == "":
        return None
    parts = v.split(".")
    out: list[int] = []
    for p in parts:
        if p == "" or not all("0" <= c <= "9" for c in p):
            return None
        out.append(int(p))
    return tuple(out)


def _ver_lt(a: tuple[int, ...], b: tuple[int, ...]) -> bool:
    n = max(len(a), len(b))
    aa = a + (0,) * (n - len(a))
    bb = b + (0,) * (n - len(b))
    return aa < bb


def _ver_ge(a: tuple[int, ...], b: tuple[int, ...]) -> bool:
    n = max(len(a), len(b))
    aa = a + (0,) * (n - len(a))
    bb = b + (0,) * (n - len(b))
    return aa >= bb


def _err(wf: str, code: str) -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}


def _check_common(wf: str, fields: Any, required: list[str]) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    if type(fields) is not dict:
        return _err(wf, "bad_shape"), {}
    for k in fields.keys():
        if type(k) is not str:
            return _err(wf, "bad_shape"), {}
    missing = [k for k in required if k not in fields]
    if missing:
        return _need(wf, missing), {}
    return None, fields


# 1
def _r_osv(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["ecosystem", "packages", "advisories"])
    if pre:
        return pre
    ecosystem = _str(f.get("ecosystem"))
    packages_s = _str(f.get("packages"))
    advisories_s = _str(f.get("advisories"))
    if ecosystem is None or packages_s is None or advisories_s is None:
        return _err(wf, "bad_input")
    if ecosystem.strip() == "":
        return _err(wf, "bad_input")
    pkg_map: dict[str, tuple[int, ...]] = {}
    for row in _split_rows(packages_s, "|"):
        if "=" not in row:
            return _err(wf, "bad_input")
        name, ver = row.split("=", 1)
        if name == "" or _ver_tuple(ver) is None:
            return _err(wf, "bad_input")
        if name in pkg_map:
            return _err(wf, "bad_input")
        pkg_map[name] = _ver_tuple(ver)  # type: ignore[assignment]
    hits: list[str] = []
    high_count = 0
    for row in _split_rows(advisories_s, "|"):
        parts = row.split(",")
        if len(parts) != 5:
            return _err(wf, "bad_input")
        cve, pkg, intro, fixed, sev = parts
        if cve == "" or pkg == "" or sev == "":
            return _err(wf, "bad_input")
        intro_t = _ver_tuple(intro)
        fixed_t = _ver_tuple(fixed) if fixed != "" else None
        if intro_t is None:
            return _err(wf, "bad_input")
        if fixed != "" and fixed_t is None:
            return _err(wf, "bad_input")
        if pkg in pkg_map:
            inst = pkg_map[pkg]
            if _ver_ge(inst, intro_t) and (fixed_t is None or _ver_lt(inst, fixed_t)):
                hits.append(cve + ":" + pkg + ":" + ".".join(str(x) for x in inst) + ":" + sev)
                if sev.upper() == "HIGH" or sev.upper() == "CRITICAL":
                    high_count += 1
    hits = sorted(hits)
    return {"task_id": wf, "status": "valid", "affected": "|".join(hits), "affected_count": len(hits), "high_or_critical_count": high_count}

# 2
def _r_fr(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["agency", "rules"])
    if pre:
        return pre
    agency = _str(f.get("agency"))
    rules_s = _str(f.get("rules"))
    if agency is None or rules_s is None or agency.strip() == "":
        return _err(wf, "bad_input")
    rows: list[tuple[str, str, str, str]] = []
    seen: set[str] = set()
    for row in _split_rows(rules_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        doc, fr_cite, due, rule_type = parts
        if doc == "" or fr_cite == "" or due == "" or rule_type == "":
            return _err(wf, "bad_input")
        # basic date check YYYY-MM-DD
        if _parse_ymd(due) is None:
            return _err(wf, "bad_input")
        if doc in seen:
            return _err(wf, "bad_input")
        seen.add(doc)
        rows.append((due, doc, fr_cite, rule_type))
    rows.sort(key=lambda x: (x[0], x[1]))
    out = "|".join([f"{d}:{doc}:{fr}:{rt}" for d, doc, fr, rt in rows])
    return {"task_id": wf, "status": "valid", "agency": agency, "docket_count": len(rows), "dockets": out}


# 3
def _r_uspto(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["owner", "records"])
    if pre:
        return pre
    owner = _str(f.get("owner"))
    records_s = _str(f.get("records"))
    if owner is None or records_s is None or owner.strip() == "":
        return _err(wf, "bad_input")
    rows: list[tuple[str, str, str, str]] = []
    seen: set[str] = set()
    for row in _split_rows(records_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        serial, mark, classes_s, renewal = parts
        if serial == "" or mark == "" or classes_s == "" or renewal == "":
            return _err(wf, "bad_input")
        if serial in seen:
            return _err(wf, "bad_input")
        seen.add(serial)
        # validate classes
        cls = classes_s.split(";")
        nums: list[int] = []
        for c in cls:
            if c == "" or not all("0" <= ch <= "9" for ch in c):
                return _err(wf, "bad_input")
            nums.append(int(c))
        nums = sorted(set(nums))
        # renewal date
        if _parse_ymd(renewal) is None:
            return _err(wf, "bad_input")
        rows.append((renewal, serial, mark, ";".join(str(n) for n in nums)))
    rows.sort(key=lambda x: (x[0], x[1]))
    out = "|".join([f"{serial}:{mark}:{cls}:{renewal}" for renewal, serial, mark, cls in rows])
    return {"task_id": wf, "status": "valid", "owner": owner, "record_count": len(rows), "records": out}


# 4
def _r_form4(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["issuer", "filings"])
    if pre:
        return pre
    issuer = _str(f.get("issuer"))
    filings_s = _str(f.get("filings"))
    if issuer is None or filings_s is None or issuer.strip() == "":
        return _err(wf, "bad_input")
    rows: list[tuple[str, str, str, str, str, str]] = []
    for row in _split_rows(filings_s, "|"):
        parts = row.split(",")
        if len(parts) != 6:
            return _err(wf, "bad_input")
        insider, tx_date, code, shares_s, price_s, post_s = parts
        if insider == "" or tx_date == "" or code == "":
            return _err(wf, "bad_input")
        if code not in ("P", "S", "A"):
            return _err(wf, "bad_input")
        shares = _dec(shares_s)
        price = _dec(price_s)
        post = _dec(post_s)
        if shares is None or price is None or post is None:
            return _err(wf, "bad_input")
        if shares < 0 or price < 0 or post < 0:
            return _err(wf, "bad_input")
        if _parse_ymd(tx_date) is None:
            return _err(wf, "bad_input")
        rows.append((tx_date, insider, code, _dec_str(shares), _dec_str(price), _dec_str(post)))
    rows.sort(key=lambda x: (x[0], x[1], x[2]))
    out = "|".join([f"{d}:{ins}:{code}:{sh}:{pr}:{po}" for d, ins, code, sh, pr, po in rows])
    buy_count = sum(1 for r in rows if r[2] == "P")
    sell_count = sum(1 for r in rows if r[2] == "S")
    return {"task_id": wf, "status": "valid", "issuer": issuer, "trade_count": len(rows), "buy_count": buy_count, "sell_count": sell_count, "trades": out}

# 5
def _r_fec(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["committee", "cap", "contributions"])
    if pre:
        return pre
    committee = _str(f.get("committee"))
    cap = _dec(_str(f.get("cap")) if type(f.get("cap")) is str else None)
    if cap is None and _is_int(f.get("cap")):
        cap = Decimal(f.get("cap"))
    contrib_s = _str(f.get("contributions"))
    if committee is None or contrib_s is None or committee.strip() == "":
        return _err(wf, "bad_input")
    if cap is None or cap <= 0:
        return _err(wf, "bad_input")
    totals: dict[str, Decimal] = {}
    for row in _split_rows(contrib_s, "|"):
        parts = row.split(",")
        if len(parts) != 2:
            return _err(wf, "bad_input")
        donor, amt_s = parts
        if donor == "":
            return _err(wf, "bad_input")
        amt = _dec(amt_s)
        if amt is None or amt < 0:
            return _err(wf, "bad_input")
        totals[donor] = totals.get(donor, Decimal(0)) + amt
    items = sorted(totals.items(), key=lambda x: x[0])
    over: list[str] = []
    total = Decimal(0)
    for donor, amt in items:
        total += amt
        if amt > cap:
            over.append(donor + ":" + _dec_str(amt - cap))
    out = "|".join([f"{d}:{_dec_str(a)}" for d, a in items])
    return {"task_id": wf, "status": "valid", "committee": committee, "donor_count": len(items), "total": _dec_str(total), "over_cap": "|".join(over), "over_cap_count": len(over), "subtotals": out}


# 6
def _r_rfp(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["agency", "notices"])
    if pre:
        return pre
    agency = _str(f.get("agency"))
    notices_s = _str(f.get("notices"))
    if agency is None or notices_s is None or agency.strip() == "":
        return _err(wf, "bad_input")
    rows: list[tuple[str, str, str, str]] = []
    seen: set[str] = set()
    for row in _split_rows(notices_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        sol, naics, deadline, set_aside = parts
        if sol == "" or naics == "" or deadline == "" or set_aside == "":
            return _err(wf, "bad_input")
        if sol in seen:
            return _err(wf, "bad_input")
        seen.add(sol)
        if not all("0" <= c <= "9" for c in naics):
            return _err(wf, "bad_input")
        if _parse_ymd(deadline) is None:
            return _err(wf, "bad_input")
        rows.append((deadline, sol, naics, set_aside))
    rows.sort(key=lambda x: (x[0], x[1]))
    out = "|".join([f"{sol}:{naics}:{dl}:{sa}" for dl, sol, naics, sa in rows])
    return {"task_id": wf, "status": "valid", "agency": agency, "notice_count": len(rows), "notices": out}


# 7
def _r_job(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["currency", "listings"])
    if pre:
        return pre
    currency = _str(f.get("currency"))
    listings_s = _str(f.get("listings"))
    if currency is None or listings_s is None or currency.strip() == "":
        return _err(wf, "bad_input")
    rows: list[tuple[str, str, str, str]] = []
    for row in _split_rows(listings_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        job_id, amount_s, period, hours_s = parts
        if job_id == "" or period == "":
            return _err(wf, "bad_input")
        amount = _dec(amount_s)
        hours = _dec(hours_s)
        if amount is None or hours is None or amount < 0 or hours <= 0:
            return _err(wf, "bad_input")
        if period == "hourly":
            annual = amount * hours * Decimal(52)
        elif period == "monthly":
            annual = amount * Decimal(12)
        elif period == "annual":
            annual = amount
        else:
            return _err(wf, "bad_input")
        rows.append((job_id, _dec_str(annual), period, _dec_str(hours)))
    rows.sort(key=lambda x: (Decimal(x[1]), x[0]), reverse=False)
    # sort by annual desc then id
    rows_sorted = sorted(rows, key=lambda x: (-Decimal(x[1]), x[0]))
    out = "|".join([f"{jid}:{ann}:{per}" for jid, ann, per, _ in rows_sorted])
    return {"task_id": wf, "status": "valid", "currency": currency, "listing_count": len(rows_sorted), "annualized": out}


# 8
def _r_realestate(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["market", "subject_sqft", "comps"])
    if pre:
        return pre
    market = _str(f.get("market"))
    subject_sqft = _dec(_str(f.get("subject_sqft")) if type(f.get("subject_sqft")) is str else None)
    if subject_sqft is None and _is_int(f.get("subject_sqft")):
        subject_sqft = Decimal(f.get("subject_sqft"))
    comps_s = _str(f.get("comps"))
    if market is None or comps_s is None or market.strip() == "":
        return _err(wf, "bad_input")
    if subject_sqft is None or subject_sqft <= 0:
        return _err(wf, "bad_input")
    rows: list[tuple[str, Decimal, Decimal, Decimal]] = []
    for row in _split_rows(comps_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        comp_id, price_s, sqft_s, dist_s = parts
        if comp_id == "":
            return _err(wf, "bad_input")
        price = _dec(price_s)
        sqft = _dec(sqft_s)
        dist = _dec(dist_s)
        if price is None or sqft is None or dist is None or price < 0 or sqft <= 0 or dist < 0:
            return _err(wf, "bad_input")
        pps = price / sqft
        rows.append((comp_id, pps, dist, price))
    if not rows:
        return _err(wf, "bad_input")
    rows_sorted = sorted(rows, key=lambda x: (x[2], x[0]))
    pps_vals = sorted([r[1] for r in rows])
    n = len(pps_vals)
    mid = n // 2
    if n % 2 == 1:
        median = pps_vals[mid]
    else:
        median = (pps_vals[mid - 1] + pps_vals[mid]) / Decimal(2)
    # round median to 2 decimal places
    median_q = (median * Decimal(100)).to_integral_value()
    # proper rounding half up
    median_cents = (median * Decimal(100))
    # manual half-up
    import decimal as _decimal
    with _decimal.localcontext() as ctx:
        ctx.rounding = _decimal.ROUND_HALF_UP
        median_2 = (median).quantize(Decimal("0.01"))
    suggested = subject_sqft * median_2
    with _decimal.localcontext() as ctx:
        ctx.rounding = _decimal.ROUND_HALF_UP
        suggested_2 = suggested.quantize(Decimal("0.01"))
    out = "|".join([f"{cid}:{_dec_str(pps)}:{_dec_str(dist)}" for cid, pps, dist, _ in rows_sorted])
    return {"task_id": wf, "status": "valid", "market": market, "comp_count": len(rows_sorted), "median_price_per_sqft": _dec_str(median_2), "suggested_price": _dec_str(suggested_2), "comps": out}

# 9
def _r_flight(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["origin", "destination", "itineraries"])
    if pre:
        return pre
    origin = _str(f.get("origin"))
    destination = _str(f.get("destination"))
    itin_s = _str(f.get("itineraries"))
    if origin is None or destination is None or itin_s is None:
        return _err(wf, "bad_input")
    if origin.strip() == "" or destination.strip() == "":
        return _err(wf, "bad_input")
    rows: list[tuple[str, int, int, Decimal, Decimal]] = []
    for row in _split_rows(itin_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        itin_id, minutes_s, stops_s, price_s = parts
        if itin_id == "":
            return _err(wf, "bad_input")
        if not (minutes_s != "" and all("0" <= c <= "9" for c in minutes_s)):
            return _err(wf, "bad_input")
        if not (stops_s != "" and all("0" <= c <= "9" for c in stops_s)):
            return _err(wf, "bad_input")
        minutes = int(minutes_s)
        stops = int(stops_s)
        price = _dec(price_s)
        if minutes <= 0 or price is None or price < 0:
            return _err(wf, "bad_input")
        hours = Decimal(minutes) / Decimal(60)
        if hours == 0:
            return _err(wf, "bad_input")
        usd_per_hr = price / hours
        import decimal as _decimal
        with _decimal.localcontext() as ctx:
            ctx.rounding = _decimal.ROUND_HALF_UP
            usd_per_hr_2 = usd_per_hr.quantize(Decimal("0.01"))
        rows.append((itin_id, minutes, stops, price, usd_per_hr_2))
    rows_sorted = sorted(rows, key=lambda x: (x[4], x[1], x[0]))
    out = "|".join([f"{iid}:{mins}:{stops}:{_dec_str(price)}:{_dec_str(uphr)}" for iid, mins, stops, price, uphr in rows_sorted])
    best = rows_sorted[0][0] if rows_sorted else ""
    return {"task_id": wf, "status": "valid", "origin": origin, "destination": destination, "itinerary_count": len(rows_sorted), "best_itinerary": best, "ranked": out}


# 10
def _r_changelog(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["vendor", "as_of", "entries"])
    if pre:
        return pre
    vendor = _str(f.get("vendor"))
    as_of = _str(f.get("as_of"))
    entries_s = _str(f.get("entries"))
    if vendor is None or as_of is None or entries_s is None or vendor.strip() == "":
        return _err(wf, "bad_input")
    if len(as_of) != 10 or as_of[4] != "-" or as_of[7] != "-":
        return _err(wf, "bad_input")
    if not all("0" <= c <= "9" for c in as_of[0:4]+as_of[5:7]+as_of[8:10]):
        return _err(wf, "bad_input")
    as_of_d = _parse_ymd(as_of)
    if as_of_d is None:
        return _err(wf, "bad_input")
    rows: list[tuple[str, str, int, str]] = []
    for row in _split_rows(entries_s, "|"):
        parts = row.split(",")
        if len(parts) != 3:
            return _err(wf, "bad_input")
        api, deprecated_on, sunset_on = parts
        if api == "" or deprecated_on == "" or sunset_on == "":
            return _err(wf, "bad_input")
        dep_d = _parse_ymd(deprecated_on)
        sun_d = _parse_ymd(sunset_on)
        if dep_d is None or sun_d is None:
            return _err(wf, "bad_input")
        days = (sun_d - as_of_d).days
        rows.append((sunset_on, api, days, deprecated_on))
    rows.sort(key=lambda x: (x[0], x[1]))
    out = "|".join([f"{api}:{dep}:{sun}:{days}" for sun, api, days, dep in rows])
    overdue = sum(1 for r in rows if r[2] < 0)
    return {"task_id": wf, "status": "valid", "vendor": vendor, "entry_count": len(rows), "overdue_count": overdue, "entries": out}


def _parse_ymd(s: str) -> Any:
    # returns (y,m,d) tuple as comparable; we compute days manually to avoid datetime
    if type(s) is not str or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return None
    y_s, m_s, d_s = s[0:4], s[5:7], s[8:10]
    if not (all("0" <= c <= "9" for c in y_s) and all("0" <= c <= "9" for c in m_s) and all("0" <= c <= "9" for c in d_s)):
        return None
    y, m, d = int(y_s), int(m_s), int(d_s)
    if m < 1 or m > 12 or d < 1 or d > 31:
        return None
    # basic month day validation
    mdays = {1:31,2:29,3:31,4:30,5:31,6:30,7:31,8:31,9:30,10:31,11:30,12:31}
    if d > mdays[m]:
        return None
    if m == 2 and d == 29:
        if not (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)):
            return None
    return (y, m, d)


def _days_since_epoch(ymd: tuple[int, int, int]) -> int:
    # Rata Die algorithm (Gregorian)
    y, m, d = ymd
    if m < 3:
        y -= 1
        m += 12
    return 365 * y + y // 4 - y // 100 + y // 400 + (153 * (m - 3) + 2) // 5 + d - 719469


# patch _r_changelog to use numeric days
def _r_changelog(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["vendor", "as_of", "entries"])
    if pre:
        return pre
    vendor = _str(f.get("vendor"))
    as_of = _str(f.get("as_of"))
    entries_s = _str(f.get("entries"))
    if vendor is None or as_of is None or entries_s is None or vendor.strip() == "":
        return _err(wf, "bad_input")
    as_of_d = _parse_ymd(as_of)
    if as_of_d is None:
        return _err(wf, "bad_input")
    as_of_n = _days_since_epoch(as_of_d)
    rows: list[tuple[str, str, int, str]] = []
    for row in _split_rows(entries_s, "|"):
        parts = row.split(",")
        if len(parts) != 3:
            return _err(wf, "bad_input")
        api, deprecated_on, sunset_on = parts
        if api == "" or deprecated_on == "" or sunset_on == "":
            return _err(wf, "bad_input")
        dep_d = _parse_ymd(deprecated_on)
        sun_d = _parse_ymd(sunset_on)
        if dep_d is None or sun_d is None:
            return _err(wf, "bad_input")
        days = _days_since_epoch(sun_d) - as_of_n
        rows.append((sunset_on, api, days, deprecated_on))
    rows.sort(key=lambda x: (x[0], x[1]))
    out = "|".join([f"{api}:{dep}:{sun}:{days}" for sun, api, days, dep in rows])
    overdue = sum(1 for r in rows if r[2] < 0)
    return {"task_id": wf, "status": "valid", "vendor": vendor, "entry_count": len(rows), "overdue_count": overdue, "entries": out}

# 11
def _is_qid(s: str) -> bool:
    if type(s) is not str or len(s) < 2 or s[0] != "Q":
        return False
    return all("0" <= c <= "9" for c in s[1:]) and len(s[1:]) > 0


def _is_pid(s: str) -> bool:
    if type(s) is not str or len(s) < 2 or s[0] != "P":
        return False
    return all("0" <= c <= "9" for c in s[1:]) and len(s[1:]) > 0


def _r_wikidata(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["dataset", "rows"])
    if pre:
        return pre
    dataset = _str(f.get("dataset"))
    rows_s = _str(f.get("rows"))
    if dataset is None or rows_s is None or dataset.strip() == "":
        return _err(wf, "bad_input")
    rows: list[tuple[str, str, str, str]] = []
    qid_seen: set[str] = set()
    dup_qids: set[str] = set()
    invalid = 0
    null_labels = 0
    for row in _split_rows(rows_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        qid, pid, label, value = parts
        if not _is_qid(qid):
            invalid += 1
        if not _is_pid(pid):
            invalid += 1
        if label == "" or label.lower() == "null":
            null_labels += 1
        if qid in qid_seen:
            dup_qids.add(qid)
        qid_seen.add(qid)
        rows.append((qid, pid, label, value))
    rows_sorted = sorted(rows, key=lambda x: (x[0], x[1], x[2]))
    out = "|".join([f"{q}:{p}:{lab}:{val}" for q, p, lab, val in rows_sorted])
    dup_list = sorted(dup_qids)
    return {
        "task_id": wf,
        "status": "valid",
        "dataset": dataset,
        "row_count": len(rows_sorted),
        "invalid_id_count": invalid,
        "null_label_count": null_labels,
        "duplicate_qids": "|".join(dup_list),
        "duplicate_qid_count": len(dup_list),
        "rows": out,
    }


# 12
def _r_table(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["table_name", "cells"])
    if pre:
        return pre
    table_name = _str(f.get("table_name"))
    cells_s = _str(f.get("cells"))
    if table_name is None or cells_s is None or table_name.strip() == "":
        return _err(wf, "bad_input")
    # cell format: r,c,rowspan,colspan,value
    cells: list[tuple[int, int, int, int, str]] = []
    max_row = 0
    max_col = 0
    for row in _split_rows(cells_s, "|"):
        parts = row.split(",")
        if len(parts) != 5:
            return _err(wf, "bad_input")
        r_s, c_s, rs_s, cs_s, val = parts
        if not (r_s != "" and all("0" <= ch <= "9" for ch in r_s)):
            return _err(wf, "bad_input")
        if not (c_s != "" and all("0" <= ch <= "9" for ch in c_s)):
            return _err(wf, "bad_input")
        if not (rs_s != "" and all("0" <= ch <= "9" for ch in rs_s)):
            return _err(wf, "bad_input")
        if not (cs_s != "" and all("0" <= ch <= "9" for ch in cs_s)):
            return _err(wf, "bad_input")
        r, c, rs, cs = int(r_s), int(c_s), int(rs_s), int(cs_s)
        if r < 0 or c < 0 or rs <= 0 or cs <= 0:
            return _err(wf, "bad_input")
        cells.append((r, c, rs, cs, val))
        if r + rs > max_row:
            max_row = r + rs
        if c + cs > max_col:
            max_col = c + cs
    if max_row > 100 or max_col > 100 or max_row * max_col > 10000:
        return _err(wf, "bad_input")
    grid: list[list[str]] = [["" for _ in range(max_col)] for _ in range(max_row)]
    # apply in given order but deterministic; check conflicts
    for r, c, rs, cs, val in cells:
        for rr in range(r, r + rs):
            for cc in range(c, c + cs):
                if grid[rr][cc] != "":
                    # conflict: later value wins only if same? better mark invalid
                    return _err(wf, "bad_input")
                grid[rr][cc] = val
    flat_rows: list[str] = []
    for rr in range(max_row):
        flat_rows.append(";".join(grid[rr]))
    return {"task_id": wf, "status": "valid", "table_name": table_name, "row_count": max_row, "col_count": max_col, "rows": "|".join(flat_rows)}


# 13
def _r_benchmark(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["benchmark", "scale", "results"])
    if pre:
        return pre
    benchmark = _str(f.get("benchmark"))
    scale_s = _str(f.get("scale"))
    results_s = _str(f.get("results"))
    if benchmark is None or scale_s is None or results_s is None or benchmark.strip() == "":
        return _err(wf, "bad_input")
    if scale_s not in ("100", "1"):
        return _err(wf, "bad_input")
    scale = Decimal(scale_s)
    rows: list[tuple[str, Decimal]] = []
    seen: set[str] = set()
    for row in _split_rows(results_s, "|"):
        parts = row.split(",")
        if len(parts) != 2:
            return _err(wf, "bad_input")
        model, score_s = parts
        if model == "" or model in seen:
            return _err(wf, "bad_input")
        seen.add(model)
        score = _dec(score_s)
        if score is None or score < 0:
            return _err(wf, "bad_input")
        # normalize to 0-100
        if scale == Decimal("1"):
            norm = score * Decimal(100)
        else:
            norm = score
        if norm < 0 or norm > 100:
            return _err(wf, "bad_input")
        import decimal as _decimal
        with _decimal.localcontext() as ctx:
            ctx.rounding = _decimal.ROUND_HALF_UP
            norm2 = norm.quantize(Decimal("0.01"))
        rows.append((model, norm2))
    rows_sorted = sorted(rows, key=lambda x: (-x[1], x[0]))
    out = "|".join([f"{m}:{_dec_str(s)}" for m, s in rows_sorted])
    top = rows_sorted[0][0] if rows_sorted else ""
    return {"task_id": wf, "status": "valid", "benchmark": benchmark, "model_count": len(rows_sorted), "top_model": top, "scores": out}

# 14
def _r_hardware(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["category", "items"])
    if pre:
        return pre
    category = _str(f.get("category"))
    items_s = _str(f.get("items"))
    if category is None or items_s is None or category.strip() == "":
        return _err(wf, "bad_input")
    rows: list[tuple[str, str, str, str]] = []
    for row in _split_rows(items_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        name, tdp_s, cap_gb_s, price_s = parts
        if name == "":
            return _err(wf, "bad_input")
        tdp = _dec(tdp_s)
        cap = _dec(cap_gb_s)
        price = _dec(price_s)
        if tdp is None or cap is None or price is None or tdp < 0 or cap <= 0 or price < 0:
            return _err(wf, "bad_input")
        tb = cap / Decimal(1024)
        if tb <= 0:
            return _err(wf, "bad_input")
        per_tb = price / tb
        import decimal as _decimal
        with _decimal.localcontext() as ctx:
            ctx.rounding = _decimal.ROUND_HALF_UP
            per_tb_2 = per_tb.quantize(Decimal("0.01"))
            tdp_2 = tdp.quantize(Decimal("0.01"))
            cap_2 = cap.quantize(Decimal("0.01"))
        rows.append((name, _dec_str(tdp_2), _dec_str(cap_2), _dec_str(per_tb_2)))
    rows_sorted = sorted(rows, key=lambda x: (Decimal(x[3]), x[0]))
    out = "|".join([f"{n}:{tdp}:{cap}:{ptb}" for n, tdp, cap, ptb in rows_sorted])
    return {"task_id": wf, "status": "valid", "category": category, "item_count": len(rows_sorted), "items": out}


# 15
def _r_llm_pricing(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["provider", "models"])
    if pre:
        return pre
    provider = _str(f.get("provider"))
    models_s = _str(f.get("models"))
    if provider is None or models_s is None or provider.strip() == "":
        return _err(wf, "bad_input")
    rows: list[tuple[str, Decimal, Decimal, Decimal]] = []
    seen: set[str] = set()
    for row in _split_rows(models_s, "|"):
        parts = row.split(",")
        if len(parts) != 3:
            return _err(wf, "bad_input")
        model, in_s, out_s = parts
        if model == "" or model in seen:
            return _err(wf, "bad_input")
        seen.add(model)
        inp = _dec(in_s)
        outp = _dec(out_s)
        if inp is None or outp is None or inp < 0 or outp < 0:
            return _err(wf, "bad_input")
        blended = (inp + outp) / Decimal(2)
        import decimal as _decimal
        with _decimal.localcontext() as ctx:
            ctx.rounding = _decimal.ROUND_HALF_UP
            inp2 = inp.quantize(Decimal("0.0001"))
            out2 = outp.quantize(Decimal("0.0001"))
            blend2 = blended.quantize(Decimal("0.0001"))
        rows.append((model, inp2, out2, blend2))
    rows_sorted = sorted(rows, key=lambda x: (x[3], x[0]))
    out = "|".join([f"{m}:{_dec_str(i)}:{_dec_str(o)}:{_dec_str(b)}" for m, i, o, b in rows_sorted])
    cheapest = rows_sorted[0][0] if rows_sorted else ""
    return {"task_id": wf, "status": "valid", "provider": provider, "model_count": len(rows_sorted), "cheapest_model": cheapest, "models": out}


# 16
def _r_lighthouse(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["site", "budgets", "pages"])
    if pre:
        return pre
    site = _str(f.get("site"))
    budgets_s = _str(f.get("budgets"))
    pages_s = _str(f.get("pages"))
    if site is None or budgets_s is None or pages_s is None or site.strip() == "":
        return _err(wf, "bad_input")
    # budgets: lcp_ms,inp_ms,cls
    bparts = budgets_s.split(",")
    if len(bparts) != 3:
        return _err(wf, "bad_input")
    lcp_budget = _dec(bparts[0])
    inp_budget = _dec(bparts[1])
    cls_budget = _dec(bparts[2])
    if lcp_budget is None or inp_budget is None or cls_budget is None:
        return _err(wf, "bad_input")
    if lcp_budget <= 0 or inp_budget <= 0 or cls_budget < 0:
        return _err(wf, "bad_input")
    rows: list[tuple[str, str, str, str, str]] = []
    for row in _split_rows(pages_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        url, lcp_s, inp_s, cls_s = parts
        if url == "":
            return _err(wf, "bad_input")
        lcp = _dec(lcp_s)
        inp = _dec(inp_s)
        cls = _dec(cls_s)
        if lcp is None or inp is None or cls is None or lcp < 0 or inp < 0 or cls < 0:
            return _err(wf, "bad_input")
        fails: list[str] = []
        if lcp > lcp_budget:
            fails.append("LCP")
        if inp > inp_budget:
            fails.append("INP")
        if cls > cls_budget:
            fails.append("CLS")
        verdict = "PASS" if not fails else "FAIL"
        rows.append((url, _dec_str(lcp), _dec_str(inp), _dec_str(cls), verdict + (":" + "+".join(fails) if fails else "")))
    rows_sorted = sorted(rows, key=lambda x: x[0])
    pass_count = sum(1 for r in rows_sorted if r[4].startswith("PASS"))
    fail_count = len(rows_sorted) - pass_count
    out = "|".join([f"{url}:{lcp}:{inp}:{cls}:{verdict}" for url, lcp, inp, cls, verdict in rows_sorted])
    return {"task_id": wf, "status": "valid", "site": site, "page_count": len(rows_sorted), "pass_count": pass_count, "fail_count": fail_count, "scorecard": out}


# 17
def _r_robots(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["host", "disallowed_prefixes", "requests"])
    if pre:
        return pre
    host = _str(f.get("host"))
    dis_s = _str(f.get("disallowed_prefixes"))
    req_s = _str(f.get("requests"))
    if host is None or dis_s is None or req_s is None or host.strip() == "":
        return _err(wf, "bad_input")
    prefixes = [p for p in dis_s.split(";") if p != ""] if dis_s != "" else []
    for p in prefixes:
        if not p.startswith("/"):
            return _err(wf, "bad_input")
    # requests: path,count
    rows: list[tuple[str, int, bool]] = []
    total = 0
    waste = 0
    for row in _split_rows(req_s, "|"):
        parts = row.split(",")
        if len(parts) != 2:
            return _err(wf, "bad_input")
        path, count_s = parts
        if path == "" or not path.startswith("/"):
            return _err(wf, "bad_input")
        if count_s == "" or not all("0" <= c <= "9" for c in count_s):
            return _err(wf, "bad_input")
        count = int(count_s)
        if count < 0:
            return _err(wf, "bad_input")
        blocked = any(path.startswith(p) for p in prefixes)
        rows.append((path, count, blocked))
        total += count
        if blocked:
            waste += count
    rows_sorted = sorted(rows, key=lambda x: (-x[1], x[0]))
    out = "|".join([f"{p}:{c}:{'blocked' if b else 'allowed'}" for p, c, b in rows_sorted])
    import decimal as _decimal
    pct = (Decimal(waste) * Decimal(100) / Decimal(total)) if total > 0 else Decimal(0)
    with _decimal.localcontext() as ctx:
        ctx.rounding = _decimal.ROUND_HALF_UP
        pct2 = pct.quantize(Decimal("0.01"))
    return {"task_id": wf, "status": "valid", "host": host, "total_requests": total, "wasted_requests": waste, "waste_pct": _dec_str(pct2), "paths": out}

# 18
def _r_podcast(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["category", "current_week", "previous_week", "current", "previous"])
    if pre:
        return pre
    category = _str(f.get("category"))
    current_week = _str(f.get("current_week"))
    previous_week = _str(f.get("previous_week"))
    current_s = _str(f.get("current"))
    previous_s = _str(f.get("previous"))
    if None in (category, current_week, previous_week, current_s, previous_s):
        return _err(wf, "bad_input")
    if category.strip() == "" or current_week.strip() == "" or previous_week.strip() == "":
        return _err(wf, "bad_input")
    def parse_chart(s: str) -> dict[str, int] | None:
        out: dict[str, int] = {}
        for row in _split_rows(s, "|"):
            parts = row.split(",")
            if len(parts) != 2:
                return None
            show, rank_s = parts
            if show == "" or rank_s == "" or not all("0" <= c <= "9" for c in rank_s):
                return None
            rank = int(rank_s)
            if rank <= 0 or show in out:
                return None
            out[show] = rank
        return out
    cur = parse_chart(current_s)  # type: ignore[arg-type]
    prev = parse_chart(previous_s)  # type: ignore[arg-type]
    if cur is None or prev is None:
        return _err(wf, "bad_input")
    rows: list[tuple[int, str, int, str, str]] = []
    for show, rank in cur.items():
        if show in prev:
            delta = prev[show] - rank  # positive means moved up
            delta_s = ("+" + str(delta)) if delta > 0 else str(delta)
            status = "up" if delta > 0 else ("down" if delta < 0 else "same")
            prev_rank_s = str(prev[show])
        else:
            delta_s = "new"
            status = "new"
            prev_rank_s = "-"
        rows.append((rank, show, 0, delta_s, prev_rank_s))
    rows.sort(key=lambda x: (x[0], x[1]))
    out_rows = []
    new_count = 0
    up_count = 0
    down_count = 0
    for rank, show, _, delta_s, prev_rank_s in rows:
        if delta_s == "new":
            new_count += 1
        elif delta_s.startswith("+"):
            up_count += 1
        elif delta_s.startswith("-"):
            down_count += 1
        out_rows.append(f"{rank}:{show}:{prev_rank_s}:{delta_s}")
    return {
        "task_id": wf,
        "status": "valid",
        "category": category,
        "current_week": current_week,
        "previous_week": previous_week,
        "entry_count": len(rows),
        "new_count": new_count,
        "up_count": up_count,
        "down_count": down_count,
        "chart": "|".join(out_rows),
    }


# 19
def _r_grant(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["org_state", "org_focus", "min_amount", "grants"])
    if pre:
        return pre
    org_state = _str(f.get("org_state"))
    org_focus = _str(f.get("org_focus"))
    min_amount = _dec(_str(f.get("min_amount")) if type(f.get("min_amount")) is str else None)
    if min_amount is None and _is_int(f.get("min_amount")):
        min_amount = Decimal(f.get("min_amount"))
    grants_s = _str(f.get("grants"))
    if org_state is None or org_focus is None or grants_s is None:
        return _err(wf, "bad_input")
    if org_state.strip() == "" or org_focus.strip() == "":
        return _err(wf, "bad_input")
    if min_amount is None or min_amount < 0:
        return _err(wf, "bad_input")
    org_focus_n = org_focus.strip().lower()
    eligible: list[tuple[str, str, str, Decimal]] = []
    for row in _split_rows(grants_s, "|"):
        parts = row.split(",")
        if len(parts) != 5:
            return _err(wf, "bad_input")
        gid, states_s, focus_s, amount_s, deadline = parts
        if gid == "" or states_s == "" or focus_s == "" or deadline == "":
            return _err(wf, "bad_input")
        amount = _dec(amount_s)
        if amount is None or amount < 0:
            return _err(wf, "bad_input")
        if _parse_ymd(deadline) is None:
            return _err(wf, "bad_input")
        states = [s.strip() for s in states_s.split(";") if s.strip() != ""]
        focuses = [s.strip().lower() for s in focus_s.split(";") if s.strip() != ""]
        state_ok = ("ANY" in states) or (org_state in states)
        focus_ok = ("any" in focuses) or (org_focus_n in focuses)
        amount_ok = amount >= min_amount
        if state_ok and focus_ok and amount_ok:
            eligible.append((deadline, gid, _dec_str(amount), amount))
    eligible.sort(key=lambda x: (x[0], x[1]))
    out = "|".join([f"{gid}:{amt}:{dl}" for dl, gid, amt, _ in eligible])
    return {"task_id": wf, "status": "valid", "org_state": org_state, "org_focus": org_focus, "eligible_count": len(eligible), "eligible": out}


# 20
def _r_weather(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _check_common(wf, fields, ["station", "base_c", "days"])
    if pre:
        return pre
    station = _str(f.get("station"))
    base_c = _dec(_str(f.get("base_c")) if type(f.get("base_c")) is str else None)
    if base_c is None and _is_int(f.get("base_c")):
        base_c = Decimal(f.get("base_c"))
    days_s = _str(f.get("days"))
    if station is None or days_s is None or station.strip() == "":
        return _err(wf, "bad_input")
    if base_c is None:
        return _err(wf, "bad_input")
    # days: YYYY-MM-DD,tmin,tmax,precip
    months: dict[str, dict[str, Any]] = {}
    for row in _split_rows(days_s, "|"):
        parts = row.split(",")
        if len(parts) != 4:
            return _err(wf, "bad_input")
        day, tmin_s, tmax_s, precip_s = parts
        ymd = _parse_ymd(day)
        if ymd is None:
            return _err(wf, "bad_input")
        tmin = _dec(tmin_s)
        tmax = _dec(tmax_s)
        precip = _dec(precip_s)
        if tmin is None or tmax is None or precip is None:
            return _err(wf, "bad_input")
        if tmax < tmin or precip < 0:
            return _err(wf, "bad_input")
        month = day[0:7]
        avg = (tmin + tmax) / Decimal(2)
        hdd = base_c - avg
        if hdd < 0:
            hdd = Decimal(0)
        cdd = avg - base_c
        if cdd < 0:
            cdd = Decimal(0)
        m = months.setdefault(month, {"tmin_sum": Decimal(0), "tmax_sum": Decimal(0), "precip_sum": Decimal(0), "hdd": Decimal(0), "cdd": Decimal(0), "count": 0})
        m["tmin_sum"] += tmin
        m["tmax_sum"] += tmax
        m["precip_sum"] += precip
        m["hdd"] += hdd
        m["cdd"] += cdd
        m["count"] += 1
    rows = []
    import decimal as _decimal
    for month in sorted(months.keys()):
        m = months[month]
        count = Decimal(m["count"])
        with _decimal.localcontext() as ctx:
            ctx.rounding = _decimal.ROUND_HALF_UP
            tmin_avg = (m["tmin_sum"] / count).quantize(Decimal("0.01"))
            tmax_avg = (m["tmax_sum"] / count).quantize(Decimal("0.01"))
            precip_sum = m["precip_sum"].quantize(Decimal("0.01"))
            hdd = m["hdd"].quantize(Decimal("0.01"))
            cdd = m["cdd"].quantize(Decimal("0.01"))
        rows.append(f"{month}:{_dec_str(tmin_avg)}:{_dec_str(tmax_avg)}:{_dec_str(precip_sum)}:{_dec_str(hdd)}:{_dec_str(cdd)}")
    return {"task_id": wf, "status": "valid", "station": station, "base_c": _dec_str(base_c), "month_count": len(rows), "months": "|".join(rows)}


HANDLERS = {
    "ops-web-osv-cve-package-match": _r_osv,
    "ops-web-federal-register-docket": _r_fr,
    "ops-web-uspto-trademark-status": _r_uspto,
    "ops-web-sec-form4-insider-csv": _r_form4,
    "ops-web-fec-campaign-filing-sum": _r_fec,
    "ops-web-public-bid-rfp-matrix": _r_rfp,
    "ops-web-job-posting-salary-norm": _r_job,
    "ops-web-real-estate-comp-table": _r_realestate,
    "ops-web-flight-fare-calendar-csv": _r_flight,
    "ops-web-changelog-vendor-diff": _r_changelog,
    "ops-web-wikidata-sparql-csv-qa": _r_wikidata,
    "ops-web-html-table-rowspan-norm": _r_table,
    "ops-web-benchmark-leaderboard": _r_benchmark,
    "ops-web-hardware-spec-sheet-csv": _r_hardware,
    "ops-web-llm-api-pricing-matrix": _r_llm_pricing,
    "ops-web-lighthouse-cwv-budget": _r_lighthouse,
    "ops-web-robots-crawl-budget-map": _r_robots,
    "ops-web-feed-podcast-chart-diff": _r_podcast,
    "ops-web-grant-database-eligibility": _r_grant,
    "ops-web-weather-climate-normals": _r_weather,
}


def render(text: str) -> str:
    obj = _jload(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("bad_shape")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("bad_workflow")
    out = HANDLERS[wf](wf, obj["fields"])
    return json.dumps(out, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
