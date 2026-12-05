import argparse
import hashlib
import json

FIRST = [
    'Helen', 'Jonas', 'Caleb', 'Naomi', 'Elliot', 'Hugo', 'Ruth', 'Owen',
    'Lila', 'Marco', 'Edith', 'Felix', 'Nora', 'Abel', 'Willa', 'Seth',
    'Clara', 'Ivan', 'Pearl', 'Anton',
]
LAST = [
    'Crowe', 'Pettigrew', 'Lang', 'Hart', 'Voss', 'Adler', 'Quinn', 'Keller',
    'Abebe', 'Frost', 'Cho', 'Berg', 'Ibarra', 'Sato', 'Dunn', 'Ellison',
    'Pryor', 'Nash', 'Bloom', 'Keene',
]
INITIALS = 'ABCDEFGHJKLMNPQRSTVW'
ALPHA = 'ABCDEFGHJKLMNPQRSTVWXYZ'
RATE_H = [450, 500, 525, 575, 625, 675, 725, 750, 825, 875, 950, 1050, 1125, 1200, 1275, 1500]
DATES = [
    '2024-02-29', '2025-12-31', '2026-01-01', '2024-11-30', '2023-02-28',
    '2025-01-05', '2026-04-30', '2022-07-01', '2024-08-31', '2026-09-15',
]
STATES = [
    'current', 'delinquent', 'current', 'delinquent', 'paid_off',
    'current', 'current', 'delinquent', 'paid_off', 'paid_off',
]
CUE_AT = [0, 0, 1, 1, 0, 0, 1, 0, 1, 0]
CUES = {
    'current': ['current', 'in good standing'],
    'delinquent': ['delinquent', 'past due'],
    'paid_off': ['paid off', 'closed'],
}
TEMPLATES = [
'''Night-drop bag, Cedar Street window, teller {mark}. Post this coupon onto the customer loan record before the vault count.

File tab {loan_id}. Schedule opens {date}. The coupon names {name} and prints {rate} yearly interest. The window booked {orig} as the sum originally lent, and the ledger counts {pm} scheduled installments already accepted. Each cycle the coupon shows {pay} as the fixed installment. Credits on the face total {pp} of principal already repaid. After posting, the card reads {cue}.

A voided slip from the next bag, {decoy_id}, carried {decoy} and does not belong on this record.''',
'''Afternoon blotter, Milltown office, teller {mark}. Process the late counter payment and update this customer loan record while the person waits.

Borrower at the glass is {name}, who handed over {pay} as the fixed installment. Folder tab {loan_id}. Running credits reach {pp} of principal already repaid. The note quotes {rate} yearly interest. The schedule starts {date}. The card already accepted {pm} scheduled installments before this visit. The bank advanced {orig} as the sum originally lent. Pull-list mark: {cue}.

Someone else bought a money order for {decoy}; leave that cash off this loan. Voided ticket {decoy_id} sits under the blotter.''',
'''Records room correction, teller {mark}. Maintain the loan record so the card matches the tapes. This is not a new booking.

First scheduled day {date}. Credited on the tape reaches {pp} of principal already repaid. Keeper of the file is {name}. The book expects {pay} as the fixed installment. Jacket {loan_id}. Clerk leaves the file {cue} once the correction is written. The origination tape supports {orig} as the sum originally lent. Installments the book holds: {pm}. Yearly charge on the note lists {rate} yearly interest.

Old margin ink showed {decoy} and was crossed out. Ignore that ink. The next folder is {decoy_id}.''',
'''Collection drawer, Harbor desk, teller {mark}. Maintain the collection card for this customer loan and keep the record with the pull list.

The drawer tag says {cue}. Jacket {loan_id}. Installments already on the card: {pm}. Spoke with {name}. The bank advanced {orig} as the sum originally lent. Calendar start {date}. Face credits equal {pp} of principal already repaid. Yearly print carries {rate} yearly interest. Regular remittance shows {pay} as the fixed installment.

A phone-charge slip for {decoy} was pinned to a different jacket, {decoy_id}. Do not post it here.''',
'''Payoff desk, letter kept in the loan folder, teller {mark}. Process the payoff at the window and bring the customer loan record up to date.

{name} brought the coupon book for {loan_id}. Face credits now equal {pp} of principal already repaid. The first coupon day is {date}. The coupon line shows {pay} as the fixed installment. Signing advance booked {orig} as the sum originally lent. The folder stamp reads {cue}. The note bears {rate} yearly interest. The book shows {pm} coupons already punched.

An old calculator tape clipped behind the letter still shows {decoy} from a car quote. That tape is not this note. Stray item {decoy_id}.''',
'''East cage, coupon-book maintenance, teller {mark}. Maintain the coupon book and the loan card so the two records agree.

Coupon face shows {pay} as the fixed installment. Name on the book is {name}. Opening coupon day {date}. Total punched against the face reaches {pp} of principal already repaid. Yearly line quotes {rate} yearly interest. Number on the book is {loan_id}. Book notation: {cue}. Signing figure records {orig} as the sum originally lent. Punches already on the book: {pm}.

The neighboring book {decoy_id} had a loose coupon {decoy} and was rubber-banded aside.''',
'''Opening blotter, north window, teller {mark}. Process this new customer loan onto the books and open the record. No coupons have been taken yet.

Cash advanced at the window booked {orig} as the sum originally lent. Person at the desk is {name}. New tab {loan_id}. Agreed installment sets {pay} as the fixed installment. First coupon day written {date}. Yearly print on the papers states {rate} yearly interest. Credits posted against the face: {pp}. Installments accepted so far: {pm}. Opening mark: {cue}.

The papers also list a filing charge {decoy}, which stays off the principal. Training sample {decoy_id} stays in the drawer.''',
'''Saturday cage, tickler pad, teller {mark}. Maintain the tickler and the loan record together.

Count of remittances posted: {pm}. Calendar start {date}. Sum posted to the face reaches {pp} of principal already repaid. Folder {loan_id}. Yearly charge beside that figure cites {rate} yearly interest. Pad flag: {cue}. {name} is the borrower on the pad. Expected remittance shows {pay} as the fixed installment. The pad notes {orig} as the sum originally lent.

A utility clip on the pad shows {decoy} and is not a loan figure. Extra folder {decoy_id}.''',
'''Inactive cabinet, storage transfer, teller {mark}. Maintain the stored customer loan record before the jacket leaves the active drawers.

Transfer stamp: {cue}. The jacket shows {pp} absorbed, which is principal already repaid. First coupon printed {date}. Installment line shows {pay} as the fixed installment. Jacket name {name}. Yearly line gives {rate} yearly interest. Coupons the jacket records: {pm}. Jacket tab {loan_id}. Booking advance records {orig} as the sum originally lent.

A sticky note shows {decoy} as a copy fee on a different jacket. Orphan tab {decoy_id}.''',
'''Night audit, exception pile, teller {mark}. Process the final window posting and maintain the customer loan record now that the note is retired.

Yearly figure marks {rate} yearly interest. Installments the audit counted: {pm}. Customer who waited is {name}. Funds issued at booking set {orig} as the sum originally lent. Audit slip says {cue}. Note handled {loan_id}. The audit agrees the face has taken {pp} of principal already repaid. Schedule began {date}. Last regular installment shows {pay} as the fixed installment.

The same pile holds a coin-vault difference {decoy}, unrelated to this note. Stray item {decoy_id}.''',
]


