import argparse
import hashlib
import json
import sys

SAMPLE_NO = 813
YEAR = '2026'
NL = chr(10)
CONS = 'BCDFGHJKLMNPQRSTVWXYZ'
AZ = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'

CLINICS = [
    'Harbor Orthoptic Clinic',
    'Maple Street Eye Service',
    'Cedar Vision Unit',
    'Northbridge Pediatric Eye Clinic',
    'Lakeside Binocular Vision Lab',
    'Westfield Strabismus Clinic',
    'Pine Grove Eye Center',
    'Rivergate Sensory Lab',
    'Oakmont Orthoptics',
    'Summit Pediatric Vision',
]
MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]
CLOSINGS = [
    'File the packet with the binocular jacket.',
    'Route a copy to the referring surgeon.',
    'Hold the packet for the therapy desk.',
    'Send the packet to the pediatric slot.',
]
SERIALS = [
    'alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf',
    'hotel', 'india', 'juliet', 'kilo', 'lima', 'mike', 'november',
    'oscar', 'papa', 'quebec', 'romeo', 'sierra', 'tango', 'uniform',
    'victor', 'whiskey', 'xray', 'yankee', 'zulu',
]
CUES = {
    'below': ['below range', 'low', 'decreased'],
    'within': ['within range', 'normal', 'in range'],
    'above': ['above range', 'high', 'elevated'],
}
KINDS = [
    'clinical', 'diagnostic', 'clinical', 'clinical', 'clinical',
    'diagnostic', 'diagnostic', 'clinical', 'diagnostic', 'clinical',
]
VERBS = [
    'signed', 'initialed', 'stamped', 'filed', 'locked',
    'noted', 'checked', 'posted', 'sealed', 'copied',
]


def sha(seed, n):
    return hashlib.sha256(f'{seed}-{n}'.encode()).digest()


def between(seed, n, lo, hi):
    span = hi - lo + 1
    return lo + (int.from_bytes(sha(seed, n)[:4], 'big') % span)


def letters(seed, n, count):
    raw = sha(seed, n)
    return ''.join(CONS[b % len(CONS)] for b in raw[:count])


def initials(seed, n):
    raw = sha(seed, n)
    return AZ[raw[0] % len(AZ)] + '.' + AZ[raw[1] % len(AZ)] + '.'


def text_int(n):
    if n < 0:
        return '-' + str(-n)
    return str(n)


def text_tenths(t):
    sign = '-' if t < 0 else ''
    whole, frac = divmod(abs(t), 10)
    if frac == 0:
        return sign + str(whole)
    return sign + str(whole) + '.' + str(frac)


