#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 38

COMPANIES = [
    'Northline Metals', 'Calder Birch Office', 'Fieldstone Transit',
    'Marrow Creek Mills', 'Plover Instrument', 'Redcedar Cabinet',
    'Ostler Freight', 'Kindling Paper Co', 'Westbriar Clinics', 'Sable Hook Marine',
]
FIRST = [
    'Helen', 'Chris', 'Nora', 'Edith', 'Brooks', 'Mina', 'Joel', 'Patrick', 'Leah', 'Owen',
    'Greta', 'Hugo', 'Ida', 'Nell', 'Felix', 'Ada', 'Simon', 'Willa', 'Caleb', 'June',
]
LAST = [
    'Marquette', 'Adelman', 'Pell', 'Quill', 'Langley', 'Callahan', 'Petrov', 'Hargreeve',
    'Keene', 'Solano', 'Drummond', 'Voss', 'Ellery', 'Ibanez', 'Krantz', 'Mori', 'Sutter',
    'Bale', 'Yates', 'Crowe',
]
SS_RATES = ['6.2', '4.2', '5.5', '6.5', '7.5', '3.5', '5', '4.5', '8', '3']
MED_RATES = ['1.45', '1.5', '1.25', '1.75', '2.5', '2.75', '3.5', '1.45']
STATE_RATES = ['3', '4.25', '5.5', '2', '3.75', '6', '1.5', '4.5', '1.25', '8']
BASES = [117000, 128400, 137700, 142800, 147000, 160200, 168600, 176100, 184500]
COUNTS = [2, 3, 2, 2, 1, 4, 2, 3, 2, 3]
STATUS_PLAN = [
    ['single', 'married'],
    ['married', 'single', 'single'],
    ['single', 'married'],
    ['married', 'single'],
    ['married'],
    ['single', 'married', 'single', 'married'],
    ['single', 'married'],
    ['married', 'single', 'married'],
    ['single', 'married'],
    ['single', 'married', 'single'],
]
CUE_WORDS = {
    'single': ['Single', 'single filer'],
    'married': ['Married', 'married filing jointly'],
}
VERBS = ['shows', 'reads', 'lists', 'carries', 'prints', 'records', 'cites', 'gives', 'holds', 'displays']
LABEL_KEYS = [
    'name', 'cue', 'gross', 'ret', 'health', 'ytd', 'union', 'garn',
    'ss', 'base', 'med', 'state', 'lo', 'hi', 's', 'm',
]
LABEL_ROWS = [
    ['Worker', 'W-4 says', 'Week gross wages', 'Savings deferral', 'Cafeteria medical',
     'OASDI wages paid before this week', 'Union checkoff', 'Court writ',
     'Employee OASDI withholding', 'Annual OASDI ceiling', 'Hospital insurance withholding',
     'State wage withholding', 'Bracket lower bound', 'Bracket upper bound',
     'Withholding for Single', 'Withholding for Married'],
    ['Payee', 'Filing phrase', 'Friday gross', 'Deferral percent', 'Section 125 medical',
     'Wages already taxed for OASDI', 'Dues taken', 'Writ taken',
     'OASDI percent on the card', 'Ceiling on the card', 'Medicare percent on the card',
     'State percent on the card', 'Wage band starts', 'Wage band stops before',
     'Single amount on the card', 'Married amount on the card'],
    ['Person on the voucher', 'Status phrase', 'Gross to post', 'Deferral to post', 'Medical to post',
     'OASDI wages already used', 'Checkoff to post', 'Writ to post',
     'OASDI percent for the voucher', 'OASDI ceiling for the voucher', 'Medicare percent for the voucher',
     'State percent for the voucher', 'Band opens', 'Band closes before',
     'Amount if Single', 'Amount if Married'],
    ['Name field', 'Phrase field', 'Gross field', 'Deferral field', 'Medical field',
     'Already paid field', 'Checkoff field', 'Writ field',
     'OASDI field', 'Ceiling field', 'Medicare field', 'State field',
     'Open field', 'Close field', 'Single field', 'Married field'],
    ['Employee', 'Form phrase', 'Pay this week', 'Plan deferral', 'Plan medical',
     'Prior OASDI wages', 'Dues this week', 'Writ this week',
     'OASDI rate on the bulletin', 'Ceiling on the bulletin', 'Medicare rate on the bulletin',
     'State rate on the bulletin', 'From this wage', 'Before this wage',
     'Bulletin column Single', 'Bulletin column Married'],
    ['Staff name', 'Tax phrase', 'Gross on the sheet', 'Deferral on the sheet', 'Medical on the sheet',
     'Prior OASDI on the sheet', 'Dues on the sheet', 'Writ on the sheet',
     'Sheet OASDI percent', 'Sheet OASDI ceiling', 'Sheet medicare percent', 'Sheet state percent',
     'Sheet band floor', 'Sheet band cap', 'Sheet column Single', 'Sheet column Married'],
    ['Line name', 'Line phrase', 'Line gross', 'Line deferral', 'Line medical',
     'Line prior OASDI', 'Line dues', 'Line writ',
     'Close OASDI percent', 'Close OASDI ceiling', 'Close medicare percent', 'Close state percent',
     'Close band from', 'Close band until', 'Close column Single', 'Close column Married'],
    ['Card name', 'Card phrase', 'Card gross', 'Card deferral', 'Card medical',
     'Card prior OASDI', 'Card dues', 'Card writ',
     'Card OASDI percent', 'Card OASDI ceiling', 'Card medicare percent', 'Card state percent',
     'Card floor', 'Card cap', 'Card Single withholding', 'Card Married withholding'],
    ['Dump name', 'Dump phrase', 'Dumped gross', 'Dumped deferral', 'Dumped medical',
     'Dumped prior OASDI', 'Dumped dues', 'Dumped writ',
     'Dumped OASDI percent', 'Dumped OASDI ceiling', 'Dumped medicare percent', 'Dumped state percent',
     'Dumped floor', 'Dumped cap', 'Dumped Single withholding', 'Dumped Married withholding'],
    ['Certified name', 'Certified phrase', 'Certified gross', 'Certified deferral', 'Certified medical',
     'Certified prior OASDI', 'Certified dues', 'Certified writ',
     'Certified OASDI percent', 'Certified OASDI ceiling', 'Certified medicare percent',
     'Certified state percent', 'Certified floor', 'Certified cap',
     'Certified Single withholding', 'Certified Married withholding'],
]
LABELS = [dict(zip(LABEL_KEYS, row)) for row in LABEL_ROWS]
EMP_ORDERS = [
    ['name', 'cue', 'gross', 'ret', 'health', 'ytd', 'union', 'garn'],
    ['garn', 'union', 'ytd', 'health', 'ret', 'gross', 'cue', 'name'],
    ['ytd', 'name', 'garn', 'cue', 'union', 'health', 'gross', 'ret'],
    ['cue', 'name', 'ret', 'garn', 'gross', 'ytd', 'health', 'union'],
    ['name', 'ytd', 'cue', 'garn', 'union', 'ret', 'health', 'gross'],
    ['health', 'union', 'garn', 'ret', 'ytd', 'gross', 'name', 'cue'],
    ['garn', 'name', 'cue', 'gross', 'health', 'ytd', 'ret', 'union'],
    ['union', 'health', 'name', 'ytd', 'cue', 'garn', 'ret', 'gross'],
    ['ret', 'gross', 'ytd', 'union', 'name', 'health', 'cue', 'garn'],
    ['cue', 'garn', 'ytd', 'ret', 'name', 'union', 'gross', 'health'],
]
RATE_ORDERS = [
    ['ss', 'base', 'med', 'state'],
    ['state', 'med', 'base', 'ss'],
    ['base', 'state', 'ss', 'med'],
    ['med', 'ss', 'state', 'base'],
    ['ss', 'med', 'state', 'base'],
    ['state', 'ss', 'med', 'base'],
    ['base', 'med', 'ss', 'state'],
    ['med', 'base', 'state', 'ss'],
    ['ss', 'state', 'base', 'med'],
    ['state', 'base', 'med', 'ss'],
]
BR_ORDERS = [
    ['lo', 'hi', 's', 'm'],
    ['m', 's', 'hi', 'lo'],
    ['s', 'm', 'lo', 'hi'],
    ['hi', 'lo', 'm', 's'],
    ['lo', 's', 'hi', 'm'],
    ['m', 'hi', 's', 'lo'],
    ['s', 'lo', 'm', 'hi'],
    ['hi', 'm', 'lo', 's'],
    ['lo', 'm', 'hi', 's'],
    ['m', 'lo', 's', 'hi'],
]
EMP_SEPS = [' | ', ' ~ ', ' // ', ' ~ ', '\n', ' -- ', ' | ', '\n', ' * ', ' ; ']
BR_SEPS = [' | ', ' ~ ', ' // ', ' -- ', ' / ', ' * ', ' ; ', ' ~ ', ' -- ', ' | ']
WEEKS = [
    'Week ending the second Friday of March',
    'Week ending the third Friday of April',
    'Week ending the first Friday of May',
    'Week ending the last Friday of June',
    'Week ending the second Friday of July',
    'Week ending the third Friday of August',
    'Week ending the first Friday of September',
    'Week ending the last Friday of October',
    'Week ending the second Friday of November',
    'Week ending the third Friday of December',
]
HEADS = [
    'ROUTING SLIP for the east dock reprint\n{week}\nShop named on the masthead is {company}.\nCompute all payroll deductions for this weekly pay, withhold each one from gross wages to reach net pay, and account for the withheld liabilities, the employer OASDI match, the employer medicare match, and the federal deposit.',
    'MEMO from the payroll desk to the treasurer\n{week}\nSubject weekly pay for {company}.\nPlease compute all payroll deductions on the roster below, withhold each one before direct deposit so net pay is what remains, and account for the employee liabilities plus the employer share of OASDI and medicare in the federal deposit.',
    'JOURNAL VOUCHER pulled back once and retyped\n{week}\nEmployer on the voucher is {company}.\nThis voucher is to compute, withhold, and account for all payroll deductions, then post net pay, the employer match, and the federal deposit.',
    'CODEBOOK AND RAW PAY FILE\n{week}\nEmployer header on the file is {company}.\nAfter you read the tilde rows, compute all payroll deductions, withhold them from gross wages to reach net pay, and account for them, including both employer payroll-tax matches and the federal deposit.',
    'MANILA FOLDER for one worker, coffee ring on the corner\n{week}\nEmployer typed on the tab is {company}.\nCompute all payroll deductions, withhold them from gross wages to reach net pay, and account for the deposit and the employer match.',
    'LIABILITY LEDGER the bookkeeper asked for\n{week}\nShop on the sheet is {company}.\nWithhold all payroll deductions and account for them on the liability lines. Compute each figure from the cards before you post net pay, the federal deposit, and the employer match.',
    'PAYROLL CLOSE CHECKLIST left open for the controller\n{week}\nEmployer on the close sheet is {company}.\nClose steps: compute all payroll deductions, withhold each from gross pay to reach net pay, and account for the withheld totals, the employer OASDI match, the employer medicare match, and the federal deposit.',
    'INDEX CARDS rubber-banded in the order printed here\n{week}\nEmployer written on the band is {company}.\nThe cards are the source. Compute all payroll deductions from them, withhold the amounts to reach net pay, and account for the liabilities plus the employer match and the federal deposit.',
    'TIMEKEEPING EXPORT plus the bracket card from the tax drawer\n{week}\nEmployer on the export is {company}.\nCompute all payroll deductions, withhold them to reach net pay, and account for the result, the employer match, and the federal deposit before releasing pay. Night shift differential is not in this packet.',
    'CONTROLLER CERTIFICATION for the payroll liabilities file\n{week}\nEmployer certified on this copy is {company}.\nI will compute, withhold, and account for all payroll deductions on the schedules, reach net pay, and include the employer OASDI and medicare match and the federal deposit due.',
]
METHODS = [
    'Federal income tax comes from the bracket card on federal taxable wages, which are gross wages minus the savings deferral minus cafeteria medical. OASDI and hospital insurance use gross wages minus cafeteria medical only. OASDI is limited by the annual ceiling minus wages already paid. Hospital insurance has no ceiling. State withholding uses federal taxable wages. Also withhold the deferral, cafeteria medical, union checkoff, and court writ.',
    'Do not look up gross wages on the bracket card. Subtract the deferral and cafeteria medical first. For OASDI, subtract cafeteria medical only and stop where the ceiling leaves no room. Hospital insurance ignores the ceiling. State tax follows federal taxable wages. Withhold the deferral, medical, dues, and writ as well.',
    'The voucher needs the bracket amount for the worker filing phrase, taken from federal taxable wages. OASDI stops where the ceiling leaves no room. Hospital insurance does not. State tax follows federal taxable wages. Post the deferral, medical, checkoff, and writ as withheld amounts too.',
    'Codebook note: bracket lookup uses federal taxable wages. OASDI uses wages after cafeteria medical and the ceiling. Hospital insurance uses those wages with no ceiling. State withholding uses federal taxable wages. The deferral, medical, checkoff, and writ are withheld too. Field order on each data line follows the labels.',
    'Folder note: one bracket amount, from federal taxable wages. OASDI room is the ceiling minus wages already paid. Hospital insurance has no room limit. State tax follows federal taxable wages. Withhold the plan deferral, plan medical, dues, and writ.',
    'Posting note: federal income tax is the bracket figure on federal taxable wages. OASDI is limited by the ceiling. Hospital insurance is not. State tax follows federal taxable wages. Then withhold deferral, cafeteria medical, checkoff, and writ. The employer match equals the OASDI withheld and the medicare withheld. The federal deposit is federal income tax withheld plus both the employee share and the employer share of OASDI and of medicare.',
    'Close note: zero is a real amount when the bracket or the ceiling says so. Federal income tax follows the bracket card on federal taxable wages. OASDI stops at the ceiling. Hospital insurance does not. State tax follows federal taxable wages. Withhold deferral, medical, dues, and writ even when one of them is zero.',
    'Card note: federal taxable wages drive the bracket and the state withholding. OASDI wages are gross minus cafeteria medical, limited by the ceiling. Hospital insurance uses those wages with no ceiling. Keep the card order.',
    'Export note: the bracket card is not applied to gross wages. Use federal taxable wages. OASDI is capped by the ceiling minus wages already paid. Hospital insurance is not capped. State withholding follows federal taxable wages. Deferral, medical, dues, and writ are withheld too.',
    'Schedule note: compute federal income tax from the bracket, OASDI with the ceiling, hospital insurance without a ceiling, and state tax on federal taxable wages. Withhold deferral, cafeteria medical, checkoff, and writ too. Account for the employer match and the federal deposit with the employee amounts.',
]
TAILS = [
    'Direct deposit waits on the controller signature. The shop steward left the dues tape on the spike. Post every withheld amount for {company}, the employer match, and the federal deposit. The jammed copy is void.',
    'Scratch column stays blank. Account for the liabilities of {company} after net pay is withheld. This is the second note today.',
    'Names were mistyped on the first pull. This corrected packet is the one to post for {company}. Net pay is gross wages minus every deduction you computed and withheld.',
    'The file was dumped twice. Use the tilde rows, not the scratch tab. Liabilities for {company} include every withheld amount, both employer matches, and the federal deposit.',
    'Figures below the coffee ring are the ones to pay for {company}. Net pay is what remains after you withhold every deduction.',
    'Four people are on the shop floor this week at {company}. The bookkeeper wants the liability posting, not a summary sentence.',
    'Boxes stay empty on purpose. {company} does not release pay until the deposit and the employer match are on the close sheet.',
    'Do not resort the workers. {company} posts the cards in the banded order, then the employer match and the federal deposit.',
    'Release pay for {company} only after net pay, the employer match, and the federal deposit are on the tape.',
    'Sign for {company} after the withheld liabilities, the employer match, and the federal deposit are posted. Worker order on the schedules is the posting order.',
]
RATE_TITLES = [
    'RATE CARD tacked to the weekly packet',
    'CARD the payroll desk copied onto the memo',
    'RATE BLOCK for the voucher',
    'RATE LINES the codebook points at',
    'BULLETIN pinned inside the folder',
    'RATE STRIP across the top of the ledger',
    'RATES the clerk already copied onto the checklist',
    'RATE CARD sitting under the rubber band',
    'RATE STRIP printed under the export header',
    'SCHEDULE B rates the controller certifies',
]
BR_TITLES = [
    'WEEKLY BRACKET CARD for federal income tax',
    'BRACKET CARD from the tax drawer',
    'BRACKET GRID to stamp on the voucher',
    'BRACKET ROWS after the codebook',
    'WEEKLY BRACKET clipped to the bulletin',
    'BRACKET GRID the ledger cites',
    'BRACKET LINES still open on the checklist',
    'BRACKET CARD behind the worker cards',
    'BRACKET CARD that came out of the tax drawer with the export',
    'SCHEDULE A weekly bracket certified with the packet',
]
EMP_TITLES = [
    'REGISTER ROWS in pay order',
    'ROSTER the treasurer asked for, top to bottom',
    'VOUCHER LINES in the order they post',
    'DATA LINES, one worker per line, tilde between fields',
    'FOLDER CONTENTS for the only worker',
    'LEDGER DETAIL in shop order',
    'CHECKLIST ROWS left open on purpose',
    'INDEX CARDS in the banded order',
    'TIME EXPORT rows as dumped',
    'SCHEDULE C workers in listed order',
]
SECTION_ORDERS = [
    ['head', 'method', 'rates', 'brackets', 'emps', 'tail'],
    ['head', 'emps', 'method', 'tail', 'rates', 'brackets'],
    ['head', 'brackets', 'method', 'emps', 'rates', 'tail'],
    ['head', 'method', 'tail', 'emps', 'rates', 'brackets'],
    ['head', 'rates', 'emps', 'method', 'brackets', 'tail'],
    ['head', 'emps', 'brackets', 'method', 'tail', 'rates'],
    ['head', 'method', 'rates', 'tail', 'emps', 'brackets'],
    ['head', 'brackets', 'rates', 'method', 'emps', 'tail'],
    ['head', 'emps', 'rates', 'method', 'tail', 'brackets'],
    ['head', 'tail', 'method', 'brackets', 'rates', 'emps'],
]
EXTRA = [
    'alpha', 'bravo', 'cedar', 'delta', 'echo', 'foxtrot', 'ginger', 'hazel',
    'indigo', 'juniper', 'kelp', 'linen', 'maple', 'noble', 'olive', 'poplar',
]


