#!/usr/bin/env python3
import argparse
import hashlib
import json

NL = '\n'
SAMPLE = 1147

FIRST = [
    'Helen', 'Marcus', 'Nora', 'Hugo', 'Ivy', 'Felix', 'Ruth', 'Simon',
    'Wesley', 'June', 'Owen', 'Clara', 'Ned', 'Thea', 'Paul', 'Mina',
    'Chris', 'Eva', 'Sara', 'Diana', 'Alan', 'Lois', 'Grant', 'Pearl',
]
LAST = [
    'Quill', 'Adel', 'Pellham', 'Lang', 'Orth', 'Peck', 'Croft', 'Harlow',
    'Brice', 'Deme', 'Bolton', 'Rusk', 'Solano', 'Dunlap', 'Kline', 'Okonkwo',
    'Novak', 'Berg', 'Meyer', 'Brooks', 'Ellison', 'Faraday', 'Holst', 'Jessup',
]
CLERKS = [
    'Dana Pell', 'Robin Soto', 'Alex Kimura', 'Jordan Blake', 'Sam Ortega',
    'Morgan Ellis', 'Riley Cho', 'Casey Dunn', 'Avery Cole', 'Shawn Briar',
]
HOUSES = [
    'Silver Creek Casino', 'Red Lantern Gaming Hall', 'Blue Mesa Casino',
    'Orchard Gate Casino', 'Iron Wharf Casino', 'Little Harbor Casino',
    'Cedar Bowl Casino', 'North Spur Casino', 'Quiet River Casino',
    'Lampblack Casino',
]
CITIES = [
    'Harrow Bend', 'Millford', 'Cape Solace', 'Dryden', 'West Alder',
    'Port Kline', 'Sumner Falls', 'Oak Reach', 'Bell Harbor', 'Grand Mallow',
]
BANKS = [
    'Northline Bank', 'Red Cedar Credit Union', 'Glasswater Bank', 'Fort Elm Bank',
    'Lowridge Savings', 'Copper Lane Bank', 'Bright Moor Bank', 'East Wharf Bank',
    'Kiln Street Bank', 'Harbor Plain Bank',
]
BRANDS = ['Visa', 'Mastercard', 'Discover']
STATIONS = ['Oak', 'Birch', 'Cedar', 'Alder', 'Maple', 'Spruce', 'Willow', 'Poplar', 'Hazel', 'Rowan']
SHIFTS = ['day', 'swing', 'graveyard']
MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]
ID_CUES = {
    'verified': ['ID verified', 'valid ID', 'ID checked'],
    'expired': ['ID expired', 'expired ID'],
    'missing': ['no ID', 'ID missing', 'ID not presented'],
}
BANK_CUES = {
    'clears': ['bank verified', 'clears', 'good funds'],
    'returned': ['returned', 'NSF', 'bounced'],
    'pending': ['pending', 'awaiting bank'],
}
CARD_CUES = {
    'accepted': ['authorized', 'accepted', 'approved'],
    'declined': ['declined', 'rejected'],
}
BASE = [
    ('verified', 'clears', 'accepted', 'under'),
    ('expired', 'returned', 'declined', 'over'),
    ('missing', 'pending', 'accepted', 'equal'),
    ('verified', 'clears', 'declined', 'under'),
    ('verified', 'clears', 'accepted', 'over'),
    ('verified', 'returned', 'accepted', 'under'),
    ('expired', 'clears', 'accepted', 'under'),
    ('missing', 'clears', 'declined', 'equal'),
    ('verified', 'pending', 'accepted', 'under'),
    ('expired', 'pending', 'declined', 'over'),
]
ID_ORDER = ['verified', 'expired', 'missing']
BANK_ORDER = ['clears', 'returned', 'pending']
CARD_ORDER = ['accepted', 'declined']
KIND_ORDER = ['under', 'equal', 'over']


def nat(seed, n, mod):
    raw = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    return int.from_bytes(raw[:4], 'big') % mod


def tag(i, name):
    return f'{i}-{name}'


def dollars(n):
    return f'${n:,}'


