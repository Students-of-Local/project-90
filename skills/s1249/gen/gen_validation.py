'''Validation cases for municipal license-application review.'''

import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE = 1249

CUES = {
    'identity_proof': {
        'received': (
            'identity proof received',
            'ID on file',
            'identity verified',
        ),
        'missing': (
            'identity proof missing',
            'no ID',
            'identity not provided',
        ),
    },
    'residence_proof': {
        'received': (
            'residence proof received',
            'address document on file',
        ),
        'missing': (
            'residence proof missing',
            'no address document',
        ),
    },
    'training_certificate': {
        'received': (
            'training certificate received',
            'certificate on file',
        ),
        'missing': (
            'training certificate missing',
            'no certificate',
        ),
    },
    'has_prior_revocation': {
        'yes': (
            'prior revocation: yes',
            'previously revoked',
        ),
        'no': (
            'prior revocation: no',
            'never revoked',
        ),
    },
    'qualification_status': {
        'qualified': (
            'status: qualified',
            'meets requirements',
        ),
        'not_qualified': (
            'status: not qualified',
            'does not meet requirements',
        ),
    },
}

SCENARIOS = (
    ('received', 'received', 'received', 'above', 'exact', 'no'),
    ('missing', 'received', 'received', 'above', 'exact', 'no'),
    ('received', 'missing', 'received', 'above', 'cents_short', 'no'),
    ('received', 'received', 'missing', 'under', 'exact', 'no'),
    ('received', 'received', 'received', 'equal', 'cents_over', 'no'),
    ('received', 'received', 'received', 'above', 'exact', 'yes'),
    ('missing', 'missing', 'received', 'above', 'zero', 'no'),
    ('received', 'received', 'received', 'above', 'over', 'no'),
    ('received', 'missing', 'missing', 'under', 'short', 'yes'),
    ('missing', 'received', 'missing', 'equal', 'neg', 'yes'),
)

MIN_AGES = (16, 18, 21, 25)
DUES = (35, 48, 64, 75, 96, 120, 150, 185, 240, 275, 360, 540)

