import argparse
import datetime
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 1468

FIRST = (
    'Helen', 'Andre', 'Curtis', 'Nadia', 'Owen', 'Priya', 'Leon', 'Greta',
    'Silas', 'Jonah', 'Ruth', 'Elena', 'Marcus', 'Tessa', 'Calvin', 'Nora',
    'Hector', 'Willa', 'Edgar', 'Pauline', 'Tomas', 'Ingrid', 'Cesar', 'Lydia',
    'Frank', 'Adele', 'Hugo', 'Mina', 'Oscar', 'Thea',
)
LAST = (
    'Hale', 'Okoye', 'Brennan', 'Voss', 'Pacheco', 'Lang', 'Ibarra', 'Cho',
    'Drummond', 'Feld', 'Nwosu', 'Keller', 'Santos', 'Briggs', 'Dalton',
    'Moreau', 'Petrov', 'Shah', 'Adler', 'Crowe', 'Bennet', 'Ortiz', 'Rahman',
    'Doyle', 'Espinoza', 'Kurtz', 'Nguyen', 'Pell', 'Soto', 'Walsh',
)
CARRIERS = (
    'Red Cedar Haulage', 'Lakeshore Tank Lines', 'Mesa Grain Transport',
    'Harbor Belt Logistics', 'Pine County Freight', 'Cinder Flat Carriers',
    'North Siding Express', 'Blue Heron Bulk', 'Iron Range Trucking',
    'Willow Switch Transport',
)
TERMINALS = (
    'Harrow Bend yard', 'Millford gate', 'Oak River dock', 'Salt Creek barn',
    'Gray Spur lot', 'Elm Crossing shop', 'Pine Notch terminal',
    'Low Barrens yard', 'West Kettle dock', 'Cedar Switch gate',
)
COMMODITIES = (
    'bagged flour', 'canned vegetables', 'baled cotton', 'crated hardware',
    'drummed syrup', 'palletized paper', 'boxed tools', 'sack feed',
    'rolled textiles', 'jarred sauce',
)
CUE_GROUPS = {
    'serviceable': ('cleared for service', 'serviceable'),
    'repair_pending': ('repair pending', 'awaiting parts'),
    'out_of_service': ('out of service', 'placed OOS'),
}
PLANS = (
    {
        'state': 'serviceable',
        'cue': 'cleared for service',
        'defects': 0,
        'days': (
            {'gap': 1, 'limit': 11, 'mode': 'sum'},
            {'gap': 1, 'limit': 11, 'mode': 'sum'},
        ),
    },
    {
        'state': 'repair_pending',
        'cue': 'repair pending',
        'defects': 2,
        'days': (
            {'gap': 1, 'limit': 10, 'mode': 'exact'},
        ),
    },
    {
        'state': 'out_of_service',
        'cue': 'out of service',
        'defects': 4,
        'days': (
            {'gap': 1, 'limit': 12, 'mode': 'free'},
            {'gap': 1, 'limit': 12, 'mode': 'over'},
            {'gap': 1, 'limit': 12, 'mode': 'under'},
        ),
    },
    {
        'state': 'serviceable',
        'cue': 'serviceable',
        'defects': 1,
        'days': (
            {'gap': 1, 'limit': 11, 'mode': 'free'},
            {'gap': 1, 'limit': 11, 'mode': 'free'},
            {'gap': 1, 'limit': 11, 'mode': 'zero_drive'},
            {'gap': 2, 'limit': 11, 'mode': 'free'},
        ),
    },
    {
        'state': 'repair_pending',
        'cue': 'awaiting parts',
        'defects': 3,
        'days': (
            {'gap': 1, 'limit': 10, 'mode': 'zero_off'},
            {'gap': 1, 'limit': 10, 'mode': 'free'},
        ),
    },
    {
        'state': 'out_of_service',
        'cue': 'placed OOS',
        'defects': 0,
        'days': (
            {'gap': 1, 'limit': 11, 'mode': 'free'},
            {'gap': 4, 'limit': 12, 'mode': 'free'},
            {'gap': 1, 'limit': 10, 'mode': 'zero_on'},
        ),
    },
    {
        'state': 'serviceable',
        'cue': 'cleared for service',
        'defects': 0,
        'days': (
            {'gap': 1, 'limit': 11, 'mode': 'under'},
        ),
    },
    {
        'state': 'repair_pending',
        'cue': 'repair pending',
        'defects': 5,
        'days': (
            {'gap': 1, 'limit': 12, 'mode': 'heavy'},
            {'gap': 1, 'limit': 12, 'mode': 'heavy'},
        ),
    },
    {
        'state': 'out_of_service',
        'cue': 'out of service',
        'defects': 6,
        'days': (
            {'gap': 1, 'limit': 10, 'mode': 'free'},
            {'gap': 1, 'limit': 10, 'mode': 'exact'},
            {'gap': 2, 'limit': 11, 'mode': 'free'},
        ),
    },
    {
        'state': 'serviceable',
        'cue': 'serviceable',
        'defects': 2,
        'days': (
            {'gap': 1, 'limit': 11, 'mode': 'free'},
            {'gap': 1, 'limit': 11, 'mode': 'under'},
            {'gap': 1, 'limit': 11, 'mode': 'zero_off'},
            {'gap': 3, 'limit': 11, 'mode': 'over'},
        ),
    },
)
PRIORITIES = {
    'exact': 0,
    'zero_drive': 0,
    'zero_off': 0,
    'zero_on': 0,
    'over': 1,
    'under': 1,
    'heavy': 1,
    'sum': 2,
    'free': 3,
}


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def num(seed, n, lo, hi):
    span = hi - lo + 1
    raw = int.from_bytes(digest(seed, n)[:4], 'big')
    return lo + (raw % span)


