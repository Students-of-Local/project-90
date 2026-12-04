'''Blind validation cases for fund offering and marketing reviews.'''
import argparse
import hashlib
import json
import sys

NL = chr(10)

MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]
PLACES = [
    'Calder Bay', 'Hollis Bend', 'Marren Port', 'Ostler Ridge', 'Vesper Glen',
    'Quinlan Reach', 'Bramble Ford', 'Yarrow Mesa', 'Pellam Cove', 'Sable Crossing',
]
STRATS = [
    'Credit', 'Duration', 'Municipal', 'Event', 'Asset',
    'Macro', 'Convertible', 'Treasury', 'Equity', 'Special',
]
MARKS = [
    'Lantern', 'Keel', 'Orchard', 'Quarry', 'Sparrow',
    'Thistle', 'Umber', 'Vellum', 'Willow', 'Yarrow',
]
VEHICLES = [
    'Pool Book', 'Allocation Brief', 'Program Notes', 'Vehicle Summary',
    'Opportunity Writeup', 'Portfolio Circular', 'Strategy Packet',
    'Investor Circular', 'Capital Summary', 'Holdings Update',
]
PEOPLE = [
    'Marisol Trent', 'Evan Cho', 'Priya Nandak', 'Owen Blake', 'Celia Voss',
    'Jonah Adler', 'Ruthie Pell', 'Samir Quinn', 'Helena Frost', 'Chris Daley',
]
FILLERS = [
    'Figures use the vehicle ledger.',
    'Dates follow the sponsor calendar.',
    'Headings follow the print order.',
    'Staff left the original headings in place.',
    'The desk kept the bound order.',
]
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'

CUES = {
    'net_performance_with_periods': [
        'net of fees',
        'after fees and expenses',
        '1-, 5- and 10-year returns',
    ],
    'gross_performance_only': [
        'gross of fees',
        'before fees and expenses',
        'gross returns only',
    ],
    'single_period_performance': [
        'best year only',
        'one-year return only',
        'single quarter shown',
    ],
    'guarantee_language': [
        'guaranteed',
        'risk-free',
        'cannot lose',
    ],
    'sourced_claim': [
        'Source:',
        'source and date cited',
    ],
    'unsourced_claim': [
        '#1',
        'top-ranked',
        'best-performing',
        'no source cited',
    ],
    'hypothetical_projection': [
        'hypothetical',
        'projected return',
        'back-tested',
    ],
    'testimonial_disclosed': [
        'testimonial with disclosure',
        'compensation and client status disclosed',
    ],
    'testimonial_undisclosed': [
        'client quote, compensation not disclosed',
    ],
    'risk_balanced': [
        'may lose money',
        'loss of principal',
        'risks include',
    ],
    'risk_downplayed': [
        'low risk',
        'safe',
        'no downside',
    ],
    'fees_complete': [
        'all fees listed',
        'management fee, performance fee and expenses',
    ],
    'fees_incomplete': [
        'management fee only',
        'performance fee not mentioned',
        'expenses omitted',
    ],
    'legend_present': [
        'not registered under the Securities Act',
        'eligibility legend shown',
    ],
    'legend_missing': [
        'no eligibility legend',
        'legend omitted',
        'no accredited investor legend',
    ],
    'section_present': [
        'section included',
        'present in document',
    ],
    'section_absent': [
        'missing',
        'not in document',
    ],
}

TYPE_CUES = {
    'offering_document': [
        'private placement memorandum',
        'offering memorandum',
        'prospectus',
        'term sheet',
        'subscription document',
    ],
    'marketing_material': [
        'fact sheet',
        'pitch deck',
        'brochure',
        'advertisement',
        'web page',
        'social media post',
        'investor email',
    ],
}

AUD_CUES = {
    'retail': [
        'general public',
        'retail investors',
        'individual investors',
    ],
    'qualified_investors': [
        'accredited investors',
        'qualified purchasers',
        'institutional investors',
    ],
}

