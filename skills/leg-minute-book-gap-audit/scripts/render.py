"""Structured audit rules. Monetary inputs and totals use integer cents."""

import argparse
import calendar
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal as D, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 48
ROUTES = {
    "leg-minute-book-gap-audit": ["minute book consent gap", "Minutes", "Events"],
    "leg-mobile-sms-media-audit": ["sms handle hash audit", "Extract", "Threads"],
    "leg-model-card-nist-ai-rmf": ["model card rmf gaps", "Card", "Clauses"],
    "leg-most-favored-termination": ["renewal notice cutoff", "Renewal", "Notices"],
    "leg-msa-header-party-extract": ["msa entity preamble", "Header", "Parties"],
    "leg-mssp-soc-escalation-sla": ["soc triage sla", "Sla", "Severities"],
    "leg-mtls-ca-expiry-inventory": ["cert expiry weak bits", "Inventory", "Certs"],
    "leg-muni-bond-arbitrage-rebate": ["irc rebate yield", "YieldTerms", "Periods"],
    "leg-muni-code-violation-fines": ["cure period daily fine", "Code", "Violations"],
    "leg-muni-court-speedy-trial": ["speedy trial clock", "Docket", "Cases"],
    "leg-muni-lien-payoff-cert": ["lien payoff cert", "Payoff", "Accounts"],
    "leg-muni-procurement-protest": ["bid protest cutoff", "Award", "Postings"],
    "leg-muni-tif-coverage-ratio": ["tif dscr coverage", "Tif", "Funds"],
    "leg-municipal-bail-forfeit-tie": ["bail forfeit ledger", "Bail", "Citations"],
    "leg-municipal-cba-step-pay": ["cba step pay", "CBA", "Employees"],
    "leg-municipal-franchise-fee": ["franchise fee remit", "Ordinance", "Receipts"],
    "leg-municipal-rfp-responsiveness": ["rfp responsiveness check", "Rfp", "Bids"],
    "leg-municipal-tax-abatement-kpi": ["pilot clawback fte", "Pilot", "Years"],
    "leg-mutual-termination-release": [
        "release survival audit",
        "Release",
        "Provisions",
    ],
    "leg-naic-stat-rbc-ratio-calc": ["naic rbc ratio tier", "RBC", "Charges"],
}
day = date.fromisoformat
stamp = datetime.fromisoformat


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def rounded(x, places=0):
    return D(x).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP)


def cents(x):
    return int(rounded(x))


def fields(params, data):
    pairs = [part.strip().split("=", 1) for part in params.split(";")]
    p = dict(pairs)
    rows = [tuple(s.strip() for s in part.split("|")) for part in data.split(";")]
    if (
        len(p) != len(pairs)
        or len({r[0] for r in rows}) != len(rows)
        or any(len(r) != 3 or not all(r) for r in rows)
    ):
        raise ValueError
    return p, rows


def _solve_minute_book(p, rows):
    # Consent references begin with B (board) or S (stockholder).
    need = {"B": int(p["board"]), "S": int(p["stock"])}
    refs = [ref for _, ref, _ in rows]
    out = []
    for i, ref, signed in rows:
        required = need.get(i[0])
        ok = (
            ref[0] == i[0]
            and required is not None
            and refs.count(ref) == 1
            and int(signed) >= required
        )
        out.append(
            dict(consent=ref, required=required, signed=int(signed), executed=ok)
        )
    return out, dict(gaps=[r[0] for r, x in zip(rows, out) if not x["executed"]])


def _solve_sms(p, rows):
    # Each group snapshot carries a sender, roster code and attachment digest.
    media = set(p["media"].split("/"))
    out = []
    for _, phone, attachment in rows:
        roster, digest = attachment.split("/")
        digits = phone.replace("-", "")
        if len(digits) == 10 and digits.isdigit():
            digits = "+1" + digits
        elif len(digits) == 11 and digits.startswith("1"):
            digits = "+" + digits
        handle = digits if re.fullmatch(r"\+[1-9]\d{7,14}", digits) else None
        out.append(
            dict(handle=handle, continuous=roster == p["group"], found=digest in media)
        )
    return out, dict(
        failures=sum(not (x["handle"] and x["continuous"] and x["found"]) for x in out)
    )


def _solve_model_card(p, rows):
    required = set(p["need"].split("/"))
    out = [
        dict(section=k, documented=int(words) >= int(p["min"])) for _, k, words in rows
    ]
    present = {k for x in out if x["documented"] for k in x["section"].split("/")}
    return out, dict(
        missing=sorted(required - present), covered=len(required & present)
    )