FIRST = (
    'Marcus', 'Elena', 'Owen', 'Celia', 'Noah', 'Ruth',
    'Simon', 'Grace', 'Felix', 'Hannah', 'Isaac', 'Lila',
    'Hugo', 'Nina', 'Thea', 'Wendell', 'Marisol', 'Gideon',
    'Petra', 'Calvin', 'Silas', 'Mara', 'Dean', 'Olive',
)
LAST = (
    'Hale', 'Voss', 'Briggs', 'Hart', 'Pell', 'Adler',
    'Molina', 'Drummond', 'Berger', 'Petrov', 'Sallow', 'Marchetti',
    'Calder', 'Okada', 'Brant', 'Keene', 'Yarrow', 'Holt',
    'Pacheco', 'Ibarra', 'Quill', 'Sorensen', 'Dalton', 'Fenwick',
)
LICENSES = (
    'Notary Commission',
    'General Contractor',
    'Food Handler',
    'Taxi Operator',
    'Peddler Permit',
    'Alarm Installer',
    'Liquor Server',
    'Cosmetology Operator',
    'Tow Operator',
    'Solicitor Permit',
    'Mobile Food Vendor',
    'Secondhand Dealer',
    'Tree Service',
    'Sign Hanger',
    'Locksmith Permit',
    'Auctioneer License',
    'Massage Therapist',
    'Pawnbroker License',
    'Special Event Vendor',
    'Going-Out-of-Business Sale',
)
CITIES = (
    {'name': 'Harbor Bend', 'slug': 'harbor-bend', 'hall': 'River Hall'},
    {'name': 'Mill Cross', 'slug': 'mill-cross', 'hall': 'Market Hall'},
    {'name': 'Cedar Lot', 'slug': 'cedar-lot', 'hall': 'Depot Hall'},
    {'name': 'East Wick', 'slug': 'east-wick', 'hall': 'Square Hall'},
    {'name': 'Pine Rest', 'slug': 'pine-rest', 'hall': 'Civic Hall'},
    {'name': 'Low Ford', 'slug': 'low-ford', 'hall': 'Bridge Hall'},
    {'name': 'Gray Landing', 'slug': 'gray-landing', 'hall': 'Wharf Hall'},
    {'name': 'West Marrow', 'slug': 'west-marrow', 'hall': 'Orchard Hall'},
    {'name': 'Oak Switch', 'slug': 'oak-switch', 'hall': 'Station Hall'},
    {'name': 'Red Lantern', 'slug': 'red-lantern', 'hall': 'Lamp Hall'},
)
ALPH = 'ABCEFGHJKLMNOPQRSTUVWXYZ'
HEADINGS = (
    'Counter jacket',
    'Intake memorandum',
    'License docket',
    'Board transmittal',
    'Cashier packet',
    'Window slip',
    'Review folder',
    'Clerk worksheet',
    'Morning batch',
    'Afternoon batch',
)
NOTES = (
    'The application was taken at the front window and clipped into a jacket before the office opened. The log, the cashier tape, and the history card are fastened behind the form.',
    'Intake prepared this memorandum from the paper jacket while the applicant waited in the hall. The log, the tape, and the history card were still fastened to the form.',
    'This docket line was typed from the window copy after the jacket was assembled. The log, the tape, and the history card sit behind the form.',
    'This transmittal carries a single jacket to the license board. The log, the tape, and the history card are still fastened to the form.',
    'The cashier set this packet aside with the tape still on the clip. The log and the history card are fastened behind the form.',
    'The window slip stayed on the clip when the jacket moved to review. The log, the tape, and the history card remain fastened to the form.',
    'This folder was set aside for a full read of the application. The log, the tape, and the history card are fastened behind the form.',
    'This sheet was placed on top of the source papers for the clerk. The log, the tape, and the history card are fastened behind the form.',
    'This jacket was pulled with the morning work for a license review. The log, the tape, and the history card are fastened behind the form.',
    'This jacket was pulled with the afternoon work for a license review. The log, the tape, and the history card are fastened behind the form.',
)
STATEMENT = (
    'Evaluate information on applications to verify completeness and accuracy '
    'and to determine whether applicants are qualified to obtain desired licenses.'
)
WORK = (
    'Verify completeness from the document log, verify accuracy by comparing the age lines with the fee lines, and determine whether the applicant is qualified to obtain the desired license.',
    'Use the document log for completeness, compare the age and fee lines for accuracy, and determine whether the applicant is qualified to obtain the desired license.',
    'Completeness is the document log, accuracy is the comparison of the age and fee lines, and the clerk must determine whether the applicant is qualified to obtain the desired license.',
    'Read the document log to verify completeness, compare the age and fee lines to verify accuracy, and determine whether the applicant is qualified to obtain the desired license.',
    'The log settles completeness, the age and fee lines settle accuracy, and those lines determine whether the applicant is qualified to obtain the desired license.',
    'Compare the document log for completeness and the age and fee lines for accuracy before deciding whether the applicant is qualified to obtain the desired license.',
    'The reviewer checks the document log for completeness, checks the age and fee lines for accuracy, and decides whether the applicant is qualified to obtain the desired license.',
    'Completeness comes from the document log. Accuracy comes from the age and fee lines. Together they show whether the applicant is qualified to obtain the desired license.',
    'Walk the document log for completeness, walk the age and fee lines for accuracy, and decide whether the applicant is qualified to obtain the desired license.',
    'Hold the document log beside the age and fee lines so completeness and accuracy are both checked, then decide whether the applicant is qualified to obtain the desired license.',
)


def lines(*parts):
    return NL.join(parts)