AUD_SENT = {
    'retail': [
        ('general public', [
            'The writing is aimed at the general public.',
            'Distribution covers the general public in {place}.',
        ]),
        ('retail investors', [
            'The writing is aimed at retail investors.',
            'The list is retail investors who already hold accounts.',
        ]),
        ('individual investors', [
            'The writing is aimed at individual investors.',
            'Copies go to individual investors on the direct list.',
        ]),
    ],
    'qualified_investors': [
        ('accredited investors', [
            'Circulation is limited to accredited investors.',
            'Recipients must be accredited investors.',
        ]),
        ('qualified purchasers', [
            'Sales are confined to qualified purchasers.',
            'Each recipient is among qualified purchasers.',
        ]),
        ('institutional investors', [
            'The list is institutional investors.',
            'It is sent to institutional investors at pensions and endowments.',
        ]),
    ],
}

TYPE_SENT = {
    'private placement memorandum': [
        'Counsel bound this private placement memorandum for the close.',
        'This private placement memorandum is the long-form book.',
    ],
    'offering memorandum': [
        'The enclosed offering memorandum sets the terms.',
        'This offering memorandum is the long-form book.',
    ],
    'prospectus': [
        'Regulators have this prospectus on file.',
        'This prospectus is the statutory booklet.',
    ],
    'term sheet': [
        'The grid is the term sheet circulated by the sponsor.',
        'Parties initialed this term sheet ahead of the long form.',
    ],
    'subscription document': [
        'This subscription document is the signature booklet.',
        'The signer completes this subscription document.',
    ],
    'fact sheet': [
        'This fact sheet is the short leave-behind.',
        'The handout is the fact sheet for the month.',
    ],
    'pitch deck': [
        'This pitch deck is the meeting book.',
        'The room book is the pitch deck for the visit.',
    ],
    'brochure': [
        'This brochure is the printed handout.',
        'The mailer is the brochure for the campaign.',
    ],
    'advertisement': [
        'This advertisement is the paid print placement.',
        'The newspaper unit is this advertisement.',
    ],
    'web page': [
        'This web page is the public product screen.',
        'The product screen is this web page.',
    ],
    'social media post': [
        'This social media post is the campaign unit.',
        'The campaign unit is this social media post.',
    ],
    'investor email': [
        'This investor email is the outreach note.',
        'The outreach note is this investor email.',
    ],
}

