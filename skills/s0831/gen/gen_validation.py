import argparse
import hashlib
import json
import sys

# Blind echocardiogram worksheets. Layouts are not the practice-case pipes or one-sentence lists.
SAMPLE_NO = 831
NL = '\n'
MONTHS = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'

# Printed order is the facts order. cm is the millimetre figure with the decimal moved once.
# Adult limits: both ends still count as inside the range.
PLANS = (
    ('male', 'Sex: Male', (
        ('IVSd', 10, 'mm'), ('LVPWd', 10, 'mm'), ('LVIDd', 58, 'mm'),
        ('LVIDs', 40, 'mm'), ('LA diameter', 40, 'mm'), ('RV basal diameter', 41, 'mm'),
    )),
    ('female', 'Sex: Female', (
        ('LVIDd', 52, 'mm'), ('LVIDs', 35, 'mm'), ('LA diameter', 38, 'mm'),
        ('RV basal diameter', 41, 'mm'), ('LVPWd', 9, 'mm'), ('IVSd', 10, 'mm'),
    )),
    ('male', 'Sex: M', (
        ('IVSd', 8, 'mm'), ('LVIDd', 59, 'cm'), ('LVPWd', 10, 'cm'),
        ('LVIDs', 32, 'mm'), ('LA diameter', 36, 'mm'), ('RV basal diameter', 35, 'mm'),
    )),
    ('female', 'Sex: F', (
        ('LA diameter', 42, 'cm'), ('IVSd', 5, 'cm'), ('LVPWd', 7, 'cm'),
        ('RV basal diameter', 33, 'cm'), ('LVIDs', 28, 'cm'), ('LVIDd', 45, 'cm'),
    )),
    ('male', 'Sex: Male', (
        ('LVPWd', 15, 'cm'), ('IVSd', 16, 'cm'), ('RV basal diameter', 36, 'cm'),
        ('LA diameter', 34, 'cm'), ('LVIDs', 33, 'cm'), ('LVIDd', 50, 'cm'),
    )),
    ('female', 'Sex: Female', (
        ('RV basal diameter', 24, 'mm'), ('LVIDd', 37, 'mm'), ('IVSd', 7, 'cm'),
        ('LA diameter', 27, 'mm'), ('LVPWd', 6, 'cm'), ('LVIDs', 22, 'mm'),
    )),
    ('male', 'Sex: M', (
        ('RV basal diameter', 42, 'cm'), ('IVSd', 6, 'cm'), ('LVPWd', 5, 'mm'),
        ('LVIDd', 50, 'mm'), ('LA diameter', 36, 'mm'),
    )),
    ('female', 'Sex: F', (
        ('RV basal diameter', 25, 'cm'), ('LA diameter', 27, 'cm'), ('LVIDs', 22, 'cm'),
        ('LVIDd', 38, 'cm'), ('LVPWd', 6, 'cm'), ('IVSd', 6, 'cm'),
    )),
    ('male', 'Sex: Male', (
        ('LVIDs', 30, 'cm'), ('IVSd', 8, 'mm'), ('LA diameter', 48, 'cm'), ('LVPWd', 9, 'mm'),
    )),
    ('female', 'Sex: Female', (
        ('IVSd', 8, 'mm'), ('LA diameter', 32, 'cm'), ('LVIDd', 45, 'mm'),
        ('RV basal diameter', 30, 'mm'), ('LVPWd', 13, 'mm'), ('LVIDs', 41, 'cm'),
    )),
)

