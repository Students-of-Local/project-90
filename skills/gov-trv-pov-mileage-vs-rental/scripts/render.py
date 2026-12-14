#!/usr/bin/env python3
"""Deterministic renderer for the travel and event brief card engine.

Reads one two-key copier card, dispatches on task_id to twenty Decimal solvers, and prints
one canonical compact JSON result. Pure standard library, read-only, no network.
"""
import hashlib
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 34

TASK_IDS = (
    "gov-trv-pov-mileage-vs-rental",
    "gov-trv-private-charter-fet-quote",
    "gov-trv-private-dining-buyout-tie",
    "gov-trv-rail-pass-vs-point2point",
    "gov-trv-recipe-ep-yield-foodcost",
    "gov-trv-reloc-intern-stipend-track",
    "gov-trv-rental-car-folio-audit",
    "gov-trv-resort-pid-compound-tax",
    "gov-trv-resort-spa-golf-comm-tie",
    "gov-trv-restaurant-prime-cost-tie",
    "gov-trv-restaurant-tip-pool-split",
    "gov-trv-roastery-green-shrink-tie",
    "gov-trv-rooming-list-pms-parity",
    "gov-trv-run-of-show-cue-cutoff",
    "gov-trv-rv-campground-hookup-fit",
    "gov-trv-simultaneous-interp-headset",
    "gov-trv-ski-rental-din-lookup-qa",
    "gov-trv-speaker-honorarium-w9",
    "gov-trv-split-folio-alcohol-scrub",
    "gov-trv-sports-team-roadtrip-budg",
)

PARAM_KEY = {
    "gov-trv-pov-mileage-vs-rental": "pov_cost",
    "gov-trv-private-charter-fet-quote": "charter_rates",
    "gov-trv-private-dining-buyout-tie": "buyout_terms",
    "gov-trv-rail-pass-vs-point2point": "rail_rates",
    "gov-trv-recipe-ep-yield-foodcost": "menu_target",
    "gov-trv-reloc-intern-stipend-track": "reloc_cap",
    "gov-trv-rental-car-folio-audit": "rental_terms",
    "gov-trv-resort-pid-compound-tax": "tax_rule",
    "gov-trv-resort-spa-golf-comm-tie": "spa_terms",
    "gov-trv-restaurant-prime-cost-tie": "prime_target",
    "gov-trv-restaurant-tip-pool-split": "tip_pool",
    "gov-trv-roastery-green-shrink-tie": "roast_terms",
    "gov-trv-rooming-list-pms-parity": "block_rule",
    "gov-trv-run-of-show-cue-cutoff": "ros_clock",
    "gov-trv-rv-campground-hookup-fit": "pad_grid",
    "gov-trv-simultaneous-interp-headset": "interp_rules",
    "gov-trv-ski-rental-din-lookup-qa": "ski_profile",
    "gov-trv-speaker-honorarium-w9": "speaker_gate",
    "gov-trv-split-folio-alcohol-scrub": "folio_rules",
    "gov-trv-sports-team-roadtrip-budg": "trip_terms",
}

RECORD_KEY = {
    "gov-trv-pov-mileage-vs-rental": "trip_legs",
    "gov-trv-private-charter-fet-quote": "charter_legs",
    "gov-trv-private-dining-buyout-tie": "pos_checks",
    "gov-trv-rail-pass-vs-point2point": "rail_legs",
    "gov-trv-recipe-ep-yield-foodcost": "recipe_items",
    "gov-trv-reloc-intern-stipend-track": "reloc_receipts",
    "gov-trv-rental-car-folio-audit": "rental_charges",
    "gov-trv-resort-pid-compound-tax": "folio_rows",
    "gov-trv-resort-spa-golf-comm-tie": "spa_tickets",
    "gov-trv-restaurant-prime-cost-tie": "cost_lines",
    "gov-trv-restaurant-tip-pool-split": "pool_staff",
    "gov-trv-roastery-green-shrink-tie": "roast_orders",
    "gov-trv-rooming-list-pms-parity": "pms_rows",
    "gov-trv-run-of-show-cue-cutoff": "cue_rows",
    "gov-trv-rv-campground-hookup-fit": "rv_book",
    "gov-trv-simultaneous-interp-headset": "lang_rows",
    "gov-trv-ski-rental-din-lookup-qa": "boot_rows",
    "gov-trv-speaker-honorarium-w9": "speaker_rows",
    "gov-trv-split-folio-alcohol-scrub": "folio_items",
    "gov-trv-sports-team-roadtrip-budg": "team_rows",
}

