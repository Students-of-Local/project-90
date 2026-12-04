import argparse
import hashlib
import json


def digest(seed, n):
    return hashlib.sha256(f'{seed}-{n}'.encode()).digest()


def perm(seed, salt, count):
    return sorted(range(count), key=lambda i: digest(seed, f'{salt}-{i}').hex())


def money(token, style):
    whole, dot, frac = token.partition('.')
    body = whole
    if style >= 2 and len(whole) > 3:
        body = format(int(whole), ',')
    if dot:
        body = body + '.' + frac
    if style % 2:
        body = '$' + body
    return body


def shown(seed, index, key, token):
    if key in ('reg', 'ot'):
        return token
    if key in ('ret', 'ss', 'med', 'low', 'high'):
        if digest(seed, f'pct-{index}-{key}')[0] % 2:
            return token + ' percent'
        return token + '%'
    style = digest(seed, f'sty-{index}-{key}')[0] % 4
    return money(token, style)


def as_number(token):
    if '.' in token:
        return float(token)
    return int(token)


def edge_line(profile):
    ytd = float(profile['ytd'])
    base = float(profile['base'])
    if ytd >= base:
        return 'Earnings already posted have reached the annual ceiling.'
    if base - ytd < 5000:
        return 'Earnings already posted sit close to the annual ceiling.'
    return 'Earnings already posted sit well under the annual ceiling.'


def apply_line(profile):
    if profile['filing'] == 'single':
        head = 'Apply Column S.'
        if profile['cue'] == 'Single':
            head = 'Apply Column S. The certificate is marked Single.'
    else:
        head = 'Apply Column M.'
        if profile['cue'] == 'Married':
            head = 'Apply Column M. The certificate is marked Married.'
    return head + '\n' + profile['cue']


NAMES = [
    'Helen Marrow', 'Owen Pell', 'Clara Voss', 'Nathan Keel', 'Edith Lang',
    'Simon Crowe', 'Ruth Adler', 'Paul Nerr', 'June Holt', 'Felix Bram',
]

DEPTS = [
    'streets', 'emergency room', 'food service', 'fabrication shop', 'treasury office',
    'member services', 'grounds crew', 'township clerk', 'canning line', 'vehicle shop',
]

PERIODS = [
    'the week ending the fourteenth of March',
    'the biweekly span ending the second Friday of April',
    'the semimonthly span ending the last Friday of May',
    'the week ending the ninth of June',
    'the biweekly span ending the third Friday of July',
    'the week ending the twentieth of August',
    'the semimonthly span ending the first Friday of September',
    'the week ending the eleventh of October',
    'the biweekly span ending the fourth Friday of November',
    'the week ending the sixteenth of December',
]

BUFFERS = [
    'total', 'count', 'reads', 'figure', 'entry',
    'posted', 'marked', 'listed', 'taken', 'shows',
]

