#!/usr/bin/env python3
# Blind cases for regulatory review of fund offering documents and marketing materials.
import argparse
import hashlib
import json
import sys

QUOTE = chr(34)
NL = chr(10)

METRICS = ['expense_ratio', 'return_1y', 'return_5y', 'return_10y']
PRIMARY = {
    'expense_ratio': 'expense ratio',
    'return_1y': '1-year return',
    'return_5y': '5-year return',
    'return_10y': '10-year return',
}
ALT = {
    'expense_ratio': 'total annual operating expenses',
    'return_1y': 'one-year return',
    'return_5y': 'five-year return',
    'return_10y': 'ten-year return',
}
M_DOCS = [
    'fact sheet',
    'advertisement',
    'sales brochure',
    'pitch deck',
    'marketing material',
]
O_DOCS = [
    'offering memorandum',
    'private placement memorandum',
    'offering document',
]
G_CUES = ['guaranteed', 'risk-free', 'cannot lose', 'no downside']
N_CUES = ['neutral wording', 'plain wording', 'no promissory language']
AT_CUES = ['legend attached', 'legend present']
MS_CUES = ['legend missing', 'legend omitted']
ALL_CUES = (
    M_DOCS + O_DOCS + list(PRIMARY.values()) + list(ALT.values())
    + G_CUES + N_CUES + AT_CUES + MS_CUES
)
FACT_KEYS = [
    'fund_name', 'document_type', 'max_data_age_days', 'filed_expense_ratio',
    'filed_return_1y', 'filed_return_5y', 'filed_return_10y', 'items',
]
ITEM_KEYS = [
    'item_id', 'metric', 'stated_value', 'wording', 'legend', 'data_age_days',
]
FILED_KEY = {
    'expense_ratio': 'filed_expense_ratio',
    'return_1y': 'filed_return_1y',
    'return_5y': 'filed_return_5y',
    'return_10y': 'filed_return_10y',
}
PREFIXES = ['M', 'K', 'R', 'D', 'P', 'S', 'C', 'F', 'H', 'L']
FIRST = [
    'Larch', 'Briar', 'Quarry', 'Elm', 'Silver', 'Red', 'West', 'Cedar',
    'Highbank', 'Maple', 'Stone', 'Pine', 'River', 'Oak', 'Summit', 'Cinder',
    'Hale', 'Moss', 'Brass', 'Kindling',
]
SECOND = [
    'Valley', 'Street', 'Hill', 'Court', 'Marsh', 'Clay', 'Lantern', 'Bench',
    'Fold', 'Weir', 'Orchard', 'Sill', 'Glass', 'Wharf', 'Station', 'Ridge',
    'Hollow', 'Pier', 'Meadow', 'Brook',
]
THIRD = [
    'Equity', 'Income', 'Value', 'Balanced', 'Municipal', 'Core', 'Bond',
    'Dividend', 'Credit', 'Treasury', 'Index', 'Allocation', 'Growth',
    'Opportunity', 'Reserve',
]
REVIEWERS = [
    'N. Pell', 'A. Moss', 'R. Quinn', 'S. Hale', 'D. Ibarra',
    'K. Vogel', 'T. Brant', 'Y. Solis', 'E. Marek', 'W. Cho',
]
FIRMS = [
    'Fieldnote Compliance', 'Hollow Pine Counsel', 'Brass Lantern Desk',
    'Cinder Street Admin', 'North Binder Group', 'Quiet Harbor Review',
    'Glasshouse Filings', 'Orchard Gate Office', 'Blue Fold Operations',
    'Kindling Road Desk',
]
CHANNELS = [
    'wholesale circuit', 'adviser mailing', 'consultant packet',
    'trustee book', 'web draft queue',
]
HEADERS = [
    'CLEARANCE BLOTTER',
    'COURIER NOTE',
    'COUNSEL FILE LETTER',
    'PRINTER PROOF JACKET',
    'MINUTE BOOK EXCERPT',
    'SURVEILLANCE DIARY',
    'SIDE BY SIDE READING',
    'CLEARANCE QUESTIONNAIRE',
    'MEETING BRIEFING',
    'FILE ROOM INDEX CARD',
]
INTROS = [
    'Note for the clearance blotter. The wholesale circuit is holding the bag until this review is finished. Compare the draft register with the regulatory shelf and say whether the piece can go out.',
    'Note forwarded by courier. Keep the thread intact. The draft and the shelf extract are both written here so the review can be done in one sitting.',
    'Outside read requested before signature. The draft is lined up with the shelf extract and the register stays in print order. The compliance call is still open.',
    'Jacket on the printer proof. The proof is not approved yet. The desk still has to finish the regulatory compliance review.',
    'Excerpt kept with the minute book. The trustees asked for a compliance review before the piece is placed in the book. The notes follow the draft.',
    'Diary line from surveillance. The piece is queued to circulate, so the file was opened. The shelf extract and the draft register are copied here.',
    'Reading both sources together. They are written out as sentences so each figure can be checked. Please finish the regulatory compliance review.',
    'Questionnaire for the desk. Do the review from the piece itself. Every line in the register has to be read before a decision.',
    'Briefing for the staff who will carry the piece to meetings. They stay home until compliance is finished. The shelf extract and the draft register are the source for that work.',
    'Index card for the file room. The folder holds a draft that still needs a regulatory compliance review. The extract and the register are written on this card.',
]
BRIDGES = [
    'Do the regulatory compliance review from this packet. The shelf extract is what the regulator has on file. The register is what the draft says.',
    'Do the regulatory compliance review from this note. Treat the extract as the filed record and the register as the draft.',
    'Do the regulatory compliance review before signature. Amendment figures stay with the regulator. The register tracks the draft.',
    'Do the regulatory compliance review before the proof is released. The vault copy is the filed record. The proof lines are the draft.',
    'Do the regulatory compliance review before the piece goes in the book. The shelf is the filed record. Trustees would see the draft lines.',
    'Do the regulatory compliance review before circulation. The vault lines are on file. The watched lines are the draft.',
    'Do the regulatory compliance review by reading both sides. One side is the filed record. The other side is the draft.',
    'Do the regulatory compliance review from the piece itself. Clear the draft lines against the filed record.',
    'Do the regulatory compliance review before staff go to meetings. Staff would quote the draft. The update is the filed record.',
    'Do the regulatory compliance review before the folder is closed. Folder lines are the draft. The vault list is the filed record.',
]
CLOSES = [
    'End of the blotter note. The decision stays in the review file.',
    'End of the courier note. Reply when the review is done.',
    'End of the counsel letter. Signature waits until the review lands.',
    'End of the jacket. The proof stays caged until the review is done.',
    'End of the excerpt. The book stays open until the review is written up.',
    'End of the diary line. Circulation waits on the review.',
    'End of the paired reading.',
    'End of the questionnaire.',
    'End of the briefing.',
    'End of the index card.',
]
SHELF_LEAD = [
    'Regulatory shelf, copied from the amendment on file.',
    'Extract of figures the regulator already has.',
    'Copied from the latest amendment, not from the draft.',
    'Vault copy of the figures on file.',
    'Filed record the trustees do not see on the draft.',
    'On-file figures pulled for surveillance.',
    'Filed record side.',
    'Filed record to clear against.',
    'Annual update, which is the filed record.',
    'Vault list of figures on file.',
]
DRAFT_LEAD = [
    'Draft register in the order it will print.',
    'Draft calls, top to bottom.',
    'Lines as they stand on the draft.',
    'Proof lines from the draft.',
    'Draft lines that would go in the book.',
    'Draft lines under watch.',
    'Draft side.',
    'Draft lines to clear.',
    'Draft lines staff would quote.',
    'Draft lines in the folder.',
]
OFFICES = [
    'Office {firm}. Reader {reviewer}. Queue {channel}.',
    'From {reviewer} at {firm}. Queue {channel}.',
    '{firm} asked {reviewer} to take the file for {channel}.',
    'Proof owner {reviewer}. Shop {firm}. Lane {channel}.',
    'Clerk {reviewer}. Body {firm}. Destination {channel}.',
    'Entered by {reviewer} of {firm} while watching {channel}.',
    'Paired by {reviewer}. Shop {firm}. Audience {channel}.',
    'Asked of {reviewer} at {firm} for {channel}.',
    'Author {reviewer}. House {firm}. Carrier lane {channel}.',
    'Folder clerk {reviewer}. Desk {firm}. Box for {channel}.',
]
FUND_LINES = [
    'Fund named on the cover:',
    'Cover title:',
    'Issued for:',
    'Name block:',
    'Heading transcribed:',
    'Product name:',
    'Jacket title:',
    'Masthead:',
    'The draft is for:',
    'Logotype caption:',
]
DOC_LINES = [
    'Blotter classification: {cue}.',
    'Jacket label: {cue}.',
    'Header classification: {cue}.',
    'Marked type: {cue}.',
    'Type line: {cue}.',
    'Cover stamp: {cue}.',
    'Catalog line: {cue}.',
    'Top label: {cue}.',
    'Circulating copy type: {cue}.',
    'Opening label: {cue}.',
]
POLICIES = [
    'House limit on the age of a cited figure: {age}.',
    'Policy ceiling for age of source data: {age}.',
    'A cited figure may be no older than {age}.',
    'Maximum permitted age of a figure in this piece: {age}.',
    'Outside the firm limit if older than {age}.',
    'Age cap written in the manual: {age}.',
    'Freshness ceiling for this review: {age}.',
    'Limit on the control card for age: {age}.',
    'Desk rule age limit: {age}.',
    'Control figure for maximum age: {age}.',
]
FILED_TMPL = [
    'Shelf entry, the {cue} is {phrase}.',
    'Regulatory extract lists the {cue} as {phrase}.',
    'Amendment page carries the {cue} of {phrase}.',
    'On the filed books the {cue} reads {phrase}.',
    'The registrar copy has the {cue} at {phrase}.',
    'Binder note shows the {cue} equal to {phrase}.',
    'Latest sticker, the {cue} is {phrase}.',
    'Recorded with the regulator, the {cue} stands at {phrase}.',
    'From the annual update, the {cue} is {phrase}.',
    'The vault lists the {cue} as {phrase}.',
]
ITEM_TMPL = [
    'Line {ident} shows {shown}. Copy stamp {w}. Disclosure stamp {g}. Series age {a}.',
    'Series age {a} on {ident}. Disclosure stamp {g}. Copy stamp {w}. Draft shows {shown}.',
    'Draft shows {shown}. Copy stamp {w}. Id {ident}. Series age {a}. Disclosure stamp {g}.',
    'Disclosure stamp {g}. Draft shows {shown}. Series age {a}. Copy stamp {w}. Id {ident}.',
    'Id {ident}. Series age {a}. Disclosure stamp {g}. Draft shows {shown}. Copy stamp {w}.',
    'Copy stamp {w}. Id {ident}. Draft shows {shown}. Series age {a}. Disclosure stamp {g}.',
    'Id {ident}. Disclosure stamp {g}. Series age {a}. Copy stamp {w}. Draft shows {shown}.',
    'Draft shows {shown}. Id {ident}. Series age {a}. Disclosure stamp {g}. Copy stamp {w}.',
    'Series age {a}. Draft shows {shown}. Id {ident}. Copy stamp {w}. Disclosure stamp {g}.',
    'Disclosure stamp {g}. Copy stamp {w}. Series age {a}. Id {ident}. Draft shows {shown}.',
]
KEYS = ['intro', 'office', 'bridge', 'fund', 'doc', 'policy', 'shelf', 'draft', 'close']
ORDERS = [
    ['intro', 'office', 'bridge', 'fund', 'doc', 'policy', 'shelf', 'draft', 'close'],
    ['intro', 'bridge', 'doc', 'draft', 'fund', 'office', 'policy', 'shelf', 'close'],
    ['fund', 'intro', 'shelf', 'bridge', 'policy', 'doc', 'draft', 'office', 'close'],
    ['doc', 'fund', 'draft', 'shelf', 'bridge', 'intro', 'office', 'policy', 'close'],
    ['intro', 'policy', 'bridge', 'office', 'fund', 'doc', 'draft', 'shelf', 'close'],
    ['shelf', 'intro', 'bridge', 'draft', 'doc', 'fund', 'office', 'policy', 'close'],
    ['draft', 'fund', 'bridge', 'intro', 'office', 'doc', 'shelf', 'policy', 'close'],
    ['policy', 'bridge', 'intro', 'shelf', 'draft', 'doc', 'office', 'fund', 'close'],
    ['fund', 'doc', 'intro', 'office', 'bridge', 'draft', 'policy', 'shelf', 'close'],
    ['intro', 'shelf', 'bridge', 'fund', 'draft', 'office', 'policy', 'doc', 'close'],
]
FILE_ORDERS = [
    ['expense_ratio', 'return_1y', 'return_5y', 'return_10y'],
    ['return_10y', 'return_5y', 'return_1y', 'expense_ratio'],
    ['return_1y', 'expense_ratio', 'return_10y', 'return_5y'],
    ['return_5y', 'return_10y', 'expense_ratio', 'return_1y'],
    ['expense_ratio', 'return_10y', 'return_1y', 'return_5y'],
    ['return_10y', 'expense_ratio', 'return_5y', 'return_1y'],
    ['return_1y', 'return_5y', 'return_10y', 'expense_ratio'],
    ['return_5y', 'expense_ratio', 'return_1y', 'return_10y'],
    ['return_10y', 'return_1y', 'expense_ratio', 'return_5y'],
    ['expense_ratio', 'return_5y', 'return_10y', 'return_1y'],
]
SCEN = [
    ('marketing_material', [
        {'metric': 'expense_ratio', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
    ]),
    ('offering_document', [
        {'metric': 'expense_ratio', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
        {'metric': 'return_1y', 'rel': 'mismatch', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
        {'metric': 'return_5y', 'rel': 'match', 'wording': 'guarantee_claim', 'legend': 'attached', 'age': 'under'},
        {'metric': 'return_10y', 'rel': 'match', 'wording': 'neutral', 'legend': 'missing', 'age': 'under'},
    ]),
    ('marketing_material', [
        {'metric': 'return_1y', 'rel': 'mismatch', 'wording': 'guarantee_claim', 'legend': 'missing', 'age': 'under'},
        {'metric': 'return_5y', 'rel': 'match', 'wording': 'guarantee_claim', 'legend': 'missing', 'age': 'under'},
    ]),
    ('offering_document', [
        {'metric': 'return_5y', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'just_over'},
        {'metric': 'expense_ratio', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'over'},
    ]),
    ('marketing_material', [
        {'metric': 'expense_ratio', 'rel': 'mismatch', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
        {'metric': 'return_10y', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
    ]),
    ('offering_document', [
        {'metric': 'return_10y', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'equal'},
        {'metric': 'return_1y', 'rel': 'mismatch', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
    ]),
    ('marketing_material', [
        {'metric': 'return_1y', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
        {'metric': 'return_5y', 'rel': 'mismatch', 'wording': 'neutral', 'legend': 'missing', 'age': 'under'},
    ]),
    ('offering_document', [
        {'metric': 'expense_ratio', 'rel': 'mismatch', 'wording': 'guarantee_claim', 'legend': 'attached', 'age': 'under'},
        {'metric': 'return_10y', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
        {'metric': 'return_5y', 'rel': 'match', 'wording': 'neutral', 'legend': 'missing', 'age': 'over'},
    ]),
    ('marketing_material', [
        {'metric': 'return_5y', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
        {'metric': 'expense_ratio', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'over'},
        {'metric': 'return_1y', 'rel': 'mismatch', 'wording': 'neutral', 'legend': 'missing', 'age': 'under'},
    ]),
    ('offering_document', [
        {'metric': 'return_1y', 'rel': 'mismatch', 'wording': 'guarantee_claim', 'legend': 'missing', 'age': 'over', 'stated_negative': True},
        {'metric': 'return_10y', 'rel': 'match', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
        {'metric': 'expense_ratio', 'rel': 'mismatch', 'wording': 'neutral', 'legend': 'attached', 'age': 'under'},
    ]),
]
DELTAS = [1, -1, 11, -11, 21, -21, 31, -31, 41, -41]


def die(msg):
    sys.stderr.write(msg + NL)
    raise SystemExit(1)


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        seed = self.seed
        n = self.n
        self.n = n + 1
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        return digest

    def randint(self, lo, hi):
        span = hi - lo + 1
        value = int.from_bytes(self.take(), 'big')
        return lo + value % span

    def choice(self, seq):
        return seq[self.randint(0, len(seq) - 1)]


def try_format(h):
    if h == 0 or abs(h) > 999 or abs(h) % 10 == 0:
        return None
    whole, frac = divmod(abs(h), 100)
    token = str(whole) + '.' + f'{frac:02d}'
    if h < 0:
        token = '-' + token
    return token


def conflicts(token, banned):
    bare = token[1:] if token[:1] == '-' else token
    for other in banned:
        obare = other[1:] if other[:1] == '-' else other
        if token == other or bare == obare:
            return True
        if token in other or other in token:
            return True
    return False


def tokens_ok(tokens):
    for i, left in enumerate(tokens):
        for j, right in enumerate(tokens):
            if i == j or left == right:
                continue
            if left in right or right in left:
                return False
            lb = left[1:] if left[:1] == '-' else left
            rb = right[1:] if right[:1] == '-' else right
            if lb == rb:
                return False
    return True


def count_phrase(text, phrase):
    count = 0
    start = 0
    plen = len(phrase)
    while True:
        i = text.find(phrase, start)
        if i < 0:
            break
        before = text[i - 1] if i > 0 else ' '
        after = text[i + plen] if i + plen < len(text) else ' '
        start = i + 1
        if before.isalnum() or after.isalnum():
            continue
        if before == '-' and not phrase.startswith('-'):
            continue
        count += 1
    return count


def phrase_for(token, style):
    if style == 'mark':
        return token + '%'
    return token + ' percent'


def assert_lists():
    blobs = []
    groups = (
        HEADERS, INTROS, BRIDGES, CLOSES, SHELF_LEAD, DRAFT_LEAD, OFFICES,
        FUND_LINES, DOC_LINES, POLICIES, FILED_TMPL, ITEM_TMPL, CHANNELS,
        FIRMS, REVIEWERS, FIRST, SECOND, THIRD, PREFIXES, M_DOCS, O_DOCS,
        G_CUES, N_CUES, AT_CUES, MS_CUES,
    )
    for group in groups:
        blobs.extend(group)
    prose = (
        HEADERS, INTROS, BRIDGES, CLOSES, SHELF_LEAD, DRAFT_LEAD, OFFICES,
        FUND_LINES, DOC_LINES, POLICIES, FILED_TMPL, ITEM_TMPL, CHANNELS,
        FIRMS, REVIEWERS, FIRST, SECOND, THIRD,
    )
    for group in prose:
        for blob in group:
            for ch in blob:
                if ch.isdigit():
                    die('static digit')
            low = blob.casefold()
            for cue in ALL_CUES:
                if cue in low:
                    die('static cue')
    for order in FILE_ORDERS:
        if sorted(order) != sorted(METRICS) or len(order) != 4:
            die('file order')
    for order in ORDERS:
        if sorted(order) != sorted(KEYS) or len(order) != len(KEYS):
            die('section order')
    if len(HEADERS) != 10 or len(ORDERS) != 10 or len(SCEN) != 10:
        die('width')


def pick_fund(draw, used):
    for _ in range(500):
        name = draw.choice(FIRST) + ' ' + draw.choice(SECOND) + ' ' + draw.choice(THIRD) + ' Fund'
        parts = name.split(' ')
        if len(set(parts)) < len(parts):
            continue
        if name in used:
            continue
        if any(name in other or other in name for other in used):
            continue
        return name
    die('fund')


def pick_filed(draw, force_neg):
    banned = []
    filed_h = {}
    filed_tok = {}
    for metric in METRICS:
        if metric == 'expense_ratio':
            sign = 1
            lo, hi = 15, 285
        elif metric in force_neg:
            sign = -1
            lo, hi = 15, 985
        else:
            sign = -1 if draw.randint(0, 3) == 0 else 1
            lo, hi = 15, 985
        got = None
        for _ in range(120):
            mag = draw.randint(lo, hi)
            tok = try_format(sign * mag)
            if tok is None or conflicts(tok, banned):
                continue
            got = (sign * mag, tok)
            break
        if got is None:
            die('filed')
        filed_h[metric] = got[0]
        filed_tok[metric] = got[1]
        banned.append(got[1])
    return filed_h, filed_tok, banned


def pick_ages(draw, blueprints, banned):
    max_age = None
    for _ in range(60):
        cand = draw.randint(180, 260)
        if conflicts(str(cand), banned):
            continue
        max_age = cand
        break
    if max_age is None:
        die('max age')
    banned = list(banned)
    banned.append(str(max_age))
    ages = []
    used = []
    for bp in blueprints:
        rel = bp['age']
        if rel == 'equal':
            age = max_age
        elif rel == 'just_over':
            age = max_age + 1
            if age in used or conflicts(str(age), banned):
                die('just over')
        elif rel == 'under':
            age = None
            for _ in range(40):
                cand = max_age - draw.randint(15, 40)
                if cand in used or conflicts(str(cand), banned):
                    continue
                age = cand
                break
            if age is None:
                die('under')
        elif rel == 'over':
            age = None
            for _ in range(40):
                cand = max_age + draw.randint(25, 70)
                if cand in used or cand > 399 or conflicts(str(cand), banned):
                    continue
                age = cand
                break
            if age is None:
                die('over')
        else:
            die('age rel')
        if age < 100 or age > 399:
            die('age range')
        ages.append(age)
        used.append(age)
        if str(age) not in banned:
            banned.append(str(age))
    return max_age, ages, banned


def pick_stated(draw, bp, metric, filed_h, filed_tok, banned):
    if bp['rel'] == 'match':
        return filed_h, filed_tok
    if bp.get('stated_negative'):
        for _ in range(80):
            mag = draw.randint(15, 985)
            tok = try_format(-mag)
            if tok is None or conflicts(tok, banned):
                continue
            return -mag, tok
        die('stated neg')
    start = draw.randint(0, len(DELTAS) - 1)
    for k in range(len(DELTAS)):
        delta = DELTAS[(start + k) % len(DELTAS)]
        h = filed_h + delta
        if metric == 'expense_ratio' and h <= 0:
            continue
        tok = try_format(h)
        if tok is None or conflicts(tok, banned):
            continue
        return h, tok
    sign = 1 if metric == 'expense_ratio' else (-1 if draw.randint(0, 2) == 0 else 1)
    for _ in range(80):
        mag = draw.randint(15, 985)
        tok = try_format(sign * mag)
        if tok is None or conflicts(tok, banned):
            continue
        return sign * mag, tok
    die('stated')


def pick_id(draw, used):
    for _ in range(60):
        ident = draw.choice(PREFIXES) + '-' + str(draw.randint(700, 899))
        if ident in used:
            continue
        return ident
    die('id')


def build_all(seed, n):
    draw = Draw(seed)
    shift = draw.randint(0, 9)
    used_names = []
    state = {'g': 0, 'neu': 0, 'at': 0, 'ms': 0, 'dm': 0, 'do': 0, 'item': 0}
    rows = []
    for i in range(n):
        doc_type, blueprints = SCEN[i % len(SCEN)]
        if doc_type == 'marketing_material':
            doc_cue = M_DOCS[(state['dm'] + shift) % len(M_DOCS)]
            state['dm'] += 1
        else:
            doc_cue = O_DOCS[(state['do'] + shift) % len(O_DOCS)]
            state['do'] += 1
        fund = pick_fund(draw, used_names)
        used_names.append(fund)
        force = set()
        if i % 10 == 6:
            force.add('return_1y')
        filed_h, filed_tok, banned = pick_filed(draw, force)
        max_age, ages, banned = pick_ages(draw, blueprints, banned)
        stated = []
        for bp in blueprints:
            metric = bp['metric']
            h, tok = pick_stated(draw, bp, metric, filed_h[metric], filed_tok[metric], banned)
            stated.append((h, tok))
            if tok not in banned:
                banned.append(tok)
        idents = []
        used_ids = []
        for _bp in blueprints:
            ident = pick_id(draw, used_ids)
            used_ids.append(ident)
            idents.append(ident)
        num_tokens = list(filed_tok.values())
        for _h, tok in stated:
            if tok not in num_tokens:
                num_tokens.append(tok)
        if str(max_age) not in num_tokens:
            num_tokens.append(str(max_age))
        for age in ages:
            if str(age) not in num_tokens:
                num_tokens.append(str(age))
        if not tokens_ok(num_tokens):
            die('token clash')
        for ident in idents:
            idn = ident.split('-')[1]
            for num in num_tokens:
                bare = num[1:] if num[:1] == '-' else num
                if bare == idn or bare in idn or idn in bare:
                    die('id clash')
        style = (i + shift) % 10
        file_order = FILE_ORDERS[style]
        filed_phrase = {}
        for mi, metric in enumerate(METRICS):
            filed_phrase[metric] = phrase_for(filed_tok[metric], 'mark' if (mi + shift) % 2 == 0 else 'word')
        fact_items = []
        meta_items = []
        for j, bp in enumerate(blueprints):
            metric = bp['metric']
            if bp['wording'] == 'guarantee_claim':
                word_cue = G_CUES[(state['g'] + shift) % len(G_CUES)]
                state['g'] += 1
            else:
                word_cue = N_CUES[(state['neu'] + shift) % len(N_CUES)]
                state['neu'] += 1
            if bp['legend'] == 'attached':
                legend_cue = AT_CUES[(state['at'] + shift) % len(AT_CUES)]
                state['at'] += 1
            else:
                legend_cue = MS_CUES[(state['ms'] + shift) % len(MS_CUES)]
                state['ms'] += 1
            if (state['item'] + shift) % 2 == 1:
                metric_cue = ALT[metric]
            else:
                metric_cue = PRIMARY[metric]
            state['item'] += 1
            if bp['rel'] == 'match':
                item_phrase = filed_phrase[metric]
            else:
                filed_style = 'mark' if filed_phrase[metric].endswith('%') else 'word'
                item_style = 'word' if filed_style == 'mark' else 'mark'
                item_phrase = phrase_for(stated[j][1], item_style)
            fact_items.append({
                'item_id': idents[j],
                'metric': metric,
                'wording': bp['wording'],
                'legend': bp['legend'],
                'data_age_days': ages[j],
            })
            meta_items.append({
                'h': stated[j][0],
                'token': stated[j][1],
                'phrase': item_phrase,
                'metric_cue': metric_cue,
                'word_cue': word_cue,
                'legend_cue': legend_cue,
            })
        rows.append({
            'id': f'v-t66-{i:02d}',
            'sample_no': 66,
            'style': style,
            'facts': {
                'fund_name': fund,
                'document_type': doc_type,
                'max_data_age_days': max_age,
                'items': fact_items,
            },
            'meta': {
                'doc_cue': doc_cue,
                'reviewer': draw.choice(REVIEWERS),
                'firm': draw.choice(FIRMS),
                'channel': draw.choice(CHANNELS),
                'filed_h': filed_h,
                'filed_token': filed_tok,
                'filed_phrase': filed_phrase,
                'file_order': file_order,
                'items': meta_items,
            },
        })
    return rows


def render(row):
    style = row['style']
    facts = row['facts']
    meta = row['meta']
    filed_lines = []
    for metric in meta['file_order']:
        filed_lines.append(FILED_TMPL[style].format(
            cue=PRIMARY[metric], phrase=meta['filed_phrase'][metric]))
    item_lines = []
    for it, im in zip(facts['items'], meta['items']):
        shown = 'the ' + im['metric_cue'] + ' at ' + im['phrase']
        item_lines.append(ITEM_TMPL[style].format(
            ident=it['item_id'], shown=shown, w=im['word_cue'],
            g=im['legend_cue'], a=str(it['data_age_days'])))
    sections = {
        'intro': INTROS[style],
        'office': OFFICES[style].format(
            firm=meta['firm'], reviewer=meta['reviewer'], channel=meta['channel']),
        'bridge': BRIDGES[style],
        'fund': FUND_LINES[style] + NL + facts['fund_name'],
        'doc': DOC_LINES[style].format(cue=meta['doc_cue']),
        'policy': POLICIES[style].format(age=facts['max_data_age_days']),
        'shelf': SHELF_LEAD[style] + NL + NL.join(filed_lines),
        'draft': DRAFT_LEAD[style] + NL + NL.join(item_lines),
        'close': CLOSES[style],
    }
    chunks = [HEADERS[style]]
    for key in ORDERS[style]:
        chunks.append(sections[key])
    return (NL + NL).join(chunks)


def expect_map(row):
    facts = row['facts']
    meta = row['meta']
    exp = {}

    def bump(p):
        exp[p] = exp.get(p, 0) + 1

    bump(facts['fund_name'])
    bump(meta['doc_cue'])
    bump(str(facts['max_data_age_days']))
    for metric in METRICS:
        bump(PRIMARY[metric])
        bump(meta['filed_phrase'][metric])
    for it, im in zip(facts['items'], meta['items']):
        bump(it['item_id'])
        bump(str(it['data_age_days']))
        bump(im['metric_cue'])
        bump(im['phrase'])
        bump(im['word_cue'])
        bump(im['legend_cue'])
    return exp


def validate_text(row, text):
    if QUOTE in text or chr(92) in text:
        die('bad char')
    if count_phrase(text, 'regulatory compliance review') < 1:
        die('task phrase')
    exp = expect_map(row)
    for phrase, want in exp.items():
        got = count_phrase(text, phrase)
        if got != want:
            die('count')
    for cue in ALL_CUES:
        if cue not in exp and count_phrase(text, cue) != 0:
            die('extra cue')
    for it in row['facts']['items']:
        if it['item_id'].strip() == '' or row['facts']['fund_name'].strip() == '':
            die('blank')


def emit(row, text):
    facts = row['facts']
    meta = row['meta']
    bits = []
    for it, im in zip(facts['items'], meta['items']):
        bits.append(
            '{'
            + QUOTE + 'item_id' + QUOTE + ': ' + json.dumps(it['item_id'])
            + ', ' + QUOTE + 'metric' + QUOTE + ': ' + json.dumps(it['metric'])
            + ', ' + QUOTE + 'stated_value' + QUOTE + ': ' + im['token']
            + ', ' + QUOTE + 'wording' + QUOTE + ': ' + json.dumps(it['wording'])
            + ', ' + QUOTE + 'legend' + QUOTE + ': ' + json.dumps(it['legend'])
            + ', ' + QUOTE + 'data_age_days' + QUOTE + ': ' + str(it['data_age_days'])
            + '}'
        )
    facts_out = (
        '{'
        + QUOTE + 'fund_name' + QUOTE + ': ' + json.dumps(facts['fund_name'])
        + ', ' + QUOTE + 'document_type' + QUOTE + ': ' + json.dumps(facts['document_type'])
        + ', ' + QUOTE + 'max_data_age_days' + QUOTE + ': ' + str(facts['max_data_age_days'])
        + ', ' + QUOTE + 'filed_expense_ratio' + QUOTE + ': ' + meta['filed_token']['expense_ratio']
        + ', ' + QUOTE + 'filed_return_1y' + QUOTE + ': ' + meta['filed_token']['return_1y']
        + ', ' + QUOTE + 'filed_return_5y' + QUOTE + ': ' + meta['filed_token']['return_5y']
        + ', ' + QUOTE + 'filed_return_10y' + QUOTE + ': ' + meta['filed_token']['return_10y']
        + ', ' + QUOTE + 'items' + QUOTE + ': [' + ', '.join(bits) + ']}'
    )
    return (
        '{'
        + QUOTE + 'id' + QUOTE + ': ' + json.dumps(row['id'])
        + ', ' + QUOTE + 'sample_no' + QUOTE + ': ' + str(row['sample_no'])
        + ', ' + QUOTE + 'input' + QUOTE + ': ' + json.dumps(text)
        + ', ' + QUOTE + 'facts' + QUOTE + ': ' + facts_out
        + '}'
    )


def validate_obj(line, obj, row):
    if list(obj.keys()) != ['id', 'sample_no', 'input', 'facts']:
        die('top keys')
    if 'expected' in obj or 'expected' in obj['facts']:
        die('expected')
    if obj['id'] != row['id'] or obj['sample_no'] != 66:
        die('identity')
    if obj['input'] != render(row):
        die('input')
    facts = obj['facts']
    if list(facts.keys()) != FACT_KEYS:
        die('fact keys')
    if facts['fund_name'] != row['facts']['fund_name']:
        die('fund json')
    if facts['document_type'] != row['facts']['document_type']:
        die('doc json')
    if facts['document_type'] not in ('offering_document', 'marketing_material'):
        die('doc enum')
    if type(facts['max_data_age_days']) is not int:
        die('max type')
    if facts['max_data_age_days'] != row['facts']['max_data_age_days']:
        die('max json')
    for metric, key in FILED_KEY.items():
        if type(facts[key]) is not float:
            die('filed type')
        needle = QUOTE + key + QUOTE + ': ' + row['meta']['filed_token'][metric]
        if needle not in line:
            die('filed token')
    if len(facts['items']) != len(row['facts']['items']):
        die('item n')
    for got, src, im in zip(facts['items'], row['facts']['items'], row['meta']['items']):
        if list(got.keys()) != ITEM_KEYS:
            die('item keys')
        if got['item_id'] != src['item_id'] or got['metric'] != src['metric']:
            die('item body')
        if got['wording'] != src['wording'] or got['legend'] != src['legend']:
            die('item flag')
        if got['data_age_days'] != src['data_age_days'] or type(got['data_age_days']) is not int:
            die('item age')
        if type(got['stated_value']) is not float:
            die('stated type')
        if got['metric'] not in METRICS:
            die('metric enum')
        if got['wording'] not in ('guarantee_claim', 'neutral'):
            die('word enum')
        if got['legend'] not in ('attached', 'missing'):
            die('legend enum')
        needle = QUOTE + 'stated_value' + QUOTE + ': ' + im['token']
        if needle not in line:
            die('stated token')
        if got['item_id'].strip() == '':
            die('empty id')
    if facts['fund_name'].strip() == '':
        die('empty fund')


def id_ok(value):
    if not value.startswith('v-'):
        return False
    body = value[2:]
    if not (1 <= len(body) <= 40):
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def fold(text):
    return ' '.join(text.casefold().split())


def skeleton(text):
    parts = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            parts.append('0')
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            parts.append(' ')
        else:
            parts.append(text[i])
            i += 1
    return ''.join(parts).strip()


def check_set(rows, n):
    if n < 2:
        return
    docs = set()
    metrics = set()
    words = set()
    legends = set()
    neg = over = under = equal = match = mismatch = False
    for row in rows:
        facts = row['facts']
        meta = row['meta']
        docs.add(facts['document_type'])
        mx = facts['max_data_age_days']
        for h in meta['filed_h'].values():
            if h < 0:
                neg = True
        for it, im in zip(facts['items'], meta['items']):
            metrics.add(it['metric'])
            words.add(it['wording'])
            legends.add(it['legend'])
            if im['h'] < 0:
                neg = True
            if im['h'] == meta['filed_h'][it['metric']]:
                match = True
            else:
                mismatch = True
            if it['data_age_days'] > mx:
                over = True
            elif it['data_age_days'] < mx:
                under = True
            else:
                equal = True
    if len(docs) < 2 or words != {'guarantee_claim', 'neutral'} or legends != {'attached', 'missing'}:
        die('enum cover')
    if metrics != set(METRICS):
        die('metric cover')
    if n >= 10 and not (neg and over and under and equal and match and mismatch):
        die('edge cover')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    n = args.per_task
    if n < 1:
        die('count')
    assert_lists()
    rows = build_all(args.seed, n)
    check_set(rows, n)
    seen = set()
    seen_ids = set()
    sk_counts = {}
    for row in rows:
        if not id_ok(row['id']) or row['id'] in seen_ids:
            die('bad id')
        seen_ids.add(row['id'])
        text = render(row)
        validate_text(row, text)
        line = emit(row, text)
        obj = json.loads(line)
        validate_obj(line, obj, row)
        folded = fold(text)
        if folded in seen:
            die('duplicate')
        seen.add(folded)
        sk = skeleton(text)
        sk_counts[sk] = sk_counts.get(sk, 0) + 1
        sys.stdout.write(line + NL)
    if n >= 2 and max(sk_counts.values()) * 2 > n:
        die('variety')


if __name__ == '__main__':
    main()