def scenario(seed, i, n):
    if n >= 10:
        return BASE[(i + nat(seed, 'scn', 10)) % 10]
    if i == 0:
        return BASE[0]
    if i == 1:
        return BASE[1]
    return (
        ID_ORDER[(i + nat(seed, 'ido', 3)) % 3],
        BANK_ORDER[(i + nat(seed, 'bko', 3)) % 3],
        CARD_ORDER[(i + nat(seed, 'cdo', 2)) % 2],
        KIND_ORDER[(i + nat(seed, 'kdo', 3)) % 3],
    )


def amounts(seed, i, kind):
    mag = nat(seed, tag(i, 'mag'), 3)
    if kind == 'under':
        if mag == 0:
            limit = 80 + nat(seed, tag(i, 'L'), 120)
            req = 20 + nat(seed, tag(i, 'R'), limit - 20)
            face = 25 + nat(seed, tag(i, 'F'), 200)
        elif mag == 1:
            limit = 400 + nat(seed, tag(i, 'L'), 2000)
            req = 30 + nat(seed, tag(i, 'R'), limit - 30)
            face = 100 + nat(seed, tag(i, 'F'), 4000)
        else:
            limit = 2500 + nat(seed, tag(i, 'L'), 7500)
            req = 50 + nat(seed, tag(i, 'R'), limit - 50)
            face = 1000 + nat(seed, tag(i, 'F'), 20000)
    elif kind == 'equal':
        if mag == 0:
            limit = 40 + nat(seed, tag(i, 'L'), 90)
        elif mag == 1:
            limit = 500 + nat(seed, tag(i, 'L'), 2500)
        else:
            limit = 3000 + nat(seed, tag(i, 'L'), 7000)
        req = limit
        face = 60 + nat(seed, tag(i, 'F'), 8000)
    else:
        if mag == 0:
            limit = nat(seed, tag(i, 'L'), 50)
            req = limit + 15 + nat(seed, tag(i, 'R'), 100)
            face = 20 + nat(seed, tag(i, 'F'), 150)
        elif mag == 1:
            limit = 200 + nat(seed, tag(i, 'L'), 800)
            req = limit + 20 + nat(seed, tag(i, 'R'), 600)
            face = 150 + nat(seed, tag(i, 'F'), 2500)
        else:
            limit = 1500 + nat(seed, tag(i, 'L'), 3500)
            req = limit + 100 + nat(seed, tag(i, 'R'), 4000)
            face = 4000 + nat(seed, tag(i, 'F'), 16000)
    return face, req, limit


