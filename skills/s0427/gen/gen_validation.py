import argparse
import hashlib
import json

SAMPLE_NO = 427

CONTROLLERS = [
    'North Weld Cell Controller',
    'Paint Booth Alpha Controller',
    'Packout Gantry Controller',
    'Glass Booth Controller',
    'Press Tending Controller',
    'Pallet Cell Controller',
    'Sealant Rail Controller',
    'Machine Load Controller',
    'Trim Cell Controller',
    'Crate Line Controller',
    'Fixture Station Controller',
    'Heat Stake Controller',
    'Rivet Gantry Controller',
    'Box Erector Controller',
    'Label Applicator Controller',
    'Hem Press Controller',
]

PROG_STEMS = [
    'weld_seq', 'pick_place', 'arc_start', 'home_return', 'glue_bead',
    'deburr_pass', 'pallet_shift', 'stud_pass', 'vision_pick', 'latch_close',
    'hem_fold', 'nut_run', 'spot_cycle', 'transfer_path', 'inspect_loop',
]
PARAM_STEMS = [
    'servo_gain', 'tool_frame', 'payload_set', 'speed_cap', 'zone_table',
    'user_frame', 'accel_cap', 'io_map', 'soft_limit', 'cal_offset',
    'brake_time', 'axis_map', 'torque_cap', 'dwell_table', 'force_bias',
]
PROG_EXT = ['src', 'ls', 'tp', 'mod', 'jbi']
PARAM_EXT = ['dat', 'sys', 'tbl', 'par', 'bin']

KIND_CUES = {
    'program': ['program', 'prog', 'job'],
    'parameter': ['parameter', 'param', 'config'],
}
CHECK_CUES = {
    'yes': ['checksum ok', 'checksum match'],
    'no': ['checksum fail', 'checksum mismatch'],
}

TAGS = [
    'Alpha', 'Bravo', 'Cedar', 'Delta', 'Echo', 'Foxtrot', 'Granite', 'Harbor',
    'Indigo', 'Juniper', 'Kelp', 'Linden', 'Maple', 'Orchid', 'Pebble', 'Quartz',
    'River', 'Spruce', 'Timber', 'Willow',
]
SHIFTS = ['first shift', 'second shift', 'night shift', 'weekend crew']
BAYS = ['north bay', 'south bay', 'east bay', 'west bay', 'mezzanine bay', 'dock bay']
MEDIA = [
    'the cabinet memory card',
    'the plant archive server',
    'a labeled sleeve in the cell cabinet',
    'the spare teach pendant',
    'the engineering file server',
    'the compact flash in the controller drawer',
]
REASONS = [
    'a weld tip change',
    'a servo retune',
    'a battery swap on the rack',
    'a tooling changeover',
    'a pendant swap',
    'an end of week image',
    'a payload update',
    'a frame realignment',
    'a dress package update',
    'a cable replacement',
]

CUES = ('program', 'prog', 'job', 'parameter', 'param', 'config')

ORDERS = [
    ('file', 'class', 'length', 'rev', 'check'),
    ('check', 'file', 'class', 'rev', 'length'),
    ('class', 'file', 'check', 'length', 'rev'),
    ('file', 'rev', 'length', 'check', 'class'),
    ('length', 'file', 'rev', 'class', 'check'),
    ('check', 'class', 'file', 'length', 'rev'),
    ('rev', 'check', 'class', 'file', 'length'),
    ('file', 'check', 'rev', 'class', 'length'),
    ('class', 'length', 'check', 'file', 'rev'),
    ('length', 'check', 'file', 'rev', 'class'),
]