TEMPLATES = {
    'head': (
        lines(
            '{heading}',
            'City of {city}',
            'Court, Municipal, and License Clerks',
            '{hall}, front window',
            'Batch {batch}',
        ),
        lines(
            'MEMORANDUM',
            '{heading}',
            'City of {city}',
            'Court, Municipal, and License Clerks',
            '{hall}',
            'Batch {batch}',
        ),
        lines(
            'LICENSE DOCKET',
            '{heading}',
            'Jurisdiction: City of {city}',
            'Court, Municipal, and License Clerks',
            '{hall}',
            'Batch {batch}',
        ),
        lines(
            'From: clerk@{slug}.example',
            'To: license-board@{slug}.example',
            'Subject: {heading}',
            'City of {city}',
            'Court, Municipal, and License Clerks',
            '{hall}',
            'Batch {batch}',
        ),
        lines(
            '{heading}',
            '{city} license jacket',
            'Court, Municipal, and License Clerks',
            '{hall}',
            'Batch {batch}',
        ),
    ),
    'ask': (
        '{statement} This jacket is the application under review.',
        '{statement} This memorandum covers that application.',
        '{statement} This docket line is that application.',
        '{statement} This message forwards that application.',
        '{statement} This jacket is that application.',
    ),
    'inventory': (
        'Packet contents: signed application, document log, cashier tape, and history card. The class rule sheet is clipped behind the application.',
        'Attached sources: application, document log, cashier tape, and history card. The class rule sheet is clipped behind the application.',
        'Source columns come from the application, the document log, the cashier tape, and the history card. The class rule sheet is clipped behind the application.',
        'Forwarded with the application: document log, cashier tape, history card, and the class rule sheet clipped behind the form.',
        'Jacket contents: application, document log, cashier tape, history card, and the class rule sheet clipped behind the form.',
    ),
    'note': (
        '{note}',
        'Margin: {note}',
        'Docket note: {note}',
        'Note: {note}',
        'Jacket note: {note}',
    ),
    'routing': (
        'Route the jacket to the license drawer after intake. The reviewer evaluates the application from the papers in this packet.',
        'After intake, route the memorandum with the jacket. The reviewer evaluates the application from these papers.',
        'Docket routing: license drawer, then the reviewer. Evaluate the application from the papers listed here.',
        'Routing: license board, then the license drawer. Evaluate the application from the forwarded papers.',
        'Face-sheet routing: license drawer. Evaluate the application from the jacket papers.',
    ),
    'applicant': (
        'Applicant name on the signature line: {name}.',
        'The application is signed {name}.',
        'Name column: {name}.',
        'Applicant named on the form: {name}.',
        'Signature: {name}.',
    ),
    'license': (
        'Desired license: {license}.',
        'The desired license on the application is {license}.',
        'Desired license column: {license}.',
        'The applicant wants the desired license {license}.',
        'Desired license requested: {license}.',
    ),
    'filed': (
        'Application date: {date}.',
        'The application date written on the form is {date}.',
        'Application date column: {date}.',
        'Application date stamped on the form: {date}.',
        'Application date at the counter: {date}.',
    ),
    'age': (
        'Age in whole years stated on the application: {age}.',
        'The form states an age of {age} years.',
        'Age column: {age}.',
        'The applicant wrote {age} as the age in whole years.',
        'Stated age: {age} years.',
    ),
    'minimum': (
        'Minimum age required for this license: {minimum}.',
        'The class rule lists a minimum age of {minimum} years.',
        'Minimum age column: {minimum}.',
        'Minimum age for this desired license: {minimum}.',
        'Required minimum age: {minimum} years.',
    ),
    'paid': (
        'Amount paid on the cashier tape: {paid} dollars.',
        'The cashier tape shows {paid} dollars paid.',
        'Amount paid column: {paid} dollars.',
        'Fee paid at the window: {paid} dollars.',
        'Tendered amount: {paid} dollars.',
    ),
    'due': (
        'Amount due on the fee schedule: {due} dollars.',
        'The fee schedule lists {due} dollars due.',
        'Amount due column: {due} dollars.',
        'Fee due for this license: {due} dollars.',
        'Posted fee due: {due} dollars.',
    ),
    'identity': (
        'Document log, identity: {identity_cue}.',
        'The document log quotes {identity_cue} for identity.',
        'Identity column: {identity_cue}.',
        'Identity entry in the log: {identity_cue}.',
        'Identity tab: {identity_cue}.',
    ),
    'residence': (
        'Document log, residence: {residence_cue}.',
        'The document log quotes {residence_cue} for residence.',
        'Residence column: {residence_cue}.',
        'Residence entry in the log: {residence_cue}.',
        'Residence tab: {residence_cue}.',
    ),
    'training': (
        'Document log, training: {training_cue}.',
        'The document log quotes {training_cue} for training.',
        'Training column: {training_cue}.',
        'Training entry in the log: {training_cue}.',
        'Training tab: {training_cue}.',
    ),
    'revocation': (
        'History card: {rev_cue}.',
        'The history card quotes {rev_cue}.',
        'History column: {rev_cue}.',
        'History card entry: {rev_cue}.',
        'History tab: {rev_cue}.',
    ),
    'qualification': (
        'Determination recorded on the file: {qual_cue}.',
        'The determination recorded on the file quotes {qual_cue}.',
        'Determination column: {qual_cue}.',
        'File determination: {qual_cue}.',
        'Recorded determination: {qual_cue}.',
    ),
    'worksheet': (
        '{work}',
        'Review note: {work}',
        'Worksheet: {work}',
        'Board note: {work}',
        'Clerk note: {work}',
    ),
    'foot': (
        'End of jacket {batch}. Return the packet to the license drawer after the review.',
        'End of memorandum {batch}. The paper jacket stays with the license drawer.',
        'End of docket entry {batch}. File the jacket in the license drawer.',
        'End of transmittal {batch}. The board keeps the jacket with the license drawer.',
        'End of face sheet {batch}. The jacket goes back to the license drawer.',
    ),
}

