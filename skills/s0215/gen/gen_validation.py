import argparse
import hashlib
import json

NL = chr(10)
SAMPLE_NO = 215

TYPES = [
    'business_permit',
    'professional_license',
    'trade_license',
    'alcohol_license',
]

CUES = {
    'business_permit': ['business permit', 'permit'],
    'professional_license': ['professional license', 'professional'],
    'trade_license': ['trade license', 'trade'],
    'alcohol_license': ['alcohol license', 'liquor', 'alcohol'],
}

WAIVERS = [0, 10, 25, 5, 50, 15, 100, 20, 8, 40]

FIRMS = [
    'Mesa Lantern Books',
    'Ivy Quill Studio',
    'Red Cinder Forge',
    'Northglass Surveying',
    'Pell and Bramble Catering',
    'Sable Current Outfitters',
    'Brightwick Apothecary',
    'Vesper Lane Bakery',
    'Harrow Field Electric',
    'Nimble Dock Marine',
    'Goldthread Tailoring',
    'Silver Finch Accounting',
    'Kite Harbor Fisheries',
    'Elm and Copper Builders',
    'Quill Street Gallery',
    'Bramble Provisions',
]

PEOPLE = [
    'Wren Calder',
    'Tomas Pell',
    'Aster Rowe',
    'Cade Morrell',
    'Juniper Holt',
    'Nia Pellam',
    'Hugo Brant',
    'Leona Voss',
    'Idris Quill',
    'Mara Fen',
    'Edith Garr',
    'Saul Pender',
    'Ruth Keene',
    'Owen Hask',
    'Lila Crowe',
    'Ned Arbuth',
]

CITIES = [
    'Cedar Hollow',
    'Millford',
    'Port Selwyn',
    'Gantry',
    'Hale Crossing',
    'Vesper Falls',
    'Cinder Reach',
    'Oakwharf',
    'Pellam',
    'Low Brant',
]

OFFICES = [
    'the west annex window',
    'the treasury cage',
    'the civic hall cashier',
    'the records counter',
    'the morning license desk',
    'the river ward cage',
    'the collection table',
    'the finance wicket',
    'the annex drawer',
    'the public works window',
]

KINDS = [
    'a first filing',
    'a renewal',
    'a reinstatement',
    'a duplicate card request',
    'an annual renewal',
    'a late renewal',
    'a transfer filing',
    'a seasonal filing',
    'an amended filing',
    'a replacement filing',
]

NOTES = [
    'Yellow copy goes to the treasury basket before noon.',
    'Stamp the file jacket after the money is in the drawer.',
    'The applicant waits on the bench while the cage counts the fee.',
    'A second clerk watches the count when the drawer is short.',
    'Send the pink slip upstairs with the daily deposit.',
    'Keep the application on the left and the schedule on the right.',
    'Do not release the stamped copy until the fee is in hand.',
    'The supervisor initials the corner after the collection.',
    'Batch this packet with the other window work from the same morning.',
    'Write the payer name on the band around the bills.',
]

RIDERS = [
    'File the pink copy after the drawer closes.',
    'Walk the packet to the vault with the deposit.',
    'Hold the stamped jacket for the afternoon courier.',
    'Note the window on the batch band.',
    'Leave both copies in the clerk sleeve.',
    'Ask the cage to count the bills twice.',
    'Set the jacket behind the schedule card.',
    'Call the next person only after the drawer shuts.',
    'Bundle this file with the morning slips.',
    'Initial the corner before the packet leaves the desk.',
]


class Seq:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], 'big')


def same(left, right):
    return abs(float(left) - float(right)) < 1e-9


def digits_of(number):
    negative = float(number) < 0
    value = -float(number) if negative else float(number)
    twice = int(round(value * 2))
    whole = twice // 2
    if twice % 2 == 0:
        body = str(whole)
    else:
        body = str(whole) + '.5'
    if negative:
        return '-' + body
    return body


def as_fact(number):
    body = digits_of(number)
    if '.' in body:
        return float(body)
    return int(body)


def show(number, style):
    body = digits_of(number)
    if style == 'cash':
        return '$' + body
    if style == 'usd':
        return 'USD ' + body
    return body