SYN = {
    'reg': [
        'regular hours', 'regular schedule hours', 'straight-time regular hours',
        'weekday regular hours', 'regular hours worked', 'regular shift hours',
        'regular hours clocked', 'regular pay hours', 'regular hours reported',
        'regular clock hours',
    ],
    'ot': [
        'overtime hours', 'approved overtime hours', 'premium overtime hours',
        'overtime hours on the card', 'overtime hours worked', 'overtime shift hours',
        'overtime hours clocked', 'overtime pay hours', 'overtime hours reported',
        'overtime clock hours',
    ],
    'rate': [
        'hourly rate', 'hourly rate on the card', 'hourly rate for the span',
        'hourly rate agreed', 'hourly rate in the file', 'hourly rate on the offer',
        'hourly rate recorded', 'hourly rate for this worker', 'hourly rate on the roster',
        'hourly rate on the backup',
    ],
    'ret': [
        'retirement deferral', 'retirement deferral election', 'pretax retirement deferral',
        'retirement deferral on file', 'retirement deferral chosen', 'retirement deferral for the span',
        'retirement deferral recorded', 'retirement deferral on the roster',
        'retirement deferral in the folder', 'retirement deferral on the backup',
    ],
    'health': [
        'health premium', 'cafeteria health premium', 'pretax health premium',
        'health premium on file', 'health premium for the span', 'health premium recorded',
        'health premium election', 'health premium on the roster', 'health premium in the folder',
        'health premium on the backup',
    ],
    'ytd': [
        'year-to-date social security wages', 'social security wages already credited',
        'credited social security wages before this span', 'social security wages through the prior check',
        'prior social security wages', 'social security wages brought forward',
        'social security wages before this span', 'social security wages to date before this check',
        'opening social security wages', 'social security wages credited before this paycheck',
    ],
    'base': [
        'social security wage base', 'annual social security wage base',
        'social security wage base for the year', 'published social security wage base',
        'social security wage base on the circular', 'social security annual wage base',
        'wage base for social security', 'social security wage base copied forward',
        'social security wage base on the worksheet', 'social security wage base on the backup',
    ],
    'ss': [
        'social security rate', 'employee social security rate', 'social security rate for employees',
        'social security employee rate', 'payroll social security rate', 'social security rate on the circular',
        'social security rate copied forward', 'social security rate on the worksheet',
        'social security rate in the file', 'social security rate on the backup',
    ],
    'med': [
        'medicare rate', 'employee medicare rate', 'medicare rate for employees',
        'medicare employee rate', 'payroll medicare rate', 'medicare rate on the circular',
        'medicare rate copied forward', 'medicare rate on the worksheet',
        'medicare rate in the file', 'medicare rate on the backup',
    ],
    'als': [
        'Column S withholding offset', 'withholding offset in Column S', 'Column S offset on the chart',
        'chart Column S offset', 'offset printed under Column S', 'Column S per-period offset',
        'per-period offset under Column S', 'Column S chart offset', 'offset from Column S',
        'Column S allowance offset',
    ],
    'alm': [
        'Column M withholding offset', 'withholding offset in Column M', 'Column M offset on the chart',
        'chart Column M offset', 'offset printed under Column M', 'Column M per-period offset',
        'per-period offset under Column M', 'Column M chart offset', 'offset from Column M',
        'Column M allowance offset',
    ],
    'br': [
        'first-bracket width', 'width of the first bracket', 'first bracket width on the chart',
        'dollar width of the first bracket', 'lower band width', 'width of the lower band',
        'first-bracket width on the chart', 'width of the first withholding bracket',
        'first bracket dollar width', 'lower-band width on the chart',
    ],
    'low': [
        'lower-band withholding rate', 'withholding rate on the lower band', 'lower band rate on the chart',
        'rate charged on the lower band', 'lower-band rate for the first bracket',
        'lower-band withholding rate on the chart', 'lower-band rate for the span',
        'withholding rate in the lower band', 'lower band withholding rate copied forward',
        'rate for the lower band',
    ],
    'high': [
        'upper-band withholding rate', 'withholding rate on the upper band', 'upper band rate on the chart',
        'rate charged on the upper band', 'upper-band withholding rate on the chart',
        'upper-band rate for the span', 'withholding rate in the upper band',
        'upper band withholding rate copied forward', 'rate for the upper band',
        'upper-band rate on the remainder',
    ],
    'union': [
        'union dues', 'union dues authorized', 'union dues for the period', 'periodic union dues',
        'union dues on the roster', 'union dues in the file', 'union dues recorded',
        'union dues for this span', 'union dues on the stub', 'union dues on the backup',
    ],
    'garn': [
        'garnishment', 'wage garnishment', 'garnishment order', 'active garnishment', 'court garnishment',
        'garnishment for the period', 'garnishment in the file', 'garnishment recorded',
        'garnishment on the stub', 'garnishment on the backup',
    ],
}