def take(seed, n, lo, hi, banned):
    span = hi - lo + 1
    start = int.from_bytes(digest(seed, n)[:4], 'big') % span
    step = 0
    while step < span:
        value = lo + ((start + step) % span)
        if value not in banned:
            banned.add(value)
            return value
        step += 1
    raise RuntimeError('empty range')


def alloc_sum(seed, i, di, banned):
    k = 0
    while k < 500:
        drive = num(seed, str(i) + '-sum-d-' + str(di) + '-' + str(k), 220, 660)
        onb = num(seed, str(i) + '-sum-o-' + str(di) + '-' + str(k), 30, 180)
        off = 1440 - drive - onb
        k += 1
        if off < 40 or off > 1080:
            continue
        if drive == onb or drive == off or onb == off:
            continue
        if drive in banned or onb in banned or off in banned:
            continue
        banned.add(drive)
        banned.add(onb)
        banned.add(off)
        return drive, onb, off
    for onb in (36, 48, 64, 96, 128, 150):
        if onb in banned:
            continue
        drive = 240
        while drive <= 640:
            off = 1440 - drive - onb
            drive += 1
            if off < 40 or off > 1080:
                continue
            chosen = drive - 1
            if chosen == onb or chosen == off or onb == off:
                continue
            if chosen in banned or off in banned:
                continue
            banned.add(chosen)
            banned.add(onb)
            banned.add(off)
            return chosen, onb, off
    raise RuntimeError('sum')