def pick_name(seed, i, used):
    base_f = nat(seed, tag(i, 'fn'), len(FIRST))
    base_l = nat(seed, tag(i, 'ln'), len(LAST))
    span = len(FIRST) * len(LAST)
    k = 0
    while k < span:
        name = FIRST[(base_f + k) % len(FIRST)] + ' ' + LAST[(base_l + (k // len(FIRST))) % len(LAST)]
        if name not in used:
            used.add(name)
            return name
        k += 1
    return 'Extra Name'


def unpack(c):
    keys = (
        'house', 'city', 'slip', 'date', 'shift', 'window', 'station', 'clerk',
        'name', 'id_cue', 'club', 'bank', 'check_no', 'face_m', 'bank_cue',
        'brand', 'last4', 'req_m', 'lim_m', 'card_cue', 'camera', 'drawer', 'time',
    )
    return tuple(c[k] for k in keys)


def _bind(c):
    return unpack(c)


def doc_packet(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        f'{house} - WINDOW PACKET',
        f'Packet {slip}',
        f'{city} cage, {date}, {shift} shift',
        f'Window {window}, station {station}, clerk {clerk}',
        '',
        'Work order: cash the personal check and process the credit card advance for this patron.',
        '',
        'PATRON SLIP',
        'Printed name',
        name,
        'Photo desk stamp',
        id_cue,
        f'Club card {club}',
        '',
        'CHECK SECTION',
        f'Drawee {bank}',
        f'Item {check_no}',
        f'Check face written in the courtesy box shows {face_m}',
        'Bank desk stamp',
        bank_cue,
        'Endorse before bills leave the drawer.',
        '',
        'ADVANCE SECTION',
        f'Network {brand}, ending {last4}',
        f'Requested amount on the card slip shows {req_m}',
        f'Remaining daily advance limit on the player screen shows {lim_m}',
        'Card terminal stamp',
        card_cue,
        '',
        f'Camera {camera}. Drawer {drawer}.',
        'Note: the patron mentioned a hotel folio. It is not on this packet.',
        'Count the currency twice at the glass.',
    ])


def doc_register(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        'CAGE VISIT REGISTER',
        f'House {house}',
        f'City {city}',
        f'Register page {slip}',
        f'Date {date}    {shift} shift    window {window}    station {station}',
        f'Clerk {clerk}',
        '',
        'Row purpose: cash a check and process a credit card advance for one patron.',
        '',
        'Name column',
        name,
        'Identification column',
        id_cue,
        '',
        'Advance columns come before the check on this page.',
        f'Network {brand} ending {last4}',
        f'Requested amount in the advance column reads {req_m}',
        f'Remaining daily advance limit in the allowance column reads {lim_m}',
        'Card terminal column',
        card_cue,
        '',
        'Check columns',
        f'Drawee {bank}',
        f'Item {check_no}',
        f'Check face in the ink column reads {face_m}',
        'Bank desk column',
        bank_cue,
        '',
        'A second cashier initialed the margin.',
        f'Camera {camera}   drawer {drawer}',
    ])


def doc_audit(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        'NIGHT AUDIT JACKET',
        f'Property {house} at {city}',
        f'Jacket {slip}',
        f'Pulled {date} at {time} by {clerk}',
        f'Window {window} station {station} {shift} shift',
        '',
        'The patron asked the cage to cash a check and to process a credit card advance. Audit kept the stamps and the ink.',
        '',
        f'{time} photo desk',
        id_cue,
        f'{time} name taken from the slip',
        name,
        '',
        f'{time} card network {brand} ending {last4}',
        f'Requested amount on the audit line prints {req_m}',
        f'Remaining daily advance limit on the audit line prints {lim_m}',
        f'{time} card terminal',
        card_cue,
        '',
        f'{time} drawee {bank} item {check_no}',
        f'Check face on the audit line prints {face_m}',
        f'{time} bank desk',
        bank_cue,
        '',
        'Clock on the cage wall, not the slot system.',
        f'Camera {camera}. Drawer {drawer}.',
    ])


def doc_supervisor(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        'SUPERVISOR EXCEPTION SHEET',
        house,
        city,
        f'Sheet {slip}    {date}    {shift} shift',
        f'Window {window}    station {station}    clerk {clerk}',
        '',
        'Supervisor review so the cage can cash a check and process a credit card advance for the patron.',
        '',
        'Stamps recorded before the figures.',
        'Photo desk stamp',
        id_cue,
        'Bank desk stamp',
        bank_cue,
        'Card terminal stamp',
        card_cue,
        '',
        'Figures',
        'Printed name',
        name,
        f'Drawee {bank}    item {check_no}    network {brand} ending {last4}',
        f'Check face on the supervisor copy lists {face_m}',
        f'Requested amount on the supervisor copy lists {req_m}',
        f'Remaining daily advance limit on the supervisor copy lists {lim_m}',
        '',
        'Pink copy stays with the drop box.',
        f'Camera {camera} drawer {drawer}',
    ])


def doc_tape(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        '** WINDOW PRINTER TAPE **',
        house,
        city,
        f'{date} {time}',
        f'{shift} shift window {window} station {station}',
        f'clerk {clerk}',
        f'tape {slip}',
        '',
        'Tape from the window that will cash a check and process a credit card advance for the patron.',
        '',
        'ADV',
        f'{brand} ending {last4}',
        f'Requested amount on the tape displays {req_m}',
        f'Remaining daily advance limit on the tape displays {lim_m}',
        'terminal',
        card_cue,
        '',
        'CHK',
        bank,
        f'item {check_no}',
        f'Check face on the tape displays {face_m}',
        'bank desk',
        bank_cue,
        '',
        'PATRON',
        name,
        'photo desk',
        id_cue,
        '',
        'Tape was torn and retyped from the slip.',
        f'camera {camera} drawer {drawer}',
    ])


