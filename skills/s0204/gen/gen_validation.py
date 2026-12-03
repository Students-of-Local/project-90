import argparse
import hashlib
import json


# Blind cases for preparing sewer service charge and capacity fee data.
# Layouts are source packets, not a single labeled-fact paragraph.

CLASSES = (
    'residential',
    'commercial',
    'industrial',
    'residential',
    'commercial',
    'industrial',
    'residential',
    'commercial',
    'residential',
    'industrial',
)

CUES = {
    'residential': ('residential', 'single-family', 'home'),
    'commercial': ('commercial', 'business'),
    'industrial': ('industrial', 'manufacturing'),
}

PEOPLE = (
    'Lena Vos',
    'Owen Brant',
    'Cara Singh',
    'Ned Alvarez',
    'Priya Holtz',
    'Samir Cole',
    'Edith Marrow',
    'Jonah Peck',
    'Ruth Abebe',
    'Chris Dalton',
    'Marisol Quinn',
    'Peter Lang',
    'Helen Cho',
    'Victor Ames',
    'Grace Ito',
)

REVIEWERS = (
    'Owen Brant',
    'Cara Singh',
    'Ned Alvarez',
    'Priya Holtz',
    'Samir Cole',
    'Edith Marrow',
    'Jonah Peck',
    'Ruth Abebe',
    'Chris Dalton',
    'Lena Vos',
)

DRAWERS = (
    'ash',
    'birch',
    'dune',
    'elm',
    'fern',
    'grove',
    'heath',
    'iris',
    'juniper',
    'kelp',
)

# metered, winter, service rate, base, capacity rate, connection units
BANKS = (
    (
        ('14.5', '8.3', '6.2', '11.4', '850', '1.5'),
        ('17.8', '9.6', '5.4', '13.2', '760', '1.0'),
        ('21.6', '10.4', '7.1', '16.8', '990', '0.8'),
    ),
    (
        ('86.5', '0.0', '5.4', '37', '850', '2.5'),
        ('142.6', '0.0', '4.7', '45', '1200', '3.5'),
        ('67.3', '0.0', '6.8', '28', '640', '1.7'),
    ),
    (
        ('2480', '1360', '4.3', '125', '2100', '8.5'),
        ('3675', '980', '3.9', '210', '1500', '12.5'),
        ('5125', '740', '5.1', '180', '2500', '6.4'),
    ),
    (
        ('11.0', '11.0', '6.7', '19', '735', '0.6'),
        ('7.5', '7.5', '5.8', '16', '880', '1.4'),
        ('15.2', '15.2', '4.6', '22', '690', '0.9'),
    ),
    (
        ('240.8', '33.6', '5.9', '52', '975', '4.2'),
        ('95.4', '12.7', '6.5', '44', '815', '2.8'),
        ('310.2', '28.4', '4.8', '61', '1340', '5.6'),
    ),
    (
        ('640.7', '210.3', '3.6', '88', '1675', '5.0'),
        ('455.2', '98.1', '7.4', '73', '1425', '3.2'),
        ('1288', '76.4', '4.1', '96', '1890', '9.3'),
    ),
    (
        ('2.4', '1.8', '8.9', '9.5', '425', '0.6'),
        ('3.7', '2.2', '7.6', '10.6', '510', '0.7'),
        ('4.4', '3.1', '6.9', '8.7', '390', '1.2'),
    ),
    (
        ('1250', '0.0', '5.7', '110', '990', '7.5'),
        ('860', '0.0', '6.3', '84', '1450', '6.8'),
        ('2140', '0.0', '4.9', '135', '1780', '9.2'),
    ),
    (
        ('5.3', '12.8', '6.6', '15.4', '870', '1.3'),
        ('4.9', '8.6', '5.2', '13.7', '705', '0.9'),
        ('7.2', '13.9', '7.8', '17.1', '960', '1.6'),
    ),
    (
        ('0.0', '486.2', '3.8', '160', '3200', '15.5'),
        ('0.0', '275.4', '4.4', '205', '2800', '11.6'),
        ('0.0', '910.3', '2.9', '240', '4100', '18.7'),
    ),
)