def allocate(mode, limit, banned, seed, i, di):
    if mode == 'exact':
        drive = limit * 60
        if drive in banned:
            raise RuntimeError('exact')
        banned.add(drive)
        onb = take(seed, str(i) + '-ex-o-' + str(di), 20, 180, banned)
        off = take(seed, str(i) + '-ex-f-' + str(di), 200, 780, banned)
        return drive, onb, off
    if mode == 'zero_drive':
        banned.add(0)
        onb = take(seed, str(i) + '-zd-o-' + str(di), 30, 220, banned)
        off = take(seed, str(i) + '-zd-f-' + str(di), 200, 860, banned)
        return 0, onb, off
    if mode == 'zero_off':
        banned.add(0)
        drive = take(seed, str(i) + '-zf-d-' + str(di), 120, 560, banned)
        onb = take(seed, str(i) + '-zf-o-' + str(di), 30, 200, banned)
        return drive, onb, 0
    if mode == 'zero_on':
        banned.add(0)
        drive = take(seed, str(i) + '-zo-d-' + str(di), 120, 560, banned)
        off = take(seed, str(i) + '-zo-f-' + str(di), 200, 860, banned)
        return drive, 0, off
    if mode == 'over':
        cap = limit * 60
        drive = take(seed, str(i) + '-ov-d-' + str(di), cap + 25, cap + 110, banned)
        onb = take(seed, str(i) + '-ov-o-' + str(di), 20, 160, banned)
        off = take(seed, str(i) + '-ov-f-' + str(di), 180, 600, banned)
        return drive, onb, off
    if mode == 'under':
        cap = limit * 60
        drive = take(seed, str(i) + '-un-d-' + str(di), cap - 45, cap - 1, banned)
        onb = take(seed, str(i) + '-un-o-' + str(di), 20, 160, banned)
        off = take(seed, str(i) + '-un-f-' + str(di), 180, 700, banned)
        return drive, onb, off
    if mode == 'heavy':
        drive = take(seed, str(i) + '-hv-d-' + str(di), 640, 760, banned)
        onb = take(seed, str(i) + '-hv-o-' + str(di), 400, 520, banned)
        off = take(seed, str(i) + '-hv-f-' + str(di), 460, 620, banned)
        return drive, onb, off
    if mode == 'sum':
        return alloc_sum(seed, i, di, banned)
    if mode == 'free':
        drive = take(seed, str(i) + '-fr-d-' + str(di), 90, 540, banned)
        onb = take(seed, str(i) + '-fr-o-' + str(di), 20, 190, banned)
        off = take(seed, str(i) + '-fr-f-' + str(di), 200, 860, banned)
        return drive, onb, off
    raise RuntimeError('mode')


def choose_name(seed, i, used):
    k = 0
    while k < 400:
        first = FIRST[num(seed, str(i) + '-fn-' + str(k), 0, len(FIRST) - 1)]
        last = LAST[num(seed, str(i) + '-ln-' + str(k), 0, len(LAST) - 1)]
        name = first + ' ' + last
        k += 1
        if name not in used:
            used.add(name)
            return name
    raise RuntimeError('names')


def choose_unit(seed, i, banned, used):
    prefixes = ('TR', 'TK', 'TT', 'TB', 'TX', 'TN', 'TL', 'TS', 'TV', 'TW')
    k = 0
    while k < 500:
        prefix = prefixes[num(seed, str(i) + '-pref-' + str(k), 0, len(prefixes) - 1)]
        number = num(seed, str(i) + '-unum-' + str(k), 100, 899)
        k += 1
        if number in banned:
            continue
        unit = 'Unit ' + prefix + '-' + str(number)
        if unit in used:
            continue
        used.add(unit)
        return unit
    number = 100
    while number < 900:
        if number not in banned:
            unit = 'Unit TR-' + str(number)
            if unit not in used:
                used.add(unit)
                return unit
        number += 1
    raise RuntimeError('unit')


def file_code(seed, i):
    alpha = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
    a = alpha[num(seed, str(i) + '-fa', 0, len(alpha) - 1)]
    b = alpha[num(seed, str(i) + '-fb', 0, len(alpha) - 1)]
    c = alpha[num(seed, str(i) + '-fc', 0, len(alpha) - 1)]
    return 'PK' + a + b + c


def exhibit_label(i):
    letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    n = i
    chars = []
    while True:
        chars.append(letters[n % 26])
        n = n // 26 - 1
        if n < 0:
            break
    chars.reverse()
    return ''.join(chars)