class Stream:
    def __init__(self, seed, row):
        self.seed = seed
        self.n = row * 300

    def bits(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest, 'big')

    def pick(self, seq):
        return seq[self.bits() % len(seq)]

    def irand(self, lo, hi):
        return lo + self.bits() % (hi - lo + 1)


def num_from(text):
    value = json.loads(text)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def money(value):
    neg = value < 0
    if neg:
        value = -value
    if isinstance(value, int):
        text = str(value) + '.00'
    else:
        raw = str(value)
        if '.' not in raw:
            text = raw + '.00'
        else:
            whole, frac = raw.split('.')
            text = whole + '.' + (frac + '00')[:2]
    whole, frac = text.split('.')
    body = f'{int(whole):,}' + '.' + frac
    if neg:
        return '-' + '$' + body
    return '$' + body


def percent(value, words):
    token = str(value)
    if words:
        return token + ' percent'
    return token + '%'


def knots_for(stream, slot):
    if slot == 2:
        return [0, 700, 1600, 2400, 12000]
    if slot == 6:
        return [0, 500, 1000, 1800, 2600, 12000]
    if slot == 8:
        return [0, 900, 1500, 2000, 12000]
    edges = [0]
    cursor = 0
    steps = stream.irand(4, 6)
    for _ in range(steps):
        cursor += stream.irand(450, 800)
        edges.append(cursor)
    edges.append(12000)
    return edges


