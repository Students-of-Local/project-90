import argparse
import hashlib
import json

SAMPLE_NO = 470
WIDTHS = [4, 3, 5, 2, 6, 4, 3, 5, 2, 4]
ZERO_LAYOUTS = {4, 6}
EXTS = ['.gbr', '.gbx', '.pho', '.art', '.plt']
BOARDS = [
    ('Ashford Switch', 'ashford'),
    ('Birch Array', 'birch'),
    ('Cinder Module', 'cinder'),
    ('Dune Filter', 'dune'),
    ('Elm Coil', 'elm'),
    ('Fjord Latch', 'fjord'),
    ('Grove Shunt', 'grove'),
    ('Hinge Inverter', 'hinge'),
    ('Iris Buffer', 'iris'),
    ('Keel Mixer', 'keel'),
    ('Lark Oscillator', 'lark'),
    ('Mesa Clamp', 'mesa'),
]
LAYERS = [
    ('Top Copper', 'tcop'),
    ('Bottom Copper', 'bcop'),
    ('Inner Ground', 'ignd'),
    ('Inner Power', 'ipwr'),
    ('Soldermask Top', 'smtp'),
    ('Soldermask Bottom', 'smbt'),
    ('Legend Top', 'lgtp'),
    ('Legend Bottom', 'lgbm'),
    ('Paste Top', 'pstp'),
    ('Paste Bottom', 'psbt'),
    ('Board Outline', 'outl'),
    ('Mill Path', 'mill'),
    ('Peelable Coat', 'peel'),
    ('Carbon Ink', 'carb'),
    ('Via Fill', 'vfll'),
]
NOTES = [
    'Emulsion side faces the operator and the panel coupon stays off the tape.',
    'Do not mirror the image and do not scale it to fit the film holder.',
    'Seven mil silver film goes on the plotter after the tape is read.',
    'The scratch copy from yesterday is void and stays in the reject bin.',
    'Plot room west will hold the reel until the library card is signed.',
    'Keep the aperture wheel with the tape so the mask house can reload it.',
    'Images stay unmirrored unless the drafter marks a later change.',
    'Coupon strips are punched after exposure and are not separate plot files.',
]
CLERKS = [
    'N. Pell',
    'R. Okonkwo',
    'S. Marlow',
    'T. Iqbal',
    'J. Cho',
    'M. Alvarez',
    'P. Berg',
    'K. Novak',
]
WORDS = [
    'amber', 'cobalt', 'denim', 'ebony', 'flint', 'garnet', 'hazel', 'ivory',
    'jade', 'khaki', 'linen', 'moss', 'navy', 'olive', 'pearl', 'rust', 'sage', 'teal',
]


class Bag:
    def __init__(self, seed, n):
        self.buf = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.at = 0

    def u(self, mod):
        if self.at + 4 > len(self.buf):
            self.buf = self.buf + hashlib.sha256(self.buf).digest()
        val = int.from_bytes(self.buf[self.at:self.at + 4], 'big')
        self.at += 4
        return val % mod


def show(n, commas):
    if commas and n >= 1000:
        return f'{n:,}'
    return str(n)


def lot_for(n):
    alphabet = 'abcdefghijklmnopqrstuvwxyz'
    x = n + 1
    chars = []
    while x:
        x, r = divmod(x, 26)
        chars.append(alphabet[r])
    return WORDS[n % len(WORDS)] + '-' + ''.join(reversed(chars))


def pick(bag, k):
    pool = list(range(len(LAYERS)))
    i = len(pool) - 1
    while i > 0:
        j = bag.u(i + 1)
        pool[i], pool[j] = pool[j], pool[i]
        i -= 1
    chosen = []
    i = 0
    while i < k:
        chosen.append(LAYERS[pool[i]])
        i += 1
    return chosen


def allocate(bag, k, want_zero):
    used = set()
    decoy = 7000 + bag.u(1800)
    used.add(decoy)
    pairs = []
    j = 0
    while j < k:
        ap = 18 + bag.u(40)
        while ap in used:
            ap += 1
        used.add(ap)
        if want_zero and j == 0:
            fl = 0
        elif j == 0 or (want_zero and j == 1):
            fl = 1100 + bag.u(4500)
        else:
            fl = 160 + bag.u(640)
        while fl in used:
            fl += 1
        used.add(fl)
        pairs.append((ap, fl))
        j += 1
    return decoy, pairs


def build(seed, n):
    bag = Bag(seed, n)
    layout = n % 10
    board, token = BOARDS[bag.u(len(BOARDS))]
    k = WIDTHS[layout]
    picked = pick(bag, k)
    decoy, pairs = allocate(bag, k, layout in ZERO_LAYOUTS)
    layers = []
    i = 0
    while i < k:
        name, code = picked[i]
        ap, fl = pairs[i]
        ext = EXTS[bag.u(len(EXTS))]
        layers.append({
            'name': name,
            'mask_file': token + '-' + code + ext,
            'apertures': ap,
            'flashes': fl,
        })
        i += 1
    note = NOTES[bag.u(len(NOTES))]
    clerk = CLERKS[bag.u(len(CLERKS))]
    text = render(layout, board, layers, decoy, note, clerk, lot_for(n), layout != 8)
    return text, {'board_name': board, 'layers': layers}