def _solve_renewal(p, rows):
    cutoff = day(p["renew"]) - timedelta(days=int(p["days"]))
    out = []
    for _, sent, destination in rows:
        method, address = destination.split("/")
        out.append(
            dict(
                timely=day(sent) <= cutoff,
                method=method == p["via"],
                address=address == p["to"],
            )
        )
    return out, dict(cutoff=str(cutoff), valid=sum(all(x.values()) for x in out))


def _solve_msa(p, rows):
    effective, signed = day(p["effective"]), day(p["signed"])
    out = []
    for ref, name, details in rows:
        jurisdiction, address = details.split("/")
        entity, kind = name.rsplit(" ", 1)
        if not entity or not address or len(jurisdiction) != 2:
            raise ValueError
        out.append(
            dict(
                section=ref,
                name=name,
                type=kind,
                formation=jurisdiction,
                notice=address,
            )
        )
    return out, dict(
        effective=str(effective), execution=str(signed), lag=(signed - effective).days
    )


def _solve_soc(p, rows):
    times = {}
    out = []
    for severity, minutes, owner in rows:
        # A grouped row may cover adjacent priorities with the same SLA.
        for key in severity.split("/"):
            times[key] = int(minutes)
        out.append(
            dict(
                minutes=int(minutes),
                handoff=owner,
                isolate=sorted(set(severity.split("/")) & set(p["auto"].split("/"))),
            )
        )
    values = [times["P" + str(i)] for i in range(1, 5)]
    return out, dict(
        monotonic=values == sorted(values), breach=max(values) > int(p["max"])
    )


def _solve_certs(p, rows):
    out = []
    for host, expiry, profile in rows:
        bits, signature, san = profile.split("/")
        left = (day(expiry) - day(p["asof"])).days
        out.append(
            dict(
                days=left,
                expiring=left < 30,
                weak=int(bits) < int(p["bits"]),
                sha1=signature.upper() == "SHA1",
                mismatch=host != san,
            )
        )
    return out, dict(
        flagged=sum(
            any(x[k] for k in ("expiring", "weak", "sha1", "mismatch")) for x in out
        )
    )


def _solve_rebate(p, rows):
    # Annual compounding, three lots held through the first five-year installment.
    start = day(p["issue"])
    year = start.year + 5
    end = start.replace(
        year=year, day=min(start.day, calendar.monthrange(year, start.month)[1])
    )
    benchmark = (1 + D(p["bond"]) / 100) ** 5
    gains = [
        D(amount) * ((1 + D(rate) / 100) ** 5 - benchmark) for _, amount, rate in rows
    ]
    net = max(D(0), sum(gains))
    return [dict(excess=str(rounded(g, 6))) for g in gains], dict(
        computation=str(end),
        due=str(end + timedelta(days=60)),
        rebate=cents(net),
        installment=cents(net * D("0.9")),
    )


def _solve_fines(p, rows):
    out = []
    for _, served, tier in rows:
        cured, rate = tier.split("/")
        expiry = day(served) + timedelta(days=int(p["cure"]))
        stop = day(p["asof"])
        if cured != "open":
            stop = min(stop, day(cured))
        days = max(0, (stop - expiry).days)
        out.append(dict(expiry=str(expiry), days=days, fine=days * int(rate)))
    return out, dict(lien=sum(x["fine"] for x in out))


def _solve_speedy(p, rows):
    out = []
    for _, start, clock in rows:
        toll, limit = map(int, clock.split("/"))
        elapsed = (day(p["asof"]) - day(start)).days
        if not 0 <= toll <= elapsed or limit not in (60, 90, 180):
            raise ValueError
        out.append(
            dict(
                trigger=p["from"],
                elapsed=elapsed,
                countable=elapsed - toll,
                cutoff=str(day(start) + timedelta(days=toll + limit)),
                over=elapsed - toll > limit,
            )
        )
    return out, dict(overdue=sum(x["over"] for x in out))


def _solve_payoff(p, rows):
    out = []
    for _, principal, detail in rows:
        since, penalty = detail.split("/")
        days = (day(p["close"]) - day(since)).days
        interest = cents(D(principal) * D(p["apr"]) * days / 36500)
        out.append(
            dict(
                days=days,
                interest=interest,
                payoff=int(principal) + int(penalty) + interest,
            )
        )
    return out, dict(total=sum(x["payoff"] for x in out))