def make_table(stream, knots):
    rows = []
    single = 0
    married = 0
    for index in range(len(knots) - 1):
        if index:
            single += stream.irand(15, 40)
            married += stream.irand(8, 24)
            if married > single:
                married = single - stream.irand(1, min(8, single))
        rows.append({
            'at_least': knots[index],
            'less_than': knots[index + 1],
            'single': single,
            'married': married,
        })
    return rows


def take_names(stream, count):
    names = []
    guard = 0
    while len(names) < count and guard < 60:
        guard += 1
        name = stream.pick(FIRST) + ' ' + stream.pick(LAST)
        if name not in names:
            names.append(name)
    while len(names) < count:
        names.append(FIRST[len(names)] + ' ' + LAST[len(names)] + ' Rex')
    return names


def random_emp(stream, name, status):
    gross = stream.irand(800, 2700)
    ret = num_from(stream.pick(['0', '3', '4', '5', '6', '8', '10', '4.5', '7.5']))
    health = stream.irand(0, 160)
    ytd = stream.pick([0, 8500, 24000, 61000, 93000])
    union = stream.pick([0, 8, 11, 14, 18])
    garn = stream.pick([0, 0, 25, 60, 90, 140])
    return {
        'name': name,
        'filing_status': status,
        'gross_pay': gross,
        'retirement_percent': ret,
        'health_premium': health,
        'ytd_social_security_wages': ytd,
        'union_dues': union,
        'garnishment': garn,
    }