PROFILES = [
    {'filing': 'single', 'cue': 'Single', 'reg': '40', 'ot': '6', 'rate': '22.75', 'ret': '5', 'health': '84.5', 'ytd': '48250', 'base': '168600', 'ss': '6.2', 'med': '1.45', 'als': '168', 'alm': '336', 'br': '720', 'low': '10', 'high': '22', 'union': '18.5', 'garn': '47'},
    {'filing': 'married', 'cue': 'Married', 'reg': '36', 'ot': '0', 'rate': '31.25', 'ret': '4', 'health': '62.5', 'ytd': '159640', 'base': '160200', 'ss': '6.2', 'med': '1.45', 'als': '192', 'alm': '410', 'br': '880', 'low': '12', 'high': '24', 'union': '15.75', 'garn': '0'},
    {'filing': 'single', 'cue': 'Filing status: S', 'reg': '42', 'ot': '11', 'rate': '19.75', 'ret': '0', 'health': '110.25', 'ytd': '176100', 'base': '168600', 'ss': '6.2', 'med': '1.45', 'als': '175', 'alm': '350', 'br': '640', 'low': '10', 'high': '24', 'union': '0', 'garn': '125'},
    {'filing': 'married', 'cue': 'Filing status: M', 'reg': '16', 'ot': '0', 'rate': '15.25', 'ret': '3', 'health': '0', 'ytd': '22100', 'base': '160200', 'ss': '4.25', 'med': '1.45', 'als': '210', 'alm': '480', 'br': '900', 'low': '8', 'high': '18', 'union': '0', 'garn': '0'},
    {'filing': 'single', 'cue': 'Single', 'reg': '37.5', 'ot': '3.25', 'rate': '28.5', 'ret': '8', 'health': '73.25', 'ytd': '88040', 'base': '176100', 'ss': '6.2', 'med': '2.25', 'als': '155', 'alm': '310', 'br': '500', 'low': '11', 'high': '25', 'union': '9.5', 'garn': '33'},
    {'filing': 'married', 'cue': 'Married', 'reg': '40', 'ot': '4', 'rate': '34.5', 'ret': '12', 'health': '96.75', 'ytd': '167900', 'base': '168600', 'ss': '5.5', 'med': '1.45', 'als': '200', 'alm': '400', 'br': '750', 'low': '9', 'high': '21', 'union': '22.5', 'garn': '80'},
    {'filing': 'single', 'cue': 'Filing status: S', 'reg': '38', 'ot': '0', 'rate': '18.75', 'ret': '2', 'health': '55.25', 'ytd': '0', 'base': '142800', 'ss': '6.2', 'med': '1.45', 'als': '140', 'alm': '280', 'br': '1100', 'low': '10', 'high': '20', 'union': '6.75', 'garn': '0'},
    {'filing': 'married', 'cue': 'Filing status: M', 'reg': '44', 'ot': '3', 'rate': '26.25', 'ret': '0', 'health': '120', 'ytd': '168600', 'base': '168600', 'ss': '6.2', 'med': '1.45', 'als': '180', 'alm': '360', 'br': '690', 'low': '12', 'high': '28', 'union': '0', 'garn': '210'},
    {'filing': 'single', 'cue': 'Single', 'reg': '33.25', 'ot': '1.5', 'rate': '24.5', 'ret': '7', 'health': '0', 'ytd': '41000', 'base': '160200', 'ss': '6.2', 'med': '1.45', 'als': '160', 'alm': '320', 'br': '1500', 'low': '10', 'high': '22', 'union': '11.25', 'garn': '0'},
    {'filing': 'married', 'cue': 'Married', 'reg': '48', 'ot': '8', 'rate': '41.25', 'ret': '9', 'health': '140.75', 'ytd': '174200', 'base': '176100', 'ss': '6.2', 'med': '2.75', 'als': '225', 'alm': '450', 'br': '560', 'low': '11', 'high': '27', 'union': '0', 'garn': '95'},
]

