import argparse
import hashlib
import json

SAMPLE_NO = 1074

LOCS = [
    'Cage West', 'Cage East', 'Paint Cell', 'Bulk Corner', 'Kitting Bench',
    'North Mezzanine', 'South Mezzanine', 'Spool Loft', 'Vault Room', 'Line End',
    'Ramp West', 'Annex Hall', 'Mill Cage', 'Tool Wall', 'Yard South', 'Yard North',
]
ITEMS = [
    ('HN-2201', 'Copper gasket'), ('NR-4482', 'Nylon roller'), ('KM-1174', 'Kraft mailer'),
    ('BZ-9033', 'Brass nozzle'), ('OD-5520', 'Oak dowel'), ('VS-6618', 'Vinyl sleeve'),
    ('AC-2744', 'Alloy clamp'), ('PB-8801', 'Paper band'), ('FG-3356', 'Felt washer'),
    ('LC-7190', 'Linen cord'), ('TB-1288', 'Tin buckle'), ('MP-6402', 'Maple plug'),
    ('SG-4519', 'Steel grate'), ('RB-2964', 'Resin bead'), ('QP-1184', 'Quartz puck'),
    ('HD-7740', 'Hemp twine'), ('NK-3605', 'Nickel key'), ('GL-8814', 'Glass puck'),
]
THREE = [
    ('BL-5091', 'Black oak wedge'), ('SF-8422', 'Soft maple shim'), ('GL-2670', 'Glass lens blank'),
]
UNITS = [
    'carton', 'drum', 'crate', 'reel', 'keg', 'tray', 'sack', 'coil', 'bundle', 'case', 'pallet', 'each',
]
PREFIXES = ['TR', 'MV', 'IT', 'WH', 'RL', 'BK', 'LN', 'SK', 'IM', 'XF']
CLERKS = [
    'Helen Cho', 'Marcus Pell', 'Anita Shah', 'Owen Briggs', 'Ruth Keller',
    'Elena Voss', 'Carl Ito', 'Nora Blake',
]
LEADS = [
    'Samir Nunez', 'Ivy Dalton', 'Pete Okonkwo', 'Greta Holm', 'Luis Ferreira',
    'Noah Briggs', 'Ada Petrov', 'Maya Shah',
]
WHY = [
    'a second-shift line change', 'floor space cleared for the booth',
    'kitting for an internal work order', 'a count variance that was only a bin swap',
    'the platform load limit', 'seasonal put-away inside the plant',
    'a quality hold released beside another aisle', 'restocking the assembly bench',
    'separating damaged goods beside sound stock', 'a hand-truck path blocked by a stack',
]
TEMPLATES = [
    (
        'SHIFT MOVEMENT JOURNAL',
        'Recorder {clerk}. Supervisor {lead}.',
        'Reason: {why}.',
        'Stores monitored the in-house inventory movement and will not treat it as a receipt.',
        '',
        'Move date {date}.',
        'The monitored move runs from {src} to {dst}.',
        'Item {name}',
        'Code {code}',
        'Count moved {qty} {unit}.',
        'Book cost ${price} per {unit}.',
        'Bin balance on hand before the move: {bal}.',
        'Complete inventory transfer form {tno} for bookkeeping.',
        'No carrier was booked and no supplier invoice is attached.',
        'The goods stayed inside the building. {lead} initialed the journal.',
    ),
    (
        'INTEROFFICE NOTE',
        'Writer {clerk}. Supervisor {lead}.',
        'Purpose: {why}.',
        'The clerk monitored this in-house inventory movement in person.',
        '',
        'Destination location: {dst}',
        'Source location: {src}',
        'Entry date {date}.',
        'Code {code}',
        'Item {name}',
        'Pieces relocated {qty} {unit}.',
        'Master file lists ${price} per {unit}.',
        'On hand balance before relocation: {bal}.',
        'Bookkeeping must complete inventory transfer form {tno}.',
        'Both bins were checked after the relocation.',
        'No supplier bill belongs with this note.',
    ),
    (
        'BIN CARD CONTINUATION',
        'Holder {clerk}. Reviewer {lead}.',
        'Why the card changed: {why}.',
        'Night stores monitored the in-house inventory movement on the bin card.',
        '',
        'Brought-forward balance {bal}.',
        'Item name {name}.',
        'Item code {code}.',
        'Issued from origin {src}.',
        'Received at receiving location {dst}.',
        'Shifted {qty} {unit}.',
        'Ledger cost ${price} per {unit}.',
        'Card date {date}.',
        'Post the move by completing inventory transfer form {tno} in the stock books.',
        'This is a location change inside the plant, not a sale.',
        'The card covers only this internal relocation.',
    ),
    (
        'DISPATCH LOG',
        'Listener {clerk}. Caller {lead}.',
        'Topic: {why}.',
        'Dispatch monitored the in-house inventory movement by radio.',
        '',
        'Ledger day {date}.',
        'Inventory transfer form {tno} is the voucher queued for completion.',
        'Item cost ${price} per {unit}.',
        'Receiving location {dst}.',
        'Issuing location {src}.',
        'Relocated {qty} {unit}.',
        'Description {name}.',
        'Label {code}.',
        'Balance sitting before the call: {bal}.',
        'Finish inventory transfer form {tno} for the stock ledger.',
        'No carrier was called for this load.',
        'The load never left the building.',
    ),
    (
        'STOCK LEDGER PACKET',
        'Preparer {clerk}. Approver {lead}.',
        'Support note: {why}.',
        'The ledger clerk monitored the in-house inventory movement before posting.',
        '',
        'Description {name}',
        'Label {code}',
        'Count moved {qty} {unit}',
        'Stores cost ${price} per {unit}',
        'Origin {src}',
        'Receiving location {dst}',
        'Move date {date}',
        'Unchanged balance {bal}',
        'The stock ledger needs inventory transfer form {tno} completed.',
        'Goods moved only inside the plant.',
        'Posting waits on the completed form.',
    ),
    (
        'FLOOR MESSAGE',
        'Sender {clerk}',
        'Supervisor {lead}',
        'About: {why}',
        'Floor lead monitored the in-house inventory movement this morning.',
        '',
        'Issuing location {src}',
        'Destination location {dst}',
        'Counted on {date}',
        'Item {name}',
        'Code {code}',
        'Count moved {qty} {unit}',
        'File cost ${price} per {unit}',
        'Balance before the shift {bal}',
        'Please complete inventory transfer form {tno} so the books match the floor.',
        'Both bins were walked after the message.',
        'Nothing was purchased on this message.',
    ),
    (
        'PUT-AWAY WORKSHEET',
        'Writer {clerk}. Checker {lead}.',
        'Work story: {why}.',
        'Put-away monitored the in-house inventory movement during the shift.',
        '',
        'The monitored move runs from {src} to {dst}.',
        'Code {code} / item {name}',
        'Counted on {date}.',
        'Shifted {qty} {unit}.',
        'Cost sheet lists ${price} per {unit}.',
        'Balance before put-away {bal}.',
        'Bookkeeping must complete inventory transfer form {tno}.',
        'Both ends of the move are inside the building.',
        'No supplier invoice is attached.',
    ),
    (
        'RELOCATION REGISTER',
        'Entered by {clerk}. Checked by {lead}.',
        'Cause: {why}.',
        'The register was filled while the clerk monitored the in-house inventory movement.',
        '',
        'Header order: day, label, description, origin, receiving, count, measure, book cost, balance, voucher.',
        '{date} | {code} | {name} | {src} | {dst} | {qty} | {unit} | ${price} | {bal} | {tno}',
        'Day {date}. Label {code}. Description {name}.',
        'Origin {src}. Receiving location {dst}.',
        'Count moved {qty} {unit}.',
        'Register cost ${price} per {unit}.',
        'Balance {bal}.',
        'Copy that row onto inventory transfer form {tno} for bookkeeping.',
        'The row is an in-house move, not a customer shipment.',
        'Shade no other row onto the form.',
    ),
    (
        'WORK ORDER CLOSEOUT',
        'Clerk {clerk}. Lead {lead}.',
        'Narrative: {why}.',
        'Stores monitored the in-house inventory movement before the order closed.',
        '',
        'Closeout day {date}.',
        'Item {name}, code {code}.',
        'The monitored move runs from {src} to {dst}.',
        'Relocated {qty} {unit}.',
        'Order cost ${price} per {unit}.',
        'Starting balance {bal}.',
        'Close the paperwork by completing inventory transfer form {tno}.',
        'The order never shipped off the site.',
        'The site gate was not involved.',
    ),
    (
        'COUNT CREW SHEET',
        'Crew lead {lead}. Recorder {clerk}.',
        'Why we opened the aisle: {why}.',
        'The count crew monitored the in-house inventory movement and found a location change, not a loss.',
        '',
        'Seen now at destination location {dst}.',
        'It had been at source location {src}.',
        'Tag {name}. Tag code {code}.',
        'We counted {qty} {unit}.',
        'Cost file shows ${price} per {unit}.',
        'Count date {date}.',
        'Starting balance on the card {bal}.',
        'The count crew asks bookkeeping for completion of inventory transfer form {tno}.',
        'Do not book a loss. Stock on hand did not change, only the bin.',
        'The crew left both bins labeled.',
    ),
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def render(slot, fields):
    return '\n'.join(TEMPLATES[slot]).format(**fields)


def build(seed, i):
    d = digest(seed, i)
    slot = i % 10
    nloc = len(LOCS)
    si = (d[0] + i * 3) % nloc
    di = (d[1] + i * 5) % (nloc - 1)
    if di >= si:
        di += 1
    src = LOCS[si]
    dst = LOCS[di]
    if slot == 4:
        code, name = THREE[(d[2] + i) % len(THREE)]
    else:
        code, name = ITEMS[(d[2] + i * 3) % len(ITEMS)]
    if slot == 5:
        unit = 'each'
    elif slot == 8:
        unit = 'case'
    elif slot == 9:
        unit = 'pallet'
    else:
        unit = UNITS[(d[3] + i) % len(UNITS)]
    year = 2024 + (d[15] % 4)
    month = 1 + (d[8] % 12)
    day = 1 + (d[9] % 28)
    if slot == 0:
        year, month, day = 2026, 11, 27
    date = f'{year:04d}-{month:02d}-{day:02d}'
    num = 1000 + ((i * 100 + d[10]) % 9000)
    tno = PREFIXES[slot] + '-' + str(num)
    if slot == 0:
        qty = 1
    elif slot == 1:
        qty = 1200 + (d[4] % 8) * 80 + (d[5] % 40)
    else:
        qty = 12 + ((d[4] * 3 + d[5]) % 380)
    code_n = int(code.split('-')[1])
    forbid = {month, day, year, code_n, num}
    if slot != 0:
        guard = 0
        while qty in forbid and guard < 80:
            qty += 1
            guard += 1
    if slot == 2:
        dollars, rem = 0, 25
    elif slot == 3:
        dollars, rem = 1100 + (d[6] % 15) * 10, 75
    elif slot == 6:
        dollars, rem = 0, 50
    elif slot == 7:
        dollars, rem = 8 + (d[6] % 24), 0
    else:
        dollars, rem = 2 + (d[6] % 60), (25, 75)[d[7] % 2]
    if slot not in (2, 6):
        guard = 0
        while dollars in {month, day, year, qty} and guard < 40:
            dollars += 1
            guard += 1
    frac = {0: 0.0, 25: 0.25, 50: 0.5, 75: 0.75}[rem]
    value = dollars + frac
    bal = qty + 500 + (d[17] % 70)
    forbid_b = {qty, month, day, year, code_n, num}
    if rem == 0:
        forbid_b.add(dollars)
    guard = 0
    while bal in forbid_b and guard < 40:
        bal += 3
        guard += 1
    price = f'{dollars:,}.{rem:02d}' if dollars >= 1000 else f'{dollars}.{rem:02d}'
    qty_s = f'{qty:,}' if qty >= 1000 else str(qty)
    text = render(slot, {
        'clerk': CLERKS[(d[12] + i) % len(CLERKS)],
        'lead': LEADS[(d[13] + i) % len(LEADS)],
        'why': WHY[(d[14] + i) % len(WHY)],
        'date': date,
        'src': src,
        'dst': dst,
        'name': name,
        'code': code,
        'qty': qty_s,
        'unit': unit,
        'price': price,
        'bal': str(bal),
        'tno': tno,
    })
    facts = {
        'transfer': {
            'transfer_no': tno,
            'date': date,
            'from_location': src,
            'to_location': dst,
            'item_code': code,
            'item_name': name,
            'quantity': qty,
            'unit_value': value,
            'unit': unit,
        }
    }
    return {
        'id': f'v-t1074-{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build(args.seed, i), ensure_ascii=True))


if __name__ == '__main__':
    main()
