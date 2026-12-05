#!/usr/bin/env python3
'''Blind validation cases for family s1223, payroll new-hire packets.'''

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1223

FIRSTS = [
    'Maren', 'Caleb', 'Nina', 'Owen', 'Lila', 'Jonas', 'Petra', 'Hugo',
    'Selah', 'Marcus', 'Adele', 'Roman', 'Willa', 'Ellis', 'Nora', 'Seth',
    'Clara', 'Ivan', 'Thea', 'Joel',
]
LASTS = [
    'Voss', 'Pacheco', 'Briggs', 'Okoye', 'Dalton', 'Ferro', 'Adler', 'Kline',
    'Moreau', 'Ibarra', 'Quill', 'Bergstrom', 'Yates', 'Nowak', 'Ellison',
    'Pruitt', 'Langford', 'Herrera', 'Pemberton', 'Sokolov',
]
DEPTS = [
    'Fulfillment Operations', 'Accounts Payable', 'Plant Maintenance',
    'Customer Records', 'Route Dispatch', 'Warehouse Control', 'Clinic Intake',
    'Print Services', 'Field Survey', 'Mail Operations', 'Stores Receiving',
    'Lab Support', 'Fleet Records', 'Member Services', 'Dock Scheduling',
]
TITLES = [
    'Inventory Clerk', 'Payroll Assistant', 'Maintenance Aide', 'Records Technician',
    'Dispatcher', 'Shipping Clerk', 'Intake Specialist', 'Press Operator',
    'Survey Aide', 'Mail Clerk', 'Receiving Clerk', 'Lab Aide', 'Fleet Clerk',
    'Service Clerk', 'Dock Clerk',
]
BANKS = [
    'Harbor Savings Bank', 'Northline Credit Union', 'Cedar Trust Bank',
    'Prairie Mutual Bank', 'Lumen Community Bank', 'Redoak Credit Union',
    'Millwork Savings Bank', 'Cinder Municipal Bank', 'Sable County Bank',
    'Westpier Credit Union', 'Ironwood Savings Bank', 'Lark Federal Credit Union',
    'Pebble Trust Bank', 'Highplain Credit Union', 'Stonegate Savings Bank',
]
PLACES = [
    ('Brookfield', 'OH'), ('Canton', 'OH'), ('Duluth', 'MN'), ('Mesa', 'AZ'),
    ('Reno', 'NV'), ('Akron', 'OH'), ('Provo', 'UT'), ('Pueblo', 'CO'),
    ('Tampa', 'FL'), ('Erie', 'PA'), ('Lansing', 'MI'), ('Fresno', 'CA'),
    ('Toledo', 'OH'), ('Omaha', 'NE'), ('Spokane', 'WA'), ('Dayton', 'OH'),
    ('Greenville', 'SC'), ('Odessa', 'TX'), ('Billings', 'MT'), ('Flagstaff', 'AZ'),
]
STREETS = [
    'Alder', 'Birch', 'Cedar', 'Dunham', 'Elm', 'Fulton', 'Grant', 'Hazel',
    'Ivy', 'Juniper', 'Keene', 'Larch', 'Maple', 'Northrup', 'Oak', 'Pine',
    'Quarry', 'Ridge', 'Sycamore', 'Union',
]
SUFFIXES = [
    'Street', 'Avenue', 'Road', 'Lane', 'Drive', 'Way', 'Boulevard', 'Place',
    'Circle', 'Trail',
]
CLERKS = [
    'R. Pell', 'S. Okada', 'M. Brennan', 'J. Crowe', 'T. Lang', 'K. Duarte',
    'B. Sorrel', 'H. McKay', 'F. Ostrow', 'D. Kimball',
]
HOURLY_RATES = [
    15.25, 16.5, 17.75, 18, 19.5, 21.25, 22.5, 24.5, 26.75, 28, 31.25, 33.5,
    36.75, 38, 41.25, 44.5,
]
SALARY_RATES = [
    31200, 34850, 37600, 41250, 43900, 46750, 51200, 54850, 58600, 62450,
    67100, 71550, 76400, 81250, 86700, 92400,
]
HOURS = {
    ('full-time', 'weekly'): [40],
    ('part-time', 'weekly'): [20, 24, 30],
    ('temporary', 'weekly'): [24, 32, 40],
    ('full-time', 'biweekly'): [72, 80],
    ('part-time', 'biweekly'): [32, 40, 48],
    ('temporary', 'biweekly'): [40, 56, 64],
    ('full-time', 'semimonthly'): [80, 86, 87],
    ('part-time', 'semimonthly'): [40, 48, 64],
    ('temporary', 'semimonthly'): [64, 80, 86],
    ('full-time', 'monthly'): [160, 168, 173],
    ('part-time', 'monthly'): [80, 96, 120],
    ('temporary', 'monthly'): [120, 140, 160],
}
ALLOWANCES = [0, 2, 3, 1, 4, 2, 0, 5, 1, 6]
CUES = {
    'employment_type': {
        'full-time': ['full-time', 'full time', 'FT'],
        'part-time': ['part-time', 'part time', 'PT'],
        'temporary': ['temporary', 'temp', 'seasonal'],
    },
    'pay_method': {
        'hourly': ['hourly', 'per hour', '$/hr'],
        'salary': ['salary', 'annual', 'per year'],
    },
    'pay_frequency': {
        'weekly': ['weekly'],
        'biweekly': ['biweekly', 'every two weeks'],
        'semimonthly': ['semimonthly', 'twice a month'],
        'monthly': ['monthly'],
    },
    'federal_filing_status': {
        'single': ['single'],
        'married': ['married'],
        'head_of_household': ['head of household', 'HOH'],
    },
    'direct_deposit': {
        'yes': ['direct deposit: yes', 'enrolled'],
        'no': ['direct deposit: no', 'paper check'],
    },
}
SPECS = [
    {
        'employment_type': 'full-time', 'employment_cue': 'full-time',
        'pay_method': 'hourly', 'pay_cue': 'hourly',
        'pay_frequency': 'weekly', 'frequency_cue': 'weekly',
        'federal_filing_status': 'single', 'filing_cue': 'single',
        'direct_deposit': 'yes', 'deposit_cue': 'enrolled',
    },
    {
        'employment_type': 'part-time', 'employment_cue': 'part time',
        'pay_method': 'salary', 'pay_cue': 'annual',
        'pay_frequency': 'biweekly', 'frequency_cue': 'every two weeks',
        'federal_filing_status': 'married', 'filing_cue': 'married',
        'direct_deposit': 'no', 'deposit_cue': 'paper check',
    },
    {
        'employment_type': 'temporary', 'employment_cue': 'seasonal',
        'pay_method': 'hourly', 'pay_cue': '$/hr',
        'pay_frequency': 'semimonthly', 'frequency_cue': 'semimonthly',
        'federal_filing_status': 'head_of_household', 'filing_cue': 'HOH',
        'direct_deposit': 'yes', 'deposit_cue': 'direct deposit: yes',
    },
    {
        'employment_type': 'full-time', 'employment_cue': 'FT',
        'pay_method': 'salary', 'pay_cue': 'salary',
        'pay_frequency': 'monthly', 'frequency_cue': 'monthly',
        'federal_filing_status': 'single', 'filing_cue': 'single',
        'direct_deposit': 'no', 'deposit_cue': 'direct deposit: no',
    },
    {
        'employment_type': 'part-time', 'employment_cue': 'PT',
        'pay_method': 'hourly', 'pay_cue': 'per hour',
        'pay_frequency': 'weekly', 'frequency_cue': 'weekly',
        'federal_filing_status': 'married', 'filing_cue': 'married',
        'direct_deposit': 'yes', 'deposit_cue': 'enrolled',
    },
    {
        'employment_type': 'temporary', 'employment_cue': 'temp',
        'pay_method': 'salary', 'pay_cue': 'per year',
        'pay_frequency': 'biweekly', 'frequency_cue': 'biweekly',
        'federal_filing_status': 'head_of_household', 'filing_cue': 'head of household',
        'direct_deposit': 'yes', 'deposit_cue': 'direct deposit: yes',
    },
    {
        'employment_type': 'full-time', 'employment_cue': 'full time',
        'pay_method': 'hourly', 'pay_cue': 'hourly',
        'pay_frequency': 'biweekly', 'frequency_cue': 'biweekly',
        'federal_filing_status': 'single', 'filing_cue': 'single',
        'direct_deposit': 'no', 'deposit_cue': 'paper check',
    },
    {
        'employment_type': 'part-time', 'employment_cue': 'part-time',
        'pay_method': 'hourly', 'pay_cue': '$/hr',
        'pay_frequency': 'semimonthly', 'frequency_cue': 'twice a month',
        'federal_filing_status': 'head_of_household', 'filing_cue': 'HOH',
        'direct_deposit': 'no', 'deposit_cue': 'direct deposit: no',
    },
    {
        'employment_type': 'temporary', 'employment_cue': 'temporary',
        'pay_method': 'hourly', 'pay_cue': 'per hour',
        'pay_frequency': 'monthly', 'frequency_cue': 'monthly',
        'federal_filing_status': 'married', 'filing_cue': 'married',
        'direct_deposit': 'yes', 'deposit_cue': 'enrolled',
    },
    {
        'employment_type': 'full-time', 'employment_cue': 'full-time',
        'pay_method': 'salary', 'pay_cue': 'salary',
        'pay_frequency': 'semimonthly', 'frequency_cue': 'semimonthly',
        'federal_filing_status': 'single', 'filing_cue': 'single',
        'direct_deposit': 'yes', 'deposit_cue': 'direct deposit: yes',
    },
]


