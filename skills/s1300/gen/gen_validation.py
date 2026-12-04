import argparse
import hashlib
import json

NL = chr(10)

FIRST = (
    'Caleb', 'Inez', 'Otto', 'Priya', 'Soren', 'Leona', 'Hugo', 'Tamsin',
    'Wesley', 'Nadia', 'Felix', 'Ida', 'Clara', 'Jonah', 'Esme', 'Patrick',
    'Lila', 'Gideon', 'Helena', 'Andre', 'Willa', 'Marco', 'Freya', 'Nolan',
)
LAST = (
    'Pender', 'Voss', 'Keene', 'Aldridge', 'Moreau', 'Sato', 'Brennan', 'Okoye',
    'Dalton', 'Freeman', 'Ibarra', 'Nguyen', 'Walsh', 'Petrov', 'Quincy', 'Bloom',
    'Harlow', 'Estevez', 'Kline', 'Navarro', 'Shah', 'Duval', 'Crowe', 'Lang',
)
AGENCIES = (
    'Ridge County Community Action',
    'North Harbor Energy Office',
    'Prairie Light Weatherization',
    'Cedar Parish Action Agency',
    'Ironwood Public Energy',
    'Lakeshore Community Services',
    'Red Mesa Housing Desk',
    'Blackbird County Action',
    'Sumner Energy Desk',
    'Hollis Valley Community Action',
    'Bright Ford Weatherization',
    'Stone Ford Weatherization',
)
TOWNS = (
    'Millford', 'Harrow', 'Oak Springs', 'River Junction', 'Caldera', 'Pine Orchard',
    'West Lark', 'Dunlow', 'Amber Glen', 'Copper Flats', 'Yarrow Station', 'Benton Falls',
)
STATES = (
    'Eastland', 'Calver', 'Norwick', 'Pellam', 'Sable', 'Westmark',
    'Highmere', 'Dunshire', 'Kestrel', 'Bromley', 'Marren', 'Ostland',
)
STREETS = (
    'Cedar Lane', 'Maple Court', 'Orchard Street', 'Hill Road', 'Depot Street', 'Quarry Road',
    'Birch Avenue', 'Canal Street', 'Weaver Lane', 'Cinder Path', 'Larkspur Drive', 'Pond Road',
)
FUELS = ('natural gas', 'fuel oil', 'electricity', 'propane', 'wood', 'kerosene')
DWELLINGS = (
    'site-built house', 'mobile home', 'duplex', 'brick bungalow', 'frame cottage', 'split-level house',
)
MEASURES = (
    'attic insulation and bypass air sealing',
    'wall insulation',
    'furnace replacement',
    'duct sealing',
    'floor insulation',
    'infiltration reduction',
)
AUDITORS = (
    'Helen Briggs', 'Denise Okada', 'Paul Rourke', 'Sylvia Kemp',
    'Owen Hartley', 'Mae Ellison', 'Carl Duarte', 'Nina Pell',
)
MONTHS = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)
SIZES = (1, 2, 3, 4, 5, 6, 7, 8, 10, 12)
MODES = ('equal', 'over1', 'under1', 'zero', 'well_under', 'well_over', 'modest_under')


def hashed(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode())


def pick_int(seed, n, modulo):
    return int.from_bytes(hashed(seed, n).digest()[:8], 'big') % modulo


def money(n):
    return '$' + format(n, ',')


def join(lines):
    return NL.join(lines)


def strip_thousands(text):
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == ',' and out and out[-1].isdigit() and i + 1 < len(text) and text[i + 1].isdigit():
            i += 1
            continue
        out.append(ch)
        i += 1
    return ''.join(out)


def has_number(text, number):
    folded = strip_thousands(text)
    token = str(number)
    start = 0
    while True:
        j = folded.find(token, start)
        if j < 0:
            return False
        end = j + len(token)
        before = folded[j - 1] if j else ''
        after = folded[end] if end < len(folded) else ''
        if (not before.isdigit()) and (not after.isdigit()) and before != '-':
            return True
        start = j + 1


def boundary(ch):
    if ch == '':
        return True
    return not (ch.isalnum() or ch == '_')


def has_phrase(text, phrase):
    start = 0
    while True:
        j = text.find(phrase, start)
        if j < 0:
            return False
        end = j + len(phrase)
        before = text[j - 1] if j else ''
        after = text[end] if end < len(text) else ''
        if boundary(before) and boundary(after):
            return True
        start = j + 1