VARIANTS = {
    'net_performance_with_periods': [
        'Reported results are net of fees and include 1-, 5- and 10-year returns of {a}%, {b}% and {c}%.',
        'Performance is stated after fees and expenses, with 1-, 5- and 10-year returns of {a}%, {b}% and {c}%.',
    ],
    'gross_performance_only': [
        'Displayed results are gross of fees and are gross returns only, printed as {a}%.',
        'The only performance column is before fees and expenses and reads {a}%.',
    ],
    'single_period_performance': [
        'Highlight shows the best year only, at {a}%.',
        'The sheet gives the one-year return only, at {a}%.',
        'Readers are given a single quarter shown, at {a}%.',
    ],
    'guarantee_language': [
        'The banner states the outcome is guaranteed if holders stay through the harvest.',
        'Wording on the banner says the product is risk-free for the stated horizon.',
        'The banner tells readers they cannot lose on the stated horizon.',
    ],
    'sourced_claim': [
        'Source: Pellam Independent Survey, {month} {day}, {year}.',
        'The comparison is source and date cited beside the chart in {month} {year}.',
    ],
    'unsourced_claim': [
        'The banner ranks the vehicle #1 and best-performing, with no source cited, in the {year} materials.',
        'Copy calls the vehicle top-ranked with no source cited in the {year} materials.',
    ],
    'hypothetical_projection': [
        'The path drawn is hypothetical and back-tested, illustrated at {a}% on the sponsor model.',
        'A footnote states a projected return of {a}% on the sponsor model.',
    ],
    'testimonial_disclosed': [
        'The block is a testimonial with disclosure naming the payment and the writer.',
        'Under the quotation, compensation and client status disclosed for the reader.',
    ],
    'testimonial_undisclosed': [
        'Beside the portrait sits a client quote, compensation not disclosed, from a {year} dinner.',
        'The margin holds a client quote, compensation not disclosed, attributed to a treasurer in {year}.',
    ],
    'risk_balanced': [
        'Readers may lose money. The risks include default and thin markets, and loss of principal is explained. A stress path was {signed}%.',
        'The passage says holders may lose money and that loss of principal is possible. The risks include rate shocks. Sample move: {signed}%.',
    ],
    'risk_downplayed': [
        'The opener describes the pool as low risk and safe, with no downside, over the last stretch.',
        'Language in the opener says there is no downside and that the pool is low risk and safe over a calm stretch.',
    ],
    'fees_complete': [
        'The schedule has all fees listed, namely management fee, performance fee and expenses. Management is {a}% and the performance share is {b}%.',
        'Charges show management fee, performance fee and expenses, so all fees listed. Rates are {a}% and {b}%.',
    ],
    'fees_incomplete': [
        'The schedule shows the management fee only at {a}%. The performance fee not mentioned. Operating expenses omitted.',
        'A reader sees the management fee only at {a}%. Also, the performance fee not mentioned and expenses omitted.',
    ],
    'legend_present': [
        'The notice says not registered under the Securities Act. An eligibility legend shown under the signature block.',
        'An eligibility legend shown here quotes the line not registered under the Securities Act.',
    ],
    'legend_missing': [
        'The control line says no eligibility legend, the legend omitted, and no accredited investor legend.',
        'Proof note: legend omitted. Staff wrote no eligibility legend and no accredited investor legend.',
    ],
    'section_present': [
        'The binder log says this part is present in document and is section included. Page count {b}.',
        'Catalog entry: section included. Status present in document. Pages: {b}.',
    ],
    'section_absent': [
        'The binder log says this part is missing and not in document. Page count {b}.',
        'Catalog entry: missing. Status not in document. Pages: {b}.',
    ],
}