META = (
    {
        'acct': 'HC-44821',
        'street': '14 Larkspur Lane',
        'city': 'Harrow Creek',
        'period': 'March 2026',
        'meter': 'M-55210',
        'route': '12',
        'parcel': '19-4428',
    },
    {
        'acct': 'PB-19034',
        'street': '800 Millrace Road',
        'city': 'Pemberton',
        'period': 'April 2026',
        'meter': 'M-41880',
        'route': '4',
        'parcel': '7-22019',
    },
    {
        'acct': 'WM-66217',
        'street': '22 Cinder Avenue',
        'city': 'Westmill',
        'period': 'May 2026',
        'meter': 'M-90314',
        'route': '7',
        'parcel': '4-11870',
    },
    {
        'acct': 'LK-30558',
        'street': '410 Trestle Street',
        'city': 'Lark',
        'period': 'June 2026',
        'meter': 'M-27645',
        'route': '21',
        'parcel': '8-64021',
    },
    {
        'acct': 'IV-77420',
        'street': '9 Orchard Court',
        'city': 'Ivyford',
        'period': 'July 2026',
        'meter': 'M-66102',
        'route': '15',
        'parcel': '2-50913',
    },
    {
        'acct': 'SB-28119',
        'street': '1550 Foundry Way',
        'city': 'Stonebridge',
        'period': 'August 2026',
        'meter': 'M-38419',
        'route': '9',
        'parcel': '6-17330',
    },
    {
        'acct': 'FH-91340',
        'street': '77 Bramble Drive',
        'city': 'Fairhaven',
        'period': 'September 2026',
        'meter': 'M-14770',
        'route': '6',
        'parcel': '5-80244',
    },
    {
        'acct': 'CH-55027',
        'street': '300 Wharf Street',
        'city': 'Copper Hollow',
        'period': 'October 2026',
        'meter': 'M-82036',
        'route': '11',
        'parcel': '3-46118',
    },
    {
        'acct': 'NW-83461',
        'street': '18 Cedar Bend',
        'city': 'Northwen',
        'period': 'November 2026',
        'meter': 'M-29551',
        'route': '8',
        'parcel': '1-55702',
    },
    {
        'acct': 'RC-27905',
        'street': '640 Quarry Road',
        'city': 'Redcliff',
        'period': 'December 2026',
        'meter': 'M-73408',
        'route': '14',
        'parcel': '9-39016',
    },
)

FACT_KEYS = (
    'customer_class',
    'metered_kgal',
    'winter_avg_kgal',
    'service_rate',
    'base_charge',
    'capacity_rate',
    'connection_units',
)


def digest(seed, n):
    return hashlib.sha256(f'{seed}-{n}'.encode()).digest()


def pick(seed, n, seq):
    index = int.from_bytes(digest(seed, n)[:4], 'big') % len(seq)
    return seq[index]


def as_num(token):
    value = json.loads(token)
    if json.dumps(value) != token:
        raise RuntimeError('token drift')
    return value


def gallons(token):
    if '.' not in token:
        return str(int(token) * 1000)
    whole, frac = token.split('.')
    if whole == '':
        whole = '0'
    frac = (frac + '000')[:3]
    return str(int(whole + frac))


def phrase_at(text, phrase):
    start = 0
    size = len(phrase)
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ''
        after_at = found + size
        after = text[after_at] if after_at < len(text) else ''
        before_ok = before == '' or not (before.isalnum() or before == '-')
        after_ok = after == '' or not (after.isalnum() or after == '-')
        if before_ok and after_ok:
            return True
        start = found + 1