def apply_edges(slot, emps, base):
    if slot == 0:
        emps[0]['ytd_social_security_wages'] = base + 2500
        emps[0]['garnishment'] = 95
        emps[0]['union_dues'] = 14
        emps[1]['ytd_social_security_wages'] = 18000
    elif slot == 1:
        emps[0]['gross_pay'] = 2300
        emps[0]['retirement_percent'] = 5
        emps[0]['health_premium'] = 75
        emps[0]['ytd_social_security_wages'] = base - 420
        emps[1]['ytd_social_security_wages'] = 9600
        emps[2]['ytd_social_security_wages'] = 41000
    elif slot == 2:
        emps[0]['gross_pay'] = 1600
        emps[0]['retirement_percent'] = 0
        emps[0]['health_premium'] = 0
        emps[0]['ytd_social_security_wages'] = 27000
        emps[1]['ytd_social_security_wages'] = 12000
    elif slot == 3:
        emps[0]['retirement_percent'] = 0
        emps[0]['health_premium'] = 0
        emps[0]['union_dues'] = 0
        emps[0]['garnishment'] = 0
        emps[0]['ytd_social_security_wages'] = 33000
        emps[1]['retirement_percent'] = 6
        emps[1]['health_premium'] = 48
        emps[1]['union_dues'] = 16
        emps[1]['garnishment'] = 110
        emps[1]['ytd_social_security_wages'] = base + 800
        if emps[1]['gross_pay'] < 900:
            emps[1]['gross_pay'] = 1540
    elif slot == 4:
        emps[0]['gross_pay'] = 2100
        emps[0]['retirement_percent'] = num_from('4.5')
        emps[0]['health_premium'] = 60
        emps[0]['ytd_social_security_wages'] = base - 275
        emps[0]['union_dues'] = 18
        emps[0]['garnishment'] = 0
    elif slot == 5:
        emps[0]['ytd_social_security_wages'] = 15000
        emps[1]['gross_pay'] = 2000
        emps[1]['retirement_percent'] = 4
        emps[1]['health_premium'] = 40
        emps[1]['ytd_social_security_wages'] = base - 600
        emps[2]['ytd_social_security_wages'] = base
        emps[3]['ytd_social_security_wages'] = 0
        emps[3]['garnishment'] = 75
    elif slot == 6:
        emps[0]['gross_pay'] = 320
        emps[0]['retirement_percent'] = 0
        emps[0]['health_premium'] = 0
        emps[0]['union_dues'] = 0
        emps[0]['garnishment'] = 0
        emps[0]['ytd_social_security_wages'] = 6400
        emps[1]['ytd_social_security_wages'] = 52000
        emps[1]['retirement_percent'] = 8
    elif slot == 7:
        emps[0]['gross_pay'] = 900
        emps[0]['retirement_percent'] = 0
        emps[0]['health_premium'] = 30
        emps[0]['union_dues'] = 10
        emps[0]['garnishment'] = 1100
        emps[0]['ytd_social_security_wages'] = 44000
        emps[1]['health_premium'] = 0
        emps[1]['retirement_percent'] = 10
        emps[1]['union_dues'] = 0
        emps[1]['ytd_social_security_wages'] = 8000
        if emps[1]['gross_pay'] < 1000:
            emps[1]['gross_pay'] = 1750
        emps[2]['ytd_social_security_wages'] = base + 12000
    elif slot == 8:
        emps[0]['gross_pay'] = 2200
        emps[0]['retirement_percent'] = 10
        emps[0]['health_premium'] = 600
        emps[0]['ytd_social_security_wages'] = 36000
        emps[0]['union_dues'] = 15
        emps[0]['garnishment'] = 0
        emps[1]['ytd_social_security_wages'] = 20000
    elif slot == 9:
        emps[0]['gross_pay'] = 2500
        emps[0]['retirement_percent'] = num_from('7.5')
        emps[0]['health_premium'] = 90
        emps[0]['ytd_social_security_wages'] = base - 180
        emps[0]['union_dues'] = 20
        emps[0]['garnishment'] = 55
        emps[1]['ytd_social_security_wages'] = base
        emps[1]['garnishment'] = 40
        emps[2]['ytd_social_security_wages'] = 500
        emps[2]['health_premium'] = 0
        emps[2]['retirement_percent'] = 3
    for emp in emps:
        if emp['health_premium'] >= emp['gross_pay']:
            emp['health_premium'] = 0
        if emp['ytd_social_security_wages'] < 0:
            emp['ytd_social_security_wages'] = 0