def rule_text(style, limit):
    if limit == 11:
        kind = 'the federal property-carrying daily driving limit of ' + str(limit) + ' hours'
        state = 'Cedar State adopts that federal cap for the date'
    elif limit == 10:
        kind = 'the federal passenger-carrying daily driving limit of ' + str(limit) + ' hours'
        state = 'the High Plains state hours order points back to that federal cap'
    elif limit == 12:
        kind = 'the Wabash intrastate daily driving limit of ' + str(limit) + ' hours'
        state = 'the federal hours-of-service rules stay in the file beside that state cap'
    else:
        raise RuntimeError('limit')
    state_cap = state[0].upper() + state[1:]
    frames = (
        'The limit written on this line is ' + kind + ', and ' + state + '.',
        'Logged against ' + kind + '; ' + state + '.',
        'Regulatory cap recorded here: ' + kind + '. Also noted: ' + state + '.',
        'This entry follows ' + kind + ', while ' + state + '.',
        'Hours were kept under ' + kind + '. ' + state_cap + '.',
        'Applicable cap for the date: ' + kind + ', and ' + state + '.',
        'The retained sheet uses ' + kind + '. ' + state_cap + '.',
        'Dispatch posted ' + kind + ' on this date because ' + state + '.',
        'Compliance line: ' + kind + '. Companion note: ' + state + '.',
        'The log carries ' + kind + '; ' + state + '.',
    )
    return frames[style]


def duty_bits(style, day):
    date = day['date']
    drive = str(day['driving_minutes'])
    onb = str(day['on_duty_minutes'])
    off = str(day['off_duty_minutes'])
    rule = rule_text(style, day['driving_limit_hours'])
    if style == 0:
        body = 'Date ' + date + '. Recorder grid, minutes, top to bottom: off duty ' + off + ', driving ' + drive + ', on duty not driving ' + onb + '.'
    elif style == 1:
        body = 'Duty book ' + date + ': driving ' + drive + ' minutes; on duty not driving ' + onb + ' minutes; off duty ' + off + ' minutes.'
    elif style == 2:
        body = 'Workpaper row ' + date + ' lists on duty not driving ' + onb + ' minutes, then driving ' + drive + ' minutes, then off duty ' + off + ' minutes.'
    elif style == 3:
        body = 'For the log date ' + date + ', off duty was ' + off + ' minutes, on duty not driving was ' + onb + ' minutes, and driving was ' + drive + ' minutes.'
    elif style == 4:
        body = 'Register row ' + date + ': driving ' + drive + ' minutes, off duty ' + off + ' minutes, on duty not driving ' + onb + ' minutes.'
    elif style == 5:
        body = 'Grid cell ' + date + ' records on duty not driving as ' + onb + ' minutes, off duty as ' + off + ' minutes, and driving as ' + drive + ' minutes.'
    elif style == 6:
        body = 'Gate copy dated ' + date + ' carries driving as ' + drive + ' minutes, off duty as ' + off + ' minutes, and on duty not driving as ' + onb + ' minutes.'
    elif style == 7:
        body = 'Time-sheet line ' + date + ': on duty not driving ' + onb + ' minutes, off duty ' + off + ' minutes, driving ' + drive + ' minutes.'
    elif style == 8:
        body = 'Paragraph for ' + date + ': the off-duty bucket shows ' + off + ' minutes, the driving bucket shows ' + drive + ' minutes, and the on-duty-not-driving bucket shows ' + onb + ' minutes.'
    else:
        body = 'Page-two entry ' + date + ' places on duty not driving at ' + onb + ' minutes, driving at ' + drive + ' minutes, and off duty at ' + off + ' minutes.'
    return body + ' ' + rule


