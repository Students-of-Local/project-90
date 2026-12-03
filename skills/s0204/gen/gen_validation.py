import argparse
import hashlib
import json

CLASSES = ('residential', 'commercial', 'industrial')
CUES = {
    'residential': ('residential', 'single-family'),
    'commercial': ('commercial', 'business'),
    'industrial': ('industrial', 'manufacturing'),
}
CITIES = (
    'Hollow Creek', 'West Marlin', 'Pine Depot', 'Red Clay', 'Oak Siding',
    'Lantern Falls', 'Quarry Bend', 'South Kestrel', 'Elm Crossing', 'North Pellam',
)
STREETS = (
    'Kiln Road', 'Orchard Lane', 'Depot Avenue', 'Siding Court', 'Quarry Road',
    'Lantern Street', 'Creek Way', 'Marlin Drive', 'Pellam Place', 'Clay Boulevard',
)
NOTES = (
    'The radio endpoint was silent, so the dial was copied by hand.',
    'A photo of the dial is clipped behind this sheet.',
    'Sprinklers ran during a freeze and the clerk flagged the page.',
    'The engineering stamp is in blue ink.',
    'A reread was ordered after a leak call.',
    'The route page was damp and the figures were recopied.',
    'Finance asked for this packet before the monthly print.',
    'This is the first full cycle on a tap set last spring.',
    'An irrigation meter is on the property and is listed only as a side line.',
    'The clerk initialed the sheet after checking the ordinance book.',
)
CLERKS = (
    'D. Pell', 'A. Crowe', 'M. Cho', 'S. Hart', 'L. Berg',
    'R. Quinn', 'T. Solis', 'K. Byrne', 'N. Feldman', 'W. Abebe',
)
MONTHS = (
    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
    'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
)
HOLDERS = {
    'residential': (
        'K. Adelman', 'P. Okonkwo', 'L. Breslin', 'S. Yamamoto', 'R. Pell', 'N. Voss',
    ),
    'commercial': (
        'Northwind Bakery', 'Fieldstone Market', 'Glasshouse Printing',
        'Brightloom Studio', 'Harbor Notch Storage', 'Cinder Lane Grocers',
    ),
    'industrial': (
        'Kettle Works', 'Red Clay Castings', 'Quarry Bend Alloys',
        'Elm Crossing Mills', 'Siding Kiln Co', 'Lantern Glass Plant',
    ),
}


def nat(seed, n):
    return int.from_bytes(hashlib.sha256(f'{seed}-{n}'.encode()).digest()[:8], 'big')


class Bag:
    def __init__(self, seed, i):
        self.seed = seed
        self.i = i
        self.k = 0

    def draw(self, lo, hi):
        n = 8000 + self.i * 80 + self.k
        self.k += 1
        return lo + (nat(self.seed, n) % (hi - lo + 1))


def clashes(used, value):
    f = float(value)
    if abs(f - 1000.0) < 1e-6:
        return True
    return any(abs(f - t) < 1e-6 for t in used)


def allocate_int(used, start, step=1):
    v = int(start)
    guard = 0
    while clashes(used, v) and guard < 10000:
        v += step
        guard += 1
    used.append(float(v))
    return v


def allocate_cents(used, start):
    c = int(start)
    guard = 0
    while clashes(used, c / 100.0) and guard < 10000:
        c += 25
        guard += 1
    used.append(float(c) / 100.0)
    return c


def take_day(used, start):
    for offset in range(27):
        v = 2 + ((start + offset - 2) % 27)
        if not clashes(used, v):
            used.append(float(v))
            return v
    used.append(2.0)
    return 2


def plain(cents, commas):
    whole, frac = divmod(int(cents), 100)
    if commas and whole >= 1000:
        return f'{whole:,}.{frac:02d}'
    return f'{whole}.{frac:02d}'


def pretty(cents, commas, dollar):
    body = plain(cents, commas)
    if dollar:
        return '$' + body
    return body + ' dollars'