def distinct_rates(ss, med, state, slot):
    if str(med) == str(ss):
        med = num_from('1.25')
        if str(med) == str(ss):
            med = num_from('2.75')
    if slot == 6:
        state = 0
    elif str(state) == str(ss) or str(state) == str(med):
        state = 2
        if state == ss or state == med:
            state = 8
    return ss, med, state


def build(seed, index):
    stream = Stream(seed, index)
    slot = index % 10
    company = COMPANIES[(stream.irand(0, 999) + slot) % len(COMPANIES)]
    ss = num_from(SS_RATES[(stream.irand(0, 999) + slot) % len(SS_RATES)])
    med = num_from(MED_RATES[(stream.irand(0, 999) + slot * 3) % len(MED_RATES)])
    state = num_from(STATE_RATES[(stream.irand(0, 999) + slot * 5) % len(STATE_RATES)])
    ss, med, state = distinct_rates(ss, med, state, slot)
    base = BASES[(stream.irand(0, 999) + slot) % len(BASES)]
    table = make_table(stream, knots_for(stream, slot))
    names = take_names(stream, COUNTS[slot])
    emps = []
    for name, status in zip(names, STATUS_PLAN[slot]):
        emps.append(random_emp(stream, name, status))
    apply_edges(slot, emps, base)
    facts = {
        'company': company,
        'social_security_rate': ss,
        'social_security_wage_base': base,
        'medicare_rate': med,
        'state_tax_rate': state,
        'wage_table': table,
        'employees': emps,
    }
    cues = []
    for n, emp in enumerate(emps):
        cues.append(CUE_WORDS[emp['filing_status']][(slot + n) % 2])
    return facts, cues