INTROS = [
'''HARBOR PINE UTILITIES
Time-card packet for the pay close
Employee of record: {name}
Home department: {dept}
Pay period: {period}
The badge reader skipped one morning. The foreman wrote those punches in ink, and the ink figures are the ones on this card.
{edge}''',
'''LAKESHORE COUNTY HOSPITAL
Biweekly payroll journal, not yet posted
Worker: {name}
Unit: {dept}
Span covered: {period}
Nursing left a margin note that premium-pay punches were approved before this journal was cut.
{edge}''',
'''WESTFIELD SCHOOL DISTRICT
Salary-warrant backup
Person on the warrant: {name}
Building assignment: {dept}
Warrant span: {period}
This warrant was pulled because a certificate was misfiled, then put back in the folder.
{edge}''',
'''RED CEDAR FABRICATION
Shop packet of three slips
Name on the badge: {name}
Crew: {dept}
Packet span: {period}
The steward stapled the hall slip to the levy. Both slips sit with the clock slip.
{edge}''',
'''NORTH BEND COUNTY
OASDI reconciliation worksheet
Employee: {name}
Office: {dept}
Reconciliation span: {period}
The last page of the annual circular is missing. Figures copied onto this worksheet are the ones to close.
{edge}''',
'''COPPERLINE CREDIT UNION
Payroll-file transmittal
Member employee: {name}
Desk: {dept}
File span: {period}
Member services sent the file late. It still has to be closed today.
{edge}''',
'''OAKMERE PARKS DEPARTMENT
New-hire pay folder
New employee: {name}
Crew assigned: {dept}
First paid span: {period}
The offer letter is the only pay source in the folder. An old seasonal sheet was voided and is not here.
{edge}''',
'''CINDER HILL TOWNSHIP
Hand note for the treasurer
Who: {name}
Where they work: {dept}
Which span: {period}
This note replaces a draft that was crossed out in the margin.
{edge}''',
'''MILLRACE FOODS PLANT
Clock export and deduction roster
Roster name: {name}
Line: {dept}
Export span: {period}
The export double-printed a header. The body below is the one that counts. Weekday names on the export, with no separate daily totals: Monday, Tuesday, Wednesday, Thursday, Friday.
{edge}''',
'''BRIGHTWATER TRANSIT AUTHORITY
General-ledger backup for an unposted paycheck
Payee: {name}
Barn: {dept}
Backup span: {period}
Auditors asked for this backup while the paycheck liabilities were still unposted.
{edge}''',
]

RULES = [
'Premium pay is time and a half. The deferral is a percent of gross and reduces federal withholding only. Cafeteria medical reduces federal withholding, social security, and medicare. Social security stops at the annual ceiling. Medicare has no ceiling. Federal withholding removes the certificate offset, charges the lower band across the first-bracket width, and charges the upper band on the rest. Union dues and the garnishment come off after tax.',
'Pay premium-pay punches at time and a half. Treat the deferral percent of gross as pretax for federal withholding alone. Treat cafeteria medical as pretax for federal withholding and for both payroll taxes. Stop social security once posted earnings hit the ceiling. Do not stop medicare. Remove the certificate offset, apply the lower band through the first-bracket width, then the upper band. Union dues and the garnishment are after tax.',
'The warrant pays time and a half on overtime. Retirement deferral, a percent of gross, reduces federal withholding and does not reduce the payroll taxes. Cafeteria medical reduces federal withholding and both payroll taxes. Social security is capped by the annual ceiling minus earnings already posted. Medicare is uncapped. Federal tax subtracts the matching offset, applies the lower band on the first-bracket width, and applies the upper band to the remainder. Union dues and the garnishment are post-tax.',
'Clock premium pay is time and a half. The deferral percent of gross is pretax for federal withholding. Cafeteria medical is pretax for federal withholding, social security, and medicare. Social security cannot pass the annual ceiling. Medicare can. The offset that matches the certificate comes off taxable wages, the lower band covers the first-bracket width, and the upper band covers whatever remains. Union dues and the garnishment are post-tax.',
'Overtime on this worksheet is time and a half. The deferral percent reduces federal withholding and does not reduce social security or medicare. The cafeteria share reduces all three. Social security stops once posted earnings reach the ceiling. Medicare continues. Withholding subtracts the certificate offset, fills the lower band to the first-bracket width, and then applies the upper band. Union dues and the garnishment are taken after tax.',
'Premium time is time and a half. The deferral percent of gross is pretax for federal withholding alone. Cafeteria medical is pretax for federal withholding, social security, and medicare. Social security ends at the annual ceiling. Medicare does not end. For federal withholding, drop the certificate offset, charge the lower band through the first-bracket width, and charge the upper band on the rest. Take union dues and the garnishment after tax.',
'Overtime on a first check is time and a half. The deferral is a percent of gross and is pretax for federal withholding only. Cafeteria medical is pretax for federal withholding, social security, and medicare. Social security respects the annual ceiling. Medicare does not. Federal withholding removes the offset, applies the lower band up to the first-bracket width, then the upper band. Union dues and the garnishment are after tax.',
'Overtime is time and a half. The deferral percent of gross comes out before federal withholding only. Cafeteria medical comes out before federal withholding, social security, and medicare. Social security ends at the ceiling. Medicare does not end. Federal withholding drops the offset, applies the lower band on the first-bracket width, and applies the upper band afterward. Union dues and the garnishment come out last.',
'Premium hours are time and a half. Deferral, a percent of gross, is pretax only for federal withholding. Cafeteria medical is pretax for federal withholding, social security, and medicare. Social security is limited by the annual ceiling. Medicare is not. Federal withholding takes off the certificate offset, runs the lower band across the first-bracket width, and runs the upper band on the remainder. Union dues and the garnishment are after tax.',
'Source overtime is paid at time and a half. The deferral percent of gross reduces federal withholding and not the payroll-tax shares. Cafeteria medical reduces federal withholding and both payroll-tax shares. Social security wages stop at the ceiling. Medicare wages do not. Federal withholding subtracts the offset for the certificate, applies the lower band to the first-bracket width, and applies the upper band above that width. Union dues and the garnishment are the after-tax lines.',
]