TITLES = (
    'RED CEDAR IMAGING CENTER',
    'MILLHAVEN CARDIOLOGY ASSOCIATES',
    'BIRCH COUNTY HOSPITAL',
    'PORT ELLISON HEART STATION',
    'KESTREL BEND OUTPATIENT DIAGNOSTICS',
    'QUARRY LANE MEDICAL CENTER',
    'SABLE FORK COMMUNITY HOSPITAL',
    'LANTERN HILL CARDIOVASCULAR LAB',
    'COPPER MEADOW CLINIC',
    'WEST KITE REGIONAL HEART SERVICE',
)
MODALITY = (
    'Resting transthoracic echocardiogram, adult linear calipers.',
    'Outpatient transthoracic echocardiogram measurement packet.',
    'Inpatient transthoracic echocardiogram from a portable machine.',
    'Transthoracic echocardiogram core-lab dimension file.',
    'Preoperative transthoracic echocardiogram, linear dimensions only.',
    'Transthoracic echocardiogram measured for the noon conference.',
    'Limited transthoracic echocardiogram, preliminary dimensions.',
    'Transthoracic echocardiogram copied from the parasternal archive.',
    'Transthoracic echocardiogram row on the daily lab log.',
    'Transthoracic echocardiogram dimensions filed with the consult.',
)
LEGENDS = (
    'Column order: structure, then the reading, then the scale.',
    'Each dot-leader line is the structure, then the reading and the scale.',
    'Each line leads with the reading and the scale, then names the structure.',
    'Semicolon columns: structure; scale; reading.',
    'The structure sits in brackets, followed by the reading and the scale.',
    'Arrow lines run structure, then reading, then scale.',
    'Slash columns: structure / reading / scale.',
    'Each line leads with the scale, then the reading, then the structure.',
    'Wide columns: structure, reading, scale, and the view tag.',
    'Slash columns: reading / scale / structure.',
)
CLOSES = (
    'Readings only. The cardiologist has not signed this caliper sheet.',
    'Preliminary acquisition record. A dictated note is not attached.',
    'Workstation export saved before the official report was dictated.',
    'Core-lab rows only. No comment is stored beside them.',
    'Hand sheet for the reading physician. The comment box is blank.',
    'Conference worksheet. The impression box was left open.',
    'Pulled for attending review. Nothing has been written underneath.',
    'Archive excerpt. Dictation has not been started.',
    'One expanded log line. The sign-off box is empty.',
    'Consult attachment. The reader has not commented on these dimensions yet.',
)
REASONS = (
    'a murmur on examination',
    'shortness of breath while walking',
    'a check before surgery',
    'follow-up of treated blood pressure',
    'palpitations at rest',
    'swelling in both legs',
    'chest discomfort at rest',
    'a fainting spell last week',
    'a baseline study before cancer treatment',
    'a family history of cardiomyopathy',
)
SERVICES = (
    'general cardiology clinic',
    'hospital medicine',
    'preoperative clinic',
    'heart failure clinic',
    'community cardiology',
    'echo conference list',
    'night hospital service',
    'outpatient imaging desk',
    'daily lab roster',
    'consult service',
)
TECH = (
    'Loops from the parasternal long axis and the apical four-chamber view. Scanner bay %d.',
    'A resting parasternal sweep and an apical view were kept. Suite %d.',
    'Portable windows were subcostal and parasternal. Ward monitor %d.',
    'The core lab used the parasternal long axis. Rack %d.',
    'Pre-op windows were parasternal and apical. Holding room %d.',
    'Conference clips are the apical four-chamber and the parasternal long axis. Seat %d.',
    'Night windows were limited to the parasternal long axis. Cart %d.',
    'The archived sweep is parasternal. Shelf %d.',
    'The log notes a parasternal long-axis clip and an apical clip. Booth %d.',
    'The consult file includes a parasternal clip and a right-ventricle focused apical clip. Office %d.',
)


def draw(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], 'big')


def between(seed, n, lo, hi, banned):
    span = hi - lo + 1
    start = draw(seed, n) % span
    for step in range(span):
        got = lo + (start + step) % span
        if got not in banned:
            return got
    return lo