def measures(seed, i):
    p = i % 10
    b = 4000 + i * 30
    if p == 0:
        low = between(seed, b, 4, 7)
        high = low + between(seed, b + 1, 2, 5)
        value = low - between(seed, b + 2, 1, 3)
        name, unit, tenths, cat = 'Near Point of Convergence', 'cm', False, 'below'
    elif p == 1:
        low = 20 + 5 * between(seed, b, 0, 4)
        high = low + 20 + 5 * between(seed, b + 1, 0, 4)
        value = low
        name, unit, tenths, cat = 'Randot Stereoacuity', 'arcsec', False, 'within'
    elif p == 2:
        low = between(seed, b, 80, 110)
        high = low + between(seed, b + 1, 25, 45)
        value = high + between(seed, b + 2, 5, 20)
        name, unit, tenths, cat = 'Accommodative Amplitude', 'D', True, 'above'
    elif p == 3:
        low = between(seed, b, 12, 18)
        high = low + between(seed, b + 1, 8, 14)
        value = low - between(seed, b + 2, 2, 6)
        name, unit, tenths, cat = 'Base-Out Break', 'PD', False, 'below'
    elif p == 4:
        low = between(seed, b, 8, 12)
        high = low + between(seed, b + 1, 5, 10)
        value = high
        name, unit, tenths, cat = 'Distance Fusional Recovery', 'PD', False, 'within'
    elif p == 5:
        low = between(seed, b, -2, 0)
        high = between(seed, b + 1, 2, 4)
        value = high + between(seed, b + 2, 3, 10)
        name, unit, tenths, cat = 'Distance LogMAR Acuity', 'logMAR', True, 'above'
    elif p == 6:
        low = -between(seed, b, 8, 25)
        high = between(seed, b + 1, 8, 22)
        value = (low + high) // 2
        name, unit, tenths, cat = 'Field Mean Deviation', 'dB', True, 'within'
    elif p == 7:
        low = -between(seed, b, 2, 6)
        high = between(seed, b + 1, 1, 5)
        value = low - between(seed, b + 2, 1, 4)
        name, unit, tenths, cat = 'Near Phoria', 'PD', False, 'below'
    elif p == 8:
        low = between(seed, b, 15, 17)
        high = between(seed, b + 1, 18, 20)
        value = high + between(seed, b + 2, 1, 3)
        name, unit, tenths, cat = 'Contrast Sensitivity', 'logCS', True, 'above'
    else:
        low = between(seed, b, 12, 20)
        high = low + between(seed, b + 1, 15, 25)
        value = low + (high - low) // 2
        name, unit, tenths, cat = 'Positive Relative Accommodation', 'D', True, 'within'
    fmt = text_tenths if tenths else text_int
    cue = CUES[cat][(between(seed, b + 3, 0, 2) + i) % 3]
    return {
        'name': name,
        'unit': unit,
        'low': fmt(low),
        'high': fmt(high),
        'value': fmt(value),
        'category': cat,
        'cue': cue,
        'kind': KINDS[p],
    }


def finish(lines, c, pattern):
    lines.append('Orthoptist on duty ' + VERBS[pattern] + ' this packet.')
    lines.append('Form mark ' + c['cue'])
    lines.append(c['closing'])
    lines.append('Packet ' + c['serial'] + ' tag ' + c['tag'] + ' at ' + c['clinic'] + '.')
    return NL.join(lines)