def token_at(text, token):
    start = 0
    size = len(token)
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ''
        after_at = found + size
        after = text[after_at] if after_at < len(text) else ''
        before_ok = before == '' or before not in '0123456789.'
        after_ok = after == '' or after not in '0123456789'
        if before_ok and after_ok:
            return True
        start = found + 1


def wording_key(text):
    chars = []
    in_digits = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                chars.append('0')
            in_digits = True
        else:
            in_digits = False
            chars.append(ch)
    return ' '.join(''.join(chars).split())


def fold_input(text):
    return ' '.join(text.lower().split())


def valid_id(ident):
    if not ident.startswith('v-'):
        return False
    rest = ident[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def doc_workpaper(g):
    return f'''HARROW CREEK SANITARY DISTRICT
Compliance inspection workpaper {g['acct']}
Inspector {g['person']} opened this packet after the {g['period']} cycle at {g['street']}, {g['city']}.
Reviewer {g['reviewer']} logged the visit. Meter {g['meter']} is on route {g['route']}. Parcel {g['parcel']}.
The packet holds source figures for sewer service charges and capacity fees. Totals are left blank.

Account master
Class stamp: {g['cue']}
A hose bib on the side yard was open during the visit. It sits downstream of meter {g['meter']}.

Sewer service charge sources
Posted metered water use for the cycle: {g['m']} thousand gallons.
Route-book difference, kept only as gallons: {g['gal_m']} gallons.
Winter average monthly use from November through February: {g['w']} thousand gallons.
Gallon diary for that winter average: {g['gal_w']} gallons.
Volume rate copied from the rate book: ${g['r']} for each thousand gallons.
Monthly customer charge copied from the same page: ${g['b']}.
A drainage assessment of $3.25 is on the tax bill and is outside the sewer figures.

Capacity fee sources
Tap card equivalent connection units: {g['u']}
Adopted capacity fee for each equivalent unit: ${g['c']}
The tap size matches the original building permit. No upsized connection this cycle.

{g['person']} stopped after copying the source lines. The billing desk calculates sewer service charges and capacity fees from this workpaper.
Filing drawer: {g['drawer']}.'''


def doc_notebook(g):
    return f'''PEMBERTON WASTEWATER UTILITY
Field notebook, account {g['acct']}
{g['person']} walked {g['street']}, {g['city']}, during {g['period']}. Reviewer on the file is {g['reviewer']}.
These notes support sewer service charges and capacity fees. No product was extended in the field.

Capacity fee, copied first from the connection file
Equivalent connection units: {g['u']}
Capacity fee per equivalent unit: ${g['c']}
The tap is on the alley side. Meter size is unchanged. Route {g['route']}. Parcel {g['parcel']}.

Sewer service charge, copied second from the water account
Class entry: {g['cue']}
Meter {g['meter']} metered water use this cycle: {g['m']} thousand gallons.
Winter average monthly use stored on the account card: {g['w']} thousand gallons.
Fixed sewer base: ${g['b']}
Usage rate per thousand gallons: ${g['r']}
Cycle length was 29 days. The interceptor behind the kitchen was cleaned this month. That note is not a billing quantity.

{g['person']} left the money boxes empty for the rate desk.
Filing drawer: {g['drawer']}.'''


def doc_transmittal(g):
    return f'''WESTMILL SEWER AUTHORITY
Connection transmittal {g['acct']}
From {g['person']}, pretreatment desk, to the rate clerk. Reviewer {g['reviewer']}.
Plant address {g['street']}, {g['city']}. Review month {g['period']}.
Ship figures for sewer service charges and capacity fees together. Do not attach an invoice.

Capacity fee from the discharge permit
Adopted capacity fee per unit: ${g['c']}
Equivalent units on the process connection: {g['u']}
Land-use line shows {g['cue']}.
Permit rider 41 leaves the unit count as written. Parcel {g['parcel']}.

Sewer service charge from the water account
Winter average monthly use in the permit folder: {g['w']} thousand gallons.
Meter {g['meter']} posted {g['m']} thousand gallons this cycle.
Raw diary total for the same cycle: {g['gal_m']} gallons.
Fixed monthly base: ${g['b']}
Sewer commodity rate: ${g['r']} per thousand gallons.
Reading route {g['route']}. The cycle covered 30 days. One batch tank was dumped each shift. Flow metering stayed on the water meter above.

{g['person']} prepared the source figures only.
Filing drawer: {g['drawer']}.'''


def doc_codebook(g):
    return f'''LARK MUNICIPAL SEWER
Codebook and extract {g['acct']}
{g['person']} pulled this extract for {g['period']} so the desk can calculate sewer service charges and capacity fees.
Premises {g['street']}, {g['city']}. Reviewer {g['reviewer']}. Meter {g['meter']}.

How to read the row
Columns are separated by a vertical bar.
A account
B class phrase, copied as stored
C metered water use in thousand gallons
D winter average monthly use in thousand gallons
E equivalent connection units
F reading route
G parcel
H day count
I file status
Rates are not in the row. They sit in the memo under it. Column H is a day count, not a volume.

Row
{g['acct']} | {g['cue']} | {g['m']} | {g['w']} | {g['u']} | {g['route']} | {g['parcel']} | 30 | open

Rate memo for this account
Sewer commodity rate: ${g['r']} per thousand gallons.
Base service charge: ${g['b']}.
Capacity fee per equivalent unit: ${g['c']}.
Both water figures are on the row because this account showed the same thousand-gallon posting on the meter and on the winter card. {g['person']} did not choose between them here.
Filing drawer: {g['drawer']}.'''


def doc_resolution(g):
    return f'''IVYFORD WASTEWATER
Billing packet {g['acct']}
Copied by {g['person']} for the {g['period']} cycle. Reviewer {g['reviewer']}.
Premises {g['street']}, {g['city']}. Meter {g['meter']}. Parcel {g['parcel']}. Route {g['route']}.

Lines that enter sewer service charges
Volume rate: ${g['r']} for every thousand gallons.
Fixed monthly base: ${g['b']}.
Customer category entered as {g['cue']}.
Metered consumption posted for the cycle: {g['m']} thousand gallons.
Winter average monthly use recorded on the card: {g['w']} thousand gallons.

Lines that enter capacity fees
Capacity fee assessed per equivalent unit: ${g['c']}.
Connection size in equivalent units: {g['u']}.

Charges on the same parcel that are not sewer
Street light fee $2.15.
Refuse cart fee $27.4.
The cycle has 31 days. {g['person']} assembled the lines and left the products blank.
Filing drawer: {g['drawer']}.'''


def doc_mail(g):
    return f'''To: rate desk
From: {g['person']}
Reviewed by: {g['reviewer']}
Subject: inspection notes for sewer service charges and capacity fees, account {g['acct']}
Site: {g['street']}, {g['city']}
Period: {g['period']}
Meter: {g['meter']}
Route: {g['route']}
Parcel: {g['parcel']}

I walked the plant and pulled the account folder. Please calculate sewer service charges and capacity fees from the notes. I did not multiply any of the lines.

Winter average monthly use in the folder is {g['w']} thousand gallons.
This cycle the meter logged {g['m']} thousand gallons.
The land-use line shows {g['cue']}.
The connection is {g['u']} equivalent units.
Capacity fee on the fee table is ${g['c']} per unit.
Fixed monthly base on the water account is ${g['b']}.
Sewer commodity rate on that account is ${g['r']} per thousand gallons.

The boiler makeup line is tied to the same water meter. I did not split it off. A lab sample fee of $42 is invoiced by the lab and is not a sewer charge. The visit took one afternoon. No overflow was visible at the loading pad.

{g['person']}
Filing drawer: {g['drawer']}.'''


def doc_worksheet(g):
    return f'''FAIRHAVEN UTILITY BILLING
Winter-quarter worksheet {g['acct']}
Prepared by {g['person']} for {g['period']}. Reviewer {g['reviewer']}.
Dwelling at {g['street']}, {g['city']}. Meter {g['meter']}.
The sheet backs sewer service charges and capacity fees. Occupancy was light this cycle, so both water figures are small and still need to be copied.

Upper half
Average monthly use for the winter quarter: {g['w']} thousand gallons.
Meter consumption this cycle: {g['m']} thousand gallons.
Posted class: {g['cue']}
Monthly customer charge: ${g['b']}
Rate per thousand gallons: ${g['r']}

Lower half
Per-unit capacity fee: ${g['c']}
Equivalent units on the original connection: {g['u']}

Route {g['route']}. Parcel {g['parcel']}. The cycle ran 28 days. No pool and no second meter. {g['person']} signed the sheet with the totals left blank.
Filing drawer: {g['drawer']}.'''


def doc_register(g):
    return f'''COPPER HOLLOW SEWER FUND
Account register cut for sewer service charges and capacity fees
Requested by {g['person']} for {g['period']}. Reviewer {g['reviewer']}.
Subject account {g['acct']} at {g['street']}, {g['city']}. Meter {g['meter']}. Parcel {g['parcel']}.

Columns: account, class phrase, metered thousand gallons, winter average thousand gallons, equivalent units, route.
WF-4418 | municipal yard | 22.4 | 6.1 | 1.1 | 3
{g['acct']} | {g['cue']} | {g['m']} | {g['w']} | {g['u']} | {g['route']}
IR-19 | irrigation service | 44.2 | 1.9 | 0.4 | 3

Only the subject row is in this packet. The yard row and the irrigation row explain the neighboring meters and are not the account to bill.

Subject determinants outside the grid
Capacity fee per equivalent unit ${g['c']}
Volume rate ${g['r']} per thousand gallons
Fixed monthly base ${g['b']}

{g['person']} asks the desk to calculate sewer service charges and capacity fees for {g['acct']} only.
Filing drawer: {g['drawer']}.'''


def doc_exception(g):
    return f'''NORTHWEN TREATMENT DIVISION
Billing exception slip {g['acct']}
Clerk {g['person']}. Cycle {g['period']}. Reviewer {g['reviewer']}.
Address {g['street']}, {g['city']}. Meter {g['meter']}. Route {g['route']}. Parcel {g['parcel']}.

The meter finished the cycle under the winter average already posted on the account. This slip covers sewer service charges and capacity fees. It does not carry a result.

Capacity side
Equivalent connection units: {g['u']}
Capacity fee per unit: ${g['c']}

Water side
Winter average monthly use: {g['w']} thousand gallons.
Metered water use: {g['m']} thousand gallons.
Class on the slip: {g['cue']}
Volume rate confirmed in the rate book: ${g['r']} per thousand gallons.
Monthly customer charge confirmed in the rate book: ${g['b']}.

The cycle length is 31 days. A late-notice fee of $5 is being waived and is not a sewer figure.
{g['person']} prepared the slip for the billing desk.
Filing drawer: {g['drawer']}.'''


def doc_affidavit(g):
    return f'''REDCLIFF PUBLIC WORKS
Idle-plant affidavit {g['acct']}
Inspector {g['person']}. Reviewer {g['reviewer']}.
Location {g['street']}, {g['city']}. Period {g['period']}.
Meter {g['meter']}. Route {g['route']}. Parcel {g['parcel']}.

The plant did not run. Fire protection stayed connected, so the connection remains on the capacity roll. These affidavit figures feed sewer service charges and capacity fees.

Water figures
Metered water use this cycle: {g['m']} thousand gallons.
Winter average monthly use from the last operating season: {g['w']} thousand gallons.
Use type on the permit: {g['cue']}
Fixed monthly base: ${g['b']}
Sewer commodity rate: ${g['r']} per thousand gallons.

Connection figures
Capacity fee per equivalent unit: ${g['c']}
Equivalent units of connection capacity: {g['u']}

Operating days this cycle: none out of 31. {g['person']} certified the meter figure and the connection figure. Arithmetic stays with the billing desk.
Filing drawer: {g['drawer']}.'''


DOCS = (
    doc_workpaper,
    doc_notebook,
    doc_transmittal,
    doc_codebook,
    doc_resolution,
    doc_mail,
    doc_worksheet,
    doc_register,
    doc_exception,
    doc_affidavit,
)


def screen(text, cue, tokens):
    for group in CUES.values():
        for phrase in group:
            present = phrase_at(text, phrase)
            if phrase == cue and not present:
                raise RuntimeError('missing cue')
            if phrase != cue and present:
                raise RuntimeError('extra cue')
    for token in tokens:
        if not token_at(text, token):
            raise RuntimeError('missing number')


def build(seed, count):
    rows = []
    for i in range(count):
        slot = i % 10
        cls = CLASSES[slot]
        cue = pick(seed, f'cue-{i}', CUES[cls])
        option = pick(seed, f'vals-{i}', BANKS[slot])
        person = pick(seed, f'person-{i}', PEOPLE)
        reviewer = REVIEWERS[slot]
        if person == reviewer:
            person = PEOPLE[(PEOPLE.index(person) + 1) % len(PEOPLE)]
        metered, winter, rate, base, capacity, units = option
        ctx = {
            'cue': cue,
            'm': metered,
            'w': winter,
            'r': rate,
            'b': base,
            'c': capacity,
            'u': units,
            'gal_m': gallons(metered),
            'gal_w': gallons(winter),
            'person': person,
            'reviewer': reviewer,
            'drawer': DRAWERS[slot],
        }
        ctx.update(META[slot])
        text = DOCS[slot](ctx)
        if i >= 10:
            text += (
                '\nSupplement file '
                + DRAWERS[i % 10]
                + ' '
                + DRAWERS[(i // 10) % 10]
                + ' packet.'
            )
        screen(text, cue, (metered, winter, rate, base, capacity, units))
        facts = {
            'customer_class': cls,
            'metered_kgal': as_num(metered),
            'winter_avg_kgal': as_num(winter),
            'service_rate': as_num(rate),
            'base_charge': as_num(base),
            'capacity_rate': as_num(capacity),
            'connection_units': as_num(units),
        }
        rows.append({
            'id': f'v-t204-{i:02d}',
            'sample_no': 204,
            'input': text,
            'facts': facts,
        })
    return rows


def audit(rows):
    seen_ids = []
    seen_inputs = []
    seen_words = []
    classes = []
    for row in rows:
        if 'expected' in row:
            raise RuntimeError('expected')
        ident = row['id']
        if (not valid_id(ident)) or ident in seen_ids:
            raise RuntimeError('id')
        seen_ids.append(ident)
        if row['sample_no'] != 204:
            raise RuntimeError('sample')
        folded = fold_input(row['input'])
        if folded in seen_inputs:
            raise RuntimeError('input')
        seen_inputs.append(folded)
        seen_words.append(wording_key(row['input']))
        facts = row['facts']
        if tuple(facts.keys()) != FACT_KEYS:
            raise RuntimeError('keys')
        if facts['customer_class'] not in ('residential', 'commercial', 'industrial'):
            raise RuntimeError('class')
        if facts['customer_class'].strip() == '':
            raise RuntimeError('blank')
        classes.append(facts['customer_class'])
        for key in FACT_KEYS[1:]:
            if type(facts[key]) not in (int, float):
                raise RuntimeError('type')
    count = len(rows)
    if count >= 2 and len(set(classes)) < 2:
        raise RuntimeError('variety')
    if count >= 2:
        for key in set(seen_words):
            if seen_words.count(key) * 2 > count:
                raise RuntimeError('wording')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args()
    rows = build(args.seed, args.per_task)
    audit(rows)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