def number_text(mm, unit):
    if unit == 'mm':
        return str(mm), mm
    text = '%d.%d' % (mm // 10, mm % 10)
    return text, json.loads(text)


def realize(items):
    found = []
    for structure, mm, unit in items:
        text, value = number_text(mm, unit)
        found.append({
            'structure': structure,
            'value': value,
            'unit': unit,
            'text': text,
            'mm': mm,
        })
    return found


def banned_of(meas):
    bad = set()
    for item in meas:
        bad.add(item['mm'])
        if item['unit'] == 'cm':
            bad.add(int(item['text'].split('.')[0]))
    return bad


def line_for(kind, item):
    structure, text, unit = item['structure'], item['text'], item['unit']
    if kind == 0:
        return '%-22s%8s   %s' % (structure, text, unit)
    if kind == 1:
        return '%s ........ %s %s' % (structure, text, unit)
    if kind == 2:
        return '%s %s    %s' % (text, unit, structure)
    if kind == 3:
        return '%s; %s; %s' % (structure, unit, text)
    if kind == 4:
        return '[%s] %s %s' % (structure, text, unit)
    if kind == 5:
        return '%s --> %s %s' % (structure, text, unit)
    if kind == 6:
        return '%s / %s / %s' % (structure, text, unit)
    if kind == 7:
        return '%s %s   %s' % (unit, text, structure)
    if kind == 8:
        return '%s    %s    %s    PLAX frame' % (structure, text, unit)
    return '%s / %s / %s' % (text, unit, structure)


def measurement_block(meas, kind):
    lines = []
    last = None
    for item in meas:
        group = 'wall' if item['structure'] in ('IVSd', 'LVPWd') else 'chamber'
        if group != last:
            lines.append('Wall thickness' if group == 'wall' else 'Chamber size')
            last = group
        lines.append(line_for(kind, item))
    return NL.join(lines)


def four_digits(seed, n):
    for bump in range(8):
        got = 1000 + draw(seed, n + bump) % 9000
        if got != 4471:
            return got
    return 4821


def study_id(seed, i, banned):
    kind = i % 10
    four = four_digits(seed, 1000 + i * 10)
    five = 10000 + draw(seed, 2000 + i) % 90000
    two = between(seed, 3000 + i, 10, 99, banned)
    three_a = between(seed, 4000 + i, 100, 999, banned)
    three_b = between(seed, 5000 + i, 100, 999, banned)
    one = between(seed, 6000 + i, 1, 9, banned)
    if kind == 0:
        return 'ECHO-%04d' % four
    if kind == 1:
        return 'MS-%04d-Q' % four
    if kind == 2:
        return 'CVU-%05d' % five
    if kind == 3:
        return 'H-%02d-%04d' % (two, four)
    if kind == 4:
        return 'WL%03dA%03d' % (three_a, three_b)
    if kind == 5:
        return 'KEST-%04d' % four
    if kind == 6:
        return 'P%d-%04d-D' % (one, four)
    if kind == 7:
        return 'SND-%04dB' % four
    if kind == 8:
        return 'RPT%02d-%04d' % (two, four)
    return 'Y-%03d-M%02d' % (three_a, two)


def meta_for(seed, i, banned):
    day = between(seed, 7100 + i, 1, 28, banned)
    age = between(seed, 7200 + i, 32, 88, banned)
    hr = between(seed, 7300 + i, 52, 118, banned)
    dia = between(seed, 7400 + i, 62, 96, banned)
    sys = between(seed, 7500 + i, dia + 20, dia + 70, banned)
    height = between(seed, 7600 + i, 152, 188, banned)
    weight = between(seed, 7700 + i, 54, 118, banned)
    room = between(seed, 7800 + i, 1, 12, banned)
    req = 10000 + draw(seed, 7900 + i) % 90000
    return {
        'day': day,
        'month': MONTHS[draw(seed, 8000 + i) % 12],
        'year': 2024 + draw(seed, 8100 + i) % 3,
        'age': age,
        'hr': hr,
        'sys': sys,
        'dia': dia,
        'height': height,
        'weight': weight,
        'room': room,
        'req': req,
    }


def render(kind, sid, cue, meas, meta):
    date = '%d %s %d' % (meta['day'], meta['month'], meta['year'])
    req = 'RQ-%d' % meta['req']
    block = measurement_block(meas, kind)
    tech = TECH[kind] % meta['room']
    title = TITLES[kind]
    modality = MODALITY[kind]
    legend = LEGENDS[kind]
    close = CLOSES[kind]
    reason = REASONS[kind]
    service = SERVICES[kind]
    if kind == 0:
        lines = [
            title, modality,
            'Study ID: %s' % sid, cue,
            'Exam date: %s' % date,
            'Ordering service: %s' % service,
            'Reason for the study: %s.' % reason,
            'The patient is %d years old, stands %d centimeters, and weighs %d kilograms.' % (meta['age'], meta['height'], meta['weight']),
            'Pulse %d beats per minute. Pressure %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            'Requisition %s.' % req, tech, legend, block, close,
        ]
    elif kind == 1:
        lines = [
            title, cue, modality,
            'Visit date %s.' % date,
            'Study ID: %s' % sid,
            'Requested by %s for %s.' % (service, reason),
            'Age on the face sheet is %d years. Stature %d centimeters. Mass %d kilograms.' % (meta['age'], meta['height'], meta['weight']),
            'Resting pulse %d. Cuff reading %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            'Booking number %s.' % req, legend, block, tech, close,
        ]
    elif kind == 2:
        lines = [
            title, 'Order slip %s.' % req, cue,
            'Scanned on %s.' % date, modality,
            'Study ID: %s' % sid,
            'Sent from %s because of %s.' % (service, reason),
            'Recorded age %d years. Body length %d centimeters. Body mass %d kilograms.' % (meta['age'], meta['height'], meta['weight']),
            'Monitor showed pulse %d with pressure %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            legend, block, tech, close,
        ]
    elif kind == 3:
        lines = [
            title, modality, 'File ticket %s.' % req,
            'Study ID: %s' % sid,
            'Study date %s.' % date, cue,
            'Source clinic: %s.' % service,
            'History on the request: %s.' % reason,
            'Demographics strip: age %d, height %d centimeters, weight %d kilograms.' % (meta['age'], meta['height'], meta['weight']),
            'Vitals strip: pulse %d, pressure %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            legend, block, tech, close,
        ]
    elif kind == 4:
        lines = [
            title, 'Case folder %s opened %s.' % (req, date),
            modality, 'Study ID: %s' % sid, cue,
            'Booked through the %s for %s.' % (service, reason),
            'Pre-op sheet lists age %d years, height %d centimeters, weight %d kilograms.' % (meta['age'], meta['height'], meta['weight']),
            'Holding-room pulse %d and pressure %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            legend, block, tech, close,
        ]
    elif kind == 5:
        lines = [
            title, cue, 'Conference packet %s.' % req,
            modality, 'Recorded %s.' % date,
            'Study ID: %s' % sid,
            'Listed under %s. Topic: %s.' % (service, reason),
            'Face page: %d years old, %d centimeters, %d kilograms.' % (meta['age'], meta['height'], meta['weight']),
            'Chairside pulse %d. Pressure %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            legend, block, tech, close,
        ]
    elif kind == 6:
        lines = [
            title, modality, cue,
            'Night slip %s.' % req,
            'Study ID: %s' % sid,
            'Called by the %s. Note: %s.' % (service, reason),
            'Log time %s. Age %d years.' % (date, meta['age']),
            'Stretcher height %d centimeters and weight %d kilograms.' % (meta['height'], meta['weight']),
            'Rhythm strip pulse %d. Pressure %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            legend, block, tech, close,
        ]
    elif kind == 7:
        lines = [
            title, 'Archive date %s.' % date,
            'Desk ticket %s.' % req,
            'Study ID: %s' % sid, modality, cue,
            'Schedule desk: %s. Outpatient reason: %s.' % (service, reason),
            'Registration: age %d years; height %d centimeters; weight %d kilograms.' % (meta['age'], meta['height'], meta['weight']),
            'Intake pulse %d and intake pressure %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            legend, block, tech, close,
        ]
    elif kind == 8:
        lines = [
            title, 'Roster number %s.' % req, cue,
            'Service date %s.' % date, modality,
            'Study ID: %s' % sid,
            'Roster service: %s. Log comment: %s.' % (service, reason),
            'Roster demographics: %d years, %d centimeters, %d kilograms.' % (meta['age'], meta['height'], meta['weight']),
            'Roster vitals: pulse %d, pressure %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            legend, block, tech, close,
        ]
    else:
        lines = [
            title, 'Consulting team: %s.' % service, cue,
            'Consult date %s.' % date,
            'Packet number %s.' % req, modality,
            'Study ID: %s' % sid,
            'Consult question: %s.' % reason,
            'Consult face sheet: age %d years, height %d centimeters, weight %d kilograms.' % (meta['age'], meta['height'], meta['weight']),
            'Consult vitals: pulse %d, pressure %d over %d.' % (meta['hr'], meta['sys'], meta['dia']),
            legend, block, tech, close,
        ]
    return NL.join(lines)


def row_id(seed, i):
    n = 9000 + i
    token = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:8]
    return 'v-%s-%02d' % (token, i)


def build(seed, i):
    sex, cue, items = PLANS[i % 10]
    meas = realize(items)
    banned = banned_of(meas)
    sid = study_id(seed, i, banned)
    meta = meta_for(seed, i, banned)
    text = render(i % 10, sid, cue, meas, meta)
    if i >= 10:
        text = text + NL + 'Packet mark %s%s.' % (LETTERS[i % 24], LETTERS[(i // 24) % 24])
    facts = {
        'study_id': sid,
        'sex': sex,
        'measurements': [
            {'structure': item['structure'], 'value': item['value'], 'unit': item['unit']}
            for item in meas
        ],
    }
    return {'id': row_id(seed, i), 'sample_no': SAMPLE_NO, 'input': text, 'facts': facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', dest='per_task', type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, i), allow_nan=False) + NL)


if __name__ == '__main__':
    main()
