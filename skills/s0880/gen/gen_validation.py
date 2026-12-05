import argparse, hashlib, json, sys

NL = chr(10)
NAMES = ['Okafor, Dennis Ray', 'Lindqvist, Marta', 'Hernandez, Luis A.', 'Whitfield, Karen M.', 'Osei, Kwame', 'Petrov, Irina S.', 'Nakamura, Kenji', 'Delgado, Rosa E.', 'Fitzgerald, Sean P.', 'Mbeki, Thandiwe', 'Kowalski, Piotr', 'Rahman, Aisha N.', 'Sullivan, Brian T.', 'Varga, Eszter', 'Moreau, Claire L.', 'Ibrahim, Yusuf A.', 'Novak, Petra', 'Castillo, Miguel R.', 'Bergstrom, Erik J.', 'Adeyemi, Folake']
PREFIXES = ['BK', 'JL', 'DT', 'IN', 'CJ', 'DOC']
CHARGES = [
    ('PC 459.2', 'Burglary in the Second Degree'),
    ('PC 647(f)', 'Public Intoxication'),
    ('VC 21453', 'Failure to Stop at Red Signal'),
    ('HS 11350', 'Possession of a Controlled Substance'),
    ('PC 484', 'Petty Theft'),
    ('PC 245(a)(1)', 'Assault with a Deadly Weapon'),
    ('VC 10851', 'Unlawful Taking of a Vehicle'),
    ('PC 496', 'Receiving Stolen Property'),
    ('PC 602', 'Trespassing'),
    ('HS 11377', 'Possession of a Controlled Substance'),
    ('PC 415', 'Disturbing the Peace'),
    ('VC 23152', 'Driving Under the Influence'),
    ('PC 594', 'Vandalism'),
    ('PC 466', 'Possession of Burglary Tools'),
    ('PC 148', 'Resisting an Officer')
]
LEVELS = ['felony', 'misdemeanor', 'infraction']
STATUSES = ['pending', 'convicted', 'dismissed']
CUES = {
    'felony': ['felony', 'FEL'],
    'misdemeanor': ['misdemeanor', 'MISD'],
    'infraction': ['infraction', 'INF'],
    'pending': ['pending', 'hearing set', 'awaiting trial'],
    'convicted': ['convicted', 'pleaded guilty', 'found guilty'],
    'dismissed': ['dismissed', 'dropped', 'nolle prosequi']
}

def digest(seed, n, *parts):
    s = f'{seed}-{n}-' + '-'.join(str(p) for p in parts)
    return hashlib.sha256(s.encode()).digest()

def pick(d, seq, off=0):
    off = off % 32
    b = d[off:off+4]
    if len(b) < 4:
        b = b + d[:4-len(b)]
    return seq[int.from_bytes(b, 'big') % len(seq)]

def make_date(d, off, y0, y1):
    year = y0 + int.from_bytes(d[off:off+2], 'big') % (y1-y0+1)
    month = 1 + int.from_bytes(d[off+2:off+4], 'big') % 12
    day = 1 + int.from_bytes(d[off+4:off+6], 'big') % 28
    return f'{month:02d}/{day:02d}/{year}'

def row_data(seed, i):
    d = digest(seed, i)
    name = pick(d, NAMES, 0)
    prefix = pick(d, PREFIXES, 4)
    num = 100000 + int.from_bytes(d[8:12], 'big') % 900000
    inmate_id = f'{prefix}-{num}'
    birth = make_date(d, 12, 1950, 2005)
    booking = make_date(d, 18, 2024, 2026)
    count = 1 + int.from_bytes(d[24:26], 'big') % 4
    charges = []
    for j in range(count):
        base = pick(d, CHARGES, 26+j*4)
        level = LEVELS[(i+j) % 3]
        status = STATUSES[(i+2*j) % 3]
        lc = pick(d, CUES[level], 30+j*4)
        sc = pick(d, CUES[status], 34+j*4)
        charges.append({'statute': base[0], 'description': base[1], 'level': level, 'status': status, 'level_cue': lc, 'status_cue': sc})
    return {'name': name, 'id': inmate_id, 'birth': birth, 'booking': booking, 'charges': charges}

def t1(r):
    lines = ['COUNTY DETENTION CENTER', 'INTAKE RECORD - FORM 12B', '--------------------------------']
    lines.append('Name: ' + r['name'])
    lines.append('Booking No.: ' + r['id'])
    lines.append('Date of Birth: ' + r['birth'])
    lines.append('Booking Date: ' + r['booking'])
    lines.append('')
    lines.append('CHARGES (as listed on commitment sheet)')
    lines.append('Statute        Title                                  Class   Court Status')
    for c in r['charges']:
        lines.append(c['statute'].ljust(12) + ' ' + c['description'].ljust(38) + ' ' + c['level_cue'].ljust(7) + ' ' + c['status_cue'])
    lines.append('Detaining officer: J. Alvarez')
    return NL.join(lines)