def body(pattern, c):
    ask = 'Request on the jacket: interpret this ' + c['kind'] + ' test result.'
    where = c['clinic']
    when = c['month'] + ' ' + c['year']
    who = c['initials']
    tag = c['tag']
    if pattern == 0:
        lines = [
            'ORTHOPTIC CLINICAL TEST WORKSHEET',
            'ORTHOPTIC CLINICAL TEST WORKSHEET',
            'Facility ' + where,
            'Case tag ' + tag,
            'Month ' + when,
            'Patient initials ' + who,
            ask,
            'Margin scribble: sticker fell off, retested once, second figure not kept.',
            'History: spectacles full time. Patching stopped last season. Parent reports drifting when the child is tired.',
            'Method: picture sticker on a tongue blade. Room lamps on. Worth four-dot fusion at distance and suppression at near. Motility full.',
            'Slip columns, top to bottom',
            'Test title: ' + c['name'],
            'Unit token: ' + c['unit'],
            'Smallest bound: ' + c['low'],
            'Largest bound: ' + c['high'],
            'Figure recorded: ' + c['value'],
            'Cover test on the same visit: intermittent and comitant. No second slip kept.',
        ]
    elif pattern == 1:
        lines = [
            'DIAGNOSTIC DEVICE STRIP',
            'Pasted into the visit jacket at ' + where,
            'Strip tag ' + tag,
            'Calendar ' + when,
            'Subject ' + who,
            ask,
            'Tape crease across the header. Clerk retyped the strip under the crease.',
            'The child finished the booklet trial with polarized glasses on. Fixation stayed steady. A second strip was discarded.',
            'Strip body, figure first',
            'Captured figure: ' + c['value'],
            'Printed scale: ' + c['unit'],
            'Strip name: ' + c['name'],
            'Top end: ' + c['high'],
            'Bottom end: ' + c['low'],
            'Worth four-dot on the facing page: fusion at distance. Near lamp aimed at the booklet.',
        ]
    elif pattern == 2:
        lines = [
            where,
            'Orthoptic referral reply',
            when,
            'Re ' + who,
            'File ' + tag,
            'Dear colleague,',
            ask + ' The visit was for binocular comfort at school.',
            'Spectacles were worn. Motility was full. A small drift grew when the child was tired. Exercises are not started in this letter.',
            'One word on the greeting was illegible and was left blank.',
            'Schedule, ceiling first',
            'Ceiling figure: ' + c['high'],
            'Floor figure: ' + c['low'],
            'Today figure: ' + c['value'],
            'Scale word: ' + c['unit'],
            'Name of test: ' + c['name'],
            'Push-up note: the target moved toward the nose until blur was reported, then the card was filed.',
            'Sincerely, orthoptic service.',
        ]
    elif pattern == 3:
        lines = [
            'SCHOOL FOLLOW-UP CARD',
            'Orthoptic desk at ' + where,
            'Card ' + tag,
            'Seen ' + when,
            'Pupil initials ' + who,
            'The school nurse sent this pupil after a screening. The nurse wrote that the pupil squints at the board. The screening chart was not repeated here.',
            ask,
            'Nurse handwriting is hard to read on the reason line.',
            'Entry block',
            'Entry name: ' + c['name'],
            'Entry scale: ' + c['unit'],
            'Entry today: ' + c['value'],
            'Entry cap: ' + c['high'],
            'Entry floor: ' + c['low'],
            'The pupil fused Worth four-dot at distance and missed it at near. Attention wandered once, then returned.',
        ]
    elif pattern == 4:
        lines = [
            'ELECTRONIC CHART EXTRACT',
            'Orthoptic encounter export',
            'Location ' + where,
            'Extract ' + tag,
            'When ' + when,
            'Person ' + who,
            ask,
            'Export warning: empty columns dropped. Braces stripped by the interface.',
            'Motility full. No eye-movement tape was stored.',
            'Fields in export order',
            'item: ' + c['name'],
            'scale: ' + c['unit'],
            'captured: ' + c['value'],
            'cap: ' + c['high'],
            'floor: ' + c['low'],
            'Vergence note: a break was seen, and the recovery point is the scored line on this extract.',
        ]
    elif pattern == 5:
        lines = [
            'VISION THERAPY SESSION LOG',
            'Room at ' + where,
            'Log ' + tag,
            'Session month ' + when,
            'Learner ' + who,
            ask,
            'Pencil smudge over the learner line. The Brock string and the bead task were finished first. Attention was steady. No headache was reported.',
            'Session card written as prose',
            'The card names the test ' + c['name'] + '.',
            'The card prints the scale ' + c['unit'] + '.',
            'The card shows the figure ' + c['value'] + '.',
            'The card lists the cap ' + c['high'] + '.',
            'The card lists the floor ' + c['low'] + '.',
            'Acuity note: backlit chart, habitual spectacles, occlusion paddle used.',
        ]
    elif pattern == 6:
        lines = [
            'TELEPHONE CONSULT MEMO',
            'Taken by the orthoptic clerk',
            'Office ' + where,
            'Memo ' + tag,
            'Call month ' + when,
            'About ' + who,
            'A community optometrist called and asked our orthoptist to interpret this ' + c['kind'] + ' test result.',
            'Hold music ran long. The clerk missed the greeting and read the figures back once.',
            'Numbers as spoken',
            'Spoken scale: ' + c['unit'],
            'Spoken floor: ' + c['low'],
            'Spoken figure: ' + c['value'],
            'Spoken cap: ' + c['high'],
            'Spoken name: ' + c['name'],
            'Bowl note: fixation held, no error printout attached, bowl door closed. The original strip will be mailed.',
        ]
    elif pattern == 7:
        lines = [
            'POSTOPERATIVE DAY BOARD',
            'Strabismus list, orthoptic check',
            'Hospital clinic ' + where,
            'Board ' + tag,
            'Date line ' + when,
            'Case initials ' + who,
            'Day one binocular check. The surgeon asked the orthoptist to interpret this ' + c['kind'] + ' test result before discharge teaching.',
            'The patch is off. The child is comfortable. Motility is full. Stamp overlaps the corner: received.',
            'Board line, figure beside the heading',
            'Heading: ' + c['name'],
            'Board figure: ' + c['value'],
            'Board floor: ' + c['low'],
            'Board scale: ' + c['unit'],
            'Board cap: ' + c['high'],
            'Phoria note: Maddox rod in place, spot seen. Discharge teaching waits on this board line.',
        ]
    elif pattern == 8:
        lines = [
            'CASE CONFERENCE HANDOUT',
            where + ' teaching conference',
            'Handout ' + tag,
            'Meeting ' + when,
            'Case ' + who,
            'Residents will interpret this ' + c['kind'] + ' test result during the conference. Discussion lines are blank on purpose.',
            'History: headaches with near work. Spectacles are current. No imaging is attached. Coffee ring on the corner, text still readable.',
            'Slip boxed for the conference',
            'Box scale: ' + c['unit'],
            'Box name: ' + c['name'],
            'Box cap: ' + c['high'],
            'Box figure: ' + c['value'],
            'Box floor: ' + c['low'],
            'Glare note: room lamps dimmed, chart at the usual station, no repeat pass saved.',
        ]
    else:
        lines = [
            'PRIOR AUTHORIZATION ATTACHMENT',
            'Vision therapy request',
            'Provider site ' + where,
            'Attachment ' + tag,
            'Prepared ' + when,
            'Member initials ' + who,
            'The plan asked for the ' + c['kind'] + ' test result that supports therapy visits. Interpret the slip in this attachment.',
            'The narrative request is separate and carries no figures. Goals are convergence stamina and comfortable reading. Fax banner cut off the logo.',
            'Supporting cells, floor cell first',
            'Cell floor: ' + c['low'],
            'Cell name: ' + c['name'],
            'Cell cap: ' + c['high'],
            'Cell scale: ' + c['unit'],
            'Cell figure: ' + c['value'],
            'Lens note: a plus lens was introduced and reading comfort was discussed. The slip was copied from the chart by the clerk.',
        ]
    return finish(lines, c, pattern)