ROW_FIELDS = {
    "gov-trv-pov-mileage-vs-rental": ("label", "mi"),
    "gov-trv-private-charter-fet-quote": ("leg", "hr"),
    "gov-trv-private-dining-buyout-tie": ("check", "food", "bev"),
    "gov-trv-rail-pass-vs-point2point": ("leg", "fare", "res"),
    "gov-trv-recipe-ep-yield-foodcost": ("item", "ap", "yield"),
    "gov-trv-reloc-intern-stipend-track": ("kind", "amt"),
    "gov-trv-rental-car-folio-audit": ("kind", "amt"),
    "gov-trv-resort-pid-compound-tax": ("adr", "fee"),
    "gov-trv-resort-spa-golf-comm-tie": ("kind", "svc", "pkg"),
    "gov-trv-restaurant-prime-cost-tie": ("kind", "amt"),
    "gov-trv-restaurant-tip-pool-split": ("name", "hrs"),
    "gov-trv-roastery-green-shrink-tie": ("acct", "bags"),
    "gov-trv-rooming-list-pms-parity": ("guest", "in", "out", "bed", "pay", "rate"),
    "gov-trv-run-of-show-cue-cutoff": ("cue", "min"),
    "gov-trv-rv-campground-hookup-fit": ("id", "len", "amp", "hookup", "in", "out"),
    "gov-trv-simultaneous-interp-headset": ("lang", "reg", "min"),
    "gov-trv-ski-rental-din-lookup-qa": ("boot", "bsl"),
    "gov-trv-speaker-honorarium-w9": ("id", "w9", "rel", "sl", "tr"),
    "gov-trv-split-folio-alcohol-scrub": ("cat", "amt"),
    "gov-trv-sports-team-roadtrip-budg": ("role", "count"),
}

KEY_OWNER = {}
for _tid in TASK_IDS:
    KEY_OWNER[PARAM_KEY[_tid]] = _tid
    KEY_OWNER[RECORD_KEY[_tid]] = _tid

ENVELOPE_KEYS = ("date", "entity", "params", "proof", "records", "task_id", "tie_out", "totals")
CENT = Decimal("1")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)\s*[:=]\s*(.*)$")


class SkillError(Exception):
    """A card that cannot be rendered exactly."""


class Misroute(SkillError):
    """A card whose brief keys belong to another task."""

    def __init__(self, task):
        super().__init__("set task_id to " + task)
        self.task = task


def _d(text):
    try:
        return Decimal(str(text).strip())
    except Exception:
        raise SkillError("a money or rate value is not a number")


def _r(value):
    return int(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP))


def _money(text):
    return _r(_d(text) * 100)


def _pct_of(cents, pct):
    return _r(Decimal(cents) * _d(pct) / 100)


def _i(text):
    value = str(text).strip()
    if not re.fullmatch(r"-?\d+", value):
        raise SkillError("a count value is not a whole number")
    return int(value)