def block_rates(facts, labels, verb, order, words):
    bits = {
        'ss': labels['ss'] + ' ' + verb + ' ' + percent(facts['social_security_rate'], words),
        'base': labels['base'] + ' ' + verb + ' ' + money(facts['social_security_wage_base']),
        'med': labels['med'] + ' ' + verb + ' ' + percent(facts['medicare_rate'], words),
        'state': labels['state'] + ' ' + verb + ' ' + percent(facts['state_tax_rate'], words),
    }
    return '\n'.join(bits[key] for key in order)


def block_brackets(table, labels, verb, order, sep):
    lines = []
    for row in table:
        bits = {
            'lo': labels['lo'] + ' ' + verb + ' ' + money(row['at_least']),
            'hi': labels['hi'] + ' ' + verb + ' ' + money(row['less_than']),
            's': labels['s'] + ' ' + verb + ' ' + money(row['single']),
            'm': labels['m'] + ' ' + verb + ' ' + money(row['married']),
        }
        lines.append(sep.join(bits[key] for key in order))
    return '\n'.join(lines)


def block_emps(emps, cues, labels, verb, order, words, sep):
    records = []
    for emp, cue in zip(emps, cues):
        bits = {
            'name': labels['name'] + ' ' + emp['name'],
            'cue': labels['cue'] + ' ' + cue,
            'gross': labels['gross'] + ' ' + verb + ' ' + money(emp['gross_pay']),
            'ret': labels['ret'] + ' ' + verb + ' ' + percent(emp['retirement_percent'], words),
            'health': labels['health'] + ' ' + verb + ' ' + money(emp['health_premium']),
            'ytd': labels['ytd'] + ' ' + verb + ' ' + money(emp['ytd_social_security_wages']),
            'union': labels['union'] + ' ' + verb + ' ' + money(emp['union_dues']),
            'garn': labels['garn'] + ' ' + verb + ' ' + money(emp['garnishment']),
        }
        records.append(sep.join(bits[key] for key in order))
    if sep == '\n':
        return '\n\n'.join(records)
    return '\n'.join(records)


