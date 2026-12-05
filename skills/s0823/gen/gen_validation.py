'''Validation cases for refractive-error corrections, family s0823.'''

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 823
NL = chr(10)

MONTHS = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
]

DAY_WORDS = [
    'second',
    'third',
    'fourth',
    'fifth',
    'sixth',
    'seventh',
    'eighth',
    'ninth',
    'tenth',
    'eleventh',
    'twelfth',
    'thirteenth',
    'fourteenth',
    'fifteenth',
    'sixteenth',
    'seventeenth',
    'eighteenth',
    'nineteenth',
    'twentieth',
    'twenty-first',
    'twenty-second',
    'twenty-third',
    'twenty-fourth',
    'twenty-fifth',
    'twenty-sixth',
    'twenty-seventh',
    'twenty-eighth',
]

NOTES = [
    'Duochrome was balanced when the endpoint was taken',
    'The Jackson cross cylinder was the last lens moved',
    'Fog was released before the endpoint was written',
    'The patient refused one more click of sphere',
    'A second pass matched the first endpoint',
    'The room was darkened for the distance test',
    'No cycloplegia was used for this endpoint',
    'The occluder stayed on the untested side',
]

TAGS = [
    'amber',
    'birch',
    'cedar',
    'drift',
    'elm',
    'fern',
    'gorse',
    'heath',
    'ivory',
    'junco',
    'kelp',
    'larch',
    'moss',
    'north',
    'olive',
    'pine',
    'quill',
    'reed',
    'sage',
    'thyme',
    'umber',
    'vine',
    'wren',
    'yarrow',
]

# Quarter steps are inclusive indexes. Diopters = index * 0.25.
# Ranges keep each row on a different clinical edge for every seed.
PROFILES = [
    {
        'eye': 'OD',
        'who': 'OD',
        'sph': (-28, -6),
        'cyl': (2, 8),
        'axes': [165, 170, 175, 180],
        'verts': [12, 13],
    },
    {
        'eye': 'OS',
        'who': 'OS',
        'sph': (2, 16),
        'cyl': (-10, -2),
        'axes': [80, 85, 90, 95, 100],
        'verts': [13.5, 14],
    },
    {
        'eye': 'OD',
        'who': 'right eye',
        'sph': (-56, -36),
        'cyl': (-16, -4),
        'axes': [1],
        'verts': [8],
    },
    {
        'eye': 'OS',
        'who': 'left eye',
        'sph': (20, 32),
        'cyl': (4, 14),
        'axes': [40, 45, 50],
        'verts': [16],
    },
    {
        'eye': 'OD',
        'who': 'OD',
        'sph': (0, 0),
        'cyl': (-12, -3),
        'axes': [155, 160, 170],
        'verts': [14],
    },
    {
        'eye': 'OS',
        'who': 'left eye',
        'sph': (-5, -1),
        'cyl': (1, 3),
        'axes': [5, 6, 7, 8],
        'verts': [11.5],
    },
    {
        'eye': 'OD',
        'who': 'right eye',
        'sph': (-24, -8),
        'cyl': (-11, -3),
        'axes': [130, 135, 140],
        'verts': [10],
    },
    {
        'eye': 'OS',
        'who': 'OS',
        'sph': (4, 12),
        'cyl': (3, 9),
        'axes': [70, 75, 78],
        'verts': [15],
    },
    {
        'eye': 'OD',
        'who': 'OD',
        'sph': (-20, -8),
        'cyl': (-20, -14),
        'axes': [180],
        'verts': [18],
    },
    {
        'eye': 'OS',
        'who': 'OS',
        'sph': (1, 5),
        'cyl': (-1, -1),
        'axes': [2],
        'verts': [12.5],
    },
]


def mix(seed, n, salt):
    base = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    return hashlib.sha256(base + b'|' + salt.encode()).digest()


def pick_int(seed, n, salt, lo, hi):
    if lo > hi:
        lo, hi = hi, lo
    span = hi - lo + 1
    raw = int.from_bytes(mix(seed, n, salt)[:4], 'big')
    return lo + (raw % span)


def pick_from(seed, n, salt, options):
    return options[pick_int(seed, n, salt, 0, len(options) - 1)]


def show_power(value):
    if value == 0:
        return '0.00'
    return format(value, '+.2f')