def _solve_protest(p, rows):
    out = []
    for i, posted, filed in rows:
        start = stamp(posted)
        cutoff = start + timedelta(days=int(p["days"]))
        debrief = start + timedelta(days=int(p["debrief"]))
        stay = filed != "none" and start <= stamp(filed) <= cutoff
        event = "\r\n".join(
            [
                "BEGIN:VEVENT",
                "UID:" + i + "-" + posted,
                "DTSTAMP:" + start.strftime("%Y%m%dT%H%M%SZ"),
                "DTSTART:" + cutoff.strftime("%Y%m%dT%H%M%SZ"),
                "SUMMARY:Protest " + i,
                "END:VEVENT",
            ]
        )
        out.append(
            dict(
                debrief=debrief.isoformat(),
                cutoff=cutoff.isoformat(),
                stay=stay,
                event=event,
            )
        )
    return out, dict(
        stays=sum(x["stay"] for x in out),
        ics="BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//P90//EN\r\n"
        + "\r\n".join(x["event"] for x in out)
        + "\r\nEND:VCALENDAR\r\n",
    )


def _solve_tif(p, rows):
    out = []
    for _, value, service in rows:
        debt, cost = map(int, service.split("/"))
        increment = cents(max(D(0), D(value) - D(p["base"])) * D(p["levy"]) / 100)
        net = increment - cost
        out.append(
            dict(
                increment=increment,
                net=net,
                dscr=str(rounded(D(net) / debt, 4)),
                covered=net >= D(p["floor"]) * debt,
            )
        )
    return out, dict(breaches=sum(not x["covered"] for x in out))


def _solve_bail(p, rows):
    out = []
    for _, posted, detail in rows:
        fine, cost, forfeit = map(int, detail.split("/"))
        charge = fine + cost + cents(D(fine) * D(p["pct"]) / 100) + forfeit
        retained = min(int(posted), charge)
        out.append(
            dict(
                charge=charge,
                deposit=retained,
                refund=int(posted) - retained,
                balance=charge - retained,
            )
        )
    total = sum(x["deposit"] for x in out)
    return out, dict(total=total, variance=total - int(p["clerk"]))


def _solve_cba(p, rows):
    out = []
    for _, position, work in rows:
        grade, step = position.split("/")
        years, hours, paid = map(int, work.split("/"))
        rate = int(p[grade].split("/")[int(step) - 1])
        bonus = years // 5 * int(p["bonus"])
        earned = cents(
            (rate + bonus) * (min(hours, 40) + D(p["ot"]) * max(0, hours - 40))
        )
        out.append(
            dict(rate=rate, longevity=bonus, earned=earned, adjustment=earned - paid)
        )
    return out, dict(adjustment=sum(x["adjustment"] for x in out))


def _solve_franchise(p, rows):
    out = [dict(eligible=int(g) - int(e)) for _, g, e in rows]
    base = sum(x["eligible"] for x in out)
    fee = cents(D(base) * D(p["pct"]) / 100)
    return out, dict(base=base, fee=fee, variance=fee - int(p["paid"]))


def _solve_rfp(p, rows):
    required = [str(i) for i in range(1, int(p["n"]) + 1)]
    out = []
    for _, received, forms in rows:
        affidavit, bond, *acks = forms.split("/")
        out.append(
            dict(
                timely=stamp(received) <= stamp(p["cut"]),
                signed=affidavit == "Y",
                bond=bond == "Y",
                complete=sorted(acks, key=int) == required,
            )
        )
    return out, dict(responsive=[r[0] for r, x in zip(rows, out) if all(x.values())])


def _solve_pilot(p, rows):
    out = []
    for _, staff, terms in rows:
        wage, abatement = map(D, terms.split("/"))
        short = max(D(0), 1 - D(staff) / D(p["fte"]), 1 - wage / D(p["wage"]))
        out.append(
            dict(
                fte_ok=D(staff) >= D(p["fte"]),
                wage_ok=wage >= D(p["wage"]),
                pct=str(rounded(short * 100, 4)),
                recapture=cents(short * abatement),
            )
        )
    return out, dict(total=sum(x["recapture"] for x in out))


def _solve_release(p, rows):
    out = [dict(section=i, scope=k, survives=v == "Y") for i, k, v in rows]
    return out, dict(
        effective=str(day(p["end"])),
        settlement=int(p["pay"]) - int(p["offset"]),
        mutual=any(x["scope"] == "MutualGeneral" for x in out),
        survival=[x["section"] for x in out if x["survives"]],
    )


def _solve_rbc(p, rows):
    # Rows contain paired aggregate charges C1/C2 and C3/C4.
    out = [dict(squares=D(a) ** 2 + D(b) ** 2) for _, a, b in rows[1:]]
    base = D(rows[0][1]) + D(rows[0][2])
    acl = (base + sum(x["squares"] for x in out).sqrt()) / 2
    ratio = D(p["capital"]) * 100 / acl
    tier = next(
        label
        for limit, label in [
            (200, "none"),
            (150, "company"),
            (100, "regulatory"),
            (70, "authorized"),
            (0, "mandatory"),
        ]
        if ratio >= limit
    )
    return [dict(base=str(base))] + [
        dict(squares=str(x["squares"])) for x in out
    ], dict(
        acl=str(rounded(acl, 6)),
        ratio=str(rounded(ratio, 4)),
        tier=tier,
        floor_ok=ratio >= D(p["floor"]),
    )