def as_number(text):
    if '.' in text:
        return float(text)
    return int(text)


def emit(rid, text, m):
    row = {
        'id': rid,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'test_name': m['name'],
            'measured_value': as_number(m['value']),
            'unit': m['unit'],
            'range_low': as_number(m['low']),
            'range_high': as_number(m['high']),
            'result_category': m['category'],
        },
    }
    return json.dumps(row, ensure_ascii=True)


def build(seed, i):
    m = measures(seed, i)
    b = 8000 + i * 30
    ctx = dict(m)
    ctx['clinic'] = CLINICS[between(seed, b, 0, len(CLINICS) - 1)]
    ctx['month'] = MONTHS[between(seed, b + 1, 0, len(MONTHS) - 1)]
    ctx['year'] = YEAR
    ctx['initials'] = initials(seed, b + 2)
    ctx['tag'] = letters(seed, b + 3, 4)
    ctx['closing'] = CLOSINGS[between(seed, b + 4, 0, len(CLOSINGS) - 1)]
    if i < len(SERIALS):
        ctx['serial'] = SERIALS[i]
    else:
        ctx['serial'] = SERIALS[i % len(SERIALS)] + letters(seed, b + 5, 3)
    text = body(i % 10, ctx)
    rid = 'v-t813-' + f'{i:02d}'
    return emit(rid, text, m)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        sys.stdout.write(build(args.seed, i) + NL)


if __name__ == '__main__':
    main()