def show_vertex(value):
    number = float(value)
    if number.is_integer():
        return str(int(number))
    return format(number, '.1f')


def vertex_json(value):
    number = float(value)
    if number.is_integer():
        return int(number)
    return number


def choose_sphere(seed, n, lo, hi):
    q = pick_int(seed, n, 'sph', lo, hi)
    return float(q * 0.25)


def choose_cyl(seed, n, lo, hi, sph):
    if lo > hi:
        lo, hi = hi, lo
    span = hi - lo + 1
    start = pick_int(seed, n, 'cyl', lo, hi)
    banned = show_power(sph)
    for step in range(span):
        q = lo + ((start - lo + step) % span)
        value = float(q * 0.25)
        if value != 0 and show_power(value) != banned:
            return value
    fallback = lo if lo != 0 else lo + 1
    return float(fallback * 0.25)


def tag_line(n):
    first = TAGS[n % len(TAGS)]
    second = TAGS[(n // len(TAGS) + 5) % len(TAGS)]
    return first + ' ' + second


def render(kind, s):
    who = s['who']
    sph = s['sph']
    cyl = s['cyl']
    axis = s['axis']
    vtx = s['vtx']
    day = s['day']
    month = s['month']
    note = s['note']
    if kind == 0:
        rows = [
            'Northpier Eye Clinic',
            'Distance-lane worksheet',
            f'Patient Hale Morrow came through on the {day} of {month}, twenty twenty-six.',
            'Tech R. Pell used the phoropter, fogged, and refined with the Jackson cross cylinder.',
            f'Refractive error for the {who}, final subjective only.',
            f'Back vertex distance (mm): {vtx}',
            f'Cylinder {cyl} at x {axis} with sphere {sph}.',
            f'Lane note: {note}.',
            'Near work was not attempted. Calculate corrections for this refractive error before the order is written. An autorefractor strip was discarded and is not on this worksheet.',
        ]
    elif kind == 1:
        rows = [
            'Cedar Bend Vision',
            'Refraction packet',
            'Patient Juniper Cole',
            f'Visit the {day} of {month}, twenty twenty-six.',
            f'Tech C. Brant recorded the endpoint in a trial frame for the {who}.',
            f'Refracting vertex (mm): {vtx}',
            f'Recorded endpoint: {sph} {cyl} x {axis}',
            f'Packet note: {note}.',
            'Over-refraction was not performed. Calculate corrections for this refractive error from the endpoint in the packet. Nothing from an older visit is attached.',
        ]
    elif kind == 2:
        rows = [
            'Lakeward Ophthalmology',
            'Trial-frame note',
            f'Patient Rowan Ellis, the {day} of {month}, twenty twenty-six.',
            'Tech M. Voss racked the trial frame close before the first lens went in.',
            f'Vertex distance (mm): {vtx}',
            f'The {who} accepted the refractive error below and refused a further click.',
            f'Sphere {sph}',
            f'Cylinder {cyl}',
            f'Axis x {axis}',
            f'Frame note: {note}.',
            'Calculate corrections for this refractive error from the accepted endpoint. The covered side was not tested. No add is written here.',
        ]
    elif kind == 3:
        rows = [
            'Millford Optical',
            'Technologist copy for the dispensary',
            f'Patient Sable Quinn, seen the {day} of {month}, twenty twenty-six.',
            f'Eye on the copy: the {who}',
            f'Measured vertex (mm): {vtx}',
            f'Cylinder {cyl}',
            f'Axis x {axis}',
            f'Sphere {sph}',
            f'Copy note: {note}.',
            'Tech L. Keene stopped at the distance endpoint on the trial frame. Calculate corrections for this refractive error and leave the previous ticket void. Segment height, if any, is on the frame sketch and is not a lens power.',
        ]
    elif kind == 4:
        rows = [
            'Westlane Eye Service',
            'Flowsheet extract, refraction encounter',
            'Patient Maren Holt',
            f'Encounter the {day} of {month}, twenty twenty-six.',
            f'Final subjective for the {who}: {sph} / {cyl} / x {axis}',
            f'Vertex (mm): {vtx}',
            f'Flowsheet note: {note}.',
            'Tech S. Adler used the phoropter and confirmed the endpoint twice. Calculate corrections for this refractive error on the extract. The deleted autorefractor row must stay deleted. Driving acuity is stored on another tab and is not repeated as a power.',
        ]
    elif kind == 5:
        rows = [
            'Orchard Street Eye',
            'Referral refraction',
            f'Patient Ellis Ward was examined the {day} of {month}, twenty twenty-six.',
            f'Tested eye: the {who}',
            f'Axis x {axis}',
            f'Sphere {sph}',
            f'Cylinder {cyl}',
            f'Vertex distance (mm): {vtx}',
            f'Referral note: {note}.',
            'Tech T. Brooks used a trial frame and found no prism. Please calculate corrections for this refractive error in the referral. Only one eye was opened. The cover test does not change the powers.',
        ]
    elif kind == 6:
        rows = [
            'Redhook Community Eye',
            'Technician jacket',
            'Patient Nova Briggs',
            f'Date the {day} of {month}, twenty twenty-six.',
            f'Eye: the {who}',
            f'Back vertex (mm): {vtx}',
            f'Accepted endpoint {sph} {cyl} x {axis}',
            f'Jacket note: {note}.',
            'Tech N. Quill took this refractive error in a trial frame and did not balance against the covered side. Calculate corrections for this refractive error on the jacket. A tracer file is kept elsewhere and carries no lens powers.',
        ]
    elif kind == 7:
        rows = [
            'Fairmile Vision Center',
            'Subjective printout',
            f'Patient Harlow Penn, printed the {day} of {month}, twenty twenty-six.',
            f'Recorded for the {who}',
            f'Printout vertex (mm): {vtx}',
            f'sph {sph}',
            f'cyl {cyl}',
            f'x {axis}',
            f'Printout note: {note}.',
            'Tech A. Cort used the phoropter with the forehead rest set out. Autorefraction was thrown out. Calculate corrections for this refractive error on the printout. No add was offered.',
        ]
    elif kind == 8:
        rows = [
            'Stonebridge Eye Clinic',
            'Memo to the optical desk',
            f'Patient Quinby Marsh, recheck on the {day} of {month}, twenty twenty-six.',
            f'Trial-frame vertex (mm): {vtx}',
            f'Recheck for the {who}: sphere {sph}, axis x {axis}, cylinder {cyl}.',
            f'Memo note: {note}.',
            'Tech J. Bramble let the trial frame sit far for this refractive error. Calculate corrections for this refractive error in the memo. The earlier ticket is void. Keratometry stayed on the instrument and must not be treated as the refraction.',
        ]
    else:
        rows = [
            'Harborline Optical',
            'Addendum from the refraction lane',
            f'Patient Tess Alden, handed over the {day} of {month}, twenty twenty-six.',
            f'Eye: the {who}',
            f'Sphere {sph}',
            f'Cylinder {cyl}',
            f'Axis x {axis}',
            f'Addendum vertex (mm): {vtx}',
            f'Addendum note: {note}.',
            'Tech E. Moss used a trial frame and released the fog before writing this refractive error. Calculate corrections for this refractive error on the addendum. No older pair was measured. Finish and frame are not chosen yet and are not powers.',
        ]
    return NL.join(rows) + NL


def build_row(seed, n):
    profile = PROFILES[n % len(PROFILES)]
    sph = choose_sphere(seed, n, profile['sph'][0], profile['sph'][1])
    cyl = choose_cyl(seed, n, profile['cyl'][0], profile['cyl'][1], sph)
    axis = int(pick_from(seed, n, 'ax', profile['axes']))
    vert = pick_from(seed, n, 'vx', profile['verts'])
    shown = {
        'who': profile['who'],
        'sph': show_power(sph),
        'cyl': show_power(cyl),
        'axis': str(axis),
        'vtx': show_vertex(vert),
        'day': pick_from(seed, n, 'day', DAY_WORDS),
        'month': pick_from(seed, n, 'month', MONTHS),
        'note': pick_from(seed, n, 'note', NOTES),
    }
    facts = {
        'eye': profile['eye'],
        'sphere': sph,
        'cylinder': cyl,
        'axis': axis,
        'vertex_mm': vertex_json(vert),
    }
    text = render(n % 10, shown)
    if n >= 10:
        text = text + 'Batch tag ' + tag_line(n) + '.' + NL
    return {
        'id': f'v-t823-{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args(argv)
    for n in range(args.per_task):
        row = build_row(args.seed, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=True, allow_nan=False))
        sys.stdout.write(NL)


if __name__ == '__main__':
    main()