CLOSERS = [
'Please compute every payroll deduction, withhold each one on the paycheck, and account for the retirement deferral, cafeteria medical, social security, medicare, federal income tax, union dues, and garnishment as open liabilities.\nTreasurer sign-off: ________',
'Please compute the full set of deductions, withhold them from wages, and account for the retirement deferral, the cafeteria plan, social security, medicare, federal income tax, union dues, and the garnishment.\nController initial: ________',
'Please compute all payroll deductions for this warrant, withhold them before release, and account for the retirement deferral, cafeteria medical, social security, medicare, federal income tax, union dues, and garnishment in the warrant register.\nClerk initial: ________',
'Please compute each deduction, withhold it, and account for the retirement deferral, cafeteria medical, social security, medicare, federal income tax, union dues, and garnishment on the stub.\nForeman signed the clock slip.',
'Please compute every deduction, withhold each from pay, and account for the retirement deferral, cafeteria plan, social security, medicare, federal withholding, union dues, and garnishment as liabilities.\nCounty treasurer: ________',
'Please compute the deductions, withhold them on the file, and account for the retirement deferral, cafeteria medical, social security, medicare, federal income tax, union dues, and garnishment.\nTreasurer: ________',
'Please compute all payroll deductions on the first check, withhold them, and account for the retirement deferral, cafeteria medical, social security, medicare, federal income tax, union dues, and garnishment.\nParks payroll clerk: ________',
'Please compute the deductions, withhold them from the township check, and account for the retirement deferral, cafeteria medical, social security, medicare, federal income tax, union dues, and garnishment.\nTownship treasurer: ________',
'Do not release net pay until you compute every deduction, withhold it, and account for the retirement deferral, cafeteria medical, social security, medicare, federal income tax, union dues, and garnishment.\nShift lead signed the export.',
'Please compute each payroll deduction from the source lines, withhold it on the paycheck, and account for the retirement deferral, cafeteria medical, social security, medicare, federal income tax, union dues, and garnishment in the matching payable.\nController: ________',
]