FACT_KEYS = (
    'applicant',
    'license',
    'filed',
    'age',
    'minimum',
    'paid',
    'due',
    'identity',
    'residence',
    'training',
    'revocation',
    'qualification',
)

FRAMES = (
    ('head', 'ask', 'inventory', 'note', 'routing', 'FACTS', 'worksheet', 'foot'),
    ('head', 'note', 'routing', 'ask', 'inventory', 'FACTS', 'worksheet', 'foot'),
    ('head', 'inventory', 'note', 'ask', 'routing', 'FACTS', 'foot', 'worksheet'),
    ('ask', 'head', 'note', 'routing', 'FACTS', 'inventory', 'worksheet', 'foot'),
    ('head', 'worksheet', 'note', 'routing', 'FACTS', 'ask', 'inventory', 'foot'),
)


def expand(seed, salt, nbytes):
    h = hashlib.sha256(f'{seed}-{salt}'.encode()).digest()
    buf = bytearray()
    while len(buf) < nbytes:
        buf.extend(h)
        h = hashlib.sha256(h).digest()
    return bytes(buf[:nbytes])


def shuffled(items, seed, salt):
    data = list(items)
    if len(data) <= 1:
        return data
    buf = expand(seed, salt, (len(data) - 1) * 4)
    pos = 0
    for i in range(len(data) - 1, 0, -1):
        r = int.from_bytes(buf[pos:pos + 4], 'big')
        pos += 4
        j = r % (i + 1)
        data[i], data[j] = data[j], data[i]
    return data


def letter_pairs():
    return [a + b for a in ALPH for b in ALPH]


def build_names():
    return [f'{first} {last}' for first in FIRST for last in LAST]


def take_unique(pool, count, seed, salt):
    ordered = shuffled(pool, seed, salt)
    if count <= len(ordered):
        return ordered[:count]
    out = list(ordered)
    tags = shuffled(letter_pairs(), seed, salt + 17)
    k = 0
    while len(out) < count:
        extra = ordered[k % len(ordered)] + ' ' + tags[k % len(tags)]
        k += 1
        if extra not in out:
            out.append(extra)
    return out


def number_from_cents(cents):
    cents = int(cents)
    sign = '-' if cents < 0 else ''
    whole = abs(cents)
    dollars, rem = divmod(whole, 100)
    if rem == 0:
        text = f'{sign}{dollars}'
    else:
        text = f'{sign}{dollars}.{rem:02d}'
    value = json.loads(text)
    canon = json.dumps(value)
    return value, canon


def make_date(y_b, m_b, d_b):
    year = 2024 + (y_b % 3)
    month = 1 + (m_b % 12)
    day = 1 + (d_b % 28)
    return f'{year:04d}-{month:02d}-{day:02d}'


def age_for(rel, minimum, b):
    if rel == 'equal':
        return minimum
    if rel == 'under':
        return minimum - (1 + (b % 3))
    return minimum + (2 + (b % 40))