FILE_LEAD = [
    'pendant file ',
    'file listed ',
    'screen file ',
    'archive source ',
    'copied file ',
    'controller file ',
    'inventory file ',
    'source file ',
    'register file ',
    'pendant entry ',
]
CLASS_LEAD = [
    'screen class ',
    'marked ',
    'shown as ',
    'typed as ',
    'called ',
    'flagged ',
    'recorded as ',
    'set as ',
    'tagged ',
    'classed ',
]
LENGTH_LEAD = [
    'length ',
    'occupies ',
    'measures ',
    'spans ',
    'runs ',
    'uses ',
    'takes ',
    'holds ',
    'covers ',
    'fills ',
]
REV_LEAD = [
    'revision listed as ',
    'the revision reads ',
    'revision number listed as ',
    'its revision set to ',
    'revision shown as ',
    'a revision marked ',
    'revision captured as ',
    'the revision given as ',
    'revision recorded as ',
    'revision noted as ',
]
CHECK_LEAD = [
    'stored ',
    'result ',
    'screen says ',
    'check line ',
    'reported ',
    'reading ',
    'line shows ',
    'status ',
    'pendant note ',
    'note ',
]
HEADER_LEAD = [
    'Inventory header: ',
    'The inventory header reads ',
    'Printed inventory header ',
    'Header on the inventory is ',
    'From the inventory header: ',
    'Inventory header line ',
    'Controller inventory header: ',
    'The header of the inventory is ',
    'Inventory header shows ',
    'Named in the inventory header: ',
]

PROFILES = [
    ('program', 'mix', 4, ''),
    ('parameter', 'yes', 1, 'comma'),
    ('mix', 'mix', 5, ''),
    ('program', 'no', 2, ''),
    ('parameter', 'mix', 6, 'comma'),
    ('mix', 'yes', 3, ''),
    ('program', 'no', 1, 'small'),
    ('parameter', 'no', 3, ''),
    ('mix', 'mix', 4, ''),
    ('program', 'yes', 2, ''),
]

SMALL_Q = [1, 2, 3, 5, 6, 8, 9, 10, 13, 14, 18, 22, 26, 37, 50, 74, 96, 128, 192, 256, 387, 512]
BIG_Q = [4096, 5002, 6002, 8192]
LETTERS = 'abcdefghijklmnopqrstuvwxyz'


def num(seed, token):
    digest = hashlib.sha256(f"{seed}-{token}".encode()).digest()
    return int.from_bytes(digest[:8], 'big')


def tokens(text):
    found = []
    cur = []
    for ch in text:
        if ch.isalnum():
            cur.append(ch)
        elif cur:
            found.append(''.join(cur).lower())
            cur = []
    if cur:
        found.append(''.join(cur).lower())
    return found


def leaks(text):
    got = tokens(text)
    for cue in CUES:
        if cue in got:
            return True
    return False


def with_commas(text):
    dot = text.find('.')
    if dot == -1:
        ip, tail = text, ''
    else:
        ip, tail = text[:dot], text[dot:]
    if len(ip) <= 3:
        return text
    groups = []
    while len(ip) > 3:
        groups.append(ip[-3:])
        ip = ip[:-3]
    groups.append(ip)
    groups.reverse()
    return ','.join(groups) + tail


def as_number(quarters):
    whole, rem = divmod(quarters, 4)
    if rem == 0:
        return whole, str(whole)
    frac = ('25', '5', '75')[rem - 1]
    text = str(whole) + '.' + frac
    return float(text), text


def size_for(seed, i, j, force):
    if force == 'small' and j == 0:
        quarters = 1
    elif force == 'comma' and j == 0:
        quarters = BIG_Q[num(seed, f'big-{i}') % len(BIG_Q)]
    else:
        quarters = SMALL_Q[num(seed, f'q-{i}-{j}') % len(SMALL_Q)]
    number, text = as_number(quarters)
    if len(text.split('.')[0]) > 3:
        text = with_commas(text)
    return number, text


def rev_for(seed, i, j, force):
    if force == 'small' and j == 0:
        return 0
    return num(seed, f'rev-{i}-{j}') % 30 + 1


def pick_controllers(seed, count):
    picked = []
    used = set()
    start = num(seed, 'ctrl') % len(CONTROLLERS)
    for i in range(count):
        choice = None
        for step in range(len(CONTROLLERS)):
            cand = CONTROLLERS[(start + i + step) % len(CONTROLLERS)]
            if cand not in used:
                choice = cand
                break
        if choice is None:
            choice = CONTROLLERS[num(seed, f'ctrl-extra-{i}') % len(CONTROLLERS)]
        used.add(choice)
        picked.append(choice)
    return picked