SPECS = [
    {
        'kind': 'ppm',
        'document_type': 'offering_document',
        'type_cue': 'private placement memorandum',
        'audience': 'qualified_investors',
        'pairs': [
            ('Fee Table', 'fees_complete'),
            ('Risk Factors', 'risk_balanced'),
            ('Model Path', 'hypothetical_projection'),
            ('Back Cover Notice', 'legend_present'),
            ('Checklist: Soft Dollars', 'section_absent'),
            ('Opening Claim', 'guarantee_language'),
        ],
    },
    {
        'kind': 'fact',
        'document_type': 'marketing_material',
        'type_cue': 'fact sheet',
        'audience': 'retail',
        'pairs': [
            ('Panel Returns', 'net_performance_with_periods'),
            ('Panel Promise', 'guarantee_language'),
            ('Panel Rank', 'unsourced_claim'),
            ('Panel Tone', 'risk_downplayed'),
            ('Panel Window', 'single_period_performance'),
        ],
    },
    {
        'kind': 'term',
        'document_type': 'offering_document',
        'type_cue': 'term sheet',
        'audience': 'qualified_investors',
        'pairs': [
            ('Economics', 'fees_incomplete'),
            ('Risk Caption', 'risk_downplayed'),
            ('Performance Cell', 'single_period_performance'),
            ('Legend Row', 'legend_missing'),
            ('Checklist: Side Letters', 'section_present'),
        ],
    },
    {
        'kind': 'pitch',
        'document_type': 'marketing_material',
        'type_cue': 'pitch deck',
        'audience': 'qualified_investors',
        'pairs': [
            ('Frame Returns', 'gross_performance_only'),
            ('Frame Citation', 'sourced_claim'),
            ('Frame Quote', 'testimonial_disclosed'),
            ('Frame Costs', 'fees_incomplete'),
            ('Frame Model', 'hypothetical_projection'),
            ('Frame Footer', 'legend_missing'),
        ],
    },
    {
        'kind': 'prosp',
        'document_type': 'offering_document',
        'type_cue': 'prospectus',
        'audience': 'retail',
        'pairs': [
            ('Item 4 Performance', 'net_performance_with_periods'),
            ('Item 7 Citations', 'sourced_claim'),
            ('Item 9 Principal Hazards', 'risk_balanced'),
            ('Item 11 Charges', 'fees_complete'),
            ('Item 13 Cover Notice', 'legend_present'),
            ('Item 15 Endorsement', 'testimonial_disclosed'),
        ],
    },
    {
        'kind': 'broch',
        'document_type': 'marketing_material',
        'type_cue': 'brochure',
        'audience': 'retail',
        'pairs': [
            ('Flap Window', 'single_period_performance'),
            ('Flap Promise', 'guarantee_language'),
            ('Flap Quote', 'testimonial_undisclosed'),
            ('Flap Hazards', 'risk_balanced'),
            ('Flap Charges', 'fees_complete'),
            ('Flap Notice', 'legend_present'),
        ],
    },
    {
        'kind': 'sub',
        'document_type': 'offering_document',
        'type_cue': 'subscription document',
        'audience': 'qualified_investors',
        'pairs': [
            ('Checklist: Transfer Limits', 'section_present'),
            ('Signature Notice', 'legend_present'),
            ('Schedule of Charges', 'fees_complete'),
            ('Hazard Acknowledgement', 'risk_balanced'),
            ('Ranking Box', 'unsourced_claim'),
        ],
    },
    {
        'kind': 'email',
        'document_type': 'marketing_material',
        'type_cue': 'investor email',
        'audience': 'qualified_investors',
        'pairs': [
            ('Opening', 'gross_performance_only'),
            ('Record Line', 'single_period_performance'),
            ('Client Lines', 'testimonial_undisclosed'),
            ('Footnote Rank', 'sourced_claim'),
            ('Cost Lines', 'fees_incomplete'),
            ('Hazard Lines', 'risk_balanced'),
        ],
    },
    {
        'kind': 'om',
        'document_type': 'offering_document',
        'type_cue': 'offering memorandum',
        'audience': 'retail',
        'pairs': [
            ('Track Record', 'gross_performance_only'),
            ('Illustration', 'hypothetical_projection'),
            ('Client Letter', 'testimonial_undisclosed'),
            ('Cost Note', 'fees_incomplete'),
            ('Hazard Summary', 'risk_downplayed'),
            ('Distribution Mark', 'legend_missing'),
        ],
    },
    {
        'kind': 'promo',
        'document_type': 'marketing_material',
        'type_cue': None,
        'audience': 'retail',
        'pairs': [
            ('Block Returns', 'net_performance_with_periods'),
            ('Block Rank', 'unsourced_claim'),
            ('Block Model', 'hypothetical_projection'),
            ('Block Quote', 'testimonial_disclosed'),
            ('Block Fine Print', 'legend_missing'),
            ('Block Gap', 'section_absent'),
            ('Block Tone', 'risk_downplayed'),
        ],
    },
]

PROMO_CUES = ['advertisement', 'web page', 'social media post']
PROMO_KIND = {
    'advertisement': 'ad',
    'web page': 'web',
    'social media post': 'social',
}


def draw(seed, n, lo, hi):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    span = hi - lo + 1
    return lo + (int.from_bytes(digest[:8], 'big') % span)


def letter_code(i):
    n = i + 1
    code = ''
    while n > 0:
        n -= 1
        code = LETTERS[n % len(LETTERS)] + code
        n = n // len(LETTERS)
    return code


