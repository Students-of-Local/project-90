import argparse
import datetime
import hashlib
import json


SAMPLE_NO = 1139
NL = chr(10)

METHODS = ['electronic transmission', 'hand delivery', 'mail']
METHOD_CUES = {
    'electronic transmission': ['transmitted', 'uploaded', 'sent electronically'],
    'hand delivery': ['delivered by hand', 'courier', 'hand delivered'],
    'mail': ['mailed', 'sent by mail', 'postal'],
}
CONFIRM_CUES = {
    'yes': ['receipt confirmed', 'confirmed received'],
    'no': ['no confirmation', 'pending receipt'],
}

PLACES = [
    'Harbor', 'Cedar', 'Milltown', 'Oakmont', 'Westbridge', 'Pinehollow',
    'Silvercreek', 'Lowland', 'Ashford', 'Brookside', 'Fairview', 'Larkspur',
    'Quarry', 'Elmwood', 'Dover', 'Maplewood', 'Ridgeway', 'Ironwood',
    'Clearwater', 'Highmeadow',
]
KINDS = [
    'Notes Quarterly', 'Civic Guide', 'Product Catalog', 'Parish Bulletin',
    'Market Circular', 'Annual Report', 'School Calendar', 'Menu Book',
    'Trail Map', 'Chamber Directory', 'Theater Program', 'Zoning Handbook',
    'Ferry Timetable', 'Spring Issue', 'Field Manual', 'Visitor Guide',
    'Recipe Binder', 'Choir Booklet', 'Garden Planner', 'Safety Manual',
]
PREFIXES = ['North', 'South', 'East', 'West', 'Upper', 'Lower', 'Fort', 'New', 'Old', 'Great']
VALLEYS = ['Valley', 'County', 'River', 'Hill', 'Shore', 'Prairie', 'Canyon', 'Meadow', 'Bridge', 'Harbor']
STEMS = [
    'Quillon', 'Lantern', 'Bramble', 'Sable', 'Copperline', 'Fieldstone',
    'Drydock', 'Halden', 'Marrow', 'Brightwater', 'Stonekiln', 'Amberline',
    'Frost', 'Vellum', 'Nimbus', 'Cobalt', 'Wren', 'Plover', 'Yarrow', 'Kindling',
]
TYPES = ['Press', 'Litho', 'Graphics', 'Printworks', 'Impressions', 'Imaging', 'Typesetting', 'Plateworks']
CONTACTS = [
    'Elena Voss', 'Marcus Hale', 'Priya Shah', 'Owen Briggs', 'Nadine Cho',
    'Carl Ibanez', 'Ruth Pell', 'Lewis Grant', 'June Okada', 'Paul Rennie',
    'Helen Cho', 'Rita Lang', 'Simon Peck', 'Clara Nguyen', 'Edwin Marsh',
    'Nora Feldman', 'Hugo Barrett', 'Lila Crowe', 'Peter Alm', 'Wanda Kerr',
]
HUES = [
    'crimson', 'ochre', 'violet', 'scarlet', 'maroon', 'teal', 'ivory', 'indigo',
    'olive', 'khaki', 'mauve', 'garnet', 'russet', 'cerulean', 'linen', 'coral',
    'peach', 'plum', 'taupe', 'denim',
]
STUDIOS = [
    'Composition Room B', 'Makeup Hall', 'East Wing Makeup Desk', 'Basement Camera Room',
    'Stripping Bench', 'Imposition Desk', 'Flat Storage Alcove', 'Day Shift Makeup',
    'Page Assembly Bench', 'Camera Back Room',
]
BANNERS = [
    'DESKTOP PUBLISHING TRAVELER', 'FILM AND PLATE RELEASE PACKET', 'MAKEUP DESK DAILY LOG',
    'PLATE SCHEDULE EXCERPT', 'OUTBOUND REGISTER', 'IMPOSITION TRAVELER',
    'SHIFT CHANGE NOTE', 'VENDOR PACKET COVER', 'JOB BAG SHEET', 'CAMERA PACKET',
]
EDGES = ['2024-02-29', '2025-01-01', '2026-12-31']
SECTION_KEYS = ['header', 'title', 'pub', 'specs', 'printer', 'date', 'method', 'confirm', 'contact', 'closer']
ORDERS = [
    ['header', 'title', 'pub', 'specs', 'printer', 'date', 'method', 'confirm', 'contact', 'closer'],
    ['date', 'method', 'printer', 'confirm', 'specs', 'title', 'pub', 'contact', 'closer', 'header'],
    ['printer', 'title', 'confirm', 'pub', 'specs', 'method', 'date', 'closer', 'contact', 'header'],
    ['method', 'title', 'date', 'printer', 'pub', 'specs', 'confirm', 'contact', 'closer', 'header'],
    ['confirm', 'printer', 'title', 'method', 'pub', 'date', 'specs', 'closer', 'contact', 'header'],
    ['specs', 'confirm', 'date', 'title', 'printer', 'pub', 'method', 'contact', 'closer', 'header'],
    ['title', 'method', 'confirm', 'date', 'pub', 'specs', 'printer', 'closer', 'contact', 'header'],
    ['date', 'title', 'printer', 'confirm', 'method', 'specs', 'pub', 'contact', 'closer', 'header'],
    ['printer', 'date', 'specs', 'method', 'title', 'pub', 'confirm', 'closer', 'contact', 'header'],
    ['method', 'confirm', 'printer', 'specs', 'pub', 'title', 'date', 'contact', 'closer', 'header'],
]
TITLE_LINES = [
    'Piece title: {title}',
    'Job name on the traveler: {title}',
    'Board heading reads {title}',
    'Imposition locked for {title}',
    'Copy of record name: {title}',
    'Galley slug: {title}',
    'Folder label on the film can: {title}',
    'Work order line 1 names {title}',
    'Schedule cell for the piece: {title}',
    'Register row for the piece: {title}',
]
PRINTER_LINES = [
    'Commercial printer: {name}',
    'Plate vendor on the purchase line: {name}',
    'Destination plant: {name}',
    'Ship the flats to {name}',
    'Account name at the printing plant: {name}',
    'Outside printer shop: {name}',
    'Receiving dock belongs to {name}',
    'Plates are burned at {name}',
    'Vendor block: {name}',
    'Plant named for the plate run: {name}',
]
DATE_LINES = [
    'Board date: {date}',
    'Left the studio on {date}',
    'Studio stamp {date}',
    'Dispatch day {date}',
    'Logged {date} on the traveler',
    'Jacket date {date}',
    'Schedule date {date}',
    'Release day {date}',
    'Entry date {date}',
    'Shift date {date}',
]
PUBS = [
    'File status: publication master, held for the plate run, not a reader proof.',
    'Desk copy note: publication master only, proofs stay in the drawer.',
    'Can label under the slug: publication master.',
    'Makeup desk flag: publication master for the plate crew.',
    'Archival line: publication master. Do not swap in the edited galley.',
    'Makeup flag: publication master is the file that follows this traveler.',
    'Stripper note: publication master is complete, including the last folio.',
    'Camera note: publication master is paged and ready for film.',
    'Folder tab beside the slug: publication master.',
    'Control copy: publication master, with crops and bleeds marked.',
]
LEADS = [
    '',
    'on the night shift ',
    'after imposition ',
    'with the color bars in place ',
    'once the folios were checked ',
    'from the makeup desk ',
    'under jacket control ',
    'following the preflight ',
    'with crops marked ',
    'after the dummy was signed ',
]
PREDS = {
    'transmitted': 'the publication master was transmitted to the printer {printer} for production into film and plates',
    'uploaded': 'the publication master was uploaded to the printer {printer} for production into film and plates',
    'sent electronically': 'the publication master was sent electronically to the printer {printer} for production into film and plates',
    'delivered by hand': 'the publication master was delivered by hand to the printer {printer} for production into film and plates',
    'courier': 'a courier carried the publication master to the printer {printer} for production into film and plates',
    'hand delivered': 'the publication master was hand delivered to the printer {printer} for production into film and plates',
    'mailed': 'the publication master was mailed to the printer {printer} for production into film and plates',
    'sent by mail': 'the publication master was sent by mail to the printer {printer} for production into film and plates',
    'postal': 'the desk used postal dispatch to move the publication master to the printer {printer} for production into film and plates',
}
WRAPS = [
    'Release entry states that {clause}.',
    'Dispatch narrative: {clause}.',
    'Shop note on the jacket: {clause}.',
    'Movement line: {clause}.',
    'What left the building: {clause}.',
    'Action recorded: {clause}.',
    'Routing sentence: {clause}.',
    'Transfer record: {clause}.',
    'Outbound line: {clause}.',
    'Production control wrote: {clause}.',
]
CONFIRMS = [
    'Plate-room blotter, night shift: {cue}.',
    'Imagesetter comment line: {cue}.',
    'Dock clipboard, lower box: {cue}.',
    'Foreman pencil on the flat ticket: {cue}.',
    'Receiving grid note: {cue}.',
    'Queue footer at the plate punch: {cue}.',
    'Traveler sign-off: {cue}.',
    'Bindery copy stamp: {cue}.',
    'Minutes close with {cue}.',
    'Film-can tag reads {cue}.',
]
CLOSERS = [
    'Archive the flat after the plate punch and keep the film in the job bag.',
    'Do not rerun the imagesetter until the foreman clears the density strip.',
    'Ink rotation is cyan, magenta, yellow, then black, with varnish on the cover form only.',
    'Gripper margin stays along the bottom edge of the imposed sheet.',
    'Color bars sit outside the trim on the far side of the sheet.',
    'Fold the sheet to the imposition dummy before bindery takes the plates.',
    'Store the film flats flat, in the job bag, never rolled.',
    'The cover prints on a separate form from the text signatures.',
    'Bleeds are marked at 0.125 inch on each side of the page.',
    'Collate order follows the folio, with front matter at the start.',
]
CONTACT_LINES = [
    'Jacket contact: {who}, desk {phone}.',
    'Questions go to {who} at {phone}.',
    'Desk owner: {who}, phone {phone}.',
    'Shift lead {who} can be reached at {phone}.',
    'Call {who} on {phone} if the flat is short a page.',
    'Desk owner {who}, extension line {phone}.',
    'Coordinator {who} logged this jacket, phone {phone}.',
    'Reach {who} at {phone} before the plate punch.',
    'Name on the bag: {who}. Phone {phone}.',
    'Follow up with {who}, {phone}, if film density is short.',
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def all_cues():
    out = []
    for key in METHODS:
        for cue in METHOD_CUES[key]:
            out.append(cue)
    for key in ('yes', 'no'):
        for cue in CONFIRM_CUES[key]:
            out.append(cue)
    return out


def count_phrase(hay, phrase):
    count = 0
    start = 0
    plen = len(phrase)
    while True:
        i = hay.find(phrase, start)
        if i < 0:
            return count
        end = i + plen
        before_ok = i == 0 or not (hay[i - 1].isalnum() or hay[i - 1] == '_')
        after_ok = end == len(hay) or not (hay[end].isalnum() or hay[end] == '_')
        if before_ok and after_ok:
            count += 1
            start = end
        else:
            start = i + 1


def count_iso_dates(text):
    count = 0
    i = 0
    limit = len(text) - 10
    while i <= limit:
        chunk = text[i:i + 10]
        if (
            chunk[4] == '-'
            and chunk[7] == '-'
            and chunk[0:4].isdigit()
            and chunk[5:7].isdigit()
            and chunk[8:10].isdigit()
        ):
            before_ok = i == 0 or not text[i - 1].isdigit()
            after_ok = i + 10 == len(text) or not text[i + 10].isdigit()
            if before_ok and after_ok:
                count += 1
                i += 10
                continue
        i += 1
    return count


def alpha_words(text):
    tokens = []
    cur = []
    for ch in text:
        if ch.isalpha():
            cur.append(ch)
        else:
            if cur:
                tokens.append(''.join(cur))
                cur = []
    if cur:
        tokens.append(''.join(cur))
    return tokens


def fold_input(text):
    return ' '.join(text.lower().split())


def norm_wording(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append('0')
        elif ch.isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(' ')
        else:
            out.append(ch)
            i += 1
    return ''.join(out).strip()


def id_ok(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    body = value[2:]
    if not (1 <= len(body) <= 40):
        return False
    for ch in body:
        ok = ('a' <= ch <= 'z') or ('A' <= ch <= 'Z') or ('0' <= ch <= '9') or ch == '-'
        if not ok:
            return False
    return True


def shuffled(seed, tag, items):
    items = list(items)
    i = len(items) - 1
    while i > 0:
        d = digest(seed, tag + '-' + str(i))
        j = int.from_bytes(d[:4], 'big') % (i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def fill(template, key, value):
    return template.replace('{' + key + '}', value)


def bag_tab(i):
    if i < len(HUES):
        return HUES[i]
    return HUES[i % len(HUES)] + ' ' + HUES[(i // len(HUES)) % len(HUES)]


def check_static():
    assert len(ORDERS) == 10
    assert len(TITLE_LINES) == 10
    assert len(PRINTER_LINES) == 10
    assert len(DATE_LINES) == 10
    assert len(PUBS) == 10
    assert len(WRAPS) == 10
    assert len(CONFIRMS) == 10
    assert len(CLOSERS) == 10
    assert len(CONTACT_LINES) == 10
    assert len(LEADS) == 10
    assert len(BANNERS) == 10
    assert len(STUDIOS) == 10
    assert len(PREDS) == 9
    assert len(METHODS) == 3
    for order in ORDERS:
        assert sorted(order) == sorted(SECTION_KEYS)
    cues = all_cues()
    for cue in PREDS:
        pred = PREDS[cue]
        assert '{printer}' in pred
        assert 'publication master' in pred
        assert 'production into film and plates' in pred
        assert count_phrase(pred, cue) == 1
        for other in PREDS:
            if other != cue:
                assert count_phrase(pred, other) == 0
    blobs = []
    blobs.extend(LEADS)
    blobs.extend(WRAPS)
    blobs.extend(PUBS)
    blobs.extend(CLOSERS)
    blobs.extend(BANNERS)
    blobs.extend(STUDIOS)
    blobs.extend(TITLE_LINES)
    blobs.extend(PRINTER_LINES)
    blobs.extend(DATE_LINES)
    blobs.extend(CONTACT_LINES)
    blobs.extend(CONFIRMS)
    for blob in blobs:
        for cue in cues:
            assert count_phrase(blob, cue) == 0


def make_date(seed, i, attempt):
    d = digest(seed, 'date-' + str(i) + '-' + str(attempt))
    year = 2024 + (d[0] % 4)
    month = 1 + (d[1] % 12)
    day = 1 + (d[2] % 31)
    try:
        datetime.date(year, month, day)
    except ValueError:
        return None
    return f'{year:04d}-{month:02d}-{day:02d}'


def make_title(seed, i, used):
    style = i % 3
    attempt = 0
    while attempt < 800:
        d = digest(seed, 'title-' + str(i) + '-' + str(attempt))
        kind = KINDS[d[1] % len(KINDS)]
        if style == 0:
            place = PLACES[d[0] % len(PLACES)]
            title = place + ' ' + kind
        elif style == 1:
            prefix = PREFIXES[d[0] % len(PREFIXES)]
            valley = VALLEYS[d[2] % len(VALLEYS)]
            title = prefix + '-' + valley + ' ' + kind
        else:
            place = PLACES[d[0] % len(PLACES)]
            num = 2 + (d[3] % 97)
            title = 'Route ' + str(num) + ' ' + place + ' ' + kind
        attempt += 1
        if title in used or 'master' in title.lower():
            continue
        bad = False
        for cue in all_cues():
            if count_phrase(title, cue):
                bad = True
        if bad:
            continue
        used.append(title)
        return title
    raise SystemExit('title space exhausted')


def make_printer(seed, i, title, used):
    style = (i + 1) % 3
    twords = set(title.replace('-', ' ').split())
    attempt = 0
    while attempt < 800:
        d = digest(seed, 'printer-' + str(i) + '-' + str(attempt))
        stem = STEMS[d[0] % len(STEMS)]
        typ = TYPES[d[1] % len(TYPES)]
        if style == 0:
            name = stem + ' ' + typ + ' Co'
        elif style == 1:
            name = stem + ' ' + typ + ' LLC'
        else:
            num = 2 + (d[2] % 8)
            name = stem + ' ' + typ + ' Plant ' + str(num)
        attempt += 1
        if name in used or 'master' in name.lower():
            continue
        if set(name.split()) & twords:
            continue
        bad = False
        for cue in all_cues():
            if count_phrase(name, cue):
                bad = True
        if bad:
            continue
        used.append(name)
        return name
    raise SystemExit('printer space exhausted')


def make_extras(seed, i):
    d = digest(seed, 'extra-' + str(i))
    pages_opts = [8, 12, 16, 24, 32, 36, 48, 64, 72, 96]
    pages = pages_opts[d[2] % len(pages_opts)]
    trims = [(6, 9), (8, 10), (9, 12), (11, 17), (7, 10), (8, 11), (5, 8), (9, 14)]
    tw, th = trims[d[3] % len(trims)]
    dpi_opts = [1200, 2400, 2540]
    dpi = dpi_opts[d[4] % len(dpi_opts)]
    stocks = [
        '80 lb gloss text',
        '70 lb matte text',
        '100 lb cover',
        '60 lb offset',
        '65 lb smooth text',
    ]
    stock = stocks[d[5] % len(stocks)]
    sigs = 1 + (d[8] % 8)
    phone_n = 1000 + (int.from_bytes(d[6:8], 'big') % 9000)
    phone = '555-010-' + f'{phone_n:04d}'
    job = 1000 + (int.from_bytes(d[0:2], 'big') % 9000)
    return {
        'pages': pages,
        'tw': tw,
        'th': th,
        'stock': stock,
        'sigs': sigs,
        'dpi': dpi,
        'phone': phone,
        'job': job,
    }


def sec_header(method, studio, job, v, hue):
    if method == 'electronic transmission':
        heads = [
            'Transmit sheet',
            'Transmit docket',
            'Transmit release',
            'Studio transmit log',
            'Transmit packet cover',
        ]
    elif method == 'hand delivery':
        heads = [
            'Deliver sheet',
            'Deliver docket',
            'Deliver release',
            'Studio deliver log',
            'Deliver packet cover',
        ]
    else:
        heads = [
            'Outgoing mail sheet',
            'Outgoing mail docket',
            'Outgoing mail release',
            'Studio mail log',
            'Outgoing mail packet cover',
        ]
    rules = [
        '----------',
        '==========',
        '..........',
        '__________',
        '~~~~~~~~~~',
        '++++++++++',
        '**********',
        '>>>>>>>>>>',
        '<<<<<<<<<<',
        '----------',
    ]
    lines = [
        BANNERS[v],
        'Desktop publishing',
        studio,
        heads[v % 5],
        'Jacket ' + str(job),
        'Bag tab: ' + hue,
        rules[v],
    ]
    return NL.join(lines)


def sec_specs(ex, v):
    pages = ex['pages']
    tw = ex['tw']
    th = ex['th']
    stock = ex['stock']
    sigs = ex['sigs']
    dpi = ex['dpi']
    forms = [
        f'Page count {pages}. Trim {tw} x {th} inches. Stock {stock}. Ink 4 color process. Signatures {sigs}. Imagesetter {dpi} dpi, right reading, emulsion down.',
        f'Folio total {pages}, trim size {tw} x {th} inches, paper {stock}, {sigs} signatures, imagesetter {dpi} dpi.',
        f'Form data: {pages} pages, {tw} by {th} inch trim, {stock}, process ink, {sigs} signatures, {dpi} dpi film output.',
        f'Imposition block lists {pages} pages at {tw} x {th} inches on {stock}, {sigs} signatures, output {dpi} dpi.',
        f'Sheet specs: trim {tw} x {th} inches, {pages} pages, stock {stock}, {sigs} signatures, imagesetter {dpi} dpi.',
        f'Bindery copy shows {pages} pages, {sigs} signatures, trim {tw} x {th} inches, stock {stock}, {dpi} dpi.',
        f'Flat instruction: {dpi} dpi, {pages} pages, trim {tw} x {th} inches, {stock}, {sigs} signatures.',
        f'Camera settings {dpi} dpi for {pages} pages, trim {tw} x {th} inches, paper {stock}, {sigs} signatures.',
        f'Job bag card: {pages} pages, {tw} inch by {th} inch trim, {stock}, {sigs} signatures, {dpi} dpi.',
        f'Production specs list stock {stock}, trim {tw} x {th} inches, {pages} pages, {sigs} signatures, {dpi} dpi.',
    ]
    return forms[v]


def method_clause(cue, printer, v):
    return LEADS[v] + fill(PREDS[cue], 'printer', printer)


def check_row(row):
    text = row['input']
    facts = row['facts']
    assert list(facts.keys()) == ['master_title', 'printer_name', 'method', 'date_sent', 'confirmed']
    title = facts['master_title']
    printer = facts['printer_name']
    method = facts['method']
    date_sent = facts['date_sent']
    confirmed = facts['confirmed']
    assert isinstance(title, str) and title.strip()
    assert isinstance(printer, str) and printer.strip()
    assert 'master' not in title.lower()
    assert method in METHODS
    assert confirmed in ('yes', 'no')
    assert len(date_sent) == 10
    datetime.date(int(date_sent[0:4]), int(date_sent[5:7]), int(date_sent[8:10]))
    assert count_phrase(text, title) >= 1
    assert count_phrase(text, printer) >= 1
    assert count_phrase(text, date_sent) >= 1
    assert count_iso_dates(text) == 1
    present = []
    for cue in all_cues():
        if cue in METHOD_CUES['electronic transmission'] or cue in METHOD_CUES['hand delivery'] or cue in METHOD_CUES['mail']:
            if count_phrase(text, cue):
                present.append(cue)
    assert len(present) == 1
    assert present[0] in METHOD_CUES[method]
    present_c = []
    for cue in CONFIRM_CUES['yes'] + CONFIRM_CUES['no']:
        if count_phrase(text, cue):
            present_c.append(cue)
    assert len(present_c) == 1
    assert present_c[0] in CONFIRM_CUES[confirmed]
    assert 'publication master' in text
    assert 'production into film and plates' in text
    assert 'electronic transmission' not in text
    assert 'hand delivery' not in text
    assert 'master_title' not in text
    assert 'printer_name' not in text
    assert 'date_sent' not in text
    assert 'expected' not in text
    low_words = []
    for word in alpha_words(text):
        low_words.append(word.lower())
    assert 'yes' not in low_words
    if 'no confirmation' in text:
        assert low_words.count('no') == 1
    else:
        assert low_words.count('no') == 0
    if method == 'electronic transmission':
        assert 'transmit' in low_words or 'transmitted' in low_words
        assert 'mail' not in low_words and 'mailed' not in low_words
    elif method == 'hand delivery':
        assert 'deliver' in low_words or 'delivered' in low_words
        assert 'mail' not in low_words and 'mailed' not in low_words
    else:
        assert 'mail' in low_words or 'mailed' in low_words


def check_set(rows, n):
    assert len(rows) == n
    ids = []
    folded = []
    wordings = []
    methods = []
    confirmeds = []
    for row in rows:
        assert set(row.keys()) == {'id', 'sample_no', 'input', 'facts'}
        assert 'expected' not in row
        assert type(row['sample_no']) is int and row['sample_no'] == SAMPLE_NO
        assert id_ok(row['id'])
        check_row(row)
        ids.append(row['id'])
        folded.append(fold_input(row['input']))
        wordings.append(norm_wording(row['input']))
        methods.append(row['facts']['method'])
        confirmeds.append(row['facts']['confirmed'])
    assert len(ids) == len(set(ids))
    assert len(folded) == len(set(folded))
    freq = {}
    for wording in wordings:
        freq[wording] = freq.get(wording, 0) + 1
    max_count = 0
    for wording in freq:
        if freq[wording] > max_count:
            max_count = freq[wording]
    assert max_count * 2 <= n
    if n >= 2:
        assert len(set(methods)) >= 2
        assert len(set(confirmeds)) >= 2
    if n >= 3:
        assert len(set(methods)) == 3


def build(seed, n):
    if n < 1:
        raise SystemExit('per-task must be positive')
    check_static()
    positions = shuffled(seed, 'edgepos', list(range(n)))
    dates = [None] * n
    used_dates = []
    e_i = 0
    while e_i < len(EDGES) and e_i < n:
        pos = positions[e_i]
        dates[pos] = EDGES[e_i]
        used_dates.append(EDGES[e_i])
        e_i += 1
    i = 0
    while i < n:
        if dates[i] is None:
            attempt = 0
            while attempt < 500:
                iso = make_date(seed, i, attempt)
                if iso is not None and iso not in used_dates:
                    dates[i] = iso
                    used_dates.append(iso)
                    break
                attempt += 1
            if dates[i] is None:
                raise SystemExit('date space exhausted')
        i += 1
    used_titles = []
    titles = []
    i = 0
    while i < n:
        titles.append(make_title(seed, i, used_titles))
        i += 1
    used_printers = []
    printers = []
    i = 0
    while i < n:
        printers.append(make_printer(seed, i, titles[i], used_printers))
        i += 1
    moff = int.from_bytes(digest(seed, 'moff')[:2], 'big') % 3
    coff = int.from_bytes(digest(seed, 'coff')[:2], 'big') % 2
    tmpl_order = shuffled(seed, 'tmpl', list(range(10)))
    contact_order = shuffled(seed, 'contacts', CONTACTS)
    rows = []
    i = 0
    while i < n:
        method = METHODS[(i + moff) % 3]
        confirmed = ['yes', 'no'][(i + coff) % 2]
        method_cue = METHOD_CUES[method][digest(seed, 'cue-' + str(i))[0] % 3]
        confirm_cue = CONFIRM_CUES[confirmed][digest(seed, 'ccue-' + str(i))[0] % 2]
        template = tmpl_order[i % 10]
        title = titles[i]
        printer = printers[i]
        date_sent = dates[i]
        contact = contact_order[i % len(contact_order)]
        ex = make_extras(seed, i)
        clause = method_clause(method_cue, printer, template)
        parts = {
            'header': sec_header(method, STUDIOS[template], ex['job'], template, bag_tab(i)),
            'title': fill(TITLE_LINES[template], 'title', title),
            'pub': PUBS[template],
            'specs': sec_specs(ex, template),
            'printer': fill(PRINTER_LINES[template], 'name', printer),
            'date': fill(DATE_LINES[template], 'date', date_sent),
            'method': fill(WRAPS[template], 'clause', clause),
            'confirm': fill(CONFIRMS[template], 'cue', confirm_cue),
            'contact': fill(fill(CONTACT_LINES[template], 'who', contact), 'phone', ex['phone']),
            'closer': CLOSERS[template],
        }
        blocks = []
        for key in ORDERS[template]:
            blocks.append(parts[key].strip())
        text = (NL + NL).join(blocks)
        row = {
            'id': 'v-1139-' + f'{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': {
                'master_title': title,
                'printer_name': printer,
                'method': method,
                'date_sent': date_sent,
                'confirmed': confirmed,
            },
        }
        rows.append(row)
        i += 1
    check_set(rows, n)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', dest='per_task', type=int, required=True)
    args = parser.parse_args()
    rows = build(args.seed, args.per_task)
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
