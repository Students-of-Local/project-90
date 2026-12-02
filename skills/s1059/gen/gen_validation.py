import argparse
import hashlib
import json
import sys

UTIL = [
    ("Northgate Municipal Water", "Water", "kgal"),
    ("Cedar Valley Electric Co-op", "Electric", "kWh"),
    ("Harborline Gas & Light", "Gas", "therms"),
    ("Pinewood Water District", "Water", "kgal"),
    ("Lakeshore Power Authority", "Electric", "kWh"),
    ("Granite Ridge Gas Works", "Gas", "therms"),
]
TAX = [
    ("Ashford County Treasurer", "property tax"),
    ("Millbrook Tax Collector", "property tax"),
    ("State Revenue Office", "sales tax"),
    ("Fairhaven County Assessor", "property tax"),
    ("District 7 Revenue Bureau", "sales tax"),
]
OTHER = [
    ("Quill & Sable Office Supplies", "supplies"),
    ("Brightpath Janitorial Services", "service"),
    ("Copperfield Equipment Rental", "fee"),
    ("Meridian Software Licensing", "service"),
    ("Vellum Print & Copy", "supplies"),
]
CITIES = ["Northgate", "Cedar Valley", "Millbrook", "Fairhaven", "Ashford",
          "Granite Ridge", "Harborline", "Pinewood"]
STREETS = ["Kestrel Way", "Alder Street", "Mill Road", "Harbor Avenue",
           "Cedar Lane", "Foundry Street", "Quarry Road", "Linden Court"]