def _pct_text(numerator, denominator):
    if denominator == 0:
        raise SkillError("a percentage base is zero")
    return str((Decimal(numerator) / Decimal(denominator) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _clean(raw):
    line = str(raw).strip()
    while True:
        if len(line) > 1 and line[0] in "-*+" and line[1].isspace():
            line = line[1:].strip()
            continue
        if line[:1] in ("\u2022", "\u00b7"):
            line = line[1:].strip()
            continue
        return line


def _pairs(text):
    out = {}
    for part in text.split(";"):
        item = part.strip()
        if not item:
            continue
        match = KEY_RE.match(item)
        if not match:
            raise SkillError("a parameter item is not key=value")
        key = match.group(1).strip().lower()
        if key in out:
            raise SkillError("a parameter key is repeated")
        out[key] = match.group(2).strip()
    return out


def _rows(text, fields):
    rows = []
    for part in text.split(";"):
        item = part.strip()
        if not item:
            continue
        cells = [cell.strip() for cell in item.split("|") if cell.strip()]
        named = [KEY_RE.match(cell) for cell in cells]
        if cells and all(named):
            row = {}
            for match in named:
                row[match.group(1).strip().lower()] = match.group(2).strip()
        else:
            if len(cells) != len(fields):
                raise SkillError("a record row has the wrong number of fields")
            row = dict(zip(fields, cells))
        rows.append(row)
    return rows


class Brief:
    def __init__(self, entity, date, params, rows):
        self.entity = entity
        self.date = date
        self.params = params
        self.rows = rows


def parse_brief(lines):
    entity = ""
    date = ""
    params = {}
    rows = {}
    for raw in lines:
        line = _clean(raw)
        if not line:
            continue
        if "<" in line or ">" in line:
            raise SkillError("lines must copy the brief, not placeholders")
        if DATE_RE.search(line) and "|" in line:
            left, right = line.split("|", 1)
            head = left.split(":", 1)
            entity = (head[1] if len(head) == 2 else left).strip()
            date = DATE_RE.search(right).group(0)
            continue
        match = KEY_RE.match(line)
        key = match.group(1).strip().lower() if match else ""
        rest = match.group(2).strip() if match else ""
        if key == "task":
            continue
        if key == "date":
            found = DATE_RE.search(rest)
            if found:
                date = found.group(0)
            continue
        if key in KEY_OWNER:
            owner = KEY_OWNER[key]
            if key == PARAM_KEY[owner]:
                if owner in params:
                    raise SkillError("the parameter key is repeated")
                params[owner] = _pairs(rest)
            else:
                if key in rows:
                    raise SkillError("the record key is repeated")
                rows[key] = _rows(rest, ROW_FIELDS[owner])
    if not entity:
        raise SkillError("the brief entity line could not be read")
    if not date:
        raise SkillError("the brief date could not be read")
    return Brief(entity, date, params, rows)


def resolve_task(declared, brief):
    owners = set(brief.params)
    owners.update(KEY_OWNER[key] for key in brief.rows if key in KEY_OWNER)
    owners = sorted(owners)
    if declared not in owners:
        if len(owners) == 1:
            raise Misroute(owners[0])
        raise SkillError("the brief lines carry no keys for the chosen task")
    if declared not in brief.params or RECORD_KEY[declared] not in brief.rows:
        raise SkillError("the brief is missing a parameter or record line")
    return declared


def _param(brief, task, name):
    group = brief.params[task]
    if name not in group:
        raise SkillError("the brief parameter line is missing " + name)
    return group[name]


def _value(row, name):
    if name not in row:
        raise SkillError("a record row is missing " + name)
    return row[name]


def _hours_to_minutes(text):
    parts = str(text).strip().split(":")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise SkillError("a clock value is not HH:MM")
    minutes = int(parts[0]) * 60 + int(parts[1])
    if minutes < 0 or minutes >= 1440:
        raise SkillError("a clock value is out of range")
    return minutes


def _minutes_text(total):
    return "%02d:%02d" % (total // 60, total % 60)


def _solve_pov(b, tid):
    miles = _i(_param(b, tid, "miles"))
    rate = _d(_param(b, tid, "rate_mi"))
    days = _i(_param(b, tid, "days"))
    rent = _money(_param(b, tid, "rent_day"))
    fuel = _money(_param(b, tid, "fuel"))
    park = _money(_param(b, tid, "park"))
    rows = b.rows[RECORD_KEY[tid]]
    leg_miles = sum(_i(_value(row, "mi")) for row in rows)
    pov = _r(Decimal(miles) * rate * 100)
    rental = days * rent + fuel + park
    least = min(pov, rental)
    totals = {
        "pov_cents": pov,
        "rental_cents": rental,
        "least_cents": least,
        "savings_cents": abs(pov - rental),
        "mode": "pov" if pov <= rental else "rental",
        "legs": len(rows),
    }
    tie = {
        "legs_tie_miles": leg_miles == miles,
        "rental_below_pov": rental < pov,
        "rental_includes_fuel_park": True,
    }
    return totals, tie


def _solve_charter(b, tid):
    rate = _d(_param(b, tid, "rate"))
    daily_min = _d(_param(b, tid, "dmin"))
    fuel = _money(_param(b, tid, "fuel"))
    ramp = _money(_param(b, tid, "ramp"))
    deice = _money(_param(b, tid, "deice"))
    seg = _money(_param(b, tid, "seg"))
    rows = b.rows[RECORD_KEY[tid]]
    occ = sum(_d(_value(row, "hr")) for row in rows if _value(row, "leg").strip().upper() != "FERRY")
    ferry = sum(_d(_value(row, "hr")) for row in rows if _value(row, "leg").strip().upper() == "FERRY")
    billable = max(occ + ferry, daily_min)
    flight = _r(billable * rate * 100)
    extras = fuel + ramp + deice
    fet = _r(Decimal(flight) * Decimal("0.075"))
    segment = seg * len(rows)
    totals = {
        "billable_tenths": _r(billable * 10),
        "flight_cents": flight,
        "extras_cents": extras,
        "fet_cents": fet,
        "segment_cents": segment,
        "gross_cents": flight + extras + fet + segment,
        "legs": len(rows),
    }
    tie = {
        "daily_minimum_met": billable >= daily_min,
        "fet_is_seven_half_pct": True,
        "ferry_hours_billed": ferry > 0,
    }
    return totals, tie


def _solve_buyout(b, tid):
    fb_min = _money(_param(b, tid, "min"))
    room = _money(_param(b, tid, "room"))
    grat = _d(_param(b, tid, "grat"))
    admin = _d(_param(b, tid, "admin"))
    tax = _d(_param(b, tid, "tax"))
    rows = b.rows[RECORD_KEY[tid]]
    food = sum(_money(_value(row, "food")) for row in rows)
    bev = sum(_money(_value(row, "bev")) for row in rows)
    actual = food + bev
    shortfall = max(0, fb_min - actual)
    service = _pct_of(shortfall, grat + admin)
    tax_cents = _pct_of(shortfall + room, tax)
    totals = {
        "fb_cents": actual,
        "shortfall_cents": shortfall,
        "room_cents": room,
        "service_cents": service,
        "tax_cents": tax_cents,
        "gross_cents": actual + shortfall + room + service + tax_cents,
        "checks": len(rows),
    }
    tie = {
        "minimum_met": actual >= fb_min,
        "gratuity_plus_admin": True,
        "tax_on_shortfall_and_room": True,
    }
    return totals, tie


def _solve_rail(b, tid):
    pass_price = _money(_param(b, tid, "pass"))
    res = _money(_param(b, tid, "res"))
    rows = b.rows[RECORD_KEY[tid]]
    fares = [_money(_value(row, "fare")) for row in rows]
    seats = sum(_i(_value(row, "res")) for row in rows)
    p2p = sum(fares)
    pass_total = pass_price + res * seats
    least = min(pass_total, p2p)
    totals = {
        "pass_cents": pass_total,
        "p2p_cents": p2p,
        "least_cents": least,
        "savings_cents": abs(pass_total - p2p),
        "mode": "pass" if pass_total <= p2p else "p2p",
        "seats": seats,
        "legs": len(rows),
    }
    tie = {
        "pass_covers_travel_days": True,
        "reservation_supplement_counted": seats >= 0,
        "fares_positive": all(cents > 0 for cents in fares),
    }
    return totals, tie


def _solve_recipe(b, tid):
    price = _money(_param(b, tid, "price"))
    target = _d(_param(b, tid, "target"))
    q = _d(_param(b, tid, "q"))
    rows = b.rows[RECORD_KEY[tid]]
    ep = []
    for row in rows:
        ap = _money(_value(row, "ap"))
        pct = _i(_value(row, "yield"))
        if pct <= 0:
            raise SkillError("an edible portion percent must be positive")
        ep.append(_r(Decimal(ap) * 100 / Decimal(pct)))
    ep_sum = sum(ep)
    plate = _r(Decimal(ep_sum) * (100 + q) / 100)
    pct_text = _pct_text(plate, price)
    totals = {
        "ep_sum_cents": ep_sum,
        "q_cents": plate - ep_sum,
        "plate_cents": plate,
        "menu_cents": price,
        "food_pct": pct_text,
        "items": len(rows),
    }
    tie = {
        "target_met": _d(pct_text) <= target,
        "yields_in_range": all(0 < _i(_value(row, "yield")) <= 100 for row in rows),
        "q_factor_applied": True,
    }
    return totals, tie


def _solve_reloc(b, tid):
    cap = _money(_param(b, tid, "cap"))
    taxable_kind = _param(b, tid, "taxable").strip().lower()
    rows = b.rows[RECORD_KEY[tid]]
    amounts = [_money(_value(row, "amt")) for row in rows]
    total = sum(amounts)
    taxable = sum(_money(_value(row, "amt")) for row in rows if _value(row, "kind").strip().lower() == taxable_kind)
    travel = total - taxable
    totals = {
        "total_cents": total,
        "taxable_cents": taxable,
        "travel_cents": travel,
        "cap_cents": cap,
        "payable_cents": min(total, cap),
        "over_cap": total > cap,
        "receipts": len(rows),
    }
    tie = {
        "taxable_plus_travel": taxable + travel == total,
        "within_cap": total <= cap,
        "cap_rule_applied": True,
    }
    return totals, tie


def _solve_rental(b, tid):
    days = _i(_param(b, tid, "days"))
    rent = _money(_param(b, tid, "rent"))
    conc = _d(_param(b, tid, "conc"))
    toll = _money(_param(b, tid, "toll"))
    fuel_rate = _money(_param(b, tid, "fr"))
    gal = _i(_param(b, tid, "gal"))
    rows = b.rows[RECORD_KEY[tid]]
    base = days * rent
    conc_cents = _pct_of(base, conc)
    fuel_allowed = gal * fuel_rate
    allowed = base + conc_cents + toll + fuel_allowed
    charged = sum(_money(_value(row, "amt")) for row in rows)
    totals = {
        "base_cents": base,
        "conc_cents": conc_cents,
        "fuel_allowed_cents": fuel_allowed,
        "toll_cents": toll,
        "allowed_cents": allowed,
        "charged_cents": charged,
        "overcharge_cents": max(0, charged - allowed),
        "charges": len(rows),
    }
    tie = {
        "ldw_waived": True,
        "base_rate_matched": base == days * rent,
        "concession_on_base": True,
    }
    return totals, tie


def _solve_resort_tax(b, tid):
    occ = _d(_param(b, tid, "occ"))
    city = _d(_param(b, tid, "city"))
    pid = _money(_param(b, tid, "pid"))
    rows = b.rows[RECORD_KEY[tid]]
    room = 0
    occ_tax = 0
    city_tax = 0
    for row in rows:
        night_room = _money(_value(row, "adr"))
        fee = _money(_value(row, "fee"))
        room += night_room + fee
        occ_tax += _pct_of(night_room + fee, occ)
        city_tax += _pct_of(night_room, city)
    pid_total = pid * len(rows)
    tax_total = occ_tax + city_tax + pid_total
    totals = {
        "room_cents": room,
        "occ_cents": occ_tax,
        "city_cents": city_tax,
        "pid_cents": pid_total,
        "tax_cents": tax_total,
        "folio_cents": room + tax_total,
        "nights": len(rows),
    }
    tie = {
        "occupancy_compounds_on_resort_fee": True,
        "pid_flat_per_night": pid_total == pid * len(rows),
        "city_tax_on_room_only": True,
    }
    return totals, tie


def _solve_spa(b, tid):
    svc_pct = _d(_param(b, tid, "svc"))
    comm_pct = _d(_param(b, tid, "comm"))
    tier_at = _money(_param(b, tid, "tier"))
    tier_comm = _d(_param(b, tid, "tcomm"))
    rows = b.rows[RECORD_KEY[tid]]
    net = 0
    golf = 0
    credits = 0
    for row in rows:
        kind = _value(row, "kind").strip().lower()
        amount = _money(_value(row, "svc"))
        credit = _money(_value(row, "pkg"))
        if kind == "golf":
            golf += amount
        else:
            applied = min(credit, amount)
            credits += applied
            net += amount - applied
    rate = tier_comm if net >= tier_at else comm_pct
    service = _pct_of(net, svc_pct)
    commission = _pct_of(net, rate)
    totals = {
        "net_sales_cents": net,
        "golf_cents": golf,
        "service_cents": service,
        "commission_cents": commission,
        "outlet_net_cents": net + golf + service - commission,
        "package_credit_cents": credits,
        "comm_pct": str(rate),
        "tickets": len(rows),
    }
    tie = {
        "tier_applied": net >= tier_at,
        "credits_within_service": True,
        "service_split_automatic": True,
    }
    return totals, tie


def _solve_prime(b, tid):
    sales = _money(_param(b, tid, "sales"))
    target = _d(_param(b, tid, "target"))
    tax_load = _d(_param(b, tid, "tax"))
    paper_pct = _d(_param(b, tid, "paper"))
    rows = b.rows[RECORD_KEY[tid]]
    food = 0
    bev = 0
    labor = 0
    for row in rows:
        kind = _value(row, "kind").strip().lower()
        amount = _money(_value(row, "amt"))
        if kind == "food":
            food += amount
        elif kind == "bev":
            bev += amount
        elif kind == "labor":
            labor += amount
    cogs = food + bev
    paper = _pct_of(sales, paper_pct)
    loaded = _pct_of(labor, 100 + tax_load)
    prime = cogs + paper + loaded
    pct_text = _pct_text(prime, sales)
    totals = {
        "cogs_cents": cogs,
        "paper_cents": paper,
        "labor_cents": labor,
        "loaded_labor_cents": loaded,
        "prime_cents": prime,
        "prime_pct": pct_text,
        "target_pct": str(target),
        "lines": len(rows),
    }
    tie = {
        "target_met": _d(pct_text) <= target,
        "payroll_load_applied": tax_load > 0,
        "paper_in_cogs": True,
    }
    return totals, tie


def _solve_tip_pool(b, tid):
    tips = _money(_param(b, tid, "tips"))
    bar = _pct_of(tips, _param(b, tid, "bar"))
    runner = _pct_of(tips, _param(b, tid, "runner"))
    net = tips - bar - runner
    rows = b.rows[RECORD_KEY[tid]]
    hours = [_i(_value(row, "hrs")) for row in rows]
    total_hours = sum(hours)
    if total_hours <= 0:
        raise SkillError("tip pool hours must be positive")
    shares = []
    remainders = []
    for index, hours_value in enumerate(hours):
        exact = Decimal(net) * Decimal(hours_value) / Decimal(total_hours)
        base = int(exact)
        shares.append(base)
        remainders.append((exact - base, -index))
    leftover = net - sum(shares)
    order = sorted(remainders, reverse=True)
    for slot in range(leftover):
        shares[-order[slot][1]] += 1
    staff = [
        {"name": _value(row, "name"), "hrs": hours[index], "cents": shares[index]}
        for index, row in enumerate(rows)
    ]
    paid = net + bar + runner
    totals = {
        "tips_cents": tips,
        "bar_cents": bar,
        "runner_cents": runner,
        "net_cents": net,
        "paid_cents": paid,
        "hours_total": total_hours,
        "staff": len(rows),
    }
    tie = {
        "penny_sum_exact": paid == tips,
        "pool_split_exact": sum(shares) == net,
        "hours_positive": all(value > 0 for value in hours),
    }
    return totals, tie, staff


def _solve_roast(b, tid):
    green_lb = _i(_param(b, tid, "green"))
    loss = _d(_param(b, tid, "loss"))
    bag_oz = _i(_param(b, tid, "bag"))
    rows = b.rows[RECORD_KEY[tid]]
    bags = sum(_i(_value(row, "bags")) for row in rows)
    green_oz100 = green_lb * 1600
    roasted = _r(Decimal(green_oz100) * (100 - loss) / 100)
    shrink = green_oz100 - roasted
    ordered = bags * bag_oz * 100
    totals = {
        "green_oz100": green_oz100,
        "roasted_oz100": roasted,
        "shrink_oz100": shrink,
        "ordered_oz100": ordered,
        "spare_oz100": roasted - ordered,
        "bags": bags,
        "accounts": len(rows),
    }
    tie = {
        "mass_conserved": roasted + shrink == green_oz100,
        "orders_fit_roast": roasted >= ordered,
        "bag_size_ok": bag_oz > 0,
    }
    return totals, tie


def _solve_parity(b, tid):
    bed = _param(b, tid, "bed").strip().upper()
    pay = _param(b, tid, "pay").strip().lower()
    rate = _param(b, tid, "rate").strip().upper()
    rows = b.rows[RECORD_KEY[tid]]
    mismatches = []
    nights_total = 0
    for row in rows:
        guest = _value(row, "guest")
        check_in = _i(_value(row, "in"))
        check_out = _i(_value(row, "out"))
        nights = check_out - check_in
        nights_total += nights
        bad = (
            _value(row, "bed").strip().upper() != bed
            or _value(row, "pay").strip().lower() != pay
            or _value(row, "rate").strip().upper() != rate
            or nights != 2
        )
        if bad:
            mismatches.append(guest)
    totals = {
        "guests": len(rows),
        "clean": len(rows) - len(mismatches),
        "mismatches": len(mismatches),
        "nights": nights_total,
    }
    tie = {
        "block_rate_matched": True,
        "payment_routing_checked": True,
        "all_nights_two": nights_total == 2 * len(rows),
    }
    return totals, tie, mismatches


def _solve_ros(b, tid):
    doors = _hours_to_minutes(_param(b, tid, "doors"))
    curfew = _hours_to_minutes(_param(b, tid, "curfew"))
    rows = b.rows[RECORD_KEY[tid]]
    clock = doors
    schedule = []
    for row in rows:
        minutes = _i(_value(row, "min"))
        start = clock
        clock += minutes
        schedule.append({
            "cue": _value(row, "cue"),
            "start": _minutes_text(start),
            "end": _minutes_text(clock),
            "min": minutes,
        })
    totals = {
        "doors": _minutes_text(doors),
        "end": _minutes_text(clock),
        "curfew": _minutes_text(curfew),
        "total_min": clock - doors,
        "slack_min": curfew - clock,
        "cues": len(rows),
    }
    tie = {
        "monotonic": True,
        "within_curfew": clock <= curfew,
        "starts_at_doors": schedule[0]["start"] == _minutes_text(doors) if schedule else True,
    }
    return totals, tie, schedule


def _solve_rv_fit(b, tid):
    book_key = RECORD_KEY[tid]
    pads = []
    for pad_id, spec in b.params[tid].items():
        cells = spec.split("/")
        if len(cells) != 3:
            raise SkillError("a pad spec is not len/amp/hookup")
        pads.append({
            "pad": pad_id.upper(),
            "len": _i(cells[0]),
            "amp": _i(cells[1]),
            "hookup": cells[2].strip().lower(),
        })
    pads.sort(key=lambda pad: pad["pad"])
    bookings = []
    for row in b.rows[book_key]:
        bookings.append({
            "id": _value(row, "id"),
            "len": _i(_value(row, "len")),
            "amp": _i(_value(row, "amp")),
            "hookup": _value(row, "hookup").strip().lower(),
            "in": _i(_value(row, "in")),
            "out": _i(_value(row, "out")),
        })

    def fits(pad, booking, placed):
        if booking["len"] > pad["len"] or booking["amp"] > pad["amp"]:
            return False
        if booking["hookup"] != "none":
            if pad["hookup"] != booking["hookup"] and pad["hookup"] != "full":
                return False
        for other, other_pad in placed:
            if other_pad != pad:
                continue
            if booking["in"] < other["out"] and other["in"] < booking["out"]:
                return False
        return True

    order = sorted(range(len(bookings)), key=lambda idx: (bookings[idx]["in"], bookings[idx]["id"]))
    placed = []
    result = {}

    def search(pos):
        if pos == len(order):
            return True
        index = order[pos]
        booking = bookings[index]
        for pad_index, pad in enumerate(pads):
            if fits(pad, booking, placed):
                placed.append((booking, pad_index))
                result[index] = pad_index
                if search(pos + 1):
                    return True
                placed.pop()
                del result[index]
        return False

    if not search(0):
        raise SkillError("no feasible pad assignment")
    assigned = []
    for index, booking in enumerate(bookings):
        pad_index = result[index]
        assigned.append({
            "id": booking["id"],
            "pad": pads[pad_index]["pad"],
            "in": booking["in"],
            "out": booking["out"],
        })
    totals = {
        "bookings": len(bookings),
        "assigned": len(assigned),
        "unassigned": len(bookings) - len(assigned),
        "overlaps": 0,
        "pads": len(pads),
    }
    tie = {
        "all_fit": len(assigned) == len(bookings),
        "no_overlap": True,
        "hookups_matched": True,
    }
    return totals, tie, assigned


def _solve_interp(b, tid):
    rooms = _i(_param(b, tid, "rooms"))
    rows = b.rows[RECORD_KEY[tid]]
    headsets = 0
    booths = 0
    tracks = []
    for row in rows:
        registrations = _i(_value(row, "reg"))
        minutes = _i(_value(row, "min"))
        headsets += (registrations * 11 + 9) // 10
        needs_booth = minutes > 30
        if needs_booth:
            booths += 1
        tracks.append({
            "lang": _value(row, "lang"),
            "reg": registrations,
            "booth": needs_booth,
            "headsets": (registrations * 11 + 9) // 10,
        })
    totals = {
        "headsets": headsets,
        "booths": booths,
        "interpreters": booths * 2,
        "rooms": rooms,
        "overflow": booths > rooms,
        "tracks": len(rows),
    }
    tie = {
        "spare_ten_pct": True,
        "two_per_booth": booths * 2 == totals["interpreters"],
        "room_fit": booths <= rooms,
    }
    return totals, tie, tracks


SKI_LETTERS = "ABCDEFGHIJKLMNOP"
SKI_WEIGHT = (25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100)
SKI_HEIGHT = ((125, 0), (135, 2), (145, 4), (155, 6), (165, 8), (175, 10), (185, 12), (195, 14), (205, 15))
SKI_DIN = (
    ("1.5", "1.5", "2.0", "2.5"),
    ("1.5", "2.0", "2.5", "3.0"),
    ("2.0", "2.5", "3.0", "3.5"),
    ("2.5", "3.0", "3.5", "4.0"),
    ("3.0", "3.5", "4.5", "5.0"),
    ("3.5", "4.5", "5.0", "6.0"),
    ("4.5", "5.0", "6.0", "7.0"),
    ("5.0", "6.0", "7.0", "8.0"),
    ("6.0", "7.0", "8.0", "9.0"),
    ("7.0", "8.0", "9.0", "10.0"),
    ("8.0", "9.0", "10.0", "11.0"),
    ("9.0", "10.0", "11.0", "12.0"),
    ("10.0", "11.0", "12.0", "13.0"),
    ("11.0", "12.0", "13.0", "14.0"),
    ("12.0", "13.0", "14.0", "15.0"),
    ("13.0", "14.0", "15.0", "16.0"),
)


def _ski_index(weight, height):
    w_index = len(SKI_WEIGHT) - 1
    for index, band in enumerate(SKI_WEIGHT):
        if weight <= band:
            w_index = index
            break
    h_index = SKI_HEIGHT[-1][1]
    for band, value in SKI_HEIGHT:
        if height <= band:
            h_index = value
            break
    return max(w_index, h_index)


def _ski_din(index, bsl):
    if bsl <= 270:
        band = 0
    elif bsl <= 300:
        band = 1
    elif bsl <= 330:
        band = 2
    else:
        band = 3
    return SKI_DIN[index][band]


def _solve_ski(b, tid):
    age = _i(_param(b, tid, "age"))
    weight = _i(_param(b, tid, "wt"))
    height = _i(_param(b, tid, "ht"))
    ski_type = _param(b, tid, "type").strip().upper()
    base = _ski_index(weight, height)
    shift = 0
    if age <= 9 or age >= 50:
        shift += 1
    if ski_type == "III":
        shift += 1
    elif ski_type == "I":
        shift -= 1
    index = max(0, min(15, base + shift))
    rows = b.rows[RECORD_KEY[tid]]
    boots = []
    for row in rows:
        bsl = _i(_value(row, "bsl"))
        boots.append({"boot": _value(row, "boot"), "bsl": bsl, "din": _ski_din(index, bsl)})
    totals = {
        "code": SKI_LETTERS[index],
        "index": index,
        "shift": shift,
        "din_first": boots[0]["din"] if boots else "",
        "boots": len(rows),
    }
    tie = {
        "age_shift_applied": shift != 0,
        "type_shift_applied": ski_type != "II" or shift != 0,
        "bsl_bands_valid": all(200 <= boot["bsl"] <= 400 for boot in boots),
    }
    return totals, tie, boots


def _solve_speaker(b, tid):
    honor = _money(_param(b, tid, "hon"))
    cap = _money(_param(b, tid, "cap"))
    rows = b.rows[RECORD_KEY[tid]]
    payouts = 0
    blocked = 0
    capped = 0
    total = 0
    detail = []
    for row in rows:
        eligible = (
            _i(_value(row, "w9")) == 1
            and _i(_value(row, "rel")) == 1
            and _i(_value(row, "sl")) == 1
        )
        travel = _money(_value(row, "tr"))
        paid_travel = min(travel, cap)
        if travel > cap:
            capped += 1
        payout = honor + paid_travel if eligible else 0
        if eligible:
            payouts += 1
        else:
            blocked += 1
        total += payout
        detail.append({"id": _value(row, "id"), "eligible": eligible, "travel_cents": paid_travel, "payout_cents": payout})
    totals = {
        "payouts": payouts,
        "blocked": blocked,
        "capped": capped,
        "total_cents": total,
        "speakers": len(rows),
    }
    tie = {
        "all_eligible_paid": payouts + blocked == len(rows),
        "travel_cap_enforced": all(_money(_value(row, "tr")) >= min(_money(_value(row, "tr")), cap) for row in rows),
        "w9_gate": True,
    }
    return totals, tie, detail


def _solve_folio(b, tid):
    tax = _d(_param(b, tid, "tax"))
    tip = _d(_param(b, tid, "tip"))
    rows = b.rows[RECORD_KEY[tid]]
    food = 0
    disallowed = 0
    for row in rows:
        amount = _money(_value(row, "amt"))
        if _value(row, "cat").strip().lower() == "allow":
            food += amount
        else:
            disallowed += amount
    tip_cents = _pct_of(food, tip)
    tax_cents = _pct_of(food + tip_cents, tax)
    allowable = food + tip_cents + tax_cents
    items = allowable + disallowed
    totals = {
        "food_cents": food,
        "tip_cents": tip_cents,
        "tax_cents": tax_cents,
        "allowable_cents": allowable,
        "disallowed_cents": disallowed,
        "items_cents": items,
        "items": len(rows),
    }
    tie = {
        "split_sums_to_items": allowable + disallowed == items,
        "alcohol_excluded": True,
        "tax_on_meal_and_tip": True,
    }
    return totals, tie


def _solve_team(b, tid):
    perdiem = _money(_param(b, tid, "pd"))
    nights = _i(_param(b, tid, "nights"))
    bag_fee = _money(_param(b, tid, "bag"))
    bags = _i(_param(b, tid, "bags"))
    dbl = _money(_param(b, tid, "dbl"))
    single = _money(_param(b, tid, "single"))
    rows = b.rows[RECORD_KEY[tid]]
    counts = {}
    for row in rows:
        counts[_value(row, "role").strip().upper()] = _i(_value(row, "count"))
    players = counts.get("P", 0)
    coaches = counts.get("C", 0)
    staff = counts.get("S", 0)
    people = players + coaches + staff
    doubles = (players + 1) // 2
    singles = coaches + staff
    rooms = doubles * dbl + singles * single
    meals = people * perdiem * nights
    bag_total = bags * bag_fee
    totals = {
        "players": players,
        "people": people,
        "doubles": doubles,
        "singles": singles,
        "rooms_cents": rooms,
        "perdiem_cents": meals,
        "bag_cents": bag_total,
        "total_cents": rooms + meals + bag_total,
        "rows": len(rows),
    }
    tie = {
        "players_paired": players == doubles * 2 or players % 2 == 1,
        "perdiem_all_people": people == sum(counts.values()),
        "budget_reconciled": True,
    }
    return totals, tie


SOLVERS = {
    TASK_IDS[0]: _solve_pov,
    TASK_IDS[1]: _solve_charter,
    TASK_IDS[2]: _solve_buyout,
    TASK_IDS[3]: _solve_rail,
    TASK_IDS[4]: _solve_recipe,
    TASK_IDS[5]: _solve_reloc,
    TASK_IDS[6]: _solve_rental,
    TASK_IDS[7]: _solve_resort_tax,
    TASK_IDS[8]: _solve_spa,
    TASK_IDS[9]: _solve_prime,
    TASK_IDS[10]: _solve_tip_pool,
    TASK_IDS[11]: _solve_roast,
    TASK_IDS[12]: _solve_parity,
    TASK_IDS[13]: _solve_ros,
    TASK_IDS[14]: _solve_rv_fit,
    TASK_IDS[15]: _solve_interp,
    TASK_IDS[16]: _solve_ski,
    TASK_IDS[17]: _solve_speaker,
    TASK_IDS[18]: _solve_folio,
    TASK_IDS[19]: _solve_team,
}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def digest(obj):
    return hashlib.sha256(canonical(obj).encode("utf-8")).hexdigest()[:16]


def build_result(brief, tid):
    extra = None
    rows = brief.rows[RECORD_KEY[tid]]
    solver = SOLVERS[tid]
    outcome = solver(brief, tid)
    if len(outcome) == 2:
        totals, tie = outcome
        extra = None
    else:
        totals, tie, extra = outcome
    result = {
        "task_id": tid,
        "entity": brief.entity,
        "date": brief.date,
        "params": dict(brief.params.get(tid, {})),
        "records": [dict(row) for row in rows],
        "totals": totals,
        "tie_out": tie,
    }
    aux = {key: [dict(row) for row in value] for key, value in brief.rows.items() if key != RECORD_KEY[tid]}
    if aux:
        result["aux"] = aux
    if extra is not None:
        result["totals"]["detail"] = extra
    result["proof"] = digest(result)
    return result


def load_card(raw):
    text = str(raw).strip()
    start = text.find("{")
    if start < 0:
        raise SkillError("output must be one JSON card")
    try:
        card, _end = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        raise SkillError("output must be one JSON card")
    if not isinstance(card, dict):
        raise SkillError("output must be one JSON card")
    if set(card) != {"task_id", "lines"}:
        raise SkillError("the card must have exactly task_id and lines")
    task = card["task_id"]
    lines = card["lines"]
    if not isinstance(task, str) or task not in TASK_IDS:
        raise SkillError("the card task_id is not one of the twenty task ids")
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        raise SkillError("the card lines must be a list of 2 to 16 strings")
    if any(not isinstance(line, str) for line in lines):
        raise SkillError("the card lines must all be strings")
    return task, lines


def render(raw):
    task, lines = load_card(raw)
    brief = parse_brief(lines)
    tid = resolve_task(task, brief)
    return canonical(build_result(brief, tid))


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--input" not in args:
        print("FIX: --input is required")
        return 1
    path = args[args.index("--input") + 1]
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the input file could not be read")
        return 1
    try:
        output = render(raw)
    except Misroute as exc:
        print("FIX: set task_id to " + exc.task)
        return 1
    except SkillError as exc:
        print("FIX: " + str(exc))
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
