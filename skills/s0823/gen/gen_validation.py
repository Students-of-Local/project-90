import argparse
import hashlib
import json

NL = chr(10)

FIRST = [
    'Nadine', 'Harun', 'Cecily', 'Ivo', 'Marisol', 'Pavel', 'Adele', 'Soren',
    'Leila', 'Tomas', 'Greta', 'Idris', 'Paloma', 'Nils', 'Sabine',
]
LAST = [
    'Brenner', 'Okoye', 'Vale', 'Pereira', 'Dalton', 'Iversen', 'Sato', 'Moreau',
    'Kranz', 'Ellison', 'Park', 'Novak', 'Adler', 'Singh', 'Costa',
]
ALPH = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
SPECTACLE = [8, 9, 10, 10.5, 11, 11.5, 12, 12.5, 13, 13.5, 14, 15, 16, 17, 18]
AXES = [5, 15, 25, 35, 45, 55, 65, 75, 85, 95, 105, 115, 125, 135, 145, 155, 165, 175]

SPECS = [
    {'eye': 'OD', 'cue': 'OD', 'sph': (-32, -8), 'cyl': (-12, -2), 'vertex': 'closer', 'axis': 'free'},
    {'eye': 'OS', 'cue': 'left eye', 'sph': (-24, -4), 'cyl': (-8, -1), 'vertex': 'to_zero', 'axis': 'free'},
    {'eye': 'OD', 'cue': 'right eye', 'sph': (4, 20), 'cyl': (1, 8), 'vertex': 'from_zero', 'axis': 'free'},
    {'eye': 'OS', 'cue': 'OS', 'sph': (2, 12), 'cyl': None, 'vertex': 'closer', 'axis': '180'},
    {'eye': 'OD', 'cue': 'OD', 'sph': (-20, -4), 'cyl': (-16, -4), 'vertex': 'farther', 'axis': 'free'},
    {'eye': 'OS', 'cue': 'left eye', 'sph': None, 'cyl': (-12, -2), 'vertex': 'equal', 'axis': 'free'},
    {'eye': 'OD', 'cue': 'right eye', 'sph': (8, 32), 'cyl': (-8, -1), 'vertex': 'closer', 'axis': 'free'},
    {'eye': 'OS', 'cue': 'OS', 'sph': (-48, -24), 'cyl': None, 'vertex': 'to_zero', 'axis': '90'},
    {'eye': 'OD', 'cue': 'right eye', 'sph': (1, 8), 'cyl': (2, 10), 'vertex': 'farther', 'axis': 'free'},
    {'eye': 'OS', 'cue': 'left eye', 'sph': (-16, -2), 'cyl': (-4, -1), 'vertex': 'equal', 'axis': 'free'},
]


def bag_bytes(seed, n):
    digest = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    data = digest
    while len(data) < 128:
        digest = hashlib.sha256(digest).digest()
        data += digest
    return data


class Bag:
    def __init__(self, seed, n):
        self.data = bag_bytes(seed, n)
        self.at = 0

    def u(self, mod):
        value = int.from_bytes(self.data[self.at:self.at + 4], 'big')
        self.at += 4
        return value % mod


def quarters(bag, lo, hi):
    return (lo + bag.u(hi - lo + 1)) / 4


def fmt_power(x):
    cents = int(round(abs(x) * 100))
    body = f'{cents // 100}.{cents % 100:02d}'
    if x < 0:
        return '-' + body
    return body


def power_words(x):
    shown = fmt_power(x)
    if x > 0:
        return 'plus ' + shown
    return shown


def fmt_mm(x):
    tenths = int(round(x * 10))
    whole, frac = divmod(tenths, 10)
    if frac == 0:
        return str(whole)
    return f'{whole}.{frac}'


def apart(sph, cyl):
    if cyl == 0 or sph != cyl:
        return sph, cyl
    if cyl < 0:
        nxt = cyl - 0.25 if cyl > -4 else cyl + 0.25
    else:
        nxt = cyl + 0.25 if cyl < 3 else cyl - 0.25
    return sph, nxt


def vertices(bag, kind):
    if kind == 'to_zero':
        return float(SPECTACLE[bag.u(len(SPECTACLE))]), 0.0
    if kind == 'from_zero':
        return 0.0, float(SPECTACLE[bag.u(len(SPECTACLE))])
    if kind == 'equal':
        picked = float(SPECTACLE[bag.u(len(SPECTACLE))])
        return picked, picked
    high = 2 + bag.u(len(SPECTACLE) - 2)
    low = bag.u(high - 1)
    if kind == 'closer':
        return float(SPECTACLE[high]), float(SPECTACLE[low])
    return float(SPECTACLE[low]), float(SPECTACLE[high])


def pick_axis(bag, mode, sph, cyl, mv, tv):
    if mode == '180':
        return 180
    if mode == '90':
        return 90
    blocked = {round(abs(v), 2) for v in (sph, cyl, mv, tv)}
    choices = [a for a in AXES if round(float(a), 2) not in blocked]
    if not choices:
        choices = [a for a in range(1, 181) if round(float(a), 2) not in blocked]
    return choices[bag.u(len(choices))]