def cue_line(style, cue):
    leads = (
        'Status notation: ',
        'Board text: ',
        'Workpaper status: ',
        'Memorandum status: ',
        'Inspection block: ',
        'Grid header status: ',
        'Slip status: ',
        'Jacket status: ',
        'Note status: ',
        'Page-one status: ',
    )
    return leads[style] + cue + '.'


def defect_line(style, defects):
    n = str(defects)
    lines = (
        'Open defect tickets on the service record: ' + n + '.',
        'The service record lists ' + n + ' open defect tickets.',
        'Counted open defect tickets on the service record: ' + n + '.',
        'Service record, open defect tickets: ' + n + '.',
        'Open defect tickets carried on the service record total ' + n + '.',
        'From the service record, open defect tickets equal ' + n + '.',
        'Open defect tickets noted on the service record: ' + n + '.',
        'Jacket entry for open defect tickets on the service record: ' + n + '.',
        'The open defect tickets on the service record number ' + n + '.',
        'Page one records ' + n + ' open defect tickets on the service record.',
    )
    return lines[style]


def join_lines(lines):
    return NL.join(lines).strip()


def render(style, ctx):
    name = ctx['name']
    unit = ctx['unit']
    cue = ctx['cue']
    defects = ctx['defects']
    carrier = ctx['carrier']
    terminal = ctx['terminal']
    commodity = ctx['commodity']
    filecode = ctx['filecode']
    exhibit = ctx['exhibit']
    blocks = (NL + NL).join(duty_bits(style, day) for day in ctx['days'])
    cue_s = cue_line(style, cue)
    def_s = defect_line(style, defects)
    if style == 0:
        return join_lines((
            'RECORD OF DUTY STATUS',
            'Exhibit ' + exhibit + '. Packet ' + filecode + '. Carrier ' + carrier + '. Holding terminal ' + terminal + '. Freight ' + commodity + '.',
            'No co-driver is named, and the trailer seal stayed intact.',
            'The safety desk posts this record of duty status to the carrier file the same evening the driver hands in the grid.',
            'Figures are copied from the driver sheet and the shop card, not recast into a summary.',
            'Sleeper time, when any, is not its own column on this grid.',
            'The safety desk maintains the working hours log and the vehicle service log, including repair status, under the federal hours rules and the state hours order.',
            'Header',
            'Driver name: ' + name,
            'Tractor: ' + unit,
            'Posted duty entries',
            blocks,
            'Vehicle service log',
            cue_s,
            def_s,
            'The service notation is stored with the hours log for this tractor.',
        ))
    if style == 1:
        return join_lines((
            'SHOP STATUS BOARD',
            'Exhibit ' + exhibit + '. Night posting at ' + terminal + ' for ' + carrier + '. Board card ' + filecode + '. Load is ' + commodity + '.',
            'The night shop copies the board onto the vehicle file before the next dispatch.',
            'Figures come from the shop card and the driver sheet and are not rolled into a total.',
            'Night shift maintains the vehicle service log and repair status here, and maintains the working hours log in the duty lines below, under the federal hours rules and the state hours order.',
            'Tractor: ' + unit,
            cue_s,
            def_s,
            'Driver name: ' + name,
            'Duty lines',
            blocks,
            'Filed by the night shop after the driver turned in the sheet.',
        ))
    if style == 2:
        return join_lines((
            'SAFETY AUDIT WORKPAPER',
            'Exhibit ' + exhibit + '. Subject carrier ' + carrier + '. Review site ' + terminal + '. Workpaper ' + filecode + '. Commodity sample ' + commodity + '.',
            'The auditor transcribes the driver sheet and the shop card into this workpaper without combining the buckets.',
            'The workpaper maintains the working hours log and the vehicle service log so repair status and hours both follow the federal hours rules and the state hours order.',
            'Driver on the log header: ' + name,
            'Equipment: ' + unit,
            blocks,
            'Service log entry',
            cue_s,
            def_s,
            'No second driver is listed on the workpaper.',
        ))
    if style == 3:
        return join_lines((
            'MEMORANDUM FOR THE RETAINED LOG',
            'Exhibit ' + exhibit + '. To the carrier file of ' + carrier + ' at ' + terminal + '. Packet ' + filecode + '. Freight moved: ' + commodity + '.',
            'This memorandum is the retained copy the safety clerk files after each tour of duty.',
            'The clerk maintains the working hours log in the paragraphs below and the vehicle service log, with repair status, under the federal hours rules and the state hours order.',
            'The driver name on the header is ' + name + '.',
            'The tractor is ' + unit + '.',
            blocks,
            cue_s,
            def_s,
            'The memorandum stays in the carrier file with the trip envelope.',
        ))
    if style == 4:
        return join_lines((
            'PORT OF ENTRY WORKSHEET',
            'Exhibit ' + exhibit + '. State inspection copy with the federal hours log attached. Station ' + terminal + '. Carrier ' + carrier + '. Sheet ' + filecode + '. Cargo ' + commodity + '.',
            'The port clerk keeps the inspection block with the hours grid in one worksheet.',
            'This worksheet maintains the working hours log on the federal side and the vehicle service log, with repair status, under the state hours order and the federal hours rules.',
            'Driver name: ' + name,
            'Vehicle block, filled before the hours grid',
            'Tractor: ' + unit,
            cue_s,
            def_s,
            'Hours grid',
            blocks,
        ))
    if style == 5:
        return join_lines((
            'WEEKLY DUTY GRID',
            'Exhibit ' + exhibit + '. ' + carrier + ' / ' + terminal + ' / packet ' + filecode + '. Goods: ' + commodity + '.',
            'The weekly grid is the log the fleet office maintains for this tractor.',
            'Sleeper berth is not a separate bucket on this carrier sheet.',
            'The fleet office maintains the working hours log on this grid and the vehicle service log, including repair status, under the federal hours rules and the state hours order.',
            'Name: ' + name,
            'Unit line: ' + unit,
            cue_s,
            def_s,
            blocks,
        ))
    if style == 6:
        return join_lines((
            'GATE LOG',
            'Exhibit ' + exhibit + '. Outbound check at ' + terminal + '. Carrier ' + carrier + '. Gate slip ' + filecode + '. Commodity ' + commodity + '.',
            'The gate clerk writes this slip as the driver clears the yard and files it with the carrier copy.',
            'The gate clerk maintains the working hours log and the vehicle service log, repair status included, under the federal hours rules and the state hours order.',
            'Header name: ' + name,
            'Tractor called: ' + unit,
            blocks,
            'Service log on the slip',
            cue_s,
            def_s,
        ))
    if style == 7:
        return join_lines((
            'REPAIR ORDER PACKET',
            'Exhibit ' + exhibit + '. Shop at ' + terminal + ' for ' + carrier + '. Order jacket ' + filecode + '. Freight on the sealed trailer: ' + commodity + '.',
            'The shop attaches the driver time sheet to the repair jacket so both logs stay together.',
            'The shop maintains the vehicle service log and repair status on this jacket and maintains the working hours log on the attached time sheet, under the federal hours rules and the state hours order.',
            'Tractor: ' + unit,
            cue_s,
            def_s,
            'Time sheet header',
            'Driver name: ' + name,
            blocks,
        ))
    if style == 8:
        return join_lines((
            'COMPLIANCE FILE NOTE',
            'Exhibit ' + exhibit + '. ' + carrier + ', file room at ' + terminal + ', note ' + filecode + '. Cargo class: ' + commodity + '.',
            'The compliance file keeps this note as the log for the dates shown, in calendar order.',
            'This note maintains the working hours log and the vehicle service log, repair status included, under the federal hours rules and the state hours order.',
            'Driver name: ' + name,
            'Tractor: ' + unit,
            blocks,
            cue_s,
            def_s,
        ))
    if style == 9:
        return join_lines((
            'DRIVER PACKET COVER SHEET',
            'Exhibit ' + exhibit + '. Carrier ' + carrier + '. Location ' + terminal + '. Packet ' + filecode + '. Lading: ' + commodity + '.',
            'Page one and page two stay stapled as one packet.',
            'The packet maintains the vehicle service log and repair status on page one and the working hours log on page two, under the federal hours rules and the state hours order.',
            'Page one',
            'Driver name: ' + name,
            'Tractor: ' + unit,
            cue_s,
            def_s,
            'Page two',
            blocks,
        ))
    raise RuntimeError('style')