def make_name(seed, i, j, kind, used):
    stems = PROG_STEMS if kind == 'program' else PARAM_STEMS
    exts = PROG_EXT if kind == 'program' else PARAM_EXT
    for bump in range(64):
        stem = stems[num(seed, f'stem-{i}-{j}-{bump}') % len(stems)]
        letter = LETTERS[num(seed, f'let-{i}-{j}-{bump}') % 26]
        ext = exts[num(seed, f'ext-{i}-{j}-{bump}') % len(exts)]
        name = stem + '_' + letter + '.' + ext
        if name not in used and not leaks(name):
            used.add(name)
            return name
    name = 'fallback_file_' + LETTERS[j % 26] + '.src'
    used.add(name)
    return name


def purpose_for(mode, controller):
    if mode == 'program':
        head = 'Create back-ups of robot programs from '
    elif mode == 'parameter':
        head = 'Create back-ups of robot parameters from '
    else:
        head = 'Create back-ups of robot programs or parameters from '
    return head + controller + '.'


def fact_line(item, style):
    parts = []
    for key in ORDERS[style]:
        if key == 'file':
            parts.append(FILE_LEAD[style] + item['name'])
        elif key == 'class':
            parts.append(CLASS_LEAD[style] + item['cue'])
        elif key == 'length':
            parts.append(LENGTH_LEAD[style] + item['size_text'] + ' kilobytes')
        elif key == 'rev':
            parts.append(REV_LEAD[style] + str(item['revision']))
        else:
            parts.append(CHECK_LEAD[style] + item['check_cue'])
    return ' '.join(parts)


def assemble(style, meta, body):
    tag = meta['tag']
    shift = meta['shift']
    bay = meta['bay']
    media = meta['media']
    reason = meta['reason']
    purpose = meta['purpose']
    header = HEADER_LEAD[style] + meta['controller']
    if style == 0:
        lines = [
            'PLANT ENGINEERING WORK ORDER',
            'Packet ' + tag + ' for the ' + shift + ' at the ' + bay + '.',
            purpose,
            'The image goes to ' + media + ' because of ' + reason + '.',
            'Do not drop a row when the stored check does not match.',
            'Leave the rows in the order shown.',
            '',
            header,
            '',
            'File register, one file on each line.',
            body,
            '',
            'Return the pendant to teach and leave this sheet with the cell lead.',
        ]
    elif style == 1:
        lines = [
            'TEACH PENDANT DIRECTORY PRINT',
            'Taken during the ' + shift + ' in the ' + bay + '. Packet ' + tag + '.',
            purpose,
            'Copy the directory onto ' + media + '. The reason for the image is ' + reason + '.',
            'The printout below is the whole directory, top to bottom.',
            '',
            header,
            '',
            body,
            '',
            'Staple this print to the sleeve before it leaves the cell.',
        ]
    elif style == 2:
        lines = [
            'MAINTENANCE LOG EXTRACT',
            shift + ', ' + bay + ', packet ' + tag + '.',
            'The log entry is the source for the image. ' + purpose,
            'Media: ' + media + '. Occasion: ' + reason + '.',
            'Rows below are the directory lines as the pendant listed them.',
            '',
            header,
            '',
            body,
            '',
            'The cell lead keeps the log with the image sleeve.',
        ]
    elif style == 3:
        lines = [
            'CHANGE PACKAGE',
            'Cover sheet ' + tag + ' for a controller image.',
            'Bay ' + bay + ', ' + shift + '.',
            purpose,
            'Put the image on ' + media + ' ahead of ' + reason + '.',
            'The file register is part of this package and stays in screen order.',
            '',
            header,
            '',
            body,
            '',
            'Do not sort the register before the copy.',
        ]
    elif style == 4:
        lines = [
            'ARCHIVE SLEEVE CARD',
            'Sleeve ' + tag + '. ' + bay + '. ' + shift + '.',
            'This card travels with ' + media + '.',
            purpose,
            'Occasion noted on the card: ' + reason + '.',
            '',
            header,
            '',
            'Directory pasted on the card:',
            body,
            '',
            'The cabinet copy uses this card, not an older sleeve.',
        ]
    elif style == 5:
        lines = [
            'SHIFT HANDOVER',
            'From the ' + shift + ' at the ' + bay + '. Packet ' + tag + '.',
            'Handing over the controller image. ' + purpose,
            'The oncoming crew will find the image on ' + media + '.',
            'Occasion: ' + reason + '.',
            '',
            header,
            '',
            'Directory at handover:',
            body,
            '',
            'The outgoing crew did not reorder the directory.',
        ]
    elif style == 6:
        lines = [
            'CONTROLS MEMO',
            'To the archive desk. From robotics engineering. Packet ' + tag + '.',
            purpose,
            'Please image the controller onto ' + media + '.',
            'The cell is the ' + bay + ' and the shift is the ' + shift + '.',
            'Occasion: ' + reason + '.',
            '',
            header,
            '',
            'Directory quoted from the pendant:',
            body,
            '',
            'Quote the directory in the same order in the archive folder.',
        ]
    elif style == 7:
        lines = [
            'CABINET COPY SHEET',
            'Sheet ' + tag + ' for the ' + bay + '.',
            purpose,
            'The ' + shift + ' made the copy onto ' + media + ' for ' + reason + '.',
            'The sheet lists the directory that was on the screen.',
            '',
            header,
            '',
            body,
            '',
            'File the sheet in the cell cabinet with the copy.',
        ]
    elif style == 8:
        lines = [
            'COMMISSIONING FILE LIST',
            'Commission packet ' + tag + ', ' + bay + ', ' + shift + '.',
            purpose,
            'The commissioned image is stored on ' + media + '.',
            'The list was taken down because of ' + reason + '.',
            '',
            header,
            '',
            'Commission file list:',
            body,
            '',
            'The list order matches the pendant and was not edited.',
        ]
    else:
        lines = [
            'FIELD SERVICE SHEET',
            'Service packet ' + tag + '. Location ' + bay + '. Crew ' + shift + '.',
            purpose,
            'The service image was written to ' + media + '.',
            'Service occasion: ' + reason + '.',
            '',
            header,
            '',
            'Files seen on the controller:',
            body,
            '',
            'The service copy keeps the screen order.',
        ]
    return '\n'.join(lines)