LAYOUTS = [
    [
        ('Straight-time and premium-pay clock', ['reg', 'ot', 'rate']),
        ('Withholding certificate and chart. The chart prints Column S and Column M. The certificate mark is the one that applies.', ['cue', 'als', 'alm', 'br', 'low', 'high']),
        ('Pretax elections on file', ['ret', 'health']),
        ('Social security and medicare worksheet', ['ytd', 'base', 'ss', 'med']),
        ('After-tax authorizations', ['union', 'garn']),
    ],
    [
        ('OASDI recap brought forward', ['ytd', 'base', 'ss', 'med']),
        ('After-tax attachments', ['garn', 'union']),
        ('Cafeteria and deferral elections', ['health', 'ret']),
        ('Certificate and withholding chart. Column S and Column M are both printed. Apply the certificate mark.', ['cue', 'alm', 'als', 'high', 'low', 'br']),
        ('Hours and pay', ['rate', 'ot', 'reg']),
    ],
    [
        ('Certificate in the backup', ['cue']),
        ('Agreed pay and time reported', ['rate', 'reg', 'ot']),
        ('Deferral and cafeteria', ['ret', 'health']),
        ('Post-tax lines', ['union', 'garn']),
        ('Covered earnings and ceilings', ['ytd', 'base', 'ss', 'med']),
        ('Withholding chart for the warrant. Column S or Column M follows the certificate mark.', ['als', 'alm', 'br', 'low', 'high']),
    ],
    [
        ('SLIP CLOCK', ['reg', 'ot', 'rate']),
        ('SLIP HALL AND COURT', ['union', 'garn']),
        ('SLIP CERTIFICATE', ['cue']),
        ('SLIP CHART. Column S and Column M both appear. The certificate mark chooses the column.', ['als', 'alm', 'br', 'low', 'high']),
        ('SLIP ELECTIONS AND FICA', ['ret', 'health', 'ytd', 'base', 'ss', 'med']),
    ],
    [
        ('Earnings already credited', ['ytd']),
        ('Annual ceiling copied from the circular', ['base']),
        ('Employee shares copied from the circular', ['ss', 'med']),
        ('Clock for the span', ['reg', 'ot', 'rate']),
        ('Certificate', ['cue']),
        ('Chart copied beside the certificate. Column S and Column M are both on the chart.', ['als', 'alm', 'br', 'low', 'high']),
        ('Elections', ['ret', 'health']),
        ('Authorizations', ['union', 'garn']),
    ],
    [
        ('Authorizations in the file', ['garn', 'union']),
        ('Elections in the file', ['health', 'ret']),
        ('Payroll-tax fields in the file', ['med', 'ss', 'base', 'ytd']),
        ('Chart fields in the file. Column S and Column M are both present. Follow the certificate mark.', ['high', 'low', 'br', 'alm', 'als']),
        ('Certificate field', ['cue']),
        ('Pay fields', ['rate', 'ot', 'reg']),
    ],
    [
        ('Offer', ['rate']),
        ('First clock', ['reg', 'ot']),
        ('Certificate turned in with the folder', ['cue']),
        ('Chart the certificate points at. Both Column S and Column M are printed.', ['als', 'alm', 'br', 'low', 'high']),
        ('Elections turned in with the folder', ['ret', 'health']),
        ('Payroll-tax lines for a first span', ['ytd', 'base', 'ss', 'med']),
        ('Authorizations in the folder', ['union', 'garn']),
    ],
    [
        ('Certificate I see', ['cue']),
        ('Hours I see', ['ot', 'reg']),
        ('Pay I see', ['rate']),
        ('Offsets and bands I see. Column S and Column M are both written down.', ['br', 'high', 'low', 'alm', 'als']),
        ('Pretax I see', ['health', 'ret']),
        ('Ceilings and shares I see', ['base', 'ytd', 'med', 'ss']),
        ('After tax I see', ['garn', 'union']),
    ],
    [
        ('Body of the export', ['reg', 'ot', 'rate']),
        ('Roster rows', ['union', 'garn', 'ret', 'health']),
        ('Certificate row', ['cue']),
        ('Chart rows. Column S and Column M are both on the roster.', ['als', 'alm', 'br', 'low', 'high']),
        ('Payroll-tax rows', ['ytd', 'base', 'ss', 'med']),
    ],
    [
        ('Source certificate', ['cue']),
        ('Source chart. Column S and Column M are both listed. The certificate mark controls which column is applied.', ['low', 'high', 'br', 'als', 'alm']),
        ('Source clock and pay', ['ot', 'reg', 'rate']),
        ('Source elections', ['ret', 'health']),
        ('Source payroll tax', ['ss', 'med', 'ytd', 'base']),
        ('Source after-tax', ['garn', 'union']),
    ],
]