def choose(seed, i, key, seq):
    return seq[(i + pick_int(seed, key, len(seq))) % len(seq)]


def unique_name(seed, tag, used):
    k = 0
    while k < 100:
        fn = FIRST[pick_int(seed, 'fn-' + tag + '-' + str(k), len(FIRST))]
        ln = LAST[pick_int(seed, 'ln-' + tag + '-' + str(k), len(LAST))]
        name = fn + ' ' + ln
        if name not in used:
            used.add(name)
            return name
        k += 1
    raise SystemExit('names')


def pick_unused(seed, tag, low, span, banned):
    k = 0
    while k < 60:
        n = low + pick_int(seed, tag + '-' + str(k), span)
        if n not in banned:
            return n
        k += 1
    raise SystemExit('unused')


def address(ctx):
    return str(ctx['street_no']) + ' ' + ctx['street'] + ', ' + ctx['town'] + ', ' + ctx['state']


def person_word(s):
    if s == 1:
        return 'person'
    return 'persons'


def ascending():
    return list(range(1, 13))


def descending():
    return list(range(12, 0, -1))


def window_order(size):
    if size <= 1:
        return [1, 2, 3]
    if size >= 12:
        return [10, 11, 12]
    return [size - 1, size, size + 1]


def render_table(ctx, order, kind):
    year = ctx['year']
    limits = ctx['limits']
    priors = ctx['priors']
    lines = []
    if kind == 'prior_pipes':
        lines.append(
            'persons | superseded posting (' + str(year - 1) + ') | income limit (program year ' + str(year) + ')'
        )
        lines.append('Use the column headed income limit. Do not use the superseded posting.')
        for s in order:
            lines.append(str(s) + ' ' + person_word(s) + ' | ' + money(priors[s]) + ' | ' + money(limits[s]))
    elif kind == 'plain_pipes':
        lines.append('persons | income limit (program year ' + str(year) + ')')
        for s in order:
            lines.append(str(s) + ' ' + person_word(s) + ' | ' + money(limits[s]))
    elif kind == 'prose':
        lines.append('Income limits by household size for program year ' + str(year))
        for s in order:
            lines.append('Household size ' + str(s) + ': income limit ' + money(limits[s]))
    elif kind == 'prose_prior':
        lines.append(
            'Program year ' + str(year) + ' schedule. On each line the income limit follows the superseded posting and is the figure that applies.'
        )
        for s in order:
            lines.append(
                'Household size ' + str(s) + ': superseded posting ' + money(priors[s]) + '; income limit ' + money(limits[s])
            )
    elif kind == 'sentences':
        bits = []
        for s in order:
            bits.append('household size ' + str(s) + ' is limited to ' + money(limits[s]))
        lines.append('Adopted income limits for program year ' + str(year) + ': ' + '; '.join(bits) + '.')
    elif kind == 'limit_first':
        lines.append('income limit (program year ' + str(year) + ') | persons')
        for s in order:
            lines.append(money(limits[s]) + ' | ' + str(s) + ' ' + person_word(s))
    elif kind == 'window':
        lines.append('Excerpt of income limits for program year ' + str(year) + ', rows nearest this household')
        for s in order:
            lines.append('Household size ' + str(s) + ': income limit ' + money(limits[s]))
    else:
        raise SystemExit('bad table kind')
    return join(lines)


def doc_client_file(ctx):
    table = render_table(ctx, ascending(), 'prior_pipes')
    lines = [
        'CLIENT FILE COVER',
        ctx['agency'],
        'File ' + ctx['file_no'],
        'Opened ' + ctx['date'],
        'Program: publicly financed weatherization (Weatherization Assistance Program).',
        'Reviewer: ' + ctx['auditor'],
        'Work order: verify income eligibility for this participant before any publicly financed weatherization measure is scheduled.',
        '',
        'Dwelling',
        'Address: ' + address(ctx),
        'Building: ' + ctx['dwelling'],
        'Occupancy: ' + ctx['tenure'],
        'Primary heating fuel: ' + ctx['fuel'],
        'Measure on hold: ' + ctx['measure'],
        'Projected materials cost: ' + money(ctx['cost']),
        'Weatherization priority score: ' + str(ctx['score']),
        '',
        'Intake application',
        'Applicant: ' + ctx['name'],
        'Persons in this household: ' + str(ctx['size']),
        'Current-year gross household income, all sources: ' + money(ctx['income']),
        '',
        'The schedule below is the income limit this grantee applies for this program year.',
        table,
    ]
    return join(lines)