def render(index, facts, cues):
    slot = index % 10
    company = facts['company']
    verb = VERBS[slot]
    words = slot % 2 == 1
    labels = LABELS[slot]
    parts = {
        'head': HEADS[slot].replace('{week}', WEEKS[slot]).replace('{company}', company),
        'method': METHODS[slot],
        'rates': RATE_TITLES[slot] + '\n' + block_rates(facts, labels, verb, RATE_ORDERS[slot], words),
        'brackets': BR_TITLES[slot] + '\n' + block_brackets(
            facts['wage_table'], labels, verb, BR_ORDERS[slot], BR_SEPS[slot]),
        'emps': EMP_TITLES[slot] + '\n' + block_emps(
            facts['employees'], cues, labels, verb, EMP_ORDERS[slot], words, EMP_SEPS[slot]),
        'tail': TAILS[slot].replace('{company}', company),
    }
    text = '\n\n'.join(parts[key] for key in SECTION_ORDERS[slot])
    if index >= 10:
        text += '\nBatch word ' + EXTRA[index % len(EXTRA)]
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        facts, cues = build(args.seed, index)
        row = {
            'id': f'v-8873-{index:02d}',
            'sample_no': SAMPLE_NO,
            'input': render(index, facts, cues),
            'facts': facts,
        }
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