def make_rng(seed):
    n = 0

    def rnd():
        nonlocal n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        n += 1
        return int.from_bytes(digest, 'big')

    return rnd


def take(rnd, pool, count):
    items = list(pool)
    picked = []
    while len(picked) < count:
        if not items:
            items = list(pool)
        picked.append(items.pop(rnd() % len(items)))
    return picked


def number_token(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SystemExit('bad number')
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    token = json.dumps(value, allow_nan=False)
    if json.loads(token) != value:
        raise SystemExit('number drift')
    return value, token


def four_digits(raw, leading):
    raw = raw % 10000
    if leading:
        raw = raw % 1000
        if raw == 0:
            raw = 7
        return f'{raw:04d}'
    if raw < 1000:
        raw = raw + 1000
    return f'{raw:04d}'


def five_digits(raw, leading):
    if leading:
        raw = 1000 + (raw % 9000)
        return f'{raw:05d}'
    raw = 10000 + (raw % 90000)
    return str(raw)


def make_address(rnd):
    number = 100 + (rnd() % 9900)
    street = STREETS[rnd() % len(STREETS)]
    suffix = SUFFIXES[rnd() % len(SUFFIXES)]
    return str(number) + ' ' + street + ' ' + suffix


def make_dob(rnd, index):
    year = 1968 + (rnd() % 35)
    month = 1 + (rnd() % 12)
    day = 1 + (rnd() % 28)
    if index % 10 == 2:
        year = 2004
    elif index % 10 == 8:
        year = 1965
    return f'{year:04d}-{month:02d}-{day:02d}'


def make_start(rnd, index):
    month = 1 + (rnd() % 12)
    day = 1 + (rnd() % 28)
    if index % 10 == 0:
        month = 1
        day = 5
    elif index % 10 == 8:
        month = 12
        day = 28
    return f'2026-{month:02d}-{day:02d}'


def draw_ids_and_address(rnd, leading_ssn, leading_acct, leading_zip, dob, start):
    for _attempt in range(60):
        ssn = four_digits(rnd(), leading_ssn)
        acct = four_digits(rnd(), leading_acct)
        postal = five_digits(rnd(), leading_zip)
        addr = make_address(rnd)
        if ssn == acct:
            continue
        if ssn in postal or acct in postal or postal in addr:
            continue
        if ssn in addr or acct in addr:
            continue
        if ssn in dob or ssn in start or acct in dob or acct in start:
            continue
        return ssn, acct, postal, addr
    raise SystemExit('could not draw distinct identifiers')


def pick_hours(rnd, index, employment_type, frequency):
    choices = HOURS[(employment_type, frequency)]
    hours = choices[rnd() % len(choices)]
    if index % 10 == 0:
        hours = 40
    elif index % 10 == 4:
        hours = 20
    elif index % 10 == 7:
        hours = 37.5
    return hours


def pick_rate(rnd, method):
    if method == 'hourly':
        return HOURLY_RATES[rnd() % len(HOURLY_RATES)]
    return SALARY_RATES[rnd() % len(SALARY_RATES)]


def phrase_in(text, phrase):
    if phrase == '':
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        end = i + len(phrase)
        before_ok = i == 0 or not (text[i - 1].isalnum() or text[i - 1] == '_')
        after_ok = end == len(text) or not (text[end].isalnum() or text[end] == '_')
        if before_ok and after_ok:
            return True
        start = i + 1


def is_digits(value, length):
    return isinstance(value, str) and len(value) == length and value.isdigit()


def is_iso_date(value):
    if not isinstance(value, str) or len(value) != 10:
        return False
    if value[4] != '-' or value[7] != '-':
        return False
    return value[0:4].isdigit() and value[5:7].isdigit() and value[8:10].isdigit()


def check_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def check_row(text, facts, spec):
    if set(facts) != {'employee', 'employment', 'pay', 'tax_setup', 'bank'}:
        raise SystemExit('facts keys')
    employee = facts['employee']
    employment = facts['employment']
    pay = facts['pay']
    tax = facts['tax_setup']
    bank = facts['bank']
    if set(employee) != {
        'full_name', 'ssn_last4', 'date_of_birth', 'address_line', 'city', 'state', 'postal_code',
    }:
        raise SystemExit('employee keys')
    if set(employment) != {'start_date', 'department', 'job_title', 'employment_type'}:
        raise SystemExit('employment keys')
    if set(pay) != {'pay_method', 'pay_rate', 'pay_frequency', 'standard_hours'}:
        raise SystemExit('pay keys')
    if set(tax) != {'federal_filing_status', 'federal_allowances'}:
        raise SystemExit('tax keys')
    if set(bank) != {'bank_name', 'account_last4', 'direct_deposit'}:
        raise SystemExit('bank keys')
    if not is_digits(employee['ssn_last4'], 4) or not is_digits(employee['postal_code'], 5):
        raise SystemExit('digit string')
    if not is_digits(bank['account_last4'], 4):
        raise SystemExit('account digits')
    if not is_iso_date(employee['date_of_birth']) or not is_iso_date(employment['start_date']):
        raise SystemExit('date')
    state = employee['state']
    if not (isinstance(state, str) and len(state) == 2 and state.isalpha() and state == state.upper()):
        raise SystemExit('state')
    strings = [
        employee['full_name'], employee['ssn_last4'], employee['date_of_birth'],
        employee['address_line'], employee['city'], employee['state'], employee['postal_code'],
        employment['start_date'], employment['department'], employment['job_title'],
        bank['bank_name'], bank['account_last4'],
    ]
    for item in strings:
        if not isinstance(item, str) or item.strip() == '' or item != item.strip():
            raise SystemExit('blank string fact')
        if not phrase_in(text, item):
            raise SystemExit('missing string fact')
    if isinstance(pay['pay_rate'], bool) or not isinstance(pay['pay_rate'], (int, float)):
        raise SystemExit('pay rate type')
    if isinstance(pay['standard_hours'], bool) or not isinstance(pay['standard_hours'], (int, float)):
        raise SystemExit('hours type')
    if isinstance(tax['federal_allowances'], bool) or not isinstance(tax['federal_allowances'], int):
        raise SystemExit('allowance type')
    for token in (
        json.dumps(pay['pay_rate'], allow_nan=False),
        json.dumps(pay['standard_hours'], allow_nan=False),
        json.dumps(tax['federal_allowances'], allow_nan=False),
    ):
        if not phrase_in(text, token):
            raise SystemExit('missing number fact')
    chosen = [
        ('employment_type', employment['employment_type'], spec['employment_cue']),
        ('pay_method', pay['pay_method'], spec['pay_cue']),
        ('pay_frequency', pay['pay_frequency'], spec['frequency_cue']),
        ('federal_filing_status', tax['federal_filing_status'], spec['filing_cue']),
        ('direct_deposit', bank['direct_deposit'], spec['deposit_cue']),
    ]
    for field, value, cue in chosen:
        if cue not in CUES[field][value]:
            raise SystemExit('cue not listed')
        if not phrase_in(text, cue):
            raise SystemExit('missing cue')
        for other, phrases in CUES[field].items():
            if other == value:
                continue
            for phrase in phrases:
                if phrase_in(text, phrase):
                    raise SystemExit('rival cue')


def doc_offer(c):
    return f'''NORTHWIND STAFFING OFFICE
Offer of employment and new employee packet
Batch {c['tag']}
Payroll use: process paperwork for new employees and enter employee information into the payroll system.

We are placing {c['name']} in the role of {c['title']}. The home department is {c['dept']}. The first day is {c['start']}. The schedule class is {c['etype']}. Wages are {c['method']} at ${c['rate']}, paid {c['freq']}, with standard hours {c['hours']} in each pay period.

Personal data copied from the signed sheet
Legal name: {c['name']}
Date of birth: {c['dob']}
Social security ending: {c['ssn']}
Street: {c['addr']}
City: {c['city']}
State: {c['state']}
Postal code: {c['zip']}

Withholding certificate
Federal filing status: {c['filing']}
Federal allowances: {c['allow']}

Bank authorization
Institution: {c['bank']}
Account ending: {c['acct']}
{c['dd']}

The hiring manager signed the offer. Payroll opens the master record from this packet.
Desk: {c['clerk']}
'''


def doc_checklist(c):
    return f'''NEW EMPLOYEE CHECKLIST
Batch {c['tag']}
Payroll clerk copy for a new employee. Process the paperwork in the folder and enter employee information into the payroll system after each line is confirmed from the paper.

Bank on the authorization: {c['bank']}
Account ending {c['acct']}
Pay delivery {c['dd']}
Federal filing status {c['filing']}
Federal allowances {c['allow']}
Start date on the appointment form {c['start']}
Department {c['dept']}
Job title {c['title']}
Employment class {c['etype']}
Pay basis {c['method']} amount ${c['rate']}
Frequency {c['freq']}
Standard hours {c['hours']}
Residence {c['addr']}, {c['city']}, {c['state']} {c['zip']}
Born {c['dob']}
Social security ending {c['ssn']}
Name printed on the forms {c['name']}

Every line was read off the paper file. Key the payroll master when the checklist is finished.
Checklist opened by {c['clerk']}
'''


def doc_transmittal(c):
    return f'''CREW HIRE TRANSMITTAL
Batch {c['tag']}
Plant human resources sends this folder so payroll can process paperwork for the new employee and enter employee information into the payroll system.

Assignment {c['title']} in {c['dept']}
Report date {c['start']}
Crew status {c['etype']}
Rate flag {c['method']} ${c['rate']}
Pay calendar {c['freq']}
Standard hours {c['hours']}

Identification copied from the packet
{c['name']}
Born {c['dob']}
Social security ending {c['ssn']}
{c['addr']}
{c['city']} {c['state']} {c['zip']}

Withholding
Status code {c['filing']}
Allowances {c['allow']}

Deposit slip
{c['bank']}
Account ending {c['acct']}
{c['dd']}

Transmittal from {c['clerk']}
'''


def doc_action(c):
    return f'''PERSONNEL ACTION FORM
Batch {c['tag']}
Reason for action: new employee. Process this paperwork and enter employee information into the payroll system.

Employee {c['name']}
Birth date {c['dob']}
Social security ending {c['ssn']}
Job {c['title']}
Org unit {c['dept']}
Effective {c['start']}
Appt type {c['etype']}
Pay category {c['method']}
Pay amount ${c['rate']}
Pay interval {c['freq']}
Standard hours {c['hours']}
Filing {c['filing']}
Allowances {c['allow']}
Street address {c['addr']}
City {c['city']}
State {c['state']}
Postal code {c['zip']}
Financial institution {c['bank']}
Account ending {c['acct']}
Deposit instruction {c['dd']}

Human resources routed the signed form to the payroll desk for master-file entry.
Form typed by {c['clerk']}
'''


def doc_email(c):
    return f'''From: Unit supervisor
To: Payroll team
Subject: Paperwork for a new employee
Batch {c['tag']}

Please process the signed paperwork and enter employee information into the payroll system this afternoon. The values below were copied in the order they appear on the forms.

{c['name']} was born {c['dob']}. Social security ending {c['ssn']}. Mail goes to {c['addr']} in {c['city']} {c['state']} {c['zip']}. The employee joins {c['dept']} as {c['title']} on {c['start']}. Mark the appointment {c['etype']}. The wage line reads {c['method']} ${c['rate']}, {c['freq']}, standard hours {c['hours']}. Withholding reads {c['filing']} with federal allowances {c['allow']}. The bank form lists {c['bank']}, account ending {c['acct']}, and the choice {c['dd']}.

Please open the master record today.
Copied by {c['clerk']}
'''


def doc_answers(c):
    return f'''PAYROLL ONBOARDING ANSWER SHEET
Batch {c['tag']}
The new employee filled this sheet by hand. The clerk checks the sheet against the paperwork and must enter employee information into the payroll system. Answers below were confirmed against the signed offer, the withholding certificate, and the bank slip.

Q. Which bank is named on the slip?
A. {c['bank']}
Q. Account last four on the slip?
A. {c['acct']}
Q. Deposit choice written on the slip?
A. {c['dd']}
Q. How is pay figured on the offer?
A. {c['method']}
Q. Dollar amount on the offer?
A. ${c['rate']}
Q. How often is pay issued?
A. {c['freq']}
Q. Standard hours in the pay period?
A. {c['hours']}
Q. Federal filing status on the certificate?
A. {c['filing']}
Q. Federal allowances claimed?
A. {c['allow']}
Q. First work day?
A. {c['start']}
Q. Department named on the appointment?
A. {c['dept']}
Q. Job title on the appointment?
A. {c['title']}
Q. Kind of appointment?
A. {c['etype']}
Q. Street address only?
A. {c['addr']}
Q. City?
A. {c['city']}
Q. State code?
A. {c['state']}
Q. Postal code?
A. {c['zip']}
Q. Date of birth?
A. {c['dob']}
Q. Social security ending?
A. {c['ssn']}
Q. Legal name, first and last?
A. {c['name']}

Sheet reviewed by {c['clerk']}
'''


def doc_cover(c):
    return f'''PAYROLL MASTER COVER SHEET
Batch {c['tag']}
Source documents are stapled behind this page: the appointment letter, the withholding certificate, and the bank page.
Duty: process paperwork for the new employee, then enter employee information into the payroll system.

A. Pay delivery on the bank page is {c['dd']}. Institution {c['bank']}. Account ending {c['acct']}.
B. The certificate shows filing status {c['filing']} and federal allowances {c['allow']}.
C. The offer states standard hours {c['hours']}, timing {c['freq']}, and {c['method']} pay of ${c['rate']}.
D. The appointment reads {c['etype']} {c['title']} in {c['dept']} effective {c['start']}.
E. Identity block {c['name']}, born {c['dob']}, social security ending {c['ssn']}.
F. Home {c['addr']}, {c['city']}, {c['state']}, {c['zip']}.

Entered from the paper packet. Return the file to the new-hire drawer.
Cover prepared by {c['clerk']}
'''


def doc_time(c):
    return f'''TIMEKEEPING SETUP SHEET
Batch {c['tag']}
A new employee turned in paperwork. Process the paperwork and enter employee information into the payroll system so the clocks will accept the badge.

Hours scheduled in the pay period: {c['hours']}
Pay rhythm: {c['freq']}
Earnings mark: {c['method']} ${c['rate']}
Worker category: {c['etype']}
Org: {c['dept']}
Works as: {c['title']}
Badge active on: {c['start']}

Copied from the tax form in the same folder
Filing box {c['filing']}
Allowance box {c['allow']}

Copied from the bank page
Bank {c['bank']}
Account ending {c['acct']}
Deposit box {c['dd']}

Copied from the address card
{c['name']}
{c['addr']}
{c['city']}, {c['state']} {c['zip']}
Date of birth {c['dob']}
Social security ending {c['ssn']}

Sheet opened by {c['clerk']}
'''


def doc_pages(c):
    return f'''First page of the new employee packet, compensation and tax
Batch {c['tag']}
Human resources asks payroll to process the paperwork on these pages and enter employee information into the payroll system.

Job title {c['title']}
Department {c['dept']}
First paid day {c['start']}
Length of assignment {c['etype']}
Method of pay {c['method']}
Stated rate ${c['rate']}
Issuance {c['freq']}
Standard hours per issuance {c['hours']}
Federal status {c['filing']}
Federal allowances {c['allow']}
Bank {c['bank']}
Account ending {c['acct']}
Election {c['dd']}

Second page of the same packet, identity
Name {c['name']}
Birth {c['dob']}
Social security ending {c['ssn']}
Street {c['addr']}
City {c['city']}
State {c['state']}
Postal {c['zip']}

Pages checked by {c['clerk']}
'''


def doc_register(c):
    return f'''COUNTY PAYROLL REGISTER
Batch {c['tag']}
New employee add slip. Do not treat this slip as a timecard. Process the paperwork for the new employee and enter employee information into the payroll system as a fresh master row.

Master name {c['name']} | birth {c['dob']} | social security ending {c['ssn']}
Address {c['addr']} | {c['city']} | {c['state']} | {c['zip']}
Org {c['dept']} | title {c['title']} | begin {c['start']} | class {c['etype']}
Basis {c['method']} | dollars {c['rate']} | cadence {c['freq']} | standard hours {c['hours']}
Tax {c['filing']} | allowances {c['allow']}
Bank {c['bank']} | account ending {c['acct']} | {c['dd']}

The add slip was matched to the offer, the withholding certificate, and the bank form in the folder.
Slip posted by {c['clerk']}
'''


DOCS = [
    doc_offer,
    doc_checklist,
    doc_transmittal,
    doc_action,
    doc_email,
    doc_answers,
    doc_cover,
    doc_time,
    doc_pages,
    doc_register,
]


def build(seed, count):
    rnd = make_rng(seed)
    firsts = take(rnd, FIRSTS, count)
    lasts = take(rnd, LASTS, count)
    depts = take(rnd, DEPTS, count)
    titles = take(rnd, TITLES, count)
    banks = take(rnd, BANKS, count)
    places = take(rnd, PLACES, count)
    clerks = take(rnd, CLERKS, count)
    rows = []
    for index in range(count):
        spec = SPECS[index % len(SPECS)]
        name = firsts[index] + ' ' + lasts[index]
        dept = depts[index]
        title = titles[index]
        bank = banks[index]
        city, state = places[index]
        clerk = clerks[index]
        dob = make_dob(rnd, index)
        start = make_start(rnd, index)
        slot = index % 10
        ssn, acct, postal, addr = draw_ids_and_address(
            rnd,
            slot in (0, 5),
            slot in (3, 7),
            slot in (2, 8),
            dob,
            start,
        )
        hours_value, hours_token = number_token(
            pick_hours(rnd, index, spec['employment_type'], spec['pay_frequency'])
        )
        rate_value, rate_token = number_token(pick_rate(rnd, spec['pay_method']))
        allow_value, allow_token = number_token(ALLOWANCES[slot])
        tag = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[index % 26]
        ctx = {
            'name': name,
            'ssn': ssn,
            'dob': dob,
            'addr': addr,
            'city': city,
            'state': state,
            'zip': postal,
            'start': start,
            'dept': dept,
            'title': title,
            'etype': spec['employment_cue'],
            'method': spec['pay_cue'],
            'rate': rate_token,
            'freq': spec['frequency_cue'],
            'hours': hours_token,
            'filing': spec['filing_cue'],
            'allow': allow_token,
            'bank': bank,
            'acct': acct,
            'dd': spec['deposit_cue'],
            'tag': tag,
            'clerk': clerk,
        }
        text = DOCS[slot](ctx)
        facts = {
            'employee': {
                'full_name': name,
                'ssn_last4': ssn,
                'date_of_birth': dob,
                'address_line': addr,
                'city': city,
                'state': state,
                'postal_code': postal,
            },
            'employment': {
                'start_date': start,
                'department': dept,
                'job_title': title,
                'employment_type': spec['employment_type'],
            },
            'pay': {
                'pay_method': spec['pay_method'],
                'pay_rate': rate_value,
                'pay_frequency': spec['pay_frequency'],
                'standard_hours': hours_value,
            },
            'tax_setup': {
                'federal_filing_status': spec['federal_filing_status'],
                'federal_allowances': allow_value,
            },
            'bank': {
                'bank_name': bank,
                'account_last4': acct,
                'direct_deposit': spec['direct_deposit'],
            },
        }
        check_row(text, facts, spec)
        rows.append({
            'id': f'v-s1223-{index:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    return rows


def fold_key(text):
    chunks = []
    pending = False
    for ch in text:
        if ch.isspace():
            pending = True
            continue
        if pending and chunks:
            chunks.append(' ')
        pending = False
        chunks.append(ch.lower())
    return ''.join(chunks)


def wording_key(text):
    chunks = []
    pending = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            pending = True
            i += 1
            continue
        if ch.isdigit():
            if pending and chunks:
                chunks.append(' ')
            pending = False
            while i < n and text[i].isdigit():
                i += 1
            chunks.append('0')
            continue
        if pending and chunks:
            chunks.append(' ')
        pending = False
        chunks.append(ch)
        i += 1
    return ''.join(chunks)


def check_set(rows, count):
    if len(rows) != count:
        raise SystemExit('row count')
    ids = []
    folds = []
    wordings = []
    enums = {
        'employment_type': [],
        'pay_method': [],
        'pay_frequency': [],
        'federal_filing_status': [],
        'direct_deposit': [],
    }
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise SystemExit('row keys')
        if 'expected' in row:
            raise SystemExit('expected')
        if row['sample_no'] != SAMPLE_NO or not isinstance(row['sample_no'], int):
            raise SystemExit('sample_no')
        if not isinstance(row['input'], str) or not check_id(row['id']):
            raise SystemExit('id or input')
        ids.append(row['id'])
        folds.append(fold_key(row['input']))
        wordings.append(wording_key(row['input']))
        facts = row['facts']
        enums['employment_type'].append(facts['employment']['employment_type'])
        enums['pay_method'].append(facts['pay']['pay_method'])
        enums['pay_frequency'].append(facts['pay']['pay_frequency'])
        enums['federal_filing_status'].append(facts['tax_setup']['federal_filing_status'])
        enums['direct_deposit'].append(facts['bank']['direct_deposit'])
    if len(set(ids)) != len(ids) or len(set(folds)) != len(folds):
        raise SystemExit('duplicate row')
    if count >= 2:
        counts = {}
        for key in wordings:
            counts[key] = counts.get(key, 0) + 1
        if max(counts.values()) * 2 > count:
            raise SystemExit('wording variety')
        for values in enums.values():
            if len(set(values)) < 2:
                raise SystemExit('enum variety')


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args(argv)
    if args.per_task < 1:
        raise SystemExit('per-task must be at least 1')
    rows = build(args.seed, args.per_task)
    check_set(rows, args.per_task)
    for row in rows:
        print(json.dumps(row, allow_nan=False))


if __name__ == '__main__':
    main(sys.argv[1:])