def doc_clipboard(ctx):
    table = render_table(ctx, descending(), 'plain_pipes')
    lines = [
        'CLIPBOARD PACKET',
        ctx['agency'] + ', field copy',
        'Visit date ' + ctx['date'] + '. File ' + ctx['file_no'] + '. Auditor ' + ctx['auditor'] + '.',
        'Task on this visit: verify income eligibility of the participant for the publicly financed weatherization program.',
        '',
        'Income-limit card',
        'These are the income limits the grantee adopted for this program year. Larger households are printed first.',
        table,
        '',
        'Site notes',
        'The ' + ctx['dwelling'] + ' at ' + address(ctx) + ' heats with ' + ctx['fuel'] + '.',
        'Occupancy is ' + ctx['tenure'] + '.',
        'Crew supply quote for ' + ctx['measure'] + ': ' + money(ctx['cost']) + '.',
        'Priority score recorded on the door: ' + str(ctx['score']) + '.',
        '',
        'Certification written on site',
        'Certified annual gross income of this household: ' + money(ctx['income']),
        'Household members counted on the application: ' + str(ctx['size']),
        'Participant: ' + ctx['name'],
    ]
    return join(lines)


def doc_email(ctx):
    table = render_table(ctx, ascending(), 'prose')
    lines = [
        'INTAKE DESK EMAIL',
        'From: ' + ctx['auditor'] + ', intake desk, ' + ctx['agency'],
        'To: energy auditor on rotation',
        'Date: ' + ctx['date'],
        'Subject: verify income eligibility, participant ' + ctx['name'],
        '',
        'Please verify income eligibility for the publicly financed weatherization program.',
        'The job is a ' + ctx['dwelling'] + ' at ' + address(ctx) + ', ' + ctx['tenure'] + ', heated with ' + ctx['fuel'] + '.',
        'We are holding ' + ctx['measure'] + '.',
        'Quoted price for that scope: ' + money(ctx['cost']) + '.',
        'Priority score: ' + str(ctx['score']) + '. File ' + ctx['file_no'] + '.',
        '',
        'Client name: ' + ctx['name'],
        'Number of people living in the home: ' + str(ctx['size']),
        'Household yearly gross income before taxes, all sources: ' + money(ctx['income']),
        '',
        'Schedule pasted from the grantee manual. These adopted figures are the income limits for program year ' + str(ctx['year']) + '.',
        table,
    ]
    return join(lines)


def doc_slips(ctx):
    table = render_table(ctx, ascending(), 'plain_pipes')
    used = ctx['used']
    decoys = []
    j = 0
    while j < 3:
        name = unique_name(ctx['seed'], 'decoy-' + str(ctx['i']) + '-' + str(j), used)
        size_j = 1 + pick_int(ctx['seed'], 'ds-' + str(ctx['i']) + '-' + str(j), 12)
        inc = ctx['limits'][size_j] - 960 - pick_int(ctx['seed'], 'di-' + str(ctx['i']) + '-' + str(j), 12) * 35
        banned = set(ctx['limits'].values()) | set(ctx['priors'].values())
        banned.add(ctx['income'])
        banned.add(ctx['limit'])
        banned.add(ctx['cost'])
        banned.add(ctx['score'])
        guard = 0
        while inc in banned or inc <= 0:
            inc += 41
            guard += 1
            if guard > 100:
                raise SystemExit('decoy')
        town = TOWNS[(j + pick_int(ctx['seed'], 'dt-' + str(ctx['i']) + '-' + str(j), len(TOWNS))) % len(TOWNS)]
        if town == ctx['town']:
            town = TOWNS[(TOWNS.index(town) + 1) % len(TOWNS)]
        decoys.append((name, size_j, inc, town))
        j += 1
    slips = list(decoys)
    pos = pick_int(ctx['seed'], 'slipos-' + str(ctx['i']), 4)
    slips.insert(pos, (ctx['name'], ctx['size'], ctx['income'], ctx['town']))
    lines = [
        'SLIP BATCH',
        ctx['agency'],
        'Intake day ' + ctx['date'] + '. Batch ' + ctx['file_no'] + '. Clerk ' + ctx['auditor'] + '.',
        'Verify income eligibility for participant ' + ctx['name'] + ' only, for the publicly financed weatherization program.',
        'The other slips were taken the same day and are outside this review.',
        'Dwelling for that participant: ' + ctx['dwelling'] + ' at ' + address(ctx) + ', ' + ctx['tenure'] + ', fuel ' + ctx['fuel'] + '.',
        'Measure on hold: ' + ctx['measure'] + '.',
        'Crew supply quote: ' + money(ctx['cost']) + '.',
        'Priority score: ' + str(ctx['score']) + '.',
        '',
    ]
    for name, size, inc, town in slips:
        lines.append('Intake slip')
        lines.append('Name: ' + name)
        lines.append('Persons in this household: ' + str(size))
        lines.append('Current-year gross household income, all sources: ' + money(inc))
        lines.append('Town: ' + town)
        lines.append('')
    lines.append('Income-limit schedule the grantee adopted for this program. Match the household size on the slip under review.')
    lines.append(table)
    return join(lines)