SOLVERS = {
    "leg-minute-book-gap-audit": _solve_minute_book,
    "leg-mobile-sms-media-audit": _solve_sms,
    "leg-model-card-nist-ai-rmf": _solve_model_card,
    "leg-most-favored-termination": _solve_renewal,
    "leg-msa-header-party-extract": _solve_msa,
    "leg-mssp-soc-escalation-sla": _solve_soc,
    "leg-mtls-ca-expiry-inventory": _solve_certs,
    "leg-muni-bond-arbitrage-rebate": _solve_rebate,
    "leg-muni-code-violation-fines": _solve_fines,
    "leg-muni-court-speedy-trial": _solve_speedy,
    "leg-muni-lien-payoff-cert": _solve_payoff,
    "leg-muni-procurement-protest": _solve_protest,
    "leg-muni-tif-coverage-ratio": _solve_tif,
    "leg-municipal-bail-forfeit-tie": _solve_bail,
    "leg-municipal-cba-step-pay": _solve_cba,
    "leg-municipal-franchise-fee": _solve_franchise,
    "leg-municipal-rfp-responsiveness": _solve_rfp,
    "leg-municipal-tax-abatement-kpi": _solve_pilot,
    "leg-mutual-termination-release": _solve_release,
    "leg-naic-stat-rbc-ratio-calc": _solve_rbc,
}


def parse(task, lines):
    labels = {
        k.lower(): (tid, j)
        for tid, route in ROUTES.items()
        for j, k in enumerate(route)
    }
    labels.update({tid: (tid, 0) for tid in ROUTES})
    entity = when = ""
    bodies = ["", "", ""]
    last = 0
    for raw in lines:
        for part in raw.splitlines():
            line = re.sub(r"^[-*+•]\s*", "", part.strip()).strip()
            if "<" in line or ">" in line:
                raise ValueError
            if not line:
                continue
            cue = re.sub(r"^task\s*[:=]\s*", "", line, flags=re.I)
            if cue.lower() in labels and labels[cue.lower()][1] == 0:
                owner, _ = labels[cue.lower()]
                if owner != task:
                    raise ValueError("set task_id to " + owner)
                continue
            head = re.fullmatch(
                r"(?:Entity\s*[:=]\s*)?([^|=:]+?)\s*\|\s*(?:(?:Release )?Date\s*[:=]\s*)?(\d{4}-\d\d-\d\d)",
                line,
                re.I,
            )
            if head:
                entity, when = head.groups()
                continue
            match = re.match(r"^([^:=|]+?)\s*[:=]\s*(.+)$", line)
            key, body = (match[1].lower(), match[2]) if match else ("", line)
            if key == "entity":
                entity = body
            elif key in ("date", "release date"):
                when = body
            elif key in labels:
                owner, last = labels[key]
                if owner != task:
                    raise ValueError("set task_id to " + owner)
                if not last or bodies[last]:
                    raise ValueError
                bodies[last] = body
            elif "=" in line or "|" in line:
                last = 2 if "|" in line else 1
                bodies[last] = (
                    bodies[last].rstrip(";, ") + ("; " if bodies[last] else "") + line
                )
            elif last and bodies[last].endswith((",", ";")):
                bodies[last] += line
    if not entity:
        raise ValueError
    return entity, str(day(when)), *fields(*bodies[1:])


def render(card):
    if set(card) != {"task_id", "lines"}:
        raise ValueError
    task = card["task_id"]
    lines = card["lines"]
    if task not in ROUTES or not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        raise ValueError
    entity, when, p, rows = parse(task, lines)
    results, summary = SOLVERS[task](p, rows)
    output = ["Entity: " + entity + " | Date: " + when]
    output.extend(r[0] + "|" + compact(x) for r, x in zip(rows, results, strict=True))
    output.append("summary|" + compact(summary))
    proof = hashlib.sha256(compact([task, p, rows, output]).encode()).hexdigest()[:16]
    return dict(task_id=task, lines=output + ["proof|" + proof])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        print(compact(render(json.loads(Path(args.input).read_text()))))
    except Exception as exc:
        if str(exc).startswith("set task_id to "):
            print("FIX: " + str(exc))
        else:
            print("FIX: copy the complete four lines and match the cue table.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