def fmt_money(n):
    return '$' + format(n, ',')


def slug(title):
    out = []
    prev_dash = False
    for ch in title.lower():
        if ch.isalnum():
            out.append(ch)
            prev_dash = False
        elif ch == ' ' or ch == '-':
            if out and not prev_dash:
                out.append('-')
                prev_dash = True
    if out and out[-1] == '-':
        out.pop()
    return ''.join(out)


def feat_text(num, feature):
    a = num(2, 18)
    b = num(2, 20)
    c = num(2, 16)
    mag = num(1, 12)
    neg = num(0, 1)
    month = MONTHS[num(0, 11)]
    day = num(1, 28)
    year = num(2014, 2026)
    which = num(0, 2)
    signed = '-' + str(mag) if neg == 1 else str(mag)
    variants = VARIANTS[feature]
    template = variants[which % len(variants)]
    return template.format(
        a=a, b=b, c=c, signed=signed, month=month, day=day, year=year,
    )


def neutral(num, month):
    page = num(2, 40)
    amt = fmt_money(num(25, 900) * 10000)
    count = num(2, 18)
    which = num(0, 5)
    options = [
        'The print shop kept this heading.',
        'Figures in the line come from the sponsor ledger.',
        'The block was set in ' + month + '.',
        'Account staff tied the block to page ' + str(page) + '.',
        'The amount beside the block is ' + amt + '.',
        'Readers see ' + str(count) + ' lines in the block.',
    ]
    return options[which]


def shuffle(num, pairs):
    arr = list(pairs)
    k = len(arr) - 1
    while k > 0:
        j = num(0, k)
        arr[k], arr[j] = arr[j], arr[k]
        k -= 1
    return arr


def join_blocks(blocks):
    return (NL + NL).join(blocks)


def render_ppm(c, blocks):
    parts = [
        c['firm'],
        c['place'] + ' Office',
        '',
        'The closing desk set ' + c['when'] + ' as the book date and penciled commitments of ' + c['amount'] + '. ' + c['filler'],
        '',
        c['title'],
        '',
        c['aud'] + ' ' + c['typ'],
        '',
        join_blocks(blocks),
    ]
    return NL.join(parts)


def render_term(c, blocks):
    parts = [
        'SPONSOR GRID',
        c['firm'],
        'Seat: ' + c['place'],
        'Initial date ' + c['when'],
        'Round size ' + c['amount'],
        '',
        c['typ'],
        '',
        'Eligible holders',
        c['aud'],
        '',
        'Vehicle name',
        c['title'],
        '',
        c['filler'],
        '',
        join_blocks(blocks),
    ]
    return NL.join(parts)


def render_prosp(c, blocks):
    parts = [
        'STATUTORY BOOKLET',
        'File date ' + c['when'],
        'Series size ' + c['amount'],
        c['typ'],
        c['aud'],
        '',
        'Cover heading',
        c['title'],
        '',
        'Prepared by ' + c['firm'] + ' in ' + c['place'] + '. ' + c['filler'],
        '',
        join_blocks(blocks),
    ]
    return NL.join(parts)


def render_sub(c, blocks):
    parts = [
        'SIGN HERE FIRST',
        'Name of signer: ' + c['person'],
        'Commitment ' + c['amount'],
        'Date ' + c['when'],
        '',
        join_blocks(blocks),
        '',
        'The bound name on the last leaf:',
        c['title'],
        '',
        'Who may sign',
        c['aud'],
        '',
        c['typ'],
        '',
        'Packet from ' + c['firm'] + ', ' + c['place'] + '. ' + c['filler'],
    ]
    return NL.join(parts)


def render_om(c, blocks):
    parts = [
        'PRINT ROOM COPY',
        c['firm'],
        c['place'],
        'Run ' + c['when'],
        'Account size ' + c['amount'],
        c['filler'],
        '',
        join_blocks(blocks),
        '',
        'The name on the spine:',
        c['title'],
        '',
        'Who reads it',
        c['aud'],
        '',
        c['typ'],
    ]
    return NL.join(parts)