def doc_manual(ctx):
    table = render_table(ctx, ascending(), 'sentences')
    lines = [
        'MANUAL SECTION 4.2',
        ctx['agency'] + ' grantee manual',
        'Revision date ' + ctx['date'] + '. Reference ' + ctx['file_no'] + '.',
        'This section is the income schedule for the publicly financed weatherization program.',
        'Auditors verify income eligibility of each participant against this section.',
        'The figures were adopted by the grantee for program year ' + str(ctx['year']) + '.',
        '',
        table,
        '',
        'Client data sheet attached to the work order',
        'All-source annual gross income on the application: ' + money(ctx['income']),
        'Name on the application: ' + ctx['name'],
        'People in the household, including the applicant: ' + str(ctx['size']),
        'Service address: ' + address(ctx),
        'Dwelling: ' + ctx['dwelling'],
        'Heating fuel: ' + ctx['fuel'],
        'Occupancy: ' + ctx['tenure'],
        'Measure requested: ' + ctx['measure'],
        'Blower-door supplies quote: ' + money(ctx['cost']),
        'Priority score: ' + str(ctx['score']),
        'Assigned auditor: ' + ctx['auditor'],
    ]
    return join(lines)


def doc_checklist(ctx):
    table = render_table(ctx, descending(), 'prose')
    lines = [
        'COMPLETENESS CHECKLIST',
        ctx['agency'] + ' -- Weatherization Assistance Program',
        'File ' + ctx['file_no'] + '    Date ' + ctx['date'] + '    Reviewer ' + ctx['auditor'],
        'Funding: publicly financed weatherization.',
        '',
        '[x] Ownership or rental permission matches the occupancy noted below',
        '[x] Fuel record: ' + ctx['fuel'],
        '[x] Dwelling: ' + ctx['dwelling'] + ' at ' + address(ctx),
        '[x] Occupancy: ' + ctx['tenure'],
        '[x] Measure requested: ' + ctx['measure'],
        '[x] Materials quote on file: ' + money(ctx['cost']),
        '[x] Priority score: ' + str(ctx['score']),
        '[ ] Income eligibility -- verify income eligibility for this participant before releasing the job',
        '',
        'Box C, income certification',
        'Intake certification of current-year gross income for the household: ' + money(ctx['income']),
        'Printed name: ' + ctx['name'],
        'Count of household members: ' + str(ctx['size']),
        '',
        'Box D, income limits the grantee adopted (larger households printed first)',
        table,
    ]
    return join(lines)


def doc_memo(ctx):
    table = render_table(ctx, descending(), 'prose_prior')
    lines = [
        'ELIGIBILITY MEMORANDUM',
        'To: ' + ctx['auditor'],
        'From: intake unit, ' + ctx['agency'],
        'Date: ' + ctx['date'],
        'Re: file ' + ctx['file_no'] + ', publicly financed weatherization',
        '',
        ctx['name'] + ' applied for weatherization assistance on the ' + ctx['dwelling'] + ' at ' + address(ctx) + '.',
        'The home heats with ' + ctx['fuel'] + '. Occupancy: ' + ctx['tenure'] + '.',
        'The crew would install ' + ctx['measure'] + ' if the file clears review.',
        'Supply quote: ' + money(ctx['cost']) + '.',
        'Priority score: ' + str(ctx['score']) + '.',
        '',
        'Please verify income eligibility for this participant.',
        'Residents in the dwelling: ' + str(ctx['size']) + '.',
        'The schedule runs from larger households to smaller ones.',
        table,
        'The combined gross income of the household for the current year is ' + money(ctx['income']) + '.',
    ]
    return join(lines)


