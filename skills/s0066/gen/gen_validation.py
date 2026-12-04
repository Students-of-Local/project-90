import argparse
import hashlib
import json


def draw(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def raw(self):
        digest = draw(self.seed, self.n)
        self.n += 1
        return digest

    def num(self, modulo):
        return int.from_bytes(self.raw()[:8], 'big') % modulo

    def pick(self, seq):
        return seq[self.num(len(seq))]

    def shuffle(self, seq):
        items = list(seq)
        index = len(items) - 1
        while index > 0:
            swap = self.num(index + 1)
            items[index], items[swap] = items[swap], items[index]
            index -= 1
        return items


FIRST = [
    'Calder', 'Brookline', 'Marlowe', 'Pendleton', 'Sable', 'Whitford',
    'Langley', 'Osprey', 'Harrow', 'Vesper', 'Briar', 'Copperline',
]
SECOND = [
    'Basin', 'Hollow', 'Causeway', 'Terrace', 'Wharf', 'Meadow',
    'Crossing', 'Forge', 'Parish', 'Common', 'Landing', 'Heath',
]
SUFFIX = [
    'Municipal Fund LP', 'Absolute Return Fund', 'Credit Opportunities LP',
    'Short Duration Fund', 'Income Partners LP', 'Global Macro Fund',
    'Lending Fund LP', 'Balanced Fund',
]
CITIES = [
    'Bend', 'Provo', 'Tulsa', 'Boise', 'Reno', 'Duluth',
    'Akron', 'Laramie', 'Flagstaff', 'Erie', 'Ogden', 'Billings',
]
FEES = ['0.5', '0.75', '1', '1.25', '1.5', '1.75', '2', '2.25', '2.5', '2.75', '3']
SHORT = [6, 8, 9]
LONG = [14, 18, 24, 27, 36, 48, 60]
OTHER = ['Investment Strategy', 'Management Team', 'Tax Considerations', 'Service Providers']
HEADS = {
    'risk_factors': ['Risk Factors'],
    'fees_and_expenses': ['Fees and Expenses', 'Fee Schedule'],
    'conflicts_of_interest': ['Conflicts of Interest'],
    'redemption_terms': ['Redemption Terms', 'Withdrawal Terms'],
}
DOC_CUES = {
    'offering_memorandum': ['offering memorandum', 'private placement memorandum', 'PPM'],
    'marketing_material': ['marketing material', 'brochure', 'pitch deck', 'fact sheet'],
}
BASIS_CUES = {
    'net_of_fees': ['net of fees', 'after fees'],
    'gross_of_fees': ['gross of fees', 'before fees'],
}
DISC_CUES = {
    'present': ['past performance is not indicative', 'disclaimer shown'],
    'absent': ['no disclaimer', 'disclaimer omitted'],
}
KIND_CUES = {
    'guarantee': ['guaranteed', 'risk-free', 'cannot lose'],
    'projection': ['projected', 'target return', 'expected to'],
    'testimonial': ['investor testimonial', 'client says', 'one investor said'],
    'risk_disclosure': ['risk disclosure', 'you may lose'],
}
CAV_CUES = {
    'with_caveat': ['see disclosures', 'not a guarantee', 'with caveat'],
    'without_caveat': ['no caveat', 'no disclosure', 'without disclosure'],
}
KIND_LINE = {
    'guaranteed': 'the wording says capital is guaranteed by the sponsor',
    'risk-free': 'the wording calls the sleeve risk-free',
    'cannot lose': 'the wording says a subscriber cannot lose contributed capital',
    'projected': 'the wording says distributions are projected to rise',
    'target return': 'the wording posts a target return above peers',
    'expected to': 'the wording says coupon income is expected to rise',
    'investor testimonial': 'the wording carries an investor testimonial about the desk',
    'client says': 'the wording quotes a line the client says was clear',
    'one investor said': 'the wording reports that one investor said the reports were plain',
    'risk disclosure': 'the wording prints a risk disclosure about drawdowns',
    'you may lose': 'the wording warns that you may lose the entire commitment',
}
CAV_LINE = {
    'see disclosures': 'Readers are told to see disclosures in the back.',
    'not a guarantee': 'The same passage adds that the wording is not a guarantee.',
    'with caveat': 'The printer set the passage with caveat type in the margin.',
    'no caveat': 'The passage stands with no caveat beside it.',
    'no disclosure': 'The passage appears with no disclosure of any payment.',
    'without disclosure': 'The passage runs without disclosure of any payment.',
}
PREFIX = [
    'Exhibit', 'Card', 'Schedule', 'Annex', 'Note',
    'Frame', 'Sidebar', 'Callout', 'Tab', 'Leaf',
]
COVERS = [
    'Confidential {cue} for qualified purchasers. Do not copy.',
    'Roadshow copy of this {cue}. Read the cards and do not invent the economics.',
    'Closing-file copy of this {cue}, assembled for the purchasers.',
    'Leave-behind {cue} set on the chairs before the meeting.',
    'Investors initial this {cue} in the margin where the pencil mark sits.',
    'Field jacket copy of this {cue}, sent out with the courier pouch.',
    'Print-shop copy of this {cue} on cream stock.',
    'Conference leave-behind {cue}, still carrying a crease from the folder.',
    'Quarterly mailing copy of this {cue}.',
    'Diligence-file copy of this {cue}, opening the jacket.',
]
SMUDGE = [
    'A lined-out preface sentence remains visible under the strike.',
    'A handwritten arrow in the margin points toward the economics card.',
    'Counsel left a pencil tick beside a word and did not erase it.',
    'A coffee ring sits on the lower corner.',
    'A staple caught two sheets and tore a corner.',
    'The jacket flap is creased from the courier pouch.',
    'A print band is slightly light along the left edge.',
    'Someone circled a word and then crossed the circle out.',
    'The letterhead sits slightly crooked.',
    'A divider was inserted upside down and left that way.',
]
SCHED = [
    'The controlling compensation grid, adopted by the general partner as the management fee, retains {p} of net assets every year.',
    'The economics aside, adopted as the management fee and controlling if the spoken word disagrees, levies {p} of net assets each anniversary.',
    'The controlling paragraph, adopted as the management fee, assesses subscribers {p} of net assets once a year.',
    'The economics rail, adopted as the management fee and controlling if another cell disagrees, levies {p} of net assets annually.',
    'The inside-cover grid, adopted as the management fee and controlling the booklet, levies {p} of net assets each year.',
    'The jacket economics line, adopted as the management fee and controlling the enclosure, levies {p} of net assets a year.',
    'The folio compensation article, adopted as the management fee, levies {p} of net assets each year under the controlling grid.',
    'The handout economics strip, adopted as the management fee, levies {p} of net assets annually and controls the handout.',
    'The letter recalls the controlling grid, adopted as the management fee, which levies {p} of net assets a year.',
    'The diligence economics transcription, adopted as the management fee, levies {p} of net assets each year and controls the file.',
]
FEE_LINE = [
    'In the passage tagged {ref}, the body bills limited partners {p} of committed capital each year and names that charge the management fee.',
    'Spoken aside on {ref}: the presenter bills the room {p} a year and calls the charge the management fee.',
    'Quoted block {ref} bills subscribers {p} yearly and labels the charge the management fee.',
    'Rail cell {ref} bills holders {p} each year and identifies the charge as the management fee.',
    'Booklet clause {ref} bills subscribers {p} a year and refers to the charge as the management fee.',
    'Jacket line {ref} bills accounts {p} yearly and calls it the management fee.',
    'Folio clause {ref} bills members {p} each year and names the charge the management fee.',
    'Handout box {ref} bills attendees {p} a year and calls that sum the management fee.',
    'Letter paragraph {ref} bills the reader {p} yearly and names it the management fee.',
    'Transcribed line {ref} bills partners {p} each year and calls the charge the management fee.',
]
PERF_LINE = [
    'Box {ref} shows returns presented {basis}. The window runs {m} months. {disc}',
    'Chart {ref} shows returns presented {basis}. The span covers {m} months. {disc}',
    'Band {ref} shows returns presented {basis}. The record spans {m} months. {disc}',
    'Strip {ref} shows returns presented {basis}. The record lasts {m} months. {disc}',
    'Block {ref} shows returns presented {basis}. The record fills {m} months. {disc}',
    'Plot {ref} shows returns presented {basis}. The record occupies {m} months. {disc}',
    'Graphic {ref} shows returns presented {basis}. The record measures {m} months. {disc}',
    'Column {ref} shows returns presented {basis}. The record counts {m} months. {disc}',
    'Entry {ref} shows returns presented {basis}. The record reaches {m} months. {disc}',
    'Lane {ref} shows returns presented {basis}. The record marks {m} months. {disc}',
]
STMT_LEAD = [
    'At {ref}, {kind}. {cav}',
    'Voiceover {ref}: {kind}. {cav}',
    'Pull quote {ref}: {kind}. {cav}',
    'Rail note {ref}: {kind}. {cav}',
    'Clause {ref}: {kind}. {cav}',
    'Jacket note {ref}: {kind}. {cav}',
    'Folio line {ref}: {kind}. {cav}',
    'Handout note {ref}: {kind}. {cav}',
    'Letter line {ref}: {kind}. {cav}',
    'Binder note {ref}: {kind}. {cav}',
]
CONTENT_TITLE = [
    'Contents leaf, headings only, in reading order',
    'Divider cards, front to back',
    'Binder tabs, in order',
    'Left rail, top to bottom',
    'Booklet tabs, in order',
    'Jacket contents, in order',
    'Folio contents, in order',
    'Handout contents, in order',
    'Letter contents, in order',
    'Binder index, in order',
]
SECTION_TITLE = [
    ('Volume face', 'Compensation grid', 'Body billing', 'Track-record boxes', 'Lines to subscribers'),
    ('Roadshow cover', 'Economics aside', 'Spoken billing', 'Chart boxes', 'Quote cards'),
    ('Circular cover', 'Economics paragraph', 'Quoted billing', 'Performance bands', 'Subscriber lines'),
    ('Tear-sheet masthead', 'Economics rail', 'Billing rail', 'Performance rail', 'Statement rail'),
    ('Booklet cover', 'Inside-cover grid', 'Booklet billing', 'Booklet record', 'Booklet lines'),
    ('Jacket face', 'Jacket economics', 'Jacket billing', 'Jacket plots', 'Jacket lines'),
    ('Folio title', 'Folio grid', 'Folio billing', 'Folio record', 'Folio lines'),
    ('Handout masthead', 'Handout strip', 'Handout billing', 'Handout graphics', 'Handout lines'),
    ('Letterhead block', 'Letter grid', 'Letter billing', 'Letter record', 'Letter lines'),
    ('Binder face', 'Binder grid', 'Binder billing', 'Binder record', 'Binder lines'),
]
CLOSE = [
    'End of the bound volume. The formation desk in {city} holds the wet-ink original.',
    'End of the roadshow script. Questions go to the desk in {city}.',
    'End of the closing file. The desk in {city} keeps the comparison copy.',
    'End of the leave-behind. Extra copies sit with the desk in {city}.',
    'End of the booklet. The desk in {city} initials the control copy.',
    'End of the jacket. The desk in {city} logged the pouch.',
    'End of the folio. The desk in {city} filed the paper only, not the words.',
    'End of the handout. The desk in {city} collected the leftovers.',
    'End of the letter. The desk in {city} kept the salutation copy.',
    'End of the diligence jacket. The desk in {city} re-shelved the file.',
]
ORDER = [
    ['fund', 'cover', 'smudge', 'city', 'contents', 'grid', 'billing', 'record', 'lines', 'close'],
    ['fund', 'cover', 'record', 'lines', 'city', 'contents', 'billing', 'grid', 'smudge', 'close'],
    ['cover', 'fund', 'contents', 'smudge', 'billing', 'record', 'grid', 'lines', 'city', 'close'],
    ['fund', 'city', 'cover', 'grid', 'contents', 'record', 'billing', 'lines', 'smudge', 'close'],
    ['smudge', 'fund', 'cover', 'lines', 'record', 'contents', 'billing', 'grid', 'city', 'close'],
    ['fund', 'cover', 'billing', 'grid', 'smudge', 'contents', 'lines', 'record', 'city', 'close'],
    ['city', 'fund', 'cover', 'record', 'billing', 'contents', 'grid', 'lines', 'smudge', 'close'],
    ['fund', 'smudge', 'cover', 'lines', 'billing', 'record', 'city', 'contents', 'grid', 'close'],
    ['cover', 'city', 'fund', 'grid', 'lines', 'contents', 'record', 'billing', 'smudge', 'close'],
    ['fund', 'contents', 'cover', 'record', 'smudge', 'billing', 'lines', 'grid', 'city', 'close'],
]
# Kind of document, headings left out, how body charges relate to the controlling grid,
# performance rows, and other statements. Body text stays a document, not a labeled extract.
PLANS = [
    ('offering_memorandum', (), 'second_off',
     [('gross_of_fees', 'long', 'present')],
     [('guarantee', 'without_caveat')]),
    ('marketing_material', ('conflicts_of_interest', 'redemption_terms'), 'match1',
     [('net_of_fees', 'short', 'present')],
     [('projection', 'without_caveat')]),
    ('offering_memorandum', ('conflicts_of_interest',), 'low',
     [('net_of_fees', 'long', 'absent')],
     [('testimonial', 'without_caveat')]),
    ('marketing_material', ('risk_factors', 'fees_and_expenses', 'conflicts_of_interest', 'redemption_terms'), 'match1',
     [('net_of_fees', 'long', 'present')],
     [('risk_disclosure', 'without_caveat')]),
    ('offering_memorandum', (), 'match2',
     [('net_of_fees', 'long', 'present'), ('net_of_fees', 'long', 'present')],
     [('projection', 'with_caveat'), ('testimonial', 'with_caveat')]),
    ('marketing_material', ('fees_and_expenses', 'conflicts_of_interest', 'redemption_terms'), 'match1',
     [('net_of_fees', 'long', 'present')],
     [('risk_disclosure', 'with_caveat')]),
    ('offering_memorandum', ('redemption_terms',), 'high',
     [('gross_of_fees', 'short', 'absent')],
     [('guarantee', 'with_caveat')]),
    ('marketing_material', ('fees_and_expenses', 'conflicts_of_interest'), 'match1',
     [('net_of_fees', 'm11', 'absent')],
     [('testimonial', 'with_caveat'), ('projection', 'without_caveat')]),
    ('offering_memorandum', ('fees_and_expenses', 'conflicts_of_interest'), 'first_off',
     [('net_of_fees', 'm12', 'absent')],
     [('testimonial', 'without_caveat')]),
    ('marketing_material', ('redemption_terms',), 'second_off',
     [('net_of_fees', 'long', 'present'), ('net_of_fees', 'short', 'present')],
     [('projection', 'with_caveat'), ('guarantee', 'without_caveat')]),
]


def as_num(token):
    if '.' in token:
        return float(token)
    return int(token)


def two_diff(bag):
    left = bag.pick(FEES)
    right = bag.pick([item for item in FEES if item != left])
    if float(left) <= float(right):
        return left, right
    return right, left


def fee_pair(bag, mode):
    low, high = two_diff(bag)
    if mode == 'match1':
        return low, [low]
    if mode == 'match2':
        return high, [high, high]
    if mode == 'low':
        return high, [low]
    if mode == 'high':
        return low, [high]
    if mode == 'second_off':
        return low, [low, high]
    if mode == 'first_off':
        return high, [low, high]
    raise RuntimeError(mode)


def period_for(bag, kind):
    if kind == 'short':
        return bag.pick(SHORT)
    if kind == 'long':
        return bag.pick(LONG)
    if kind == 'm11':
        return 11
    if kind == 'm12':
        return 12
    raise RuntimeError(kind)


def paint(bag, token):
    if bag.num(2) == 0:
        return token + '%'
    return token + ' percent'


def disc_sentence(phrase):
    if phrase == 'past performance is not indicative':
        return 'The legend under that box reads: past performance is not indicative of future results.'
    if phrase == 'disclaimer shown':
        return 'The legend under that box reads disclaimer shown.'
    if phrase == 'no disclaimer':
        return 'The legend under that box has no disclaimer.'
    return 'The legend under that box was marked disclaimer omitted.'


def sections_for(bag, omit):
    required = [
        'risk_factors', 'fees_and_expenses', 'conflicts_of_interest', 'redemption_terms',
    ]
    present = [(bag.pick(HEADS[kind]), kind) for kind in required if kind not in omit]
    extra = bag.shuffle(OTHER)[: 1 + bag.num(2)]
    present.extend((heading, 'other') for heading in extra)
    return bag.shuffle(present)


def build(bag, index):
    style = index % 10
    kind, omit, fee_mode, perf_plan, stmt_plan = PLANS[style]
    digest = bag.raw().hex()
    row_id = 'v-' + digest[:8] + '-' + f'{index:02d}'
    fund = FIRST[index % len(FIRST)] + ' ' + bag.pick(SECOND) + ' ' + bag.pick(SUFFIX)
    city = bag.pick(CITIES)
    cue = bag.pick(DOC_CUES[kind])
    official, stated = fee_pair(bag, fee_mode)
    section_rows = sections_for(bag, omit)
    prefix = PREFIX[style]
    cursor = 0

    def ref():
        nonlocal cursor
        label = prefix + ' ' + 'ABCDEFGHJKLMNPQRSTUVWXYZ'[cursor]
        cursor += 1
        return label

    face, grid_title, bill_title, record_title, line_title = SECTION_TITLE[style]
    schedule = SCHED[style].format(p=paint(bag, official))
    fee_rows = []
    fee_text = []
    for token in stated:
        label = ref()
        fee_rows.append({'ref': label, 'stated_fee_pct': as_num(token)})
        fee_text.append(FEE_LINE[style].format(ref=label, p=paint(bag, token)))
    perf_rows = []
    perf_text = []
    for basis, span, disclaimer in perf_plan:
        label = ref()
        months = period_for(bag, span)
        basis_phrase = bag.pick(BASIS_CUES[basis])
        disc_phrase = bag.pick(DISC_CUES[disclaimer])
        perf_rows.append({
            'ref': label,
            'basis': basis,
            'period_months': months,
            'disclaimer': disclaimer,
        })
        perf_text.append(PERF_LINE[style].format(
            ref=label,
            basis=basis_phrase,
            m=months,
            disc=disc_sentence(disc_phrase),
        ))
    stmt_rows = []
    stmt_text = []
    for stmt_kind, caveat in stmt_plan:
        label = ref()
        kind_phrase = bag.pick(KIND_CUES[stmt_kind])
        cav_phrase = bag.pick(CAV_CUES[caveat])
        stmt_rows.append({'ref': label, 'kind': stmt_kind, 'caveat': caveat})
        stmt_text.append(STMT_LEAD[style].format(
            ref=label,
            kind=KIND_LINE[kind_phrase],
            cav=CAV_LINE[cav_phrase],
        ))
    headings = [heading for heading, _section_type in section_rows]
    chunks = {
        'fund': fund + '\n\n' + face,
        'cover': COVERS[style].format(cue=cue),
        'smudge': SMUDGE[style],
        'city': 'Questions go to the formation desk in ' + city + '.',
        'contents': CONTENT_TITLE[style] + '\n' + '\n'.join(headings),
        'grid': grid_title + '\n\n' + schedule,
        'billing': bill_title + '\n\n' + '\n'.join(fee_text),
        'record': record_title + '\n\n' + '\n'.join(perf_text),
        'lines': line_title + '\n\n' + '\n'.join(stmt_text),
        'close': CLOSE[style].format(city=city),
    }
    text = '\n\n'.join(chunks[name] for name in ORDER[style])
    facts = {
        'fund_name': fund,
        'document_type': kind,
        'management_fee_pct': as_num(official),
        'sections': [
            {'heading': heading, 'section_type': section_type}
            for heading, section_type in section_rows
        ],
        'fee_statements': fee_rows,
        'performance_claims': perf_rows,
        'statements': stmt_rows,
    }
    return {'id': row_id, 'sample_no': 66, 'input': text, 'facts': facts}


def generate(seed, per_task):
    bag = Bag(seed)
    return [build(bag, index) for index in range(per_task)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