def waiver_text(percent, wordy):
    if wordy:
        return str(percent) + ' percent'
    return str(percent) + '%'


def pick_name(seq, index, used):
    pool = FIRMS if index % 2 == 0 else PEOPLE
    start = seq.take() % len(pool)
    for offset in range(len(pool)):
        name = pool[(start + offset) % len(pool)]
        if name not in used:
            used.add(name)
            return name
    name = pool[start] + ' Holdings'
    while name in used:
        name = name + ' Partners'
    used.add(name)
    return name


def fold(text):
    pieces = []
    in_digits = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                pieces.append('0')
                in_digits = True
        else:
            in_digits = False
            pieces.append(ch)
    return ' '.join(''.join(pieces).lower().split())


def has_words(text, phrase):
    cleaned = []
    for ch in text.lower():
        if ch.isalnum() or ch.isspace():
            cleaned.append(ch)
        else:
            cleaned.append(' ')
    blob = ' '.join(''.join(cleaned).split())
    return (' ' + phrase.lower() + ' ') in (' ' + blob + ' ')


def lay_packet(d):
    lines = [
        'City of ' + d['city'],
        'Office of the City Clerk',
        'Packet assembled for license fee collection',
        'Desk: ' + d['office'],
        'The packet covers ' + d['kind'] + '.',
        '',
        'Paper 1. Application clipped inside the folder',
        'Applicant name as typed on the name line:',
        d['applicant'],
        'Kind of filing checked on the form:',
        d['cue'],
        'Reduction written on the approval stamp:',
        d['waiver'],
        '',
        'Paper 2. Fee card for the current quarter',
        'Item | Amount',
        'Filing charge | ' + d['base'],
        'Added assessment | ' + d['surcharge'],
        '',
        'Paper 3. Receipt register page for this file',
        'Dollars already posted to this file:',
        d['paid'],
        '',
        'The window clerk collects the license fee from this packet.',
        d['note'],
    ]
    return NL.join(lines)


def lay_memo(d):
    lines = [
        'Memorandum, City of ' + d['city'],
        'From the cage at ' + d['office'],
        'To the license clerk on duty',
        'Subject is ' + d['kind'] + '.',
        '',
        'Receipts already in the register for this file:',
        d['paid'],
        '',
        'Posted fee card clipped behind the memo',
        'Schedule charge for the filing: ' + d['base'],
        'Late assessment on that card: ' + d['surcharge'],
        '',
        'Application cover sheet',
        'Filed by:',
        d['applicant'],
        'Box checked:',
        d['cue'],
        'Council reduction:',
        d['waiver'],
        '',
        'Please collect the outstanding license fee before the file leaves the cage.',
        d['note'],
    ]
    return NL.join(lines)


def lay_checklist(d):
    lines = [
        d['city'] + ' cashier checklist',
        'Collection of the license fee is the only action on this card.',
        'Station: ' + d['office'],
        'Work in front of the clerk is ' + d['kind'] + '.',
        '',
        'Read the application first.',
        'Payer named on the form:',
        d['applicant'],
        'Filing they asked for:',
        d['cue'],
        '',
        'Then read the register.',
        'Sums already received:',
        d['paid'],
        '',
        'Then read the fee card.',
        'Ordinance amount ' + d['base'],
        'Processing add-on ' + d['surcharge'],
        'Relief marked beside the signature ' + d['waiver'],
        '',
        d['note'],
    ]
    return NL.join(lines)


def lay_ordinance(d):
    lines = [
        'Excerpt from the ' + d['city'] + ' fee ordinance',
        'and the application it is collected against',
        'The filing in question is ' + d['kind'] + '.',
        'Collection desk: ' + d['office'],
        '',
        'Schedule section',
        'Charge set for this filing    ' + d['base'],
        'Extra assessment beside it    ' + d['surcharge'],
        '',
        'Application section',
        'Name printed:',
        d['applicant'],
        'Selection on the form:',
        d['cue'],
        'Stamp for the reduction:',
        d['waiver'],
        '',
        'Register section',
        'Prior takings on the account:',
        d['paid'],
        '',
        'The ordinance directs the clerk to collect the fee for the license.',
        d['note'],
    ]
    return NL.join(lines)