def build_row(seed, i, names_used, units_used):
    plan = PLANS[i % len(PLANS)]
    style = i % 10
    name = choose_name(seed, i, names_used)
    carrier = CARRIERS[num(seed, str(i) + '-carrier', 0, len(CARRIERS) - 1)]
    terminal = TERMINALS[num(seed, str(i) + '-terminal', 0, len(TERMINALS) - 1)]
    commodity = COMMODITIES[num(seed, str(i) + '-commodity', 0, len(COMMODITIES) - 1)]
    code = file_code(seed, i)
    start = datetime.date(2025, 4, 1) + datetime.timedelta(days=num(seed, str(i) + '-start', 0, 540))
    specs = plan['days']
    dates = []
    cur = start
    di = 0
    while di < len(specs):
        if di:
            cur = cur + datetime.timedelta(days=specs[di]['gap'])
        dates.append(cur.isoformat())
        di += 1
    banned = {10, 11, 12}
    for iso in dates:
        year, month, day = iso.split('-')
        banned.add(int(year))
        banned.add(int(month))
        banned.add(int(day))
    defects = plan['defects']
    if defects != 0:
        banned.add(defects)
    order = list(range(len(specs)))
    order.sort(key=lambda di: (PRIORITIES[specs[di]['mode']], di))
    built = {}
    for di in order:
        spec = specs[di]
        drive, onb, off = allocate(spec['mode'], spec['limit'], banned, seed, i, di)
        built[di] = {
            'date': dates[di],
            'driving_minutes': drive,
            'on_duty_minutes': onb,
            'off_duty_minutes': off,
            'driving_limit_hours': spec['limit'],
        }
    days = [built[di] for di in range(len(specs))]
    unit = choose_unit(seed, i, banned, units_used)
    text = render(style, {
        'name': name,
        'unit': unit,
        'cue': plan['cue'],
        'defects': defects,
        'carrier': carrier,
        'terminal': terminal,
        'commodity': commodity,
        'filecode': code,
        'exhibit': exhibit_label(i),
        'days': days,
    })
    return {
        'id': 'v-t' + str(SAMPLE_NO) + '-' + format(i, '02d'),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'driver': {'name': name},
            'vehicle': {
                'unit': unit,
                'defects_open': defects,
                'service_state': plan['state'],
            },
            'days': days,
        },
    }