def doc_extract(ctx):
    table = render_table(ctx, ascending(), 'limit_first')
    lines = [
        'SYSTEM EXTRACT WAP-INTAKE',
        'Agency: ' + ctx['agency'],
        'Program: publicly financed weatherization',
        'Extract date: ' + ctx['date'],
        'Operator note: verify income eligibility prior to releasing measures for this participant.',
        '',
        'Codebook',
        'client -- name as printed on the intake form',
        'reported gross annual income -- dollars for the current year, whole household, before taxes',
        'occupants -- people living in the home',
        'The table at the bottom lists the program income limit by household size, amount first.',
        'Fuel, dwelling, tenure, measure, materials quote, and priority score describe the job.',
        '',
        'Client row',
        'client: ' + ctx['name'],
        'reported gross annual income: ' + money(ctx['income']),
        'occupants: ' + str(ctx['size']),
        'fuel: ' + ctx['fuel'],
        'dwelling: ' + ctx['dwelling'],
        'tenure: ' + ctx['tenure'],
        'site: ' + address(ctx),
        'measure: ' + ctx['measure'],
        'materials quote: ' + money(ctx['cost']),
        'priority score: ' + str(ctx['score']),
        'file: ' + ctx['file_no'],
        'auditor: ' + ctx['auditor'],
        '',
        'Income limit table adopted for program year ' + str(ctx['year']),
        table,
    ]
    return join(lines)


def doc_board(ctx):
    table = render_table(ctx, ascending(), 'prose')
    lines = [
        'COMMITTEE DOCKET',
        ctx['agency'] + ' weatherization committee',
        'Meeting date ' + ctx['date'] + '. Docket ' + ctx['file_no'] + '.',
        'Program: publicly financed weatherization.',
        'Clerk ' + ctx['auditor'] + ' will verify income eligibility for the participant and mark the docket before the vote.',
        '',
        'Income limits adopted for this program year',
        table,
        '',
        'Application under review',
        'Subject participant: ' + ctx['name'],
        'Number of household occupants: ' + str(ctx['size']),
        'Household gross income for the current year, all sources: ' + money(ctx['income']),
        'Service address: ' + address(ctx),
        'Structure: ' + ctx['dwelling'],
        'Heat: ' + ctx['fuel'],
        'Occupancy: ' + ctx['tenure'],
        'Work proposed: ' + ctx['measure'],
        'Contractor materials figure: ' + money(ctx['cost']),
        'Priority score: ' + str(ctx['score']),
    ]
    return join(lines)


def doc_visit(ctx):
    table = render_table(ctx, window_order(ctx['size']), 'window')
    lines = [
        'SITE VISIT LOG',
        'Energy auditor: ' + ctx['auditor'],
        'Agency: ' + ctx['agency'],
        'On site ' + ctx['date'] + '. File ' + ctx['file_no'] + '.',
        'Program: publicly financed weatherization.',
        'Follow-up after the visit: verify income eligibility for this participant using the certification and the limit excerpt.',
        '',
        'Site',
        address(ctx),
        ctx['dwelling'] + '; fuel ' + ctx['fuel'] + '; occupancy ' + ctx['tenure'] + '.',
        'Talked through ' + ctx['measure'] + '.',
        'Rough materials figure: ' + money(ctx['cost']) + '.',
        'Priority score: ' + str(ctx['score']) + '.',
        '',
        'Signature',
        'Weatherization client: ' + ctx['name'],
        '',
        'Roster',
        'Persons counted for this household: ' + str(ctx['size']),
        '',
        'Income certification',
        'The total gross income for the current year for the entire household is ' + money(ctx['income']) + '.',
        '',
        'Limit excerpt adopted by the grantee',
        'Rows nearest this household size. The income limit is the figure on the matching row.',
        table,
    ]
    return join(lines)


TEMPLATES = (
    doc_client_file,
    doc_clipboard,
    doc_email,
    doc_slips,
    doc_manual,
    doc_checklist,
    doc_memo,
    doc_extract,
    doc_board,
    doc_visit,
)