def render_fact(c, blocks):
    mid = len(blocks) // 2
    if mid < 1:
        mid = len(blocks)
    left = join_blocks(blocks[:mid])
    right = join_blocks(blocks[mid:])
    parts = [
        'LEFT PANEL',
        left,
        '',
        'CENTER MASTHEAD',
        c['title'],
        'Issue ' + c['when'],
        'Assets ' + c['amount'],
        c['typ'],
        c['filler'],
        'Shop ' + c['firm'] + ', ' + c['place'],
        '',
        'RIGHT PANEL',
        right,
        '',
        'BOTTOM BAND',
        c['aud'],
    ]
    return NL.join(parts)


def render_pitch(c, blocks):
    parts = [
        'ROOM AGENDA',
        'Host ' + c['firm'],
        'Boardroom ' + c['place'],
        'Visit ' + c['when'],
        'Pipeline ' + c['amount'],
        c['typ'],
        c['filler'],
        '',
    ]
    idx = 1
    for block in blocks:
        parts.append('Stop ' + str(idx))
        parts.append(block)
        parts.append('')
        idx += 1
    parts.append('Spoken title')
    parts.append(c['title'])
    parts.append('')
    parts.append('Who sits in the room')
    parts.append(c['aud'])
    return NL.join(parts)


def render_broch(c, blocks):
    parts = [
        'OUTSIDE FRONT',
        c['title'],
        c['typ'],
        c['firm'],
        c['place'],
        '',
        'OUTSIDE BACK',
        'Phone desk',
        c['aud'],
        'Print date ' + c['when'],
        'Quantity value ' + c['amount'],
        c['filler'],
        '',
        'INSIDE SPREAD',
        join_blocks(blocks),
    ]
    return NL.join(parts)


def render_email(c, blocks):
    parts = [
        'From: ' + c['person'],
        'Org: ' + c['firm'],
        'Sent: ' + c['when'],
        'Subject: ' + c['title'],
        '',
        c['typ'],
        '',
        'Hello,',
        c['aud'],
        'I am writing from ' + c['place'] + '. The figure in the books is ' + c['amount'] + '. ' + c['filler'],
        '',
        join_blocks(blocks),
        '',
        'Regards,',
        c['person'],
    ]
    return NL.join(parts)


def render_ad(c, blocks):
    parts = [
        'PAID NEWSPAPER PLACEMENT',
        c['firm'] + ' of ' + c['place'],
        'Run ' + c['when'],
        'Spend ' + c['amount'],
        c['typ'],
        c['filler'],
        '',
        'HEADLINE',
        c['title'],
        '',
        'COPY',
        join_blocks(blocks),
        '',
        'FINE PRINT LINE',
        c['aud'],
    ]
    return NL.join(parts)


def render_web(c, blocks):
    parts = [
        'PRODUCT SCREEN',
        'Updated ' + c['when'],
        'Path slug ' + slug(c['title']),
        c['typ'],
        '',
        c['title'],
        '',
        'Shown when the visitor is in this group:',
        c['aud'],
        '',
        join_blocks(blocks),
        '',
        'Operator ' + c['firm'] + ', ' + c['place'] + '. Book figure ' + c['amount'] + '. ' + c['filler'],
    ]
    return NL.join(parts)


def render_social(c, blocks):
    parts = [
        'CAMPAIGN UNIT',
        'Posted ' + c['when'],
        c['firm'],
        c['typ'],
        '',
        c['title'],
        '',
        c['aud'],
        '',
        join_blocks(blocks),
        '',
        'Desk ' + c['place'] + '. Spend ' + c['amount'] + '. ' + c['filler'],
    ]
    return NL.join(parts)