def money(cents, commas):
    dollars, rem = divmod(cents, 100)
    if commas:
        body = '{:,}'.format(dollars)
    else:
        body = str(dollars)
    if rem:
        body = '{}.{:02d}'.format(body, rem)
    return '$' + body


def fact_num(cents):
    if cents % 100 == 0:
        return cents // 100
    return cents / 100


def rate_value(h):
    if h % 100 == 0:
        return h // 100
    return h / 100


def rate_text(h, word):
    if h % 100 == 0:
        s = str(h // 100)
    elif h % 10 == 0:
        s = '{}.{}'.format(h // 100, (h % 100) // 10)
    else:
        s = '{}.{:02d}'.format(h // 100, h % 100)
    return s + (' percent' if word else '%')


def build(seed, row):
    k = 0

    def take(mod):
        nonlocal k
        n = row * 1000 + k
        k += 1
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        return int.from_bytes(digest[:8], 'big') % mod

    layout = row % 10
    state = STATES[layout]
    cue = CUES[state][CUE_AT[layout]]
    if layout == 6:
        pm = 0
    elif layout == 5:
        pm = 1
    elif layout in (4, 8, 9):
        pm = 8 + take(28)
    else:
        pm = 2 + take(20)
    dollars = 4000 + take(160) * 100
    orig_c = dollars * 100 + (50 if layout == 2 else 0)
    if layout in (4, 8, 9):
        pp_c = orig_c
    elif layout == 6:
        pp_c = 0
    else:
        pp_c = take(orig_c // 25) * 25
        if pp_c >= orig_c:
            pp_c = orig_c - 25
    pay_c = (45 + take(500)) * 100 + (25, 50, 75)[take(3)]
    guard = 0
    while (pay_c == orig_c or pay_c == pp_c) and guard < 8:
        pay_c += 25
        guard += 1
    h = RATE_H[take(len(RATE_H))]
    guard = 0
    while rate_value(h) == pm and guard < len(RATE_H):
        h = RATE_H[(RATE_H.index(h) + 1) % len(RATE_H)]
        guard += 1
    first = FIRST[take(len(FIRST))]
    last = LAST[take(len(LAST))]
    mid = INITIALS[take(len(INITIALS))]
    if row % 2 == 0:
        name = '{} {}. {}'.format(first, mid, last)
    else:
        name = '{} {}'.format(first, last)
    loan_id = 'LN-{}'.format(64000 + row * 97 + take(50))
    mark = ALPHA[take(len(ALPHA))] + ALPHA[take(len(ALPHA))]
    banned = {pm}
    rv = rate_value(h)
    if rv == int(rv):
        banned.add(int(rv))
    decoy_d = 21 + take(50)
    guard = 0
    while decoy_d in banned and guard < 40:
        decoy_d += 1
        guard += 1
    commas = row % 3 != 1
    text = TEMPLATES[layout].format(
        mark=mark,
        loan_id=loan_id,
        date=DATES[layout],
        name=name,
        rate=rate_text(h, row % 2 == 1),
        orig=money(orig_c, commas),
        pm=str(pm),
        pay=money(pay_c, commas),
        pp=money(pp_c, commas),
        cue=cue,
        decoy=money(decoy_d * 100, commas),
        decoy_id='VX-{}'.format(88000 + row),
    )
    facts = {
        'loan_id': loan_id,
        'customer_name': name,
        'original_principal': fact_num(orig_c),
        'payments_made': pm,
        'payment_amount': fact_num(pay_c),
        'interest_rate': rate_value(h),
        'principal_paid': fact_num(pp_c),
        'first_due_date': DATES[layout],
        'loan_state': state,
    }
    return {
        'id': 'v-t1080-{:02d}'.format(row),
        'sample_no': 1080,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in range(args.per_task):
        print(json.dumps(build(args.seed, row)))


if __name__ == '__main__':
    main()