def storeroom(decoy):
    return 'Storeroom tool crib tag ' + show(decoy, True) + ' labels a wrench set left beside the plotter.'


def render(layout, board, layers, decoy, note, clerk, lot, commas):
    if layout == 0:
        return invoice(board, layers, decoy, note, clerk, lot, commas)
    if layout == 1:
        return traveler(board, layers, decoy, note, clerk, lot, commas)
    if layout == 2:
        return reel(board, layers, decoy, note, clerk, lot, commas)
    if layout == 3:
        return codebook(board, layers, decoy, note, clerk, lot, commas)
    if layout == 4:
        return orders(board, layers, decoy, note, clerk, lot, commas)
    if layout == 5:
        return delivery(board, layers, decoy, note, clerk, lot, commas)
    if layout == 6:
        return queue(board, layers, decoy, note, clerk, lot, commas)
    if layout == 7:
        return library(board, layers, decoy, note, clerk, lot, commas)
    if layout == 8:
        return export(board, layers, decoy, note, clerk, lot, commas)
    return outline(board, layers, decoy, note, clerk, lot, commas)


def invoice(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'North Wharf Mask Shop',
        'Mask house invoice ' + lot,
        'Part name on the mask order: ' + board,
        'This invoice covers work to generate computer tapes of the final layout design.',
        'Those tapes produce layered photo masks and also cover photo plotting design onto film.',
        storeroom(decoy),
        'Clerk signing the invoice: ' + clerk + '.',
        'Layer // tape image // emulsion // apertures defined // flashes recorded',
    ]
    for layer in layers:
        lines.append(
            layer['name'] + ' // ' + layer['mask_file'] + ' // down // '
            + show(layer['apertures'], commas) + ' apertures defined // '
            + show(layer['flashes'], commas) + ' flashes recorded'
        )
    lines.append(note)
    lines.append('Invoice closed for ' + board + '.')
    return '\n'.join(lines)


def traveler(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'West Dock Film Lab traveler ' + lot,
        'Film set title ' + board,
        'The drafter must generate computer tapes of the final layout design so the lab can carry out photo plotting design onto film and also produce layered photo masks.',
        storeroom(decoy),
        'Traveler carried by clerk ' + clerk + '.',
        'flashes recorded // apertures defined // tape image // layer name // emulsion',
    ]
    for layer in layers:
        lines.append(
            show(layer['flashes'], commas) + ' flashes recorded // '
            + show(layer['apertures'], commas) + ' apertures defined // '
            + layer['mask_file'] + ' // ' + layer['name'] + ' // down'
        )
    lines.append(note)
    lines.append('Traveler stays with the film set ' + board + '.')
    return '\n'.join(lines)


def reel(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'Tape reel manifest ' + lot,
        'Reel label names the board ' + board + '.',
        'Generate computer tapes of the final layout design named on that label.',
        'The reel is how the shop will produce layered photo masks, and it is also the source for photo plotting design onto film.',
        storeroom(decoy),
        'Manifest written by clerk ' + clerk + '.',
    ]
    for layer in layers:
        lines.append(
            'Plot image ' + layer['mask_file'] + ' on this computer tape carries '
            + show(layer['flashes'], commas) + ' flashes recorded for layer '
            + layer['name'] + ' and carries '
            + show(layer['apertures'], commas) + ' apertures defined on its wheel.'
        )
    lines.append(note)
    lines.append('Close the manifest for ' + board + '.')
    return '\n'.join(lines)


def codebook(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'Raw plot export ' + lot,
        'Product written in the export header is ' + board + '.',
        'Field B is the computer tape file, field D is flashes recorded, field A is the layer name, and field C is apertures defined.',
        'Rows below are written field B, field D, field A, field C, separated by a vertical bar.',
        'Use the export to generate computer tapes of the final layout design, whether the shop will produce layered photo masks or carry out photo plotting design onto film.',
        storeroom(decoy),
        'Export pulled by clerk ' + clerk + '.',
        'DATA',
    ]
    for layer in layers:
        lines.append(
            layer['mask_file'] + ' | ' + show(layer['flashes'], commas)
            + ' flashes recorded | ' + layer['name'] + ' | '
            + show(layer['apertures'], commas) + ' apertures defined'
        )
    lines.append(note)
    lines.append('End of export for ' + board + '.')
    return '\n'.join(lines)