RENDER = {
    'ppm': render_ppm,
    'term': render_term,
    'prosp': render_prosp,
    'sub': render_sub,
    'om': render_om,
    'fact': render_fact,
    'pitch': render_pitch,
    'broch': render_broch,
    'email': render_email,
    'ad': render_ad,
    'web': render_web,
    'social': render_social,
}


def build(seed, i):
    k = [0]

    def num(lo, hi):
        n = i * 10000 + k[0]
        k[0] += 1
        return draw(seed, n, lo, hi)

    spec = SPECS[i % len(SPECS)]
    place = PLACES[num(0, len(PLACES) - 1)]
    strat = STRATS[num(0, len(STRATS) - 1)]
    vehicle = VEHICLES[num(0, len(VEHICLES) - 1)]
    person = PEOPLE[num(0, len(PEOPLE) - 1)]
    month = MONTHS[num(0, 11)]
    day = num(1, 28)
    year = num(2014, 2026)
    amount = fmt_money(num(250, 8000) * 1000)
    filler = FILLERS[num(0, len(FILLERS) - 1)]
    audience = spec['audience']
    aud_options = AUD_SENT[audience]
    aud_variants = aud_options[num(0, len(aud_options) - 1)][1]
    aud = aud_variants[num(0, len(aud_variants) - 1)].format(place=place)
    if spec['type_cue'] is None:
        type_cue = PROMO_CUES[num(0, len(PROMO_CUES) - 1)]
        kind = PROMO_KIND[type_cue]
    else:
        type_cue = spec['type_cue']
        kind = spec['kind']
    typ_options = TYPE_SENT[type_cue]
    typ = typ_options[num(0, len(typ_options) - 1)]
    title = place + ' ' + strat + ' ' + MARKS[i % len(MARKS)] + ' ' + letter_code(i) + ' ' + vehicle
    ordered = shuffle(num, spec['pairs'])
    blocks = []
    items = []
    for ref, feature in ordered:
        line = feat_text(num, feature)
        note = neutral(num, month)
        if num(0, 1) == 0:
            body = line + NL + note
        else:
            body = note + NL + line
        blocks.append(ref + NL + body)
        items.append({'ref': ref, 'feature': feature})
    ctx = {
        'firm': place + ' Capital',
        'place': place,
        'person': person,
        'when': month + ' ' + str(day) + ', ' + str(year),
        'amount': amount,
        'filler': filler,
        'title': title,
        'aud': aud,
        'typ': typ,
    }
    text = RENDER[kind](ctx, blocks)
    return {
        'id': 'v-t66-' + str(i).zfill(2),
        'sample_no': 66,
        'input': text,
        'facts': {
            'document_title': title,
            'document_type': spec['document_type'],
            'audience': audience,
            'items': items,
        },
    }


def bounded_count(text, phrase):
    count = 0
    start = 0
    plen = len(phrase)
    limit = len(text)
    while start <= limit - plen:
        i = text.find(phrase, start)
        if i < 0:
            break
        before_ok = i == 0 or not text[i - 1].isalnum()
        j = i + plen
        after_ok = j == limit or not text[j].isalnum()
        if before_ok and after_ok:
            count += 1
        start = i + 1
    return count


def any_cue(text, cues):
    for cue in cues:
        if bounded_count(text, cue):
            return True
    return False