BODY = ['cue', 'reg', 'ot', 'rate', 'ret', 'health', 'ytd', 'base', 'ss', 'med', 'als', 'alm', 'br', 'low', 'high', 'union', 'garn']
NEED = (
    'employee', 'filing_status', 'regular_hours', 'overtime_hours', 'hourly_rate',
    'retirement_percent', 'health_premium', 'ytd_ss_wages', 'ss_wage_base',
    'ss_rate_percent', 'medicare_rate_percent', 'allowance_single', 'allowance_married',
    'bracket_limit', 'rate_low_percent', 'rate_high_percent', 'union_dues', 'garnishment',
)
FACT = [
    ('reg', 'regular_hours'), ('ot', 'overtime_hours'), ('rate', 'hourly_rate'),
    ('ret', 'retirement_percent'), ('health', 'health_premium'), ('ytd', 'ytd_ss_wages'),
    ('base', 'ss_wage_base'), ('ss', 'ss_rate_percent'), ('med', 'medicare_rate_percent'),
    ('als', 'allowance_single'), ('alm', 'allowance_married'), ('br', 'bracket_limit'),
    ('low', 'rate_low_percent'), ('high', 'rate_high_percent'), ('union', 'union_dues'),
    ('garn', 'garnishment'),
]


def has_token(text, token):
    raw = text.lower()
    needle = token.lower()
    start = 0
    while True:
        i = raw.find(needle, start)
        if i < 0:
            return False
        before = raw[i - 1] if i else ' '
        after_at = i + len(needle)
        after = raw[after_at] if after_at < len(raw) else ' '
        if not before.isalnum() and not after.isalnum():
            return True
        start = i + 1


def forbid(text):
    if any(ch.isdigit() for ch in text):
        return True
    if 'out of' in text.lower():
        return True
    for word in ('between', 'range', 'using', 'divided', 'single', 'married'):
        if has_token(text, word):
            return True
    return False


def placeholders(text):
    found = []
    i = 0
    while True:
        a = text.find('{', i)
        if a < 0:
            return found
        b = text.find('}', a)
        if b < 0:
            raise RuntimeError('brace')
        found.append(text[a + 1:b])
        i = b + 1


def check():
    if not (len(NAMES) == len(DEPTS) == len(PERIODS) == len(BUFFERS) == len(PROFILES) == len(INTROS) == len(RULES) == len(CLOSERS) == len(LAYOUTS) == 10):
        raise RuntimeError('count')
    if set(SYN) != set(BODY) - {'cue'}:
        raise RuntimeError('syn')
    for key, labels in SYN.items():
        if len(labels) != 10:
            raise RuntimeError('synlen')
        for label in labels:
            if forbid(label) or '{' in label:
                raise RuntimeError('label')
    for intro in INTROS:
        if sorted(placeholders(intro)) != ['dept', 'edge', 'name', 'period']:
            raise RuntimeError('intro')
        if forbid(intro):
            raise RuntimeError('introtext')
    for text in RULES + CLOSERS:
        if forbid(text) or '{' in text:
            raise RuntimeError('prose')
        low = text.lower()
        if text in RULES:
            for phrase in ('time and a half', 'deferral', 'cafeteria', 'social security', 'medicare', 'ceiling', 'offset', 'lower', 'upper', 'union dues', 'garnishment'):
                if phrase not in low:
                    raise RuntimeError('rule')
        else:
            for phrase in ('compute', 'withhold', 'account', 'retirement', 'cafeteria', 'social security', 'medicare', 'federal', 'union dues', 'garnishment'):
                if phrase not in low:
                    raise RuntimeError('closer')
    for layout in LAYOUTS:
        keys = [key for _title, group in layout for key in group]
        if sorted(keys) != sorted(BODY) or len(keys) != len(set(keys)):
            raise RuntimeError('layout')
        for title, _group in layout:
            if forbid(title) or '{' in title:
                raise RuntimeError('title')
    allowed = {'filing', 'cue'} | set(SYN)
    for profile in PROFILES:
        if set(profile) != allowed:
            raise RuntimeError('profile')
        if profile['filing'] == 'single' and profile['cue'] not in ('Single', 'Filing status: S'):
            raise RuntimeError('cue')
        if profile['filing'] == 'married' and profile['cue'] not in ('Married', 'Filing status: M'):
            raise RuntimeError('cue')
        if any(ch.isdigit() for ch in apply_line(profile)):
            raise RuntimeError('apply')
        if forbid(edge_line(profile)):
            raise RuntimeError('edge')
        seen = {}
        for key in SYN:
            token = profile[key]
            if token == '0':
                continue
            if token in seen and not (set((seen[token], key)) == {'ytd', 'base'}):
                raise RuntimeError('dup')
            seen[token] = key
    for pool in (NAMES, DEPTS, PERIODS):
        for item in pool:
            if forbid(item):
                raise RuntimeError('pool')