def show_int(n, commas):
    n = int(n)
    if commas and n >= 1000:
        return f'{n:,}'
    return str(n)


def money_fact(cents):
    whole, frac = divmod(int(cents), 100)
    if frac == 0:
        return whole
    return float(f'{whole}.{frac:02d}')


def letters(seed, i):
    digest = hashlib.sha256(f'{seed}-{4000000 + i}'.encode()).digest()
    alpha = 'abcdefghijklmnopqrstuvwxyz'
    return ''.join(alpha[b % 26] for b in digest[:8])


def pick_gallons(cls, i, bag, used):
    if i % 10 == 0:
        start, step = 0, 1
    elif i % 10 == 1:
        start, step = bag.draw(40, 900), 1
    elif i % 10 == 2:
        hi = 30 if cls == 'residential' else 80 if cls == 'commercial' else 4000
        start, step = bag.draw(2, hi) * 1000, 1000
    elif i % 10 == 5:
        if cls == 'residential':
            start = bag.draw(18000, 42000)
        elif cls == 'commercial':
            start = bag.draw(350000, 900000)
        else:
            start = bag.draw(2500000, 6000000)
        step = 1
    elif cls == 'residential':
        start, step = bag.draw(1200, 32000), 1
    elif cls == 'commercial':
        start, step = bag.draw(9000, 420000), 1
    else:
        start, step = bag.draw(90000, 1800000), 1
    return allocate_int(used, start, step)


def pick_eru(cls, i, bag, used):
    if i % 10 == 3:
        start = 1
    elif i % 10 == 6:
        hi = 28 if cls == 'residential' else 40
        start = bag.draw(14, hi)
    elif cls == 'residential':
        start = bag.draw(1, 3)
    elif cls == 'commercial':
        start = bag.draw(2, 12)
    else:
        start = bag.draw(6, 24)
    return allocate_int(used, start)