def error_kind(sph, cyl):
    if sph > 0 and cyl == 0:
        return 'hyperopia'
    if sph > 0:
        return 'hyperopia with astigmatism'
    if sph < 0 and cyl == 0:
        return 'myopia'
    if sph < 0:
        return 'myopia with astigmatism'
    return 'astigmatism'


def pack_of(p):
    return (
        p['name'], p['code'], p['cue'], p['kind'], p['sph'], p['cyl'], p['ax'], p['mv'], p['tv'],
    )


def doc_finish(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'FINISHING TICKET',
        'Shop: Red Elm Optical Laboratory',
        f'Ticket: {code}',
        f'Wearer: {name}',
        f'Laterality on the ticket: {cue}.',
        '',
        f'Refractive error for this eye: {kind}.',
        f'The refraction was measured with the trial frame seated {mv} millimeters from the cornea.',
        f'Sphere power reads {sph} diopters.',
        f'Cylinder power reads {cyl} diopters.',
        f'Axis recorded as {ax} degrees.',
        '',
        f'The frame that will be worn sits {tv} millimeters from the cornea.',
        'Calculate the lens correction for that wear distance before surfacing.',
        'Plastic resin, no tint, polish the edges. The fellow eye is on a separate ticket.',
    ])


def doc_contact(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'CONTACT LENS PARAMETER SHEET',
        'Bay Workshop Optical, dispenser desk',
        f'Sheet: {code}',
        '',
        f'Ordered lens the patient will wear: soft lens at {tv} millimeters, on the cornea.',
        f'Account name: {name}.',
        f'Eye under order: {cue}.',
        '',
        f'Spectacle refraction supplying the refractive error ({kind}).',
        f'It was measured with a back-vertex seating of {mv} millimeters.',
        f'Sphere finding reads {sph} diopters.',
        f'Cylinder finding reads {cyl} diopters.',
        f'Axis notation reads {ax} degrees.',
        '',
        'Calculate the contact-lens correction from that spectacle refraction.',
        'Peroxide system. Replace the lens annually. The fellow eye is not on this sheet.',
    ])


def doc_over(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'OVER-REFRACTION MEMO',
        'Clinic: Quarry Lane Eye Service',
        f'File: {code}',
        f'Subject wearer: {name}',
        '',
        f'A trial contact already on the {cue} put the measurement plane at {mv} millimeters.',
        'The over-refraction was measured there.',
        f'The blur that cleared is the refractive error ({kind}) to convert.',
        f'Sphere power {sph} diopters, cylinder power {cyl} diopters, axis at {ax} degrees.',
        '',
        f'Spectacles are requested. The chosen frame rests {tv} millimeters from the cornea.',
        'Calculate the spectacle correction for that frame before the lab cuts the lenses.',
        'No slab-off. Standard bevel. Fellow eye deferred to the next visit.',
    ])


def doc_school(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'SCHOOL VISION FOLLOW-UP',
        'District wellness office, birch hall',
        f'Packet: {code}',
        '',
        f'Pupil {name} failed the distance screen and was refracted on site.',
        f'Laterality: {cue}.',
        f'Refractive error recorded for the pupil: {kind}.',
        f'Sphere component reads {sph} diopters.',
        f'No astigmatism was found, so cylinder power reads {cyl} diopters.',
        f'Axis, recorded as {ax} degrees, is kept so the order is complete.',
        '',
        f'The refraction was measured while trial lenses were held {mv} millimeters off the cornea.',
        f'The glasses the family will wear sit {tv} millimeters off the cornea.',
        'Calculate the worn correction from the trial-lens refraction. Recheck next term.',
    ])


def doc_goggle(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'DISPENSARY RECORD',
        'Post: North Pier Vision Room',
        f'Jacket: {code}',
        f'Wearer {name} / laterality {cue}',
        '',
        f'Refractive error: {kind}. New goggles sit farther from the face than the phoropter.',
        f'Wear distance for the goggles reads {tv} millimeters.',
        f'The refraction was measured at the phoropter. Phoropter distance reads {mv} millimeters.',
        '',
        'Powers below are already in minus-cylinder form, listed axis-first:',
        f'Axis reads {ax} degrees.',
        f'Cylinder power reads {cyl} diopters.',
        f'Sphere power reads {sph} diopters.',
        '',
        'Calculate the goggle correction at the wear distance. Elastic strap. No coat.',
    ])


def doc_letter(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'To the surfacing bench',
        'From the low-vision corner at Ivy Court Eye Care',
        f'Reference: {code}',
        '',
        f'Please calculate a correction for {name}.',
        f'The {cue} has this refractive error: {kind}.',
        f'Sphere power reads {sph} diopters and cylinder power reads {cyl} diopters.',
        f'Axis reads {ax} degrees.',
        '',
        'The phoropter and the ordered frame use one shared back-vertex distance.',
        f'The refraction was measured at {mv} millimeters, and the lens will be worn at {tv} millimeters.',
        'Calculate the compensated powers even though the two distances match.',
        'Tint declined. Case included.',
    ])