def doc_memo(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        'CREDIT DESK MEMO',
        f'From {clerk}, window {window}, station {station}',
        f'Site {house}, {city}',
        f'Date {date} {shift} shift',
        f'Memo {slip}',
        '',
        'This memo documents a patron visit so the cage can cash a check and process a credit card advance.',
        '',
        'Patron name',
        name,
        'Photo desk',
        id_cue,
        '',
        'The check section follows.',
        f'Drawee {bank}',
        f'Item {check_no}',
        f'Check face cited in the memo records {face_m}',
        'Bank desk',
        bank_cue,
        '',
        'The advance section follows.',
        f'Network {brand} ending {last4}',
        f'Requested amount cited in the memo records {req_m}',
        f'Remaining daily advance limit cited in the memo records {lim_m}',
        'Card terminal',
        card_cue,
        '',
        'Phone to the credit desk was busy, so this paper replaces the call.',
        f'Camera {camera}. Drawer {drawer}.',
    ])


def doc_jacket(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        'PLAYER WINDOW JACKET',
        f'{house} / {city}',
        f'Jacket {slip}',
        f'{date} / {shift} shift / window {window} / station {station}',
        f'Clerk {clerk}',
        '',
        'Open this jacket to process a credit card advance and cash a check for the patron.',
        '',
        'ADVANCE HALF',
        f'Network {brand} ending {last4}',
        f'Requested amount on the jacket carries {req_m}',
        f'Remaining daily advance limit on the jacket carries {lim_m}',
        'Card terminal stamp',
        card_cue,
        '',
        'CHECK HALF',
        f'Drawee {bank}',
        f'Item {check_no}',
        f'Check face on the jacket carries {face_m}',
        'Bank desk stamp',
        bank_cue,
        '',
        'IDENTITY HALF',
        'Printed name',
        name,
        'Photo desk stamp',
        id_cue,
        '',
        'The patron stepped away, then came back to the glass.',
        f'Camera {camera}. Drawer {drawer}.',
    ])


def doc_schedule(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        'CAGE SCHEDULE CELL',
        f'Property {house}',
        f'City {city}',
        f'Cell {slip}',
        f'{date} {shift} shift',
        f'Window {window} station {station}',
        f'Clerk {clerk}',
        '',
        'Cell booked to cash a check and process a credit card advance for one patron.',
        '',
        f'Name -- {name}',
        f'Photo desk -- {id_cue}',
        f'Drawee -- {bank}',
        f'Item -- {check_no}',
        f'Check face cell -- the courtesy ink marks {face_m}',
        f'Bank desk -- {bank_cue}',
        f'Network -- {brand}',
        f'Ending -- {last4}',
        f'Requested amount cell -- the slip ink marks {req_m}',
        f'Daily advance limit cell -- the screen ink marks {lim_m}',
        f'Card terminal -- {card_cue}',
        '',
        'Do not move this patron to another cell.',
        f'Camera {camera} drawer {drawer}',
    ])


def doc_pencil(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        'PENCIL SLIP TRANSCRIPTION',
        f'House {house} ({city})',
        f'Transcription {slip}',
        f'Cashier {clerk} on {date}, {shift} shift, window {window}, station {station}',
        '',
        'The original slip was pencil. This copy is what the cage uses to cash a check and process a credit card advance for the patron.',
        '',
        'I read the printed name as',
        name,
        'The photo desk stamp quotes',
        id_cue,
        '',
        f'Check item {check_no} on {bank}.',
        f'The check face in pencil states {face_m}',
        'The bank desk stamp quotes',
        bank_cue,
        '',
        f'Card {brand} ending {last4}.',
        f'The requested amount in pencil states {req_m}',
        f'The remaining daily advance limit in pencil states {lim_m}',
        'The card terminal stamp quotes',
        card_cue,
        '',
        'File this typed copy. The pencil original stays in the shift folder.',
        f'Camera {camera} drawer {drawer}',
    ])