def bounded(text, phrase):
    start = 0
    while True:
        j = text.find(phrase, start)
        if j < 0:
            return False
        before = text[j - 1] if j else ' '
        after_i = j + len(phrase)
        after = text[after_i] if after_i < len(text) else ' '
        if (not before.isalnum()) and (not after.isalnum()):
            return True
        start = j + 1


def has_number(text, value):
    token = str(value)
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            j = i + 1
            while j < n and text[j].isdigit():
                j += 1
            while j < n and text[j] == ',' and (j + 1) < n and text[j + 1].isdigit():
                j += 1
                while j < n and text[j].isdigit():
                    j += 1
            raw = text[i:j].replace(',', '')
            if raw == token:
                return True
            i = j
        else:
            i += 1
    return False


def wording(text):
    out = []
    i = 0
    t = text.lower()
    n = len(t)
    while i < n:
        if t[i].isdigit():
            while i < n and t[i].isdigit():
                i += 1
            out.append('0')
        elif t[i].isspace():
            while i < n and t[i].isspace():
                i += 1
            out.append(' ')
        else:
            out.append(t[i])
            i += 1
    return ''.join(out).strip()


def check_row(row):
    text = row['input']
    facts = row['facts']
    if set(facts) != {'driver', 'vehicle', 'days'}:
        raise RuntimeError('fact keys')
    driver = facts['driver']
    if set(driver) != {'name'} or type(driver['name']) is not str or not driver['name'].strip():
        raise RuntimeError('driver')
    if not bounded(text, driver['name']):
        raise RuntimeError('driver text')
    vehicle = facts['vehicle']
    if set(vehicle) != {'unit', 'defects_open', 'service_state'}:
        raise RuntimeError('vehicle')
    if type(vehicle['unit']) is not str or not bounded(text, vehicle['unit']):
        raise RuntimeError('unit')
    if type(vehicle['defects_open']) is not int or not has_number(text, vehicle['defects_open']):
        raise RuntimeError('defects')
    state = vehicle['service_state']
    if state not in CUE_GROUPS:
        raise RuntimeError('state')
    present = []
    for group in CUE_GROUPS.values():
        for phrase in group:
            if phrase in text:
                present.append(phrase)
    if len(present) != 1 or present[0] not in CUE_GROUPS[state] or not bounded(text, present[0]):
        raise RuntimeError('cues')
    days = facts['days']
    if type(days) is not list or not days:
        raise RuntimeError('days')
    for day in days:
        if set(day) != {'date', 'driving_minutes', 'on_duty_minutes', 'off_duty_minutes', 'driving_limit_hours'}:
            raise RuntimeError('day keys')
        if type(day['date']) is not str or not bounded(text, day['date']):
            raise RuntimeError('date')
        for key in ('driving_minutes', 'on_duty_minutes', 'off_duty_minutes', 'driving_limit_hours'):
            if type(day[key]) is not int or not has_number(text, day[key]):
                raise RuntimeError(key)
        if day['driving_limit_hours'] not in (10, 11, 12):
            raise RuntimeError('limit')
    for phrase in ('working hours', 'vehicle service', 'repair status', 'federal', 'state'):
        if phrase not in text:
            raise RuntimeError('cover')
    if len(text) < 400:
        raise RuntimeError('short')