def make_ctx(seed, i, used):
    size = SIZES[(i + pick_int(seed, 'size-shift', len(SIZES))) % len(SIZES)]
    base_shift = pick_int(seed, 'base-' + str(i), 25) * 40
    limits = {}
    s = 1
    while s <= 12:
        jitter = pick_int(seed, 'lim-' + str(i) + '-' + str(s), 17) * 25
        limits[s] = 19200 + base_shift + (s - 1) * 7480 + jitter
        s += 1
    vals = []
    s = 1
    while s <= 12:
        vals.append(limits[s])
        s += 1
    if vals != sorted(vals) or len(set(vals)) != 12:
        raise SystemExit('limit order')
    priors = {}
    s = 1
    while s <= 12:
        priors[s] = limits[s] - 2500
        if priors[s] in limits.values() or priors[s] <= 0:
            raise SystemExit('prior')
        s += 1
    if len(set(priors.values())) != 12:
        raise SystemExit('prior dup')
    mode = MODES[(i + pick_int(seed, 'mode-shift', len(MODES))) % len(MODES)]
    limit = limits[size]
    if mode == 'equal':
        income = limit
    elif mode == 'over1':
        income = limit + 1
    elif mode == 'under1':
        income = limit - 1
    elif mode == 'zero':
        income = 0
    elif mode == 'well_under':
        pct = 32 + pick_int(seed, 'pct-' + str(i), 22)
        income = (limit * pct) // 100
    elif mode == 'well_over':
        pct = 118 + pick_int(seed, 'pct-' + str(i), 55)
        income = (limit * pct) // 100
    else:
        pct = 76 + pick_int(seed, 'pct-' + str(i), 16)
        income = (limit * pct) // 100
    banned_income = set(limits.values()) | set(priors.values())
    if mode != 'equal':
        if mode in ('under1', 'well_under', 'modest_under'):
            step = -7
        else:
            step = 7
        guard = 0
        while income in banned_income:
            income += step
            guard += 1
            if income < 0 or guard > 80:
                raise SystemExit('income nudge')
    if mode == 'equal' and income != limit:
        raise SystemExit('mode')
    if mode in ('over1', 'well_over') and income <= limit:
        raise SystemExit('mode')
    if mode in ('under1', 'well_under', 'modest_under') and not (income < limit):
        raise SystemExit('mode')
    if mode == 'zero' and income != 0:
        raise SystemExit('mode')
    if limit <= 0 or income < 0 or size < 1 or size > 12:
        raise SystemExit('range')
    cost = 640 + pick_int(seed, 'cost-' + str(i), 28) * 25
    score = 50 + pick_int(seed, 'score-' + str(i), 36)
    if cost == income or cost == limit or score == size or score == income:
        raise SystemExit('distractor')
    banned = set(limits.values()) | set(priors.values())
    banned.add(income)
    banned.add(limit)
    banned.add(cost)
    banned.add(score)
    banned.add(size)
    street_no = pick_unused(seed, 'st-' + str(i), 220, 600, banned)
    banned.add(street_no)
    file_n = pick_unused(seed, 'file-' + str(i), 14000, 70000, banned)
    year = 2025 + pick_int(seed, 'yr-' + str(i), 2)
    month = 1 + pick_int(seed, 'mo-' + str(i), 12)
    day = 1 + pick_int(seed, 'dy-' + str(i), 28)
    if day == size:
        if day < 28:
            day = 28
        else:
            day = 27
    if pick_int(seed, 'ten-' + str(i), 2) == 0:
        tenure = 'owner occupied'
    else:
        tenure = 'renter, owner permission filed'
    ctx = {
        'seed': seed,
        'i': i,
        'used': used,
        'name': unique_name(seed, 'p-' + str(i), used),
        'size': size,
        'income': income,
        'limit': limit,
        'limits': limits,
        'priors': priors,
        'cost': cost,
        'score': score,
        'year': year,
        'date': str(day) + ' ' + MONTHS[month - 1] + ' ' + str(year),
        'file_no': 'WA-' + str(file_n),
        'street_no': street_no,
        'agency': choose(seed, i, 'ag', AGENCIES),
        'town': choose(seed, i, 'town', TOWNS),
        'state': choose(seed, i, 'state', STATES),
        'street': choose(seed, i, 'street', STREETS),
        'fuel': choose(seed, i, 'fuel', FUELS),
        'dwelling': choose(seed, i, 'dwell', DWELLINGS),
        'measure': choose(seed, i, 'meas', MEASURES),
        'auditor': choose(seed, i, 'aud', AUDITORS),
        'tenure': tenure,
        'mode': mode,
    }
    return ctx