def doc_drawer(c):
    house, city, slip, date, shift, window, station, clerk, name, id_cue, club, bank, check_no, face_m, bank_cue, brand, last4, req_m, lim_m, card_cue, camera, drawer, time = _bind(c)
    return NL.join([
        'DRAWER PAYOUT SHEET',
        house,
        city,
        f'Sheet {slip}',
        f'{date} {time} {shift} shift',
        f'Window {window} station {station} clerk {clerk}',
        '',
        'Payout sheet prepared so the cashier can cash a check and process a credit card advance for the patron.',
        '',
        'COUNT BLOCK',
        f'Check face to count from the courtesy box shows {face_m}',
        f'Requested amount to count from the card slip shows {req_m}',
        f'Remaining daily advance limit posted on the screen shows {lim_m}',
        '',
        'WHO AND STAMPS',
        'Printed name',
        name,
        'Photo desk stamp',
        id_cue,
        f'Drawee {bank}',
        f'Item {check_no}',
        'Bank desk stamp',
        bank_cue,
        f'Network {brand} ending {last4}',
        'Card terminal stamp',
        card_cue,
        '',
        'Bills move only after this sheet is signed.',
        f'Camera {camera} drawer {drawer}',
        'A recount matched the first count.',
    ])


RENDERS = [
    doc_packet, doc_register, doc_audit, doc_supervisor, doc_tape,
    doc_memo, doc_jacket, doc_schedule, doc_pencil, doc_drawer,
]


def build(seed, n):
    used = set()
    rows = []
    lay = nat(seed, 'lay', 10)
    for i in range(n):
        id_status, bank_status, card_status, kind = scenario(seed, i, n)
        face, req, limit = amounts(seed, i, kind)
        name = pick_name(seed, i, used)
        id_cue = ID_CUES[id_status][nat(seed, tag(i, 'idc'), len(ID_CUES[id_status]))]
        bank_cue = BANK_CUES[bank_status][nat(seed, tag(i, 'bkc'), len(BANK_CUES[bank_status]))]
        card_cue = CARD_CUES[card_status][nat(seed, tag(i, 'cdc'), len(CARD_CUES[card_status]))]
        clerk = CLERKS[nat(seed, tag(i, 'clerk'), len(CLERKS))]
        if clerk == name:
            clerk = CLERKS[(CLERKS.index(clerk) + 1) % len(CLERKS)]
        month = MONTHS[nat(seed, tag(i, 'mo'), 12)]
        day = 1 + nat(seed, tag(i, 'dy'), 28)
        hour = 8 + nat(seed, tag(i, 'hr'), 14)
        minute = nat(seed, tag(i, 'mn'), 60)
        club_n = 1000 + nat(seed, tag(i, 'club'), 9000)
        slip_n = nat(seed, tag(i, 'slip'), 1000)
        ctx = {
            'house': HOUSES[nat(seed, tag(i, 'house'), len(HOUSES))],
            'city': CITIES[nat(seed, tag(i, 'city'), len(CITIES))],
            'bank': BANKS[nat(seed, tag(i, 'bank'), len(BANKS))],
            'brand': BRANDS[nat(seed, tag(i, 'brand'), len(BRANDS))],
            'station': STATIONS[nat(seed, tag(i, 'sta'), len(STATIONS))],
            'shift': SHIFTS[nat(seed, tag(i, 'shift'), len(SHIFTS))],
            'clerk': clerk,
            'name': name,
            'id_cue': id_cue,
            'bank_cue': bank_cue,
            'card_cue': card_cue,
            'window': 1 + nat(seed, tag(i, 'win'), 18),
            'check_no': 100000 + nat(seed, tag(i, 'ck'), 900000),
            'last4': 1000 + nat(seed, tag(i, 'l4'), 9000),
            'camera': 1 + nat(seed, tag(i, 'cam'), 40),
            'drawer': 1 + nat(seed, tag(i, 'dr'), 30),
            'date': f'{month} {day}, 2026',
            'time': f'{hour}:{minute:02d}',
            'slip': f'PK{i + 1:02d}{slip_n:03d}',
            'club': f'PC{club_n}',
            'face_m': dollars(face),
            'req_m': dollars(req),
            'lim_m': dollars(limit),
        }
        text = RENDERS[(i + lay) % 10](ctx)
        facts = {
            'patron': {'name': name, 'id_status': id_status},
            'check': {'face_amount': face, 'bank_status': bank_status},
            'advance': {
                'requested_amount': req,
                'daily_limit': limit,
                'card_status': card_status,
            },
        }
        rows.append({
            'id': f'v-t1147-{i:02d}',
            'sample_no': SAMPLE,
            'input': text,
            'facts': facts,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