def wording_key(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append('0')
                in_digits = True
            in_space = False
        elif ch.isspace():
            in_digits = False
            if not in_space:
                out.append(' ')
                in_space = True
        else:
            in_digits = False
            in_space = False
            out.append(ch)
    return ''.join(out).strip()


def valid_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def check(rows):
    if not rows:
        return ''
    seen_id = {}
    seen_input = {}
    seen_word = {}
    types = {}
    auds = {}
    for row in rows:
        if set(row.keys()) != set(['id', 'sample_no', 'input', 'facts']):
            return 'row keys'
        if row['sample_no'] != 66 or not isinstance(row['sample_no'], int):
            return 'sample_no'
        if not valid_id(row['id']) or row['id'] in seen_id:
            return 'id'
        seen_id[row['id']] = True
        text = row['input']
        if not isinstance(text, str) or text.strip() == '':
            return 'input'
        folded = ' '.join(text.lower().split())
        if folded in seen_input:
            return 'duplicate input'
        seen_input[folded] = True
        word = wording_key(text)
        seen_word[word] = seen_word.get(word, 0) + 1
        lowered = text.lower()
        if 'draft' in lowered or 'for review' in lowered:
            return 'banned wording'
        facts = row['facts']
        if set(facts.keys()) != set(['document_title', 'document_type', 'audience', 'items']):
            return 'facts keys'
        title = facts['document_title']
        if not isinstance(title, str) or title.strip() == '' or title != title.strip():
            return 'title'
        if chr(34) in title or chr(39) in title:
            return 'title quotes'
        if facts['document_type'] not in TYPE_CUES or facts['audience'] not in AUD_CUES:
            return 'enum'
        types[facts['document_type']] = True
        auds[facts['audience']] = True
        if bounded_count(text, title) < 1:
            return 'title missing'
        if not any_cue(text, TYPE_CUES[facts['document_type']]):
            return 'type cue'
        for dtype, cues in TYPE_CUES.items():
            if dtype != facts['document_type'] and any_cue(text, cues):
                return 'type clash'
        if not any_cue(text, AUD_CUES[facts['audience']]):
            return 'audience cue'
        for aud, cues in AUD_CUES.items():
            if aud != facts['audience'] and any_cue(text, cues):
                return 'audience clash'
        items = facts['items']
        if not isinstance(items, list) or not items:
            return 'items'
        used = {}
        refs = {}
        for item in items:
            if set(item.keys()) != set(['ref', 'feature']):
                return 'item keys'
            ref = item['ref']
            feature = item['feature']
            if not isinstance(ref, str) or ref.strip() == '' or ref != ref.strip():
                return 'ref'
            if ref.endswith(':') or ref.endswith('-') or ref in refs:
                return 'ref form'
            if feature not in CUES:
                return 'feature'
            refs[ref] = True
            used[feature] = True
            if bounded_count(text, ref) != 1:
                return 'ref count'
        for feature, cues in CUES.items():
            present = any_cue(text, cues)
            if present and feature not in used:
                return 'extra cue'
            if feature in used and not present:
                return 'missing cue'
        cursor = 0
        spans = []
        for item in items:
            loc = text.find(item['ref'], cursor)
            if loc < 0:
                return 'ref order'
            spans.append((loc, loc + len(item['ref']), item['feature']))
            cursor = loc + len(item['ref'])
        preamble = text[:spans[0][0]]
        for feature, cues in CUES.items():
            if any_cue(preamble, cues):
                return 'preamble cue'
        idx = 0
        while idx < len(spans):
            start = spans[idx][1]
            end = spans[idx + 1][0] if idx + 1 < len(spans) else len(text)
            chunk = text[start:end]
            feature = spans[idx][2]
            if not any_cue(chunk, CUES[feature]):
                return 'item cue'
            for other, cues in CUES.items():
                if other != feature and any_cue(chunk, cues):
                    return 'item clash'
            idx += 1
    if len(rows) >= 2 and (len(types) < 2 or len(auds) < 2):
        return 'enum coverage'
    if len(rows) >= 2:
        most = 0
        for count in seen_word.values():
            if count > most:
                most = count
        if most > len(rows) / 2.0:
            return 'wording'
    return ''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.stderr.write('per-task must be >= 0' + NL)
        sys.exit(2)
    rows = []
    i = 0
    while i < args.per_task:
        rows.append(build(args.seed, i))
        i += 1
    err = check(rows)
    if err:
        sys.stderr.write(err + NL)
        sys.exit(1)
    for row in rows:
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