def doc_counsel(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'REFRACTIVE COUNSEL NOTE',
        'Site: West Orchard Ophthalmic Suite',
        f'Note: {code}',
        '',
        f'Counsel only. No procedure booked. {name} asked what everyday spectacles would need if the vertex changed.',
        f'Refractive error: {kind}.',
        f'{cue} manifest. The refraction was measured at {mv} millimeters.',
        f'Sphere power reads {sph} diopters; cylinder power reads {cyl} diopters; axis reads {ax} degrees.',
        f'Everyday frames that will be worn sit at {tv} millimeters.',
        '',
        'Calculate the spectacle correction at the everyday frame so the counsel sheet can show it beside the manifest.',
    ])


def doc_high(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'HIGH MYOPIA CONTACT CONVERSION',
        'Desk: Cinder Path Eye Clinic',
        f'Card: {code}',
        f'Patient on the jacket: {name}',
        f'Laterality code {cue}',
        '',
        f'Refractive error: {kind}. Convert the spectacle finding into a corneal-plane lens.',
        f'The spectacle refraction was measured with a back-vertex seating of {mv} millimeters.',
        f'Sphere power -> {sph} diopters',
        f'Cylinder power -> {cyl} diopters',
        f'Axis -> {ax} degrees',
        f'The contact lens will be worn at {tv} millimeters.',
        '',
        'Calculate the contact-lens correction from the spectacle finding.',
        'Diameter and base curve are chosen on another card.',
    ])


def doc_prog(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'PROGRESSIVE FITTING SLIP',
        'House: Linden Optical',
        f'Slip: {code}',
        f'Order name: {name}',
        '',
        f'The fitter measured the {cue} with the phoropter seated {mv} millimeters from the cornea,',
        f'then chose a frame that rides farther out, at {tv} millimeters.',
        f'Distance refractive error, plus-cylinder form: {kind}.',
        'Cylinder is written before sphere.',
        f'Cylinder power reads {cyl} diopters.',
        f'Axis reads {ax} degrees.',
        f'Sphere power reads {sph} diopters.',
        '',
        'Calculate the distance correction for the frame before edging.',
        'Near addition is not part of this order.',
    ])


def doc_ledger(p):
    name, code, cue, kind, sph, cyl, ax, mv, tv = pack_of(p)
    return NL.join([
        'LENS LEDGER ENTRY',
        'Ledger: Moss Street Optical Cooperative',
        f'Entry: {code}',
        '',
        'Line purpose: distance refractive correction for one eye.',
        f'Laterality written as {cue}.',
        f'The refraction was measured at a back-vertex that reads {mv} millimeters.',
        f'The lens ordered will be worn at a back-vertex that reads {tv} millimeters.',
        f'Sphere power reads {sph} diopters.',
        f'Cylinder power reads {cyl} diopters.',
        f'Axis reads {ax} degrees.',
        f'Refractive error on the line: {kind}.',
        '',
        'The two back-vertex distances are intentional and may match. Calculate the correction anyway.',
        f'Patient named on the ledger: {name}.',
    ])


DOCS = [
    doc_finish, doc_contact, doc_over, doc_school, doc_goggle,
    doc_letter, doc_counsel, doc_high, doc_prog, doc_ledger,
]


def build_row(seed, n):
    bag = Bag(seed, n)
    spec = SPECS[n % len(SPECS)]
    name = FIRST[bag.u(len(FIRST))] + ' ' + LAST[bag.u(len(LAST))]
    code = ''.join(ALPH[bag.u(len(ALPH))] for _ in range(4))
    sph = 0.0 if spec['sph'] is None else quarters(bag, *spec['sph'])
    cyl = 0.0 if spec['cyl'] is None else quarters(bag, *spec['cyl'])
    sph, cyl = apart(sph, cyl)
    mv, tv = vertices(bag, spec['vertex'])
    axis = pick_axis(bag, spec['axis'], sph, cyl, mv, tv)
    text = DOCS[n % len(DOCS)]({
        'name': name,
        'code': code,
        'cue': spec['cue'],
        'kind': error_kind(sph, cyl),
        'sph': power_words(sph),
        'cyl': power_words(cyl),
        'ax': str(axis),
        'mv': fmt_mm(mv),
        'tv': fmt_mm(tv),
    })
    facts = {
        'patient_name': name,
        'eye': spec['eye'],
        'measured_sphere': sph,
        'measured_cylinder': cyl,
        'measured_axis': axis,
        'measured_vertex_mm': mv,
        'target_vertex_mm': tv,
    }
    return {'id': f'v-t823-{n:02d}', 'sample_no': 823, 'input': text, 'facts': facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build_row(args.seed, n)))


if __name__ == '__main__':
    main()