def validate_row(ctx, text):
    name = ctx['name']
    size = ctx['size']
    income = ctx['income']
    limit = ctx['limit']
    cost = ctx['cost']
    low = text.lower()
    for needle in (
        'verify',
        'income',
        'eligibility',
        'participant',
        'publicly financed',
        'weatherization',
    ):
        if needle not in low:
            raise SystemExit('missing phrase')
    scrub = low.replace('eligibility', '')
    if 'eligible' in scrub:
        raise SystemExit('leak')
    if not has_phrase(text, name):
        raise SystemExit('name')
    if money(income) not in text or not has_number(text, income):
        raise SystemExit('income')
    if money(limit) not in text or not has_number(text, limit):
        raise SystemExit('limit')
    if not has_number(text, size):
        raise SystemExit('size')
    size_ok = False
    pair_ok = False
    income_ok = False
    cost_ok = False
    for line in text.split(NL):
        low_line = line.lower()
        if has_number(line, size) and (
            'person' in low_line
            or 'household' in low_line
            or 'occupant' in low_line
            or 'resident' in low_line
            or 'people' in low_line
        ):
            size_ok = True
        if has_number(line, size) and has_number(line, limit):
            pair_ok = True
        if has_number(line, income) and 'income' in low_line and 'gross' in low_line:
            income_ok = True
        if has_number(line, cost) and 'income' not in low_line:
            cost_ok = True
    if not (size_ok and pair_ok and income_ok and cost_ok):
        raise SystemExit('lines')
    for bad in ('participant_name', 'household_size', 'annual_income', 'income_limit'):
        if bad in text:
            raise SystemExit('schema key')


def wording_key(text):
    out = []
    digit = False
    space = False
    for ch in text.strip():
        if ch.isdigit():
            if not digit:
                out.append('0')
            digit = True
            space = False
        elif ch.isspace():
            digit = False
            if not space:
                out.append(' ')
            space = True
        else:
            digit = False
            space = False
            out.append(ch)
    return ''.join(out).strip()


def valid_id(value):
    if type(value) is not str or not value.startswith('v-'):
        return False
    body = value[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def validate_set(rows):
    seen_in = set()
    seen_id = set()
    counts = {}
    fact_keys = [
        'participant_name',
        'household_size',
        'annual_income',
        'income_limit',
    ]
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise SystemExit('row keys')
        if row['sample_no'] != 1300 or type(row['sample_no']) is not int:
            raise SystemExit('sample')
        if not valid_id(row['id']) or row['id'] in seen_id:
            raise SystemExit('id')
        seen_id.add(row['id'])
        facts = row['facts']
        if list(facts.keys()) != fact_keys:
            raise SystemExit('fact keys')
        if type(facts['participant_name']) is not str or not facts['participant_name'].strip():
            raise SystemExit('name type')
        if type(facts['household_size']) is not int:
            raise SystemExit('size type')
        if type(facts['annual_income']) is not int or type(facts['income_limit']) is not int:
            raise SystemExit('money type')
        folded = ' '.join(row['input'].lower().split())
        if folded in seen_in:
            raise SystemExit('dup input')
        seen_in.add(folded)
        key = wording_key(row['input'])
        counts[key] = counts.get(key, 0) + 1
    if len(rows) >= 2:
        half = len(rows) / 2
        for key in counts:
            if counts[key] > half:
                raise SystemExit('wording')


def build_row(seed, i, used):
    ctx = make_ctx(seed, i, used)
    shift = pick_int(seed, 'tpl', len(TEMPLATES))
    text = TEMPLATES[(i + shift) % len(TEMPLATES)](ctx)
    text = text.strip()
    validate_row(ctx, text)
    n = 'id-' + str(i)
    hex6 = hashed(seed, n).hexdigest()[:6]
    return {
        'id': 'v-s1300-' + format(i, '02d') + '-' + hex6,
        'sample_no': 1300,
        'input': text,
        'facts': {
            'participant_name': ctx['name'],
            'household_size': ctx['size'],
            'annual_income': ctx['income'],
            'income_limit': ctx['limit'],
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit('per-task')
    used = set()
    rows = []
    i = 0
    while i < args.per_task:
        rows.append(build_row(args.seed, i, used))
        i += 1
    validate_set(rows)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