def build_items(seed, i, mode, check_mode, count, force):
    items = []
    facts = []
    used = set()
    for j in range(count):
        if mode == 'program':
            kind = 'program'
        elif mode == 'parameter':
            kind = 'parameter'
        else:
            kind = 'program' if j % 2 == 0 else 'parameter'
        if check_mode == 'yes':
            ok = 'yes'
        elif check_mode == 'no':
            ok = 'no'
        else:
            ok = 'yes' if j % 2 == 0 else 'no'
        name = make_name(seed, i, j, kind, used)
        size_num, size_text = size_for(seed, i, j, force)
        rev = rev_for(seed, i, j, force)
        cue = KIND_CUES[kind][(i + j) % 3]
        check_cue = CHECK_CUES[ok][(i + j) % 2]
        items.append({
            'name': name,
            'cue': cue,
            'size_text': size_text,
            'revision': rev,
            'check_cue': check_cue,
        })
        facts.append({
            'name': name,
            'kind': kind,
            'size_kb': size_num,
            'revision': rev,
            'checksum_ok': ok,
        })
    return items, facts


def build_row(seed, i, controller, style):
    mode, check_mode, count, force = PROFILES[i % len(PROFILES)]
    items, facts = build_items(seed, i, mode, check_mode, count, force)
    meta = {
        'controller': controller,
        'tag': TAGS[(num(seed, 'tag') + i) % len(TAGS)],
        'shift': SHIFTS[num(seed, f'shift-{i}') % len(SHIFTS)],
        'bay': BAYS[num(seed, f'bay-{i}') % len(BAYS)],
        'media': MEDIA[num(seed, f'media-{i}') % len(MEDIA)],
        'reason': REASONS[num(seed, f'reason-{i}') % len(REASONS)],
        'purpose': purpose_for(mode, controller),
    }
    body = '\n'.join(fact_line(item, style) for item in items)
    text = assemble(style, meta, body)
    row_id = 'v-t427-' + f'{i:02d}'
    return {
        'id': row_id,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {'controller': controller, 'items': facts},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    seed = args.seed
    count = args.per_task
    controllers = pick_controllers(seed, count)
    style0 = num(seed, 'style') % 10
    for i in range(count):
        style = (style0 + i) % 10
        row = build_row(seed, i, controllers[i], style)
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
