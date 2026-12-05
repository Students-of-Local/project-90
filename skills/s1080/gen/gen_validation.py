'''Blind validation rows for teller loan-record work.'''

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1080

NAMES = [
    'Harbor Supply Co',
    'Maple Street Bakery',
    'Northline Freight',
    'Brightwater Clinic',
    'Oak Bend Hardware',
    'Lantern Bookshop',
    'Fieldstone Dairy',
    'Westmill Printers',
    'Copper Kettle Diner',
    'Cedar Ridge Market',
    'Elena Ward',
    'Marcus Hale',
    'Priya Nandakumar',
    'Jonah Ellis',
    'Ruth Calder',
    'Samuel Ortega',
    'Helen Cho',
    'Andre Wallace',
    'Claire Benton',
    'Owen Briggs',
    'Nadine Brooks',
    'Victor Lang',
    'Isaac Fenn',
    'Rosa Pell',
]

RATES = [
    3, 3.5, 4, 4.25, 4.5, 5, 5.25, 5.5, 5.75, 6,
    6.25, 6.5, 6.75, 7, 7.5, 8, 8.25, 9, 9.5, 10,
    10.5, 12, 13.5,
]

TERMS = [12, 24, 36, 48, 60, 72, 84, 120, 180, 240, 360]

FRACTIONS = [4.25, 5.75, 6.75, 8.25, 9.5, 13.5]