def document(seed, index, template, profile, name, dept, period):
    chunks = {'cue': apply_line(profile)}
    for key in SYN:
        chunks[key] = SYN[key][template] + ' ' + BUFFERS[template] + ' ' + shown(seed, index, key, profile[key])
    intro = INTROS[template].format(name=name, dept=dept, period=period, edge=edge_line(profile))
    lines = [intro]
    for title, group in LAYOUTS[template]:
        lines.append('')
        lines.append(title)
        for key in group:
            lines.append(chunks[key])
    lines.append('')
    lines.append(RULES[template])
    lines.append('')
    lines.append(CLOSERS[template])
    return '\n'.join(lines)


def facts_for(name, profile):
    facts = {'employee': name, 'filing_status': profile['filing']}
    for key, fact_name in FACT:
        facts[fact_name] = as_number(profile[key])
    return facts


def ok_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    return all(ch.isalnum() or ch == '-' for ch in rest)


def fold(text):
    return ' '.join(text.split()).lower()


def skeleton(text):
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


def build(seed, count):
    check()
    profiles = perm(seed, 'profile', len(PROFILES))
    templates = perm(seed, 'template', len(INTROS))
    names = perm(seed, 'name', len(NAMES))
    depts = perm(seed, 'dept', len(DEPTS))
    periods = perm(seed, 'period', len(PERIODS))
    tag = digest(seed, 'batch').hex()[:6]
    rows = []
    for i in range(count):
        profile = PROFILES[profiles[i % len(profiles)]]
        template = templates[i % len(templates)]
        name = NAMES[names[i % len(names)]]
        dept = DEPTS[depts[i % len(depts)]]
        period = PERIODS[periods[i % len(periods)]]
        if count >= 2 and i == count - 1:
            have = {PROFILES[profiles[j % len(profiles)]]['filing'] for j in range(count - 1)}
            if len(have) < 2:
                need = 'married' if 'single' in have else 'single'
                for slot in profiles:
                    if PROFILES[slot]['filing'] == need:
                        profile = PROFILES[slot]
                        break
        text = document(seed, i, template, profile, name, dept, period)
        rows.append({
            'id': 'v-' + tag + '-' + f'{i:02d}',
            'sample_no': 38,
            'input': text,
            'facts': facts_for(name, profile),
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    rows = build(args.seed, args.per_task)
    seen_ids = set()
    seen_inputs = set()
    skel = {}
    statuses = set()
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise RuntimeError('keys')
        if not ok_id(row['id']) or row['id'] in seen_ids or row['sample_no'] != 38:
            raise RuntimeError('id')
        seen_ids.add(row['id'])
        folded = fold(row['input'])
        if folded in seen_inputs:
            raise RuntimeError('input')
        seen_inputs.add(folded)
        token = skeleton(row['input'])
        skel[token] = skel.get(token, 0) + 1
        facts = row['facts']
        if tuple(facts) != NEED:
            raise RuntimeError('facts')
        if not isinstance(facts['employee'], str) or not facts['employee'].strip():
            raise RuntimeError('employee')
        if facts['employee'] not in row['input']:
            raise RuntimeError('employee')
        if facts['filing_status'] not in ('single', 'married'):
            raise RuntimeError('filing')
        statuses.add(facts['filing_status'])
        if facts['filing_status'] == 'single':
            if 'Single' not in row['input'] and 'Filing status: S' not in row['input']:
                raise RuntimeError('cue')
            if 'Married' in row['input'] or 'Filing status: M' in row['input']:
                raise RuntimeError('spill')
        else:
            if 'Married' not in row['input'] and 'Filing status: M' not in row['input']:
                raise RuntimeError('cue')
            if 'Single' in row['input'] or 'Filing status: S' in row['input']:
                raise RuntimeError('spill')
        for key in NEED[2:]:
            value = facts[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise RuntimeError('number')
    if args.per_task >= 2 and len(statuses) < 2:
        raise RuntimeError('status')
    if rows and max(skel.values()) > len(rows) // 2:
        raise RuntimeError('variety')
    for row in rows:
        print(json.dumps(row))


if __name__ == '__main__':
    main()