def fee_pair(rel, due, age, minimum, b):
    due_cents = due * 100
    if rel == 'exact':
        paid_cents = due_cents
    elif rel == 'short':
        paid_cents = due_cents - (1000 + (b % 5) * 100)
    elif rel == 'over':
        paid_cents = due_cents + (1500 + (b % 6) * 100)
    elif rel == 'zero':
        paid_cents = 0
    elif rel == 'cents_short':
        paid_cents = due_cents - 25
    elif rel == 'cents_over':
        paid_cents = due_cents + 25
    elif rel == 'neg':
        mag = 5 + (b % 16)
        avoid = {age, minimum, due}
        while mag in avoid:
            mag += 1
        paid_cents = -(mag * 100)
    else:
        raise RuntimeError('bad fee relation')
    return number_from_cents(paid_cents), number_from_cents(due_cents)


def pick_cue(kind, value, salt_byte, index):
    options = CUES[kind][value]
    return options[(salt_byte + index) % len(options)]


def decide(id_s, res_s, tr_s, age, minimum, paid_value, due_value, rev_s):
    ok = (
        id_s == 'received'
        and res_s == 'received'
        and tr_s == 'received'
        and age >= minimum
        and paid_value >= due_value
        and rev_s == 'no'
    )
    if ok:
        return 'qualified'
    return 'not_qualified'


def build_row(seed, sample, index, name, license_name, batch):
    buf = expand(seed, sample * 1000 + index + 1, 48)
    id_s, res_s, tr_s, age_rel, fee_rel, rev_s = SCENARIOS[index % len(SCENARIOS)]
    style = index % 5
    city = CITIES[(buf[0] + index) % len(CITIES)]
    minimum = MIN_AGES[(buf[1] + index) % len(MIN_AGES)]
    age = age_for(age_rel, minimum, buf[2])
    due_dollars = DUES[(buf[3] + index) % len(DUES)]
    (paid_value, paid_text), (due_value, due_text) = fee_pair(
        fee_rel, due_dollars, age, minimum, buf[4]
    )
    qual_s = decide(id_s, res_s, tr_s, age, minimum, paid_value, due_value, rev_s)
    date = make_date(buf[5], buf[6], buf[7])
    mapping = {
        'heading': HEADINGS[index % len(HEADINGS)],
        'city': city['name'],
        'hall': city['hall'],
        'slug': city['slug'],
        'batch': batch,
        'statement': STATEMENT,
        'work': WORK[index % len(WORK)],
        'note': NOTES[index % len(NOTES)],
        'name': name,
        'license': license_name,
        'date': date,
        'age': str(age),
        'minimum': str(minimum),
        'paid': paid_text,
        'due': due_text,
        'identity_cue': pick_cue('identity_proof', id_s, buf[10], index),
        'residence_cue': pick_cue('residence_proof', res_s, buf[11], index),
        'training_cue': pick_cue('training_certificate', tr_s, buf[12], index),
        'rev_cue': pick_cue('has_prior_revocation', rev_s, buf[13], index),
        'qual_cue': pick_cue('qualification_status', qual_s, buf[14], index),
    }
    fact_order = shuffled(FACT_KEYS, seed, sample * 1000 + 700 + index)
    keys = []
    for item in FRAMES[style]:
        if item == 'FACTS':
            keys.extend(fact_order)
        else:
            keys.append(item)
    parts = [TEMPLATES[key][style].format(**mapping) for key in keys]
    text = (NL + NL).join(parts).strip()
    return {
        'id': f'v-{sample}-{index:02d}',
        'sample_no': sample,
        'input': text,
        'facts': {
            'applicant_name': name,
            'license_type': license_name,
            'application_date': date,
            'required_documents': {
                'identity_proof': id_s,
                'residence_proof': res_s,
                'training_certificate': tr_s,
            },
            'age_years': age,
            'minimum_age_years': minimum,
            'fee_paid': paid_value,
            'fee_due': due_value,
            'has_prior_revocation': rev_s,
            'qualification_status': qual_s,
        },
    }


def generate(seed, per_task):
    rows = []
    names = take_unique(build_names(), per_task, seed, SAMPLE)
    license_list = shuffled(LICENSES, seed, SAMPLE + 1)
    batch_list = shuffled(letter_pairs(), seed, SAMPLE + 2)
    for index in range(per_task):
        rows.append(
            build_row(
                seed,
                SAMPLE,
                index,
                names[index],
                license_list[index % len(license_list)],
                batch_list[index % len(batch_list)],
            )
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', dest='per_task', type=int, required=True)
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