def pick_base(cls, i, bag, used):
    if cls == 'residential':
        lo, hi = 800, 5500
    elif cls == 'commercial':
        lo, hi = 2800, 14000
    else:
        lo, hi = 7500, 28000
    start = lo + 25 * bag.draw(0, (hi - lo) // 25)
    if i % 10 == 7:
        start = (start // 100) * 100 + 25
    return allocate_cents(used, start)


def pick_usage(i, bag, used):
    if i % 10 == 4:
        start = 25
    else:
        start = 150 + 25 * bag.draw(0, 56)
    return allocate_cents(used, start)


def pick_cap(cls, bag, used):
    if cls == 'residential':
        lo, hi = 175000, 620000
    elif cls == 'commercial':
        lo, hi = 250000, 980000
    else:
        lo, hi = 420000, 1650000
    start = lo + 25 * bag.draw(0, (hi - lo) // 25)
    return allocate_cents(used, start)


def side_cents(bag):
    raw = bag.draw(200, 2400)
    c = (raw - (raw % 25)) + 13
    return c if c >= 13 else 13


T0 = '''{city} Sanitary District codebook
Environmental compliance billing desk
Packet mark {mark}
{note}
{move}
This codebook and semicolon extract are the source packet for calculating the sewer service charge and the capacity fee.
Holder {holder}. Location {addr}. Account {acct}. Badge {meter}. Clerk {insp}.
Cycle {opened} to {closed}. Ordinance {ord}.
Codebook. A is the account key. B is the category word from the account master. C is metered water gallons for the cycle. D is the monthly base charge in dollars. E is the usage charge in dollars for each 1,000 gallons. F is the capacity fee in dollars for one ERU. G is the number of ERUs. H is the storm drain amount to leave out. I is the trash cart amount to leave out.
Cover transcription of that extract:
Category word .... {cue}
Metered water gallons .... {gal} gal
Voided pass, do not bill .... {voided} gal
Irrigation, leave out .... {irrig} gal
Monthly base charge .... {base}
Usage charge .... {usage} for each 1,000 gallons
Capacity fee .... {cap} for one ERU
Number of ERUs .... {eru}
Storm drain, leave out .... {storm}
Trash cart, leave out .... {trash}
Extract
{acct};{cue};{gal};{basep};{usagep};{capp};{eru};{stormp};{trashp}
'''

T1 = '''{city} Wastewater cycle register
Compliance clerk packet {mark}
{note}
{move}
Billing prints this register to calculate the sewer service charge and the capacity fee.
Holder {holder}. Premises {addr}. Account {acct}. Badge {meter}. Clerk {insp}.
Window {opened} through {closed}. Ordinance {ord}.
Billed metered gallons .... {gal} gal
Ignore the voided first pass .... {voided} gal
Master category word .... {cue}
Engineering ERU total .... {eru}
Tap capacity fee .... {cap} for one ERU
Volume usage charge .... {usage} for each 1,000 gallons
Fixed monthly base charge .... {base}
Hose-bib irrigation, excluded .... {irrig} gal
Storm drain flat, excluded .... {storm}
Trash cart, excluded .... {trash}
'''

T2 = '''{city} Public Works connection certificate
Compliance file {mark}
{note}
{move}
Public works assembled this certificate so finance can calculate the sewer service charge and the capacity fee.
Premises {addr}. Holder {holder}. Account {acct}. Badge {meter}. Clerk {insp}.
Period {opened} to {closed}. Ordinance {ord}.
File category word .... {cue}
Stamped number of ERUs .... {eru}
Clerk tally of metered gallons .... {gal} gal
Thrown-out voided pass .... {voided} gal
Separate irrigation meter, excluded .... {irrig} gal
One-time capacity fee .... {cap} for one ERU
Recurring monthly base charge .... {base}
Schedule usage charge .... {usage} for each 1,000 gallons
Storm drain excluded .... {storm}
Trash cart excluded .... {trash}
'''

T3 = '''{city} Pretreatment crosswalk
Compliance crosswalk {mark}
{note}
{move}
Compliance staff calculate the sewer service charge and the capacity fee from this sampler sheet and the attached ordinance schedule.
Facility {holder}. Site {addr}. Account {acct}. Badge {meter}. Monitor {insp}.
Window {opened} through {closed}. Ordinance {ord}.
Net metered gallons .... {gal} gal
Discarded grab total .... {voided} gal
Cooling water excluded .... {irrig} gal
Sampler category word .... {cue}
Permitted ERU total .... {eru}
Plant capacity fee .... {cap} for one ERU
Flow usage charge .... {usage} for each 1,000 gallons
Standing monthly base charge .... {base}
Storm drain excluded .... {storm}
Trash cart excluded .... {trash}
'''

T4 = '''{city} Utility Board resolution packet
Compliance worksheet {mark}
{note}
{move}
The board packet supplies the figures used to calculate sewer service charges and capacity fees.
Account {acct}. Holder {holder}. Location {addr}. Badge {meter}. Clerk {insp}.
Dates {opened} to {closed}. Ordinance {ord}.
Adopted capacity fee .... {cap} for one ERU
Adopted usage charge .... {usage} for each 1,000 gallons
Adopted monthly base charge .... {base}
Worksheet category word .... {cue}
Worksheet metered gallons .... {gal} gal
Lined-out scratch total .... {voided} gal
Irrigation not on the sewer bill .... {irrig} gal
Worksheet ERU total .... {eru}
Storm drain set aside .... {storm}
Trash cart set aside .... {trash}
'''

T5 = '''{city} Compliance desk memo
Memo {mark}
{note}
{move}
The desk memo gathers the lines needed to calculate the sewer service charge and the capacity fee.
From {insp}. Account {acct}. Holder {holder}. Site {addr}. Badge {meter}.
Cycle {opened} through {closed}. Ordinance {ord}.
Memo category word .... {cue}
Memo ERU total .... {eru}
Ordinance capacity fee .... {cap} for one ERU
Underlined route metered gallons .... {gal} gal
Crossed-out figure, not billable .... {voided} gal
Irrigation gallons to leave out .... {irrig} gal
Ordinance monthly base charge .... {base}
Ordinance usage charge .... {usage} for each 1,000 gallons
Storm drain not in either calculation .... {storm}
Trash cart not in either calculation .... {trash}
'''

T6 = '''{city} Sewer ledger facing pages
Compliance ledger {mark}
{note}
{move}
The ledger pages are the working papers for calculating the sewer service charge and the capacity fee.
Left page, customer card. Name {holder}. Premises {addr}. Account {acct}. Badge {meter}. Clerk {insp}.
Span {opened} to {closed}.
Card margin metered gallons .... {gal} gal
Rejected margin guess .... {voided} gal
Irrigation side line .... {irrig} gal
Card category word .... {cue}
Card monthly base charge .... {base}
Ledger ERU total .... {eru}
Right page, ordinance {ord}.
Ledger usage charge .... {usage} for each 1,000 gallons
Ledger capacity fee .... {cap} for one ERU
Storm drain on the card, excluded .... {storm}
Trash cart on the card, excluded .... {trash}
'''

T7 = '''{city} Billing source form
Compliance source form {mark}
{note}
{move}
This form is filled out when calculating a sewer service charge and a capacity fee. The sections come from the schedule, the meter slip, and the account card.
Account {acct}. Holder {holder}. Address {addr}. Badge {meter}. Clerk {insp}.
Period {opened} to {closed}. Ordinance {ord}.
Section schedule. Listed usage charge .... {usage} for each 1,000 gallons
Listed monthly base charge .... {base}
Listed capacity fee .... {cap} for one ERU
Section meter slip. Circled metered gallons .... {gal} gal
Superseded slip figure .... {voided} gal
Irrigation line excluded .... {irrig} gal
Section account card. Form category word .... {cue}
Form ERU total .... {eru}
Section other charges, excluded. Storm drain .... {storm}
Trash cart .... {trash}
'''

T8 = '''{city} Utility Board workshop minutes
Compliance workshop minutes {mark}
{note}
{move}
Minutes record the figures the clerk will use to calculate the sewer service charge and the capacity fee before the print run.
Account {acct}, holder {holder}, location {addr}, badge {meter}, clerk {insp}, ordinance {ord}.
The span discussed was {opened} to {closed}.
Staff read the following into the record.
Minutes category word .... {cue}
Called-in metered gallons .... {gal} gal
Corrected earlier call .... {voided} gal
Hose bib excluded .... {irrig} gal
Discussed monthly base charge .... {base}
Discussed usage charge .... {usage} for each 1,000 gallons
Discussed capacity fee .... {cap} for one ERU
Minutes ERU total .... {eru}
A storm drain charge was set aside .... {storm}
A trash cart charge was set aside .... {trash}
'''

T9 = '''{city} Route office driver packet
Compliance route packet {mark}
{note}
{move}
The route packet is what billing uses to calculate the sewer service charge and the capacity fee.
Driver {insp}. Account {acct}. Holder {holder}. Stop {addr}. Badge {meter}.
Slip dates {opened} and {closed}. Ordinance {ord}.
Driver-circled metered gallons .... {gal} gal
Scratched-off first note .... {voided} gal
Irrigation the driver was told to ignore .... {irrig} gal
Slip category word .... {cue}
Card monthly base charge .... {base}
Card usage charge .... {usage} for each 1,000 gallons
Card capacity fee .... {cap} for one ERU
Route ERU total .... {eru}
Also on the slip but excluded from both calculations. Storm drain .... {storm}
Trash cart .... {trash}
'''

TEMPLATES = (T0, T1, T2, T3, T4, T5, T6, T7, T8, T9)


def build(seed, i):
    bag = Bag(seed, i)
    used = []
    cls = CLASSES[(nat(seed, 11) + i) % 3]
    cue = CUES[cls][(nat(seed, 12) + i) % 2]
    gal = pick_gallons(cls, i, bag, used)
    eru = pick_eru(cls, i, bag, used)
    base_c = pick_base(cls, i, bag, used)
    use_c = pick_usage(i, bag, used)
    cap_c = pick_cap(cls, bag, used)
    d1 = take_day(used, bag.draw(2, 28))
    d2 = take_day(used, bag.draw(2, 28))
    year = allocate_int(used, 2024 + bag.draw(0, 2))
    mi = bag.draw(0, 11)
    year2 = year
    if mi == 11:
        nxt = year + 1
        if not clashes(used, nxt):
            year2 = nxt
            used.append(float(year2))
    holders = HOLDERS[cls]
    holder = holders[bag.draw(0, len(holders) - 1)]
    city = CITIES[bag.draw(0, len(CITIES) - 1)]
    street = STREETS[bag.draw(0, len(STREETS) - 1)]
    note = NOTES[bag.draw(0, len(NOTES) - 1)]
    insp = CLERKS[bag.draw(0, len(CLERKS) - 1)]
    if gal == 0:
        vstart = bag.draw(180, 900)
    else:
        vstart = gal + bag.draw(120, 2400)
    voided_n = allocate_int(used, vstart)
    irrig_n = allocate_int(used, bag.draw(25, 650))
    addr_n = allocate_int(used, bag.draw(120, 9400))
    ord_n = allocate_int(used, bag.draw(31, 89))
    acct_n = allocate_int(used, bag.draw(100000, 899999))
    meter_n = allocate_int(used, bag.draw(10000, 99999))
    storm_c = side_cents(bag)
    trash_c = side_cents(bag)
    if trash_c == storm_c:
        trash_c += 25
    commas = ((nat(seed, 6000000 + i) + i) % 2) == 0
    dollar = ((nat(seed, 6100000 + i) + i) % 2) == 0
    move = (
        'The meter did not move, and the posted gallons line is the cycle total.'
        if gal == 0
        else 'A reread replaced the voided pass before these lines were posted.'
    )
    fields = {
        'city': city,
        'mark': letters(seed, i),
        'note': note,
        'move': move,
        'holder': holder,
        'addr': f'{addr_n} {street}',
        'acct': f'WQ-{acct_n}',
        'meter': f'M{meter_n}',
        'insp': insp,
        'opened': f'{d1} {MONTHS[mi]} {year}',
        'closed': f'{d2} {MONTHS[(mi + 1) % 12]} {year2}',
        'ord': str(ord_n),
        'cue': cue,
        'gal': show_int(gal, commas),
        'voided': show_int(voided_n, commas),
        'irrig': show_int(irrig_n, commas),
        'base': pretty(base_c, commas, dollar),
        'usage': pretty(use_c, commas, dollar),
        'cap': pretty(cap_c, commas, dollar),
        'eru': str(eru),
        'storm': pretty(storm_c, commas, dollar),
        'trash': pretty(trash_c, commas, dollar),
        'basep': plain(base_c, commas),
        'usagep': plain(use_c, commas),
        'capp': plain(cap_c, commas),
        'stormp': plain(storm_c, commas),
        'trashp': plain(trash_c, commas),
    }
    text = TEMPLATES[i % 10].format(**fields)
    ident = hashlib.sha256(f'{seed}-{3000000 + i}'.encode()).hexdigest()[:6]
    return {
        'id': f'v-204-{i:02d}-{ident}',
        'sample_no': 204,
        'input': text,
        'facts': {
            'customer_class': cls,
            'meter_gallons': gal,
            'base_charge_rate': money_fact(base_c),
            'usage_rate_per_1000': money_fact(use_c),
            'capacity_fee_per_eru': money_fact(cap_c),
            'eru_count': eru,
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build(args.seed, i)))


if __name__ == '__main__':
    main()