def t2(r):
    lines = ['JAIL RECORD ABSTRACT', 'Prepared by Records Unit, Shift B', 'Subject: ' + r['name'], 'Inmate #: ' + r['id'], 'DOB: ' + r['birth'], 'Admitted: ' + r['booking'], '', 'The following charges appear on the commitment order:']
    for idx, c in enumerate(r['charges'], 1):
        lines.append(str(idx) + '. ' + c['statute'] + ' - ' + c['description'] + ' (' + c['level_cue'] + ', ' + c['status_cue'] + ')')
    lines.append('Court notes: see attached docket sheet.')
    return NL.join(lines)

def t3(r):
    lines = ['MEMORANDUM', 'TO: Classification Unit', 'FROM: Court Liaison', 'RE: ' + r['name'] + ', ' + r['id'], 'DOB ' + r['birth'] + '; booked ' + r['booking'] + '.', 'Charge ledger:']
    for c in r['charges']:
        lines.append('- ' + c['statute'] + ': ' + c['description'] + ' - ' + c['level_cue'] + '; ' + c['status_cue'])
    lines.append('Please update the master record accordingly.')
    return NL.join(lines)

def t4(r):
    lines = ['DETENTION REGISTER - PAGE 4', 'Row | Name | ID | DOB | Booked | Charge | Title | Level | Status']
    for idx, c in enumerate(r['charges'], 1):
        lines.append(str(idx) + ' | ' + r['name'] + ' | ' + r['id'] + ' | ' + r['birth'] + ' | ' + r['booking'] + ' | ' + c['statute'] + ' | ' + c['description'] + ' | ' + c['level_cue'] + ' | ' + c['status_cue'])
    return NL.join(lines)

def t5(r):
    lines = ['Intake notes (night shift)', 'Prisoner: ' + r['name'], 'ID tag: ' + r['id'], 'Born: ' + r['birth'], 'Booked in: ' + r['booking'], 'Charges copied from warrant:']
    for c in r['charges']:
        lines.append('  ' + c['statute'] + ' / ' + c['description'] + ' / ' + c['level_cue'] + ' / ' + c['status_cue'])
    lines.append('End of notes.')
    return NL.join(lines)

def t6(r):
    lines = ['HARRIS COUNTY SHERIFF', 'BOOKING PACKET', 'Cover sheet:', 'Inmate name ... ' + r['name'], 'Inmate ID ... ' + r['id'], 'Birth date ... ' + r['birth'], 'Booking date ... ' + r['booking'], 'Schedule A - Charges']
    for c in r['charges']:
        lines.append(c['statute'] + ' | ' + c['description'] + ' | ' + c['level_cue'] + ' | ' + c['status_cue'])
    return NL.join(lines)

def t7(r):
    lines = ['From: Records Clerk', 'To: Classification', 'Subject: New admission ' + r['id'], 'Name as printed: ' + r['name'], 'DOB: ' + r['birth'], 'Booking: ' + r['booking'], 'Charges:']
    for c in r['charges']:
        lines.append(c['statute'] + ' - ' + c['description'] + ' [' + c['level_cue'] + '] [' + c['status_cue'] + ']')
    return NL.join(lines)

def t8(r):
    lines = ['STATE OF NORTH CAROLINA', 'DEPARTMENT OF CORRECTIONS', 'ADMITTANCE RECORD', '1. Full name: ' + r['name'], '2. Inmate number: ' + r['id'], '3. Birth date: ' + r['birth'], '4. Booking date: ' + r['booking'], '5. Charges:']
    for c in r['charges']:
        lines.append('   ' + c['statute'] + ' ' + c['description'] + ' ' + c['level_cue'] + ' ' + c['status_cue'])
    return NL.join(lines)

def t9(r):
    lines = ['BOOKING SHEET (rev. 03/24)', 'Inmate: ' + r['name'], 'No.: ' + r['id'], 'DOB: ' + r['birth'], 'Booked: ' + r['booking'], 'Charge listing:']
    for c in r['charges']:
        lines.append('[' + c['statute'] + '] ' + c['description'] + ' :: ' + c['level_cue'] + ' :: ' + c['status_cue'])
    lines.append('Notes: fingerprints on file.')
    return NL.join(lines)

def t10(r):
    lines = ['Sheriff report supplement', 'Arrestee: ' + r['name'], 'Booking ID: ' + r['id'], 'Date of birth: ' + r['birth'], 'Date booked: ' + r['booking'], 'The arrestee was charged as follows:']
    for c in r['charges']:
        lines.append(c['statute'] + ' ' + c['description'] + ' (' + c['level_cue'] + ', ' + c['status_cue'] + ')')
    return NL.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    n = args.per_task
    templates = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]
    for i in range(n):
        r = row_data(args.seed, i)
        inp = templates[i % len(templates)](r)
        facts = {'inmate_name': r['name'], 'inmate_id': r['id'], 'birth_date': r['birth'], 'booking_date': r['booking'], 'charges': [{'statute': c['statute'], 'description': c['description'], 'level': c['level'], 'status': c['status']} for c in r['charges']]}
        row = {'id': 'v-880-' + f'{i:02d}', 'sample_no': 880, 'input': inp, 'facts': facts}
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