def lay_jacket(d):
    lines = [
        'License file jacket',
        'Held at ' + d['office'] + ' in ' + d['city'],
        'Jacket label: ' + d['kind'] + '.',
        '',
        'Tab A, who filed',
        d['applicant'],
        '',
        'Tab B, what was filed',
        d['cue'],
        '',
        'Tab C, money already taken',
        d['paid'],
        '',
        'Tab D, reduction on the stamp',
        d['waiver'],
        '',
        'Tab E, fee card photocopy',
        'Posted license charge ' + d['base'],
        'Penalty add-on ' + d['surcharge'],
        '',
        'This jacket is at the desk because the fee is being collected today.',
        d['note'],
    ]
    return NL.join(lines)


def lay_deposit(d):
    lines = [
        'Deposit preparation sheet, ' + d['city'],
        'Cage: ' + d['office'],
        'Sheet opened for ' + d['kind'] + '.',
        '',
        'The clerk is preparing to collect a license fee and needs the source lines below.',
        '',
        'From the receipt book',
        'Already entered ' + d['paid'],
        '',
        'From the fee card',
        'Card rate ' + d['base'],
        'Added assessment ' + d['surcharge'],
        '',
        'From the approval stamp',
        'Reduction ' + d['waiver'],
        '',
        'From the application signature block',
        'Applicant:',
        d['applicant'],
        'Filing:',
        d['cue'],
        '',
        'Take the license fee while the applicant is at the desk.',
        d['note'],
    ]
    return NL.join(lines)


def lay_appointment(d):
    lines = [
        'Window appointment card, ' + d['city'],
        'Purpose of the appointment: collect the license fee.',
        'Where: ' + d['office'],
        'Appointment is for ' + d['kind'] + '.',
        '',
        'Form selection',
        d['cue'],
        '',
        'Fee card brought to the window',
        'Filing charge ' + d['base'],
        'Surcharge line ' + d['surcharge'],
        '',
        'Who is at the window',
        d['applicant'],
        '',
        'Relief on the stamp',
        d['waiver'],
        '',
        'Register balance brought forward',
        d['paid'],
        '',
        d['note'],
    ]
    return NL.join(lines)


def lay_register(d):
    lines = [
        'Daily collection register, ' + d['city'],
        'Wicket: ' + d['office'],
        'Register instruction: collect the fee tied to the license filing.',
        'Row reason: ' + d['kind'] + '.',
        '',
        'The row was pulled from the morning book so the fee can be collected before the deposit leaves.',
        '',
        'Open row',
        'Prior receipts ' + d['paid'],
        'Extra assessment ' + d['surcharge'],
        'Name on the application',
        d['applicant'],
        'Stamp ' + d['waiver'],
        'Schedule price ' + d['base'],
        'Category on the filing',
        d['cue'],
        '',
        d['note'],
    ]
    return NL.join(lines)


def lay_routing(d):
    lines = [
        'Routing slip, ' + d['city'] + ' clerk',
        'Reason for the route: fee collection for the license.',
        'Send the packet to ' + d['office'] + '.',
        'The attached filing is ' + d['kind'] + '.',
        '',
        'Quoted from the fee card',
        'The filing charge reads ' + d['base'] + '.',
        'The processing add-on reads ' + d['surcharge'] + '.',
        '',
        'Handwritten by the cashier',
        'Already received ' + d['paid'] + '.',
        '',
        'Rubber stamp',
        'Reduction ' + d['waiver'] + '.',
        '',
        'Cover of the application',
        d['applicant'],
        d['cue'],
        '',
        d['note'],
    ]
    return NL.join(lines)


def lay_worksheet(d):
    lines = [
        'Counter worksheet, ' + d['city'],
        'Used at ' + d['office'] + ' while the fee is collected.',
        'Script for the counter: collect the fee, then date the license file.',
        'Worksheet is for ' + d['kind'] + '.',
        '',
        'Step, confirm the filing',
        d['cue'],
        'Step, confirm who signed',
        d['applicant'],
        'Step, read the card rate and the add-on',
        'Card rate ' + d['base'],
        'Add-on ' + d['surcharge'],
        'Step, read the stamp and the register',
        'Stamp ' + d['waiver'],
        'Register ' + d['paid'],
        '',
        d['note'],
    ]
    return NL.join(lines)