def num_text(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def rate_phrase(rate, use_word):
    text = num_text(rate)
    if use_word:
        return text + ' percent'
    return text + '%'


def choose(seed, index):
    n = str(SAMPLE_NO) + '-' + str(index)
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    name = NAMES[digest[0] % len(NAMES)]
    rate = RATES[digest[1] % len(RATES)]
    term = TERMS[digest[2] % len(TERMS)]
    principal = 1500 + (int.from_bytes(digest[3:5], 'big') % 1000) * 25
    slot = index % 10
    if slot == 0:
        paid = 0
        status = 'current'
    elif slot == 1:
        paid = term
        status = 'paid off'
    elif slot == 2:
        rate = 0
        paid = 1 if term > 1 else 0
        status = 'current'
    elif slot == 3:
        paid = min(term, digest[6] % 3)
        status = 'late'
    elif slot == 4:
        principal = 250 + (digest[7] % 15) * 50
        paid = min(2, term)
        status = 'current'
    elif slot == 5:
        principal = 60000 + (digest[8] % 30) * 1000
        paid = min(term - 1, 8 + (digest[9] % 10))
        status = 'current'
    elif slot == 6:
        rate = FRACTIONS[digest[10] % len(FRACTIONS)]
        paid = 1 + (digest[11] % (term - 1))
        status = 'in grace'
    elif slot == 7:
        term = 6
        paid = digest[12] % 6
        status = 'past due'
    elif slot == 8:
        term = 360
        paid = digest[13] % 360
        status = 'late' if paid < 12 else 'current'
    else:
        paid = max(1, min(term - 1, term // 3))
        status = 'past due'
    return {
        'customer': {'name': name},
        'loan': {
            'principal': principal,
            'annual_rate_percent': rate,
            'term_months': term,
            'payments_made': paid,
            'status_text': status,
        },
    }


TEMPLATES = [
'''Plover Branch teller blotter

The window uses this blotter to process records of customer loans. A borrower is waiting at the second window with a coupon book. Pull the jacket, post the visit, and leave a teller initial on the blotter.

Loan card transcribed for the visit
Borrower name on the jacket
{name}
Interest each year
{rate}
Amount financed
{principal}
Months on the schedule
{term}
Installments already entered
{paid}
Mark written on the card
{status}

After you process the customer loan record, refile the jacket in the open drawer. Leave the vault copy where it is.''',
'''Redbrook Branch daily loan register

Use this page to maintain the customer loan record. It is the book copy for notes serviced on the teller line. Match the tub card to the register row, then correct the book if the two differ.

Customer | Face amount | Yearly rate | Month count | Installments in | Card mark
{name} | {principal} | {rate} | {term} | {paid} | {status}

Maintain the customer loan record before you tick the row. Put the jacket back in the same tray when the row and the card agree.''',
'''Memorandum
From the note desk to the evening clerk

Subject line: maintain records of customer loans

Please maintain the customer loan record named on this memo. The folder was flagged on the window shift and has to be brought up to date before the night drop. The figures below were copied from the loan card.

Borrower
{name}
Card mark
{status}
Installments entered
{paid}
Monthly installments called for
{term}
Interest a year
{rate}
Sum advanced at the start
{principal}

When the record has been maintained, return the folder to the open shelf. Do not send the folder to imaging on this pass.''',
'''CUSTOMER LOAN JACKET
Kiln Avenue Branch

Name on the tab
{name}

This cover is handled in two steps. First the teller will process the customer loan record when a payment or a question comes to the window. Second the teller will maintain the customer loan record when a field on the card is stale.

Repayment months
{term}
Installments credited
{paid}
Ledger mark
{status}
Coupon each year
{rate}
Principal sum
{principal}

Only one customer loan belongs in this cover. The teller stamp goes on the face of the jacket and nowhere in the margin.''',
'''New loan boarding packet
Sable office

Board this note today. The teller who opens the file will process records of customer loans into the branch cabinet and build a jacket for the tub.

Dollars advanced
{principal}
Borrower
{name}
Length in months
{term}
Contract rate
{rate}
Position of the loan
{status}
Installments on the books at boarding
{paid}

Process the customer loan record, set the jacket in the active tub, and give the coupon book to the borrower before the packet leaves the window.''',
'''Nightly loan record log
Hearthside office

The day window already took the installment. This log is how the night clerk will maintain the customer loan record so the book matches the day card.

Installments posted
{paid}
Stamp on the day card
{status}
Customer
{name}
Opening principal
{principal}
Payments contracted
{term}
Rate per year
{rate}

Sign the log when the customer loan record has been maintained. Clip the jacket if the stamp line changed, then leave it for the morning tub count.''',
'''Window inquiry slip
Ives Square

The borrower asked for the loan card to be read aloud. No cash moved at the window. Process the customer loan record from the lines below and read those lines back.

Rate on the note
{rate}
Customer
{name}
Loan record mark
{status}
Dollars borrowed
{principal}
Installments credited so far
{paid}
Months in the term
{term}

Hand the borrower a printed snapshot, then process the customer loan record back into the file. This visit does not change the card.''',
'''Correction slip
Quarry Road teller line

A field was mistyped on the prior card. Use this slip to maintain the customer loan record, then rule a line through the old card and keep it behind the new one.

Scheduled monthly payments
{term}
Credited payment count
{paid}
Customer on the loan
{name}
Record mark to keep
{status}
Principal of the obligation
{principal}
Yearly interest
{rate}

File the maintained customer loan record in front of the old card. The jacket stays in the active cabinet.''',
'''Payoff desk packet
Linden office

The borrower called to ask where the note stands. Process the customer loan record while the borrower waits, then maintain the customer loan record with the desk stamp before the next ticket.

Record mark
{status}
Installments entered
{paid}
Installments in the contract
{term}
Customer
{name}
Interest per year
{rate}
Original loan amount
{principal}

Read the record mark aloud on the visit. Return the jacket to the active tub unless it belongs in the closed box.''',
'''Payment coupon and ledger stub
Marrow drive-up

A coupon came through the slot for this note. Process the customer loan record from the stub and send the yellow copy to the note file with the coupon.

Customer
{name}
Installments already credited
{paid}
Face amount of the note
{principal}
Stub mark
{status}
Contract length in months
{term}
Annual interest
{rate}

The drive-up clerk will process the customer loan record and stamp the coupon. The night clerk posts the book from this stub on the following shift.''',
]


def render(slot, facts):
    loan = facts['loan']
    use_word = slot % 2 == 1
    amount = loan['principal']
    if slot in (6, 7):
        shown = str(amount)
    else:
        shown = '$' + str(amount)
    return TEMPLATES[slot].format(
        name=facts['customer']['name'],
        rate=rate_phrase(loan['annual_rate_percent'], use_word),
        principal=shown,
        term=loan['term_months'],
        paid=loan['payments_made'],
        status=loan['status_text'],
    ).strip()


def tokens(text):
    return text.split()


def has_phrase(text, phrase):
    hay = tokens(text)
    needle = tokens(phrase)
    width = len(needle)
    if width == 0 or width > len(hay):
        return False
    for start in range(len(hay) - width + 1):
        if hay[start:start + width] == needle:
            return True
    return False


def has_number(text, number):
    raw = num_text(number)
    for token in tokens(text):
        cleaned = token.replace('$', '').replace(',', '').replace('%', '')
        if cleaned == raw:
            return True
    return False


def wording_key(text):
    chars = []
    in_digits = False
    for ch in text:
        if '0' <= ch <= '9':
            if not in_digits:
                chars.append('0')
                in_digits = True
        else:
            chars.append(ch)
            in_digits = False
    return ' '.join(''.join(chars).split())


def fold_input(text):
    return ' '.join(text.lower().split())


def facts_stated(text, facts, slot):
    loan = facts['loan']
    if not has_phrase(text, facts['customer']['name']):
        return False
    if not has_phrase(text, loan['status_text']):
        return False
    if not has_number(text, loan['principal']):
        return False
    if not has_number(text, loan['annual_rate_percent']):
        return False
    if not has_number(text, loan['term_months']):
        return False
    if not has_number(text, loan['payments_made']):
        return False
    phrase = rate_phrase(loan['annual_rate_percent'], slot % 2 == 1)
    return phrase in text


def build_rows(seed, per_task):
    rows = []
    seen = set()
    word_counts = {}
    for index in range(per_task):
        facts = choose(seed, index)
        slot = index % 10
        text = render(slot, facts)
        bump = 0
        folded = fold_input(text)
        while folded in seen:
            bump += 1
            if bump > 20:
                sys.exit(1)
            text = render(slot, facts) + '\n\nCabinet copy ' + chr(64 + bump) + '.'
            folded = fold_input(text)
        if not facts_stated(text, facts, slot):
            sys.exit(1)
        seen.add(folded)
        key = wording_key(text)
        word_counts[key] = word_counts.get(key, 0) + 1
        rows.append({
            'id': 'v-%d-%02d' % (SAMPLE_NO, index),
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    for count in word_counts.values():
        if per_task and count * 2 > per_task:
            sys.exit(1)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