def orders(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'Exposure work order packet ' + lot,
        'Work packet subject ' + board,
        'Each order is one image for the drafter who will generate computer tapes of the final layout design.',
        'Images are exposed as layered photo masks and by photo plotting design onto film.',
        storeroom(decoy),
        'Packet issued to clerk ' + clerk + '.',
    ]
    for layer in layers:
        lines.append('Layer name ' + layer['name'])
        lines.append(
            'Computer tape file for this image is ' + layer['mask_file']
            + ' with ' + show(layer['apertures'], commas)
            + ' apertures defined on the wheel and '
            + show(layer['flashes'], commas) + ' flashes recorded in the draw list.'
        )
    lines.append(note)
    lines.append('Packet complete for ' + board + '.')
    return '\n'.join(lines)


def delivery(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'Crate delivery log ' + lot,
        'Crate mark ' + board,
        'The crate holds layered photo masks from the work to generate computer tapes of the final layout design.',
        'The log also records photo plotting design onto film from those same tapes.',
        storeroom(decoy),
        'Driver desk clerk ' + clerk + '.',
    ]
    letters = 'ABCDEFGHIJKLMNOP'
    slot = 0
    for layer in layers:
        lines.append(
            'Slot ' + letters[slot] + ' holds layer ' + layer['name']
            + ' in computer tape file ' + layer['mask_file']
            + ', emulsion down, with flashes recorded '
            + show(layer['flashes'], commas) + ' and apertures defined '
            + show(layer['apertures'], commas) + '.'
        )
        slot += 1
    lines.append(note)
    lines.append('Crate released for ' + board + '.')
    return '\n'.join(lines)


def queue(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'Photoplotter queue card ' + lot,
        'Queue entry covers ' + board + '.',
        'Jobs on this card generate computer tapes of the final layout design.',
        'The card also schedules photo plotting design onto film and the production of layered photo masks.',
        storeroom(decoy),
        'Queue owned by clerk ' + clerk + '.',
    ]
    for layer in layers:
        lines.append(
            'Queue line for layer ' + layer['name'] + ', computer tape image '
            + layer['mask_file'] + ', emulsion down, flashes recorded '
            + show(layer['flashes'], commas) + ', apertures defined '
            + show(layer['apertures'], commas) + ', seven mil film'
        )
    lines.append(note)
    lines.append('Queue card filed for ' + board + '.')
    return '\n'.join(lines)


def library(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'Tape library card ' + lot,
        'Tape library card for ' + board,
        'Use the card when staff generate computer tapes of the final layout design.',
        storeroom(decoy),
        'Card typed by clerk ' + clerk + '.',
        '====',
        'Exposure sheet',
        'Produce layered photo masks from the stored tapes, and schedule photo plotting design onto film.',
    ]
    for layer in layers:
        lines.append(
            'Layer ' + layer['name'] + ' | computer tape file ' + layer['mask_file']
            + ' | apertures defined ' + show(layer['apertures'], commas)
            + ' | flashes recorded ' + show(layer['flashes'], commas)
            + ' | emulsion down'
        )
    lines.append(note)
    lines.append('Library card closed for ' + board + '.')
    return '\n'.join(lines)


def export(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'Raw plot file and legend ' + lot,
        'Legend product field ' + board,
        'Column order is layer, then flashes recorded, then the computer tape file, then apertures defined.',
        'A drafter reads this file to generate computer tapes of the final layout design to produce layered photo masks or to send photo plotting design onto film.',
        storeroom(decoy),
        'File saved by clerk ' + clerk + '.',
        'layer, flashes recorded, tape file, apertures defined',
    ]
    for layer in layers:
        lines.append(
            layer['name'] + ', ' + show(layer['flashes'], commas)
            + ' flashes recorded, ' + layer['mask_file'] + ', '
            + show(layer['apertures'], commas) + ' apertures defined'
        )
    lines.append(note)
    lines.append('Legend closed for ' + board + '.')
    return '\n'.join(lines)


def outline(board, layers, decoy, note, clerk, lot, commas):
    lines = [
        'Drafter outline ' + lot,
        'Outline subject ' + board,
        'Follow the outline to generate computer tapes of the final layout design.',
        'Schedule the results as layered photo masks, and as photo plotting design onto film.',
        storeroom(decoy),
        'Outline checked by clerk ' + clerk + '.',
    ]
    for layer in layers:
        lines.append('flashes recorded ' + show(layer['flashes'], commas))
        lines.append('computer tape file ' + layer['mask_file'])
        lines.append('apertures defined ' + show(layer['apertures'], commas))
        lines.append('layer name ' + layer['name'])
        lines.append('')
    lines.append(note)
    lines.append('Outline finished for ' + board + '.')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    n = 0
    while n < args.per_task:
        text, facts = build(args.seed, n)
        row = {
            'id': 'v-t470-%02d' % n,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        print(json.dumps(row, ensure_ascii=True))
        n += 1


if __name__ == '__main__':
    main()