LAYOUTS = [
    lay_packet,
    lay_memo,
    lay_checklist,
    lay_ordinance,
    lay_jacket,
    lay_deposit,
    lay_appointment,
    lay_register,
    lay_routing,
    lay_worksheet,
]


def money_parts(seq, index):
    base = 40 + (seq.take() % 9000)
    if index % 3 == 0:
        base = base + 0.5
    if index % 5 == 0:
        surcharge = 0
    elif index % 5 == 2:
        surcharge = 10 + (seq.take() % 70) + 0.5
    else:
        surcharge = 15 + (seq.take() % 240)
    waiver = WAIVERS[index % len(WAIVERS)]
    if same(base, waiver):
        base = base + 3
    if surcharge != 0 and same(surcharge, base):
        surcharge = surcharge + 2
    if surcharge != 0 and same(surcharge, waiver):
        surcharge = surcharge + 2
    if surcharge != 0 and same(surcharge, base):
        surcharge = surcharge + 2
    mode = index % 4
    if mode == 0:
        paid = 0
    elif mode == 3:
        paid = int(float(base)) + int(float(surcharge)) + 50 + (seq.take() % 800)
        if index % 2 == 1:
            paid = paid + 0.5
    else:
        paid = 25 + (seq.take() % 1500)
        if index % 3 == 2:
            paid = paid + 0.5
    hops = 0
    while paid != 0 and hops < 15 and (same(paid, base) or same(paid, surcharge)):
        paid = paid + 2
        hops += 1
    return as_fact(base), as_fact(surcharge), waiver, as_fact(paid)


def build_row(seq, index, used):
    license_type = TYPES[index % len(TYPES)]
    cue = CUES[license_type][seq.take() % len(CUES[license_type])]
    base_fee, surcharge, waiver_percent, amount_paid = money_parts(seq, index)
    applicant = pick_name(seq, index, used)
    style = ('cash', 'usd', 'bare')[index % 3]
    display = {
        'applicant': applicant,
        'cue': cue,
        'base': show(base_fee, style),
        'surcharge': show(surcharge, style),
        'waiver': waiver_text(waiver_percent, index % 2 == 1),
        'paid': show(amount_paid, style),
        'city': CITIES[index % len(CITIES)],
        'office': OFFICES[index % len(OFFICES)],
        'kind': KINDS[index % len(KINDS)],
        'note': NOTES[index % len(NOTES)],
    }
    text = LAYOUTS[index % len(LAYOUTS)](display)
    if index >= len(LAYOUTS):
        text = text + NL + RIDERS[index % len(RIDERS)]
    facts = {
        'applicant': applicant,
        'license_type': license_type,
        'base_fee': base_fee,
        'surcharge': surcharge,
        'waiver_percent': waiver_percent,
        'amount_paid': amount_paid,
    }
    if not has_words(text, applicant):
        raise SystemExit(1)
    if not has_words(text, cue):
        raise SystemExit(1)
    if display['waiver'] not in text:
        raise SystemExit(1)
    if display['base'] not in text or display['surcharge'] not in text or display['paid'] not in text:
        raise SystemExit(1)
    ident = 'v-c215-' + str(index).zfill(2)
    return {
        'id': ident,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def generate(seed, count):
    seq = Seq(seed)
    used = set()
    rows = []
    seen_input = set()
    seen_fold = {}
    for index in range(count):
        row = build_row(seq, index, used)
        extra = 0
        while extra < len(RIDERS):
            key = ' '.join(row['input'].lower().split())
            folded = fold(row['input'])
            crowded = seen_fold.get(folded, 0) + 1 > max(count / 2, 1)
            if key not in seen_input and folded not in seen_fold and not crowded:
                break
            if key not in seen_input and seen_fold.get(folded, 0) + 1 <= count / 2:
                break
            row['input'] = row['input'] + NL + RIDERS[(index + extra) % len(RIDERS)]
            extra += 1
        seen_input.add(' '.join(row['input'].lower().split()))
        folded = fold(row['input'])
        seen_fold[folded] = seen_fold.get(folded, 0) + 1
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    count = args.per_task
    if count < 0:
        count = 0
    for row in generate(args.seed, count):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