def verify_all(rows):
    folds = []
    words = []
    ids = []
    index = 0
    while index < len(rows):
        row = rows[index]
        if set(row.keys()) != {'id', 'sample_no', 'input', 'facts'}:
            raise RuntimeError('keys')
        if row['sample_no'] != SAMPLE_NO or type(row['sample_no']) is not int:
            raise RuntimeError('sample')
        ident = row['id']
        if ident != 'v-t' + str(SAMPLE_NO) + '-' + format(index, '02d'):
            raise RuntimeError('id')
        rest = ident[2:]
        if not rest or len(rest) > 40:
            raise RuntimeError('id len')
        for ch in rest:
            if not (ch.isalnum() or ch == '-'):
                raise RuntimeError('id char')
        check_row(row)
        folds.append(' '.join(row['input'].lower().split()))
        words.append(wording(row['input']))
        ids.append(ident)
        index += 1
    if len(set(folds)) != len(folds) or len(set(ids)) != len(ids):
        raise RuntimeError('dup')
    counts = {}
    for item in words:
        counts[item] = counts.get(item, 0) + 1
    if counts and max(counts.values()) > len(rows) / 2:
        raise RuntimeError('wording')
    if len(rows) >= 2:
        states = set()
        for row in rows:
            states.add(row['facts']['vehicle']['service_state'])
        if len(states) < 2:
            raise RuntimeError('enum')


def main(argv):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    names_used = set()
    units_used = set()
    rows = []
    i = 0
    while i < args.per_task:
        rows.append(build_row(args.seed, i, names_used, units_used))
        i += 1
    verify_all(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main(sys.argv[1:])