def money(c):
    return "${:,}.{:02d}".format(c // 100, c % 100)


def tpl_util(c, v):
    head = "{} {} \u2014 Statement of Account".format(c['city'], c['type'])
    if v == 0:
        return "\n".join([
            head,
            "Service location: {}, {}".format(c['street'], c['city']),
            "Statement date: {}".format(c['stmt']),
            "Billing period: {} to {}".format(c['p1'], c['p2']),
            "Previous balance: {}".format(c['prev']),
            "Meter reading: {} {}".format(c['meter'], c['unit']),
            "",
            "  Base service charges .............. {}".format(c['base']),
            "  {} regulatory adjustment ......... {}".format(c['type'], c['tax']),
            "  Past-due penalty .................. {}".format(c['late']),
            "  Amount payable .................... ____________",
            "",
            "Account reference: {}".format(c['memo']),
            "Payment due: {}".format(c['due']),
            "Remit payment to {}, {}.".format(c['payee'], c['city']),
        ])
    return "\n".join([
        "{} SERVICE INVOICE".format(c['type'].upper()),
        "Issued by {}".format(c['payee']),
        "Location: {}, {}".format(c['street'], c['city']),
        "Service period {} through {}".format(c['p1'], c['p2']),
        "Prior meter {} {}".format(c['meter'], c['unit']),
        "",
        "Charges this cycle:",
        "  Service base ..................... {}".format(c['base']),
        "  {} surcharge ................... {}".format(c['type'], c['tax']),
        "  Late payment fee ................. {}".format(c['late']),
        "",
        "Account {} | due {}".format(c['memo'], c['due']),
    ])


def tpl_tax(c, v):
    if v == 0:
        return "\n".join([
            "{} \u2014 OFFICE OF THE TREASURER".format(c['city'].upper()),
            "Property Tax Notice",
            "Parcel: {}".format(c['memo']),
            "Owner of record: {}".format(c['payee']),
            "Situs: {}, {}".format(c['street'], c['city']),
            "Tax year 2026, installment 1",
            "",
            "  Assessed charge ................. {}".format(c['base']),
            "  {} levy ...................... {}".format(c['kindcue'], c['tax']),
            "  Delinquency charge .............. {}".format(c['late']),
            "",
            "Payment due: {}".format(c['due']),
            "Remit to {}, {}.".format(c['payee'], c['city']),
        ])
    return "\n".join([
        "{} REVENUE \u2014 REMITTANCE".format(c['city'].upper()),
        "Filer: {}".format(c['payee']),
        "Filing reference {}".format(c['memo']),
        "Period ending {}".format(c['p2']),
        "",
        "Taxable base .................... {}".format(c['base']),
        "  {} ...................... {}".format(c['kindcue'], c['tax']),
        "Penalty for late filing ......... {}".format(c['late']),
        "Remit by {}.".format(c['due']),
    ])


def tpl_other(c, v):
    if v == 0:
        return "\n".join([
            c['payee'],
            "INVOICE {}".format(c['memo']),
            "Bill to: Facilities Desk, {}".format(c['city']),
            "Order ref PO-{}".format(c['ponum']),
            "",
            "  Supplies subtotal ............... {}".format(c['base']),
            "  Service {} ................... {}".format(c['kindcue'], c['tax']),
            "  Late charge ..................... {}".format(c['late']),
            "",
            "Terms: payment due {}".format(c['due']),
        ])
    return "\n".join([
        "{} \u2014 SERVICE AGREEMENT BILLING".format(c['payee']),
        "Statement {} for account at {}".format(c['memo'], c['street']),
        "",
        "Line items:",
        "  Recurring service ............... {}".format(c['base']),
        "  {} fee at {} ............... {}".format(c['kindcue'], c['tax'], c['late']),
        "  Prior balance penalty ........... {}".format(c['late']),
        "",
        "Due {}. Please reference {} on the check.".format(c['due'], c['memo']),
    ])


def build(seed, i):
    def d(tag):
        return hashlib.sha256("{}-{}-{}".format(seed, i, tag).encode()).digest()

    kinds = ['utility', 'tax', 'other', 'utility', 'other',
             'tax', 'utility', 'other', 'tax', 'other']
    kind = kinds[i % len(kinds)]

    base_c = 25000 + int.from_bytes(d('base')[:4], 'big') % 7500000

    topts = [(0.0, '0'), (2.5, '2.5'), (3.5, '3.5'), (5.0, '5'),
             (6.25, '6.25'), (7.25, '7.25'), (8.75, '8.75'), (10.0, '10')]
    td = d('tax')
    tax_val, tax_label = topts[td[0] % len(topts)]
    tax_str = tax_label + ('%' if td[1] & 1 else ' percent')

    lopts = [0, 1500, 2500, 4000, 7500]
    late_c = lopts[d('late')[0] % len(lopts)]

    dd = d('due')
    due = "2026-{:02d}-{:02d}".format(1 + dd[0] % 12, 1 + dd[1] % 28)

    memo_num = 10000 + i * 271 + (int.from_bytes(d('memo')[:2], 'big') % 200)

    city = CITIES[d('city')[0] % len(CITIES)]
    street = STREETS[d('street')[0] % len(STREETS)]
    stmt = "2026-{:02d}-{:02d}".format(1 + d('s1')[0] % 12, 1 + d('s2')[0] % 28)
    p1 = "2026-{:02d}-{:02d}".format(1 + d('p1')[0] % 12, 1 + d('p1')[1] % 28)
    p2 = "2026-{:02d}-{:02d}".format(1 + d('p2')[0] % 12, 1 + d('p2')[1] % 28)
    prev = money(5000 + int.from_bytes(d('prev')[:3], 'big') % 400000)
    meter = 100 + int.from_bytes(d('meter')[:3], 'big') % 90000
    ponum = 5000 + int.from_bytes(d('po')[:3], 'big') % 40000
    v = d('var')[0] & 1

    if kind == 'utility':
        name, typ, unit = UTIL[d('payee')[0] % len(UTIL)]
        c = dict(payee=name, type=typ, unit=unit, city=city, street=street,
                 base=money(base_c), tax=tax_str, late=money(late_c), due=due,
                 memo="ACCT-" + str(memo_num), stmt=stmt, p1=p1, p2=p2,
                 prev=prev, meter=meter)
        text = tpl_util(c, v)
    elif kind == 'tax':
        name, cue = TAX[d('payee')[0] % len(TAX)]
        c = dict(payee=name, kindcue=cue, city=city, street=street,
                 base=money(base_c), tax=tax_str, late=money(late_c), due=due,
                 memo="PARCEL-" + str(memo_num), p2=p2)
        text = tpl_tax(c, v)
    else:
        name, cue = OTHER[d('payee')[0] % len(OTHER)]
        c = dict(payee=name, kindcue=cue, city=city, street=street,
                 base=money(base_c), tax=tax_str, late=money(late_c), due=due,
                 memo="INV-" + str(memo_num), ponum=ponum)
        text = tpl_other(c, v)

    facts = {
        "payee": name,
        "payment_kind": kind,
        "base_amount": round(base_c / 100, 2),
        "tax_rate_percent": tax_val,
        "late_fee": round(late_c / 100, 2),
        "due_date": due,
        "memo_ref": c['memo'],
    }
    seedtag = hashlib.sha256(seed.encode()).hexdigest()[:4]
    rid = "v-t1059-{}{:02d}".format(seedtag, i)
    return {"id": rid, "sample_no": 1059, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True, dest='per_task')
    a = ap.parse_args()
    for i in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, i)) + "\n")


if __name__ == '__main__':
    main()
