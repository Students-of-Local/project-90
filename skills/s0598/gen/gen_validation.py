#!/usr/bin/env python3
# Blind validation cases for preparing and issuing title commitments and policies.
import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 598

OWNERS = [
    'Lumen Field Holdings',
    'Cedar Post LLC',
    'Marrow and Keene',
    'Northglass Partners',
    'Elmside Properties',
    'Brightwell Grain Co',
    'Sable Court Trust',
    'Quinn Acreage Inc',
    'Westmere Land Co',
    'Iron Lantern Holdings',
    'Plover Creek Farms',
    'Dutton Mill LLC',
    'Fairbarrow Estate Co',
    'Red Lantern Storage',
    'Hale Switch Properties',
    'Kindling Road Co',
    'Otter Span Holdings',
    'Yellow Barn Lands',
    'Moss County Supply',
    'Briar Gate Holdings',
]

EXCEPTIONS = [
    'Utility easement recorded in Book 14 Page 22',
    'Covenants and restrictions recorded in Book 90 Page 15',
    'Mineral reservation retained by the prior grantor',
    'Right of way for the county road along the north line',
    'Building setback line shown on the recorded plat',
    'Terms of the farm lease noted by the searcher',
    'Overhang easement along the east boundary line',
    'Drainage agreement with the adjoining landowner',
    'Pipeline right reserved across the south field',
    'Restrictive covenant barring a second dwelling',
    'Access license for the shared driveway',
    'Slope and drainage easement along the west line',
]

REQUIREMENTS = [
    'Payoff letter from North Bend Savings',
    'Release of the deed of trust held by Canal Street Credit',
    'Deed executed by every vested owner',
    'Survey affidavit for the new fence line',
    'Estate documents for the late record owner',
    'Marital affidavit from the selling spouse',
    'Judgment release in favor of Plain County',
    'Articles of authority for the selling entity',
    'Lien waiver from the roofing contractor',
    'Corrective deed curing the misspelled name',
    'Tax certificate from the county collector',
    'Trust certificate naming the current trustee',
]

SPECS = [
    {'status': 'open_items', 'cue': 'outstanding', 'n_exc': 2, 'n_req': 2, 'style': 0},
    {'status': 'clear', 'cue': 'all requirements satisfied', 'n_exc': 1, 'n_req': 0, 'style': 1},
    {'status': 'open_items', 'cue': 'pending', 'n_exc': 3, 'n_req': 1, 'style': 2},
    {'status': 'clear', 'cue': 'all requirements satisfied', 'n_exc': 0, 'n_req': 0, 'style': 3},
    {'status': 'open_items', 'cue': 'open', 'n_exc': 0, 'n_req': 3, 'style': 0},
    {'status': 'clear', 'cue': 'all requirements satisfied', 'n_exc': 2, 'n_req': 0, 'style': 1},
    {'status': 'open_items', 'cue': 'outstanding', 'n_exc': 2, 'n_req': 2, 'style': 2},
    {'status': 'clear', 'cue': 'all requirements satisfied', 'n_exc': 1, 'n_req': 0, 'style': 3},
    {'status': 'open_items', 'cue': 'pending', 'n_exc': 1, 'n_req': 1, 'style': 1},
    {'status': 'clear', 'cue': 'all requirements satisfied', 'n_exc': 3, 'n_req': 0, 'style': 2},
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def fail(msg):
    sys.stderr.write(msg + NL)
    sys.exit(1)


def tokens(text):
    found = []
    cur = []
    for ch in text.lower():
        if ch.isalnum():
            cur.append(ch)
        else:
            if cur:
                found.append(''.join(cur))
                cur = []
    if cur:
        found.append(''.join(cur))
    return found


def has_phrase(text, phrase):
    start = 0
    while True:
        j = text.find(phrase, start)
        if j < 0:
            return False
        end = j + len(phrase)
        before_ok = j == 0 or not (text[j - 1].isalnum() or text[j - 1] == '_')
        after_ok = end == len(text) or not (text[end].isalnum() or text[end] == '_')
        if before_ok and after_ok:
            return True
        start = j + 1


def stated_numbers(text):
    found = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        start_digit = ch.isdigit()
        if ch == '$' and i + 1 < n and text[i + 1].isdigit():
            i += 1
            start_digit = True
        if start_digit:
            digits = []
            while i < n:
                if text[i].isdigit():
                    digits.append(text[i])
                    i += 1
                elif text[i] == ',' and i + 1 < n and text[i + 1].isdigit():
                    i += 1
                else:
                    break
            if digits:
                found.append(int(''.join(digits)))
            continue
        i += 1
    return found


def fmt_price(n, style):
    grouped = f'{n:,}'
    if style == 0:
        return str(n)
    if style == 1:
        return '$' + grouped
    if style == 2:
        return 'USD ' + grouped
    if style == 3:
        return '$' + str(n)
    fail('style')
    return ''


def norm_wording(text):
    out = []
    digit = False
    space = False
    for ch in text:
        if ch.isdigit():
            if not digit:
                out.append('0')
                digit = True
            space = False
        else:
            digit = False
            if ch.isspace():
                if not space:
                    out.append(' ')
                    space = True
            else:
                out.append(ch)
                space = False
    return ''.join(out).strip()


def fold_input(text):
    out = []
    space = False
    for ch in text.lower():
        if ch.isspace():
            if not space:
                out.append(' ')
                space = True
        else:
            out.append(ch)
            space = False
    return ''.join(out).strip()


def exc_lines(items, header):
    if not items:
        return ['None of the search hits were carried as an exception.']
    out = [header]
    for item in items:
        out.append(item)
    return out


def req_lines(items, header):
    if not items:
        return ['The requirement list has no entry left to type.']
    out = [header]
    for item in items:
        out.append(item)
    return out


def pool_ok(items):
    for item in items:
        if item == '' or item != item.strip():
            return False
        toks = set(tokens(item))
        for bad in ('open', 'outstanding', 'pending', 'clear', 'satisfied'):
            if bad in toks:
                return False
        if 'open_items' in item:
            return False
    return True


def self_check():
    if stated_numbers('fee $186,500.') != [186500]:
        fail('p1')
    if stated_numbers('fee 186,500 ended') != [186500]:
        fail('p2')
    if stated_numbers('fee $186500.') != [186500]:
        fail('p3')
    if stated_numbers('fee 186500.') != [186500]:
        fail('p4')
    if stated_numbers('USD 1,500,000.') != [1500000]:
        fail('p5')
    if stated_numbers('TC-2024-0417') != [2024, 417]:
        fail('p6')
    if stated_numbers('APN 123-45-678') != [123, 45, 678]:
        fail('p7')
    if fmt_price(1000000, 0) != '1000000':
        fail('f0')
    if fmt_price(1000000, 1) != '$1,000,000':
        fail('f1')
    if fmt_price(1000000, 2) != 'USD 1,000,000':
        fail('f2')
    if fmt_price(1000000, 3) != '$1000000':
        fail('f3')
    if norm_wording('A 12' + NL + 'B   3') != 'A 0 B 0':
        fail('norm')
    if fold_input('Ab  CD' + NL + 'Ef') != 'ab cd ef':
        fail('fold')
    if not pool_ok(OWNERS) or not pool_ok(EXCEPTIONS) or not pool_ok(REQUIREMENTS):
        fail('pool')


def pick_unique(seed, i, pool, used, salt):
    span = len(pool)
    attempt = 0
    while attempt < span:
        raw = digest(seed, f'{i}-{salt}-{attempt}')
        idx = int.from_bytes(raw[:4], 'big') % span
        item = pool[idx]
        if item not in used:
            return item
        attempt += 1
    for item in pool:
        if item not in used:
            return item
    extra = 2
    while extra < 80:
        cand = pool[extra % span] + ' File ' + str(extra)
        if cand not in used:
            return cand
        extra += 1
    return None


def gen_commitment(seed, i, used):
    attempt = 0
    while attempt < 40:
        raw = digest(seed, f'{i}-cmt-{attempt}')
        year = 1998 + (raw[0] % 30)
        seq = 1000 + int.from_bytes(raw[1:3], 'big') % 9000
        cmt = f'TC-{year}-{seq:04d}'
        attempt += 1
        if cmt in used or cmt == 'TC-2024-0417':
            continue
        return cmt
    return None


def gen_parcel(seed, i, used):
    attempt = 0
    while attempt < 40:
        raw = digest(seed, f'{i}-apn-{attempt}')
        a = 100 + int.from_bytes(raw[0:2], 'big') % 900
        b = 10 + raw[2] % 90
        c = 100 + int.from_bytes(raw[3:5], 'big') % 900
        parcel = f'APN {a}-{b:02d}-{c}'
        attempt += 1
        if parcel in used or parcel == 'APN 123-45-678':
            continue
        return parcel
    return None


def take_k(seed, i, pool, k, salt):
    if k <= 0:
        return []
    items = list(pool)
    for j in range(len(items) - 1, 0, -1):
        raw = digest(seed, f'{i}-{salt}-{j}')
        s = int.from_bytes(raw[:4], 'big') % (j + 1)
        items[j], items[s] = items[s], items[j]
    return items[:k]


def render0(p):
    lines = [
        'ELM COUNTY TITLE PLANT',
        'Working draft',
        '',
        'Work order: prepare title commitments based on information compiled from title searches. The plant pulled the grantor index, the grantee index, and the tract book, then stapled those hits to the contract. This jacket is still a draft on the examiner desk.',
        '',
        'This packet is the title search compilation the examiner read before preparing the commitment. Chain the searcher read: in 1998 Alma Voss conveyed to Ned Crowe by warranty deed, instrument 14-220. In 2007 Ned Crowe signed a deed of trust to a local lender. A partial reconveyance was filed in 2019. No later conveyance appears in the index. The searcher initialed every hit and wrote the book and page on the compilation. Pages of the compilation sit in date order with the contract on top. The examiner compared each index hit with the deed copies in the folder and marked the hits that affect the commitment schedules. Those marks, and not a separate arithmetic sheet, are what the draft relies on.',
        '',
        'The vested owner on the deed that closed the chain is ' + p['vested_owner'] + '.',
        'The parcel on the tax map is ' + p['parcel_id'] + '.',
        'The purchase price on the contract is ' + p['price_txt'] + '.',
        'The commitment number reserved in the log is ' + p['commitment_no'] + '.',
        '',
    ]
    lines.extend(exc_lines(p['exceptions'], 'Exceptions taken from the abstract'))
    lines.append('')
    lines.extend(req_lines(p['requirements'], 'Requirements left unfinished'))
    lines.append('')
    lines.append('Examiner disposition after comparing the index with the contract: ' + p['cue'] + '.')
    return NL.join(lines)


def render1(p):
    lines = [
        'RIDGE COUNTY ABSTRACT OFFICE',
        'Jacket release',
        '',
        'Work order: issue title commitments based on information compiled from title searches. The abstractor compared the jacket schedules with the tract index before release. One copy goes to the lender and the plant keeps the ribbon copy.',
        '',
        'This packet is the title search compilation the office read before issuing the commitment. The chain used for this issuance runs from Rita Pell to Holm Dryer under a 2004 warranty deed, instrument 22-418, then a 2012 mortgage that the lender later reconveyed. The ribbon copy is the one counsel will see at the table. The office compared each index hit with the deed copies before the jacket was released. The release uses that comparison and the contract in the folder.',
        '',
        'The jacket to issue carries commitment number ' + p['commitment_no'] + '.',
        'Requirements conclusion: ' + p['cue'] + '.',
        'The purchase price scheduled on that jacket is ' + p['price_txt'] + '.',
        'The record owner is ' + p['vested_owner'] + '.',
        'The land identifier is ' + p['parcel_id'] + '.',
        '',
    ]
    lines.extend(exc_lines(p['exceptions'], 'Exception retained from the search'))
    lines.append('')
    lines.extend(req_lines(p['requirements'], 'Requirements'))
    lines.append('')
    lines.append('The plant manager signed the release after the requirements page was finished. Mail the jacket today.')
    return NL.join(lines)


def render2(p):
    lines = [
        'SABLE COUNTY UNDERWRITING DESK',
        'Policy typing worksheet',
        '',
        'Work order: prepare title insurance policies based on information compiled from title searches. The typist must copy schedules from the search compilation and must not add a matter the search did not find.',
        '',
        'This packet is the title search compilation the typist read before preparing the policy. Typing starts only after this worksheet is initialed by underwriting. The attached notes name Gus Tanner as a prior grantee and Iva Moss as a prior grantor. A 2001 deed and a 2016 release sit behind this worksheet. Underwriting compared the worksheet with the deed copies and will not let the typist add a schedule line that the compilation does not support.',
        '',
        'Land described in the search is ' + p['parcel_id'] + '.',
        '',
    ]
    lines.extend(exc_lines(p['exceptions'], 'Exceptions typed from the search'))
    lines.append('')
    lines.extend(req_lines(p['requirements'], 'Requirement still on the clerk list'))
    lines.append('')
    lines.append('Clerk hold stamp: ' + p['cue'] + '.')
    lines.append('Owner of record is ' + p['vested_owner'] + '.')
    lines.append('The purchase price carried into the policy amount is ' + p['price_txt'] + '.')
    lines.append('The cross reference commitment is ' + p['commitment_no'] + '.')
    return NL.join(lines)


def render3(p):
    lines = [
        'WESTMERE ASSURANCE',
        'Policy delivery certificate',
        '',
        'Work order: issue title insurance policies based on information compiled from title searches. The issuing attorney signed the face of the policy after reading the search compilation. This delivery is the final policy, and the search folder stays in the vault.',
        '',
        'This packet is the title search compilation the attorney read before issuing the policy. Hand the original policy to the insured at the table and file the duplicate beside the search compilation. Prior names in the chain are Cora Brent and Hal Vine. The last deed in the rundown is a 2015 conveyance, instrument 30-102. The vault folder number is written on the face of the delivery sheet by the clerk. The attorney read the deed copies beside the index and signed only after that reading matched the compilation.',
        '',
        'The purchase price, which is also the amount of insurance, is ' + p['price_txt'] + '.',
        'Named insured vesting is ' + p['vested_owner'] + '.',
        'Land described in the policy is ' + p['parcel_id'] + '.',
        'The commitment cross reference is ' + p['commitment_no'] + '.',
        '',
    ]
    lines.extend(exc_lines(p['exceptions'], 'Schedule B from the search'))
    lines.append('')
    lines.extend(req_lines(p['requirements'], 'Requirements'))
    lines.append(p['cue'] + '.')
    return NL.join(lines)


def render4(p):
    lines = [
        'HARROW COUNTY SEARCH ROOM',
        'Drafting slip',
        '',
        'Work order: prepare title commitments based on information compiled from title searches. Staff match this slip to the tract book compilation before the typist cuts a jacket. The slip stays in the working folder until that typing is done.',
        '',
        'This packet is the title search compilation staff read before preparing the commitment. Prior parties in the compilation are June Hark and Otto Pell. The rundown shows a 1996 deed, instrument 9-314, and a later mortgage release. Nothing else was indexed. The typist waits for this slip before cutting the jacket. Staff compared the slip with the deed copies in the folder. The jacket will be cut from this slip and from those copies.',
        '',
    ]
    lines.extend(req_lines(p['requirements'], 'Requirements still unfinished'))
    lines.append('')
    lines.extend(exc_lines(p['exceptions'], 'Exceptions from the rundown'))
    lines.append('')
    lines.append('Owner named in the draft is ' + p['vested_owner'] + '.')
    lines.append('Tax map parcel is ' + p['parcel_id'] + '.')
    lines.append('Draft commitment number is ' + p['commitment_no'] + '.')
    lines.append('The purchase price on the addendum is ' + p['price_txt'] + '.')
    lines.append('Margin note: ' + p['cue'] + '.')
    return NL.join(lines)


def render5(p):
    lines = [
        'PLAIN COUNTY TITLE SERVICES',
        'Letter to lender counsel',
        '',
        'Work order: issue title commitments based on information compiled from title searches. Counsel asked for the jacket, and the schedules in this letter were taken from the search compilation in the plant. Please rely on this letter as the issuance.',
        '',
        'This packet is the title search compilation counsel relied on when issuing the commitment. Counsel may rely on the schedules in this letter without a second abstract. The chain names Lena Frost and Wes Dahl. A 2008 deed, instrument 18-640, is the vesting deed in that compilation. The letter repeats the schedules the plant took from the deed copies. Counsel gets this letter in place of a second verbal report.',
        '',
        'First we set out the purchase price of ' + p['price_txt'] + '. That figure is the amount of the commitment we issue.',
        'The party vested is ' + p['vested_owner'] + '.',
        'The assessed parcel is ' + p['parcel_id'] + '.',
        'Our commitment number is ' + p['commitment_no'] + '.',
        '',
    ]
    lines.extend(exc_lines(p['exceptions'], 'Exceptions the search left in place'))
    lines.append('')
    lines.extend(req_lines(p['requirements'], 'Requirements'))
    lines.append('')
    lines.append('The requirements page is finished and the line reads ' + p['cue'] + '.')
    lines.append('Mail the jacket to the lender and keep a plant copy with the search notes.')
    return NL.join(lines)


def render6(p):
    lines = [
        'LINDEN COUNTY POLICY TYPING',
        'Supervisor worksheet',
        '',
        'Work order: prepare title insurance policies based on information compiled from title searches. Copy the schedules in the order below. Do not invent a requirement the search compilation did not list. Stop when the listed lines are typed.',
        '',
        'This packet is the title search compilation underwriting read before preparing the policy. Underwriting will read the typed schedules against the compilation a second time. The compilation under this worksheet shows Paul Ing conveying to Rhea Quint in 2003, instrument 11-505, with a trust deed released in 2020. That is the chain the typist was told to read. The typist was told to follow the compilation and the deed copies, and to stop if a line is not in either source.',
        '',
    ]
    lines.extend(exc_lines(p['exceptions'], 'Exceptions'))
    lines.append('')
    lines.extend(req_lines(p['requirements'], 'Requirements'))
    lines.append('')
    lines.append('Owner block: ' + p['vested_owner'] + '.')
    lines.append('Parcel line: ' + p['parcel_id'] + '.')
    lines.append('Commitment cross reference: ' + p['commitment_no'] + '.')
    lines.append('The purchase price on the contract is ' + p['price_txt'] + '.')
    lines.append('Supervisor note: ' + p['cue'] + '.')
    return NL.join(lines)


def render7(p):
    lines = [
        'COPPER COUNTY POLICY REGISTER',
        'Final issuance row',
        '',
        'Work order: issue title insurance policies based on information compiled from title searches. The register clerk posts this row, then issues the policy. The source column points at the search compilation in the vault.',
        '',
        'This packet is the title search compilation the clerk read before issuing the policy. The vault copy of the policy is the copy the register points to. Prior parties on the rundown are Sara Dodd and Mel Ives. Instrument 27-773 is the 2011 deed the clerk checked. File the register row behind the search compilation. The clerk checked the row against the deed copies and the index before posting it. The posting is the issuance record.',
        '',
        'commitment',
        p['commitment_no'],
        'vested owner',
        p['vested_owner'],
        'parcel',
        p['parcel_id'],
        'purchase price',
        p['price_txt'],
    ]
    lines.extend(exc_lines(p['exceptions'], 'exception carried from the search'))
    lines.extend(req_lines(p['requirements'], 'requirements'))
    lines.append(p['cue'] + '.')
    return NL.join(lines)


def render8(p):
    lines = [
        'FALLOW COUNTY PLANT',
        'Combined folder',
        '',
        'Work order: prepare title commitments and prepare title insurance policies based on information compiled from title searches. The commitment is typed first and the policy is typed second, both from the same search compilation. Nothing on the policy may contradict the search.',
        '',
        'This packet is the title search compilation the plant read before preparing the commitment and the policy. The running note names Nina Berg and Cal Howe. A 1994 deed, instrument 6-188, and a 2018 reconveyance are the hits in the folder. The typist should read those hits before cutting either form. Either form that contradicts the compilation must be retyped. The plant will type the commitment first and the policy second, using the deed copies that sit behind the compilation.',
        '',
        'The land searched is ' + p['parcel_id'] + '.',
        'Vesting stands in ' + p['vested_owner'] + '.',
        'The contract states a purchase price of ' + p['price_txt'] + '.',
        'The commitment we will use is ' + p['commitment_no'] + '.',
        '',
    ]
    lines.extend(exc_lines(p['exceptions'], 'Exception found by the search'))
    lines.append('')
    lines.extend(req_lines(p['requirements'], 'Requirement still a hold'))
    lines.append('')
    lines.append('Plant code: ' + p['cue'] + '.')
    return NL.join(lines)


def render9(p):
    lines = [
        'BRAMBLE COUNTY CLOSING DESK',
        'Package for the table',
        '',
        'Work order: issue title commitments and issue title insurance policies based on information compiled from title searches. The lender wants both documents. The schedules match the search compilation, and the amount is the contract amount.',
        '',
        'This packet is the title search compilation the desk read before issuing the commitment and the policy. Signing happens only after the desk compares the package to the compilation. The search names Tess Ull and Roy Kemp. Instrument 33-419 is a 2006 deed, and a 2017 release closed the old trust deed. The desk compared those hits with the package before signing. The desk matched the package to the deed copies and to the index. Signing waits until that match is done.',
        '',
        'Record vesting is ' + p['vested_owner'] + '.',
        'The certified parcel is ' + p['parcel_id'] + '.',
        '',
    ]
    lines.extend(exc_lines(p['exceptions'], 'Exceptions copied from the rundown, in the order found'))
    lines.append('')
    lines.append('The purchase price on the contract is ' + p['price_txt'] + '.')
    lines.append('The number printed on both documents is ' + p['commitment_no'] + '.')
    lines.extend(req_lines(p['requirements'], 'Requirements'))
    lines.append('Release language: ' + p['cue'] + '.')
    lines.append('Send the policy original to the insured and a commitment copy to the lender.')
    return NL.join(lines)


RENDERERS = (render0, render1, render2, render3, render4, render5, render6, render7, render8, render9)


def cue_ok(text, status, cue):
    toks = set(tokens(text))
    if 'clear' in toks or 'open_items' in text or 'no open' in text.lower():
        return False
    if status == 'clear':
        if 'all requirements satisfied' not in text:
            return False
        for w in ('open', 'outstanding', 'pending'):
            if w in toks:
                return False
        return True
    if cue not in text or cue not in toks:
        return False
    if 'all requirements satisfied' in text:
        return False
    for w in ('open', 'outstanding', 'pending'):
        if w != cue and w in toks:
            return False
    return True


def make_row(seed, i, used):
    spec = SPECS[i % 10]
    status = spec['status']
    cue = spec['cue']
    if (status == 'clear') != (spec['n_req'] == 0):
        fail('req status')
    owner = pick_unique(seed, i, OWNERS, used['owner'], 'owner')
    if owner is None:
        fail('owner')
    used['owner'].add(owner)
    cmt = gen_commitment(seed, i, used['cmt'])
    if cmt is None:
        fail('cmt')
    used['cmt'].add(cmt)
    parcel = gen_parcel(seed, i, used['parcel'])
    if parcel is None:
        fail('parcel')
    used['parcel'].add(parcel)
    excs = take_k(seed, i, EXCEPTIONS, spec['n_exc'], 'exc')
    reqs = take_k(seed, i, REQUIREMENTS, spec['n_req'], 'req')
    price = None
    price_txt = None
    text = None
    attempt = 0
    slot = i % 10
    while attempt < 50:
        raw = digest(seed, f'{i}-price-{attempt}')
        num = int.from_bytes(raw[:4], 'big')
        if slot == 3 or slot == 9:
            cand = 1000000 + (num % 900) * 1000
        elif slot == 4:
            cand = 80000 + (num % 50) * 100
        else:
            cand = 120000 + (num % 4000) * 100
        attempt += 1
        if cand in used['price'] or cand == 233000:
            continue
        price_txt = fmt_price(cand, spec['style'])
        parts = {
            'commitment_no': cmt,
            'parcel_id': parcel,
            'vested_owner': owner,
            'price_txt': price_txt,
            'exceptions': excs,
            'requirements': reqs,
            'cue': cue,
        }
        text = RENDERERS[slot](parts)
        if text.count(price_txt) != 1:
            continue
        if cand not in stated_numbers(text):
            continue
        price = cand
        break
    if price is None:
        fail('price')
    used['price'].add(price)
    facts = {
        'commitment_no': cmt,
        'parcel_id': parcel,
        'vested_owner': owner,
        'purchase_price': price,
        'exceptions': list(excs),
        'requirements': list(reqs),
        'status': status,
    }
    hx = digest(seed, f'id-{i}').hex()[:8]
    ident = 'v-t598-' + hx + '-' + f'{i:02d}'
    return {
        'id': ident,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
        'price_txt': price_txt,
    }


def validate(rows, n):
    seen_id = set()
    seen_in = set()
    seen_wording = {}
    statuses = set()
    blob_parts = []
    fact_keys = [
        'commitment_no',
        'parcel_id',
        'vested_owner',
        'purchase_price',
        'exceptions',
        'requirements',
        'status',
    ]
    for row in rows:
        if list(row.keys()) != ['id', 'sample_no', 'input', 'facts']:
            fail('row keys')
        if 'expected' in row:
            fail('expected')
        ident = row['id']
        if not ident.startswith('v-'):
            fail('id prefix')
        body = ident[2:]
        if not (1 <= len(body) <= 40):
            fail('id len')
        for ch in body:
            if not (ch.isalnum() or ch == '-'):
                fail('id char')
        if ident in seen_id:
            fail('id dup')
        seen_id.add(ident)
        if type(row['sample_no']) is not int or row['sample_no'] != SAMPLE_NO:
            fail('sample')
        facts = row['facts']
        if list(facts.keys()) != fact_keys:
            fail('fact keys')
        for key in ('commitment_no', 'parcel_id', 'vested_owner'):
            val = facts[key]
            if type(val) is not str or val.strip() == '' or val != val.strip():
                fail('str fact')
        if type(facts['purchase_price']) is not int or facts['purchase_price'] <= 0:
            fail('price type')
        if type(facts['exceptions']) is not list or type(facts['requirements']) is not list:
            fail('lists')
        if facts['status'] not in ('clear', 'open_items'):
            fail('status')
        if facts['status'] == 'clear' and facts['requirements'] != []:
            fail('clear reqs')
        if facts['status'] == 'open_items' and len(facts['requirements']) < 1:
            fail('open reqs')
        for item in facts['exceptions'] + facts['requirements']:
            if type(item) is not str or item.strip() == '' or item != item.strip():
                fail('item')
        text = row['input']
        if type(text) is not str or text.strip() == '':
            fail('input')
        folded = fold_input(text)
        if folded in seen_in:
            fail('input dup')
        seen_in.add(folded)
        wording = norm_wording(text)
        seen_wording[wording] = seen_wording.get(wording, 0) + 1
        if not has_phrase(text, facts['commitment_no']):
            fail('cmt missing')
        if not has_phrase(text, facts['parcel_id']):
            fail('parcel missing')
        if not has_phrase(text, facts['vested_owner']):
            fail('owner missing')
        for item in facts['exceptions']:
            if text.count(item) != 1 or not has_phrase(text, item):
                fail('exc missing')
        for item in facts['requirements']:
            if text.count(item) != 1 or not has_phrase(text, item):
                fail('req missing')
        if facts['purchase_price'] not in stated_numbers(text):
            fail('price missing')
        if 'based on information compiled from title searches' not in text:
            fail('basis')
        if 'purchase price' not in text.lower():
            fail('price words')
        statuses.add(facts['status'])
        if facts['status'] == 'clear':
            if not cue_ok(text, 'clear', 'all requirements satisfied'):
                fail('cue clear')
        else:
            found = [w for w in ('open', 'outstanding', 'pending') if w in set(tokens(text))]
            if len(found) != 1 or not cue_ok(text, 'open_items', found[0]):
                fail('cue open')
        rest = text
        for piece in (facts['commitment_no'], facts['parcel_id'], facts['vested_owner']):
            rest = rest.replace(piece, ' ')
        for piece in facts['exceptions'] + facts['requirements']:
            rest = rest.replace(piece, ' ')
        letters = 0
        for ch in rest:
            if ch.isalpha():
                letters += 1
        if letters < 200:
            fail('thin')
        blob_parts.append(text)
    if n >= 2 and len(statuses) < 2:
        fail('enum variety')
    if n >= 1:
        max_share = 0
        for count in seen_wording.values():
            if count > max_share:
                max_share = count
        if max_share * 2 > n:
            fail('wording')
    if n >= 10:
        blob = NL.join(blob_parts)
        for phrase in (
            'prepare title commitments',
            'issue title commitments',
            'prepare title insurance policies',
            'issue title insurance policies',
            'based on information compiled from title searches',
        ):
            if phrase not in blob:
                fail('coverage')


def public_row(row):
    return {
        'id': row['id'],
        'sample_no': row['sample_no'],
        'input': row['input'],
        'facts': row['facts'],
    }


def main():
    self_check()
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = ap.parse_args()
    if args.per_task < 1:
        fail('per-task')
    used = {'owner': set(), 'cmt': set(), 'parcel': set(), 'price': set()}
    built = []
    for i in range(args.per_task):
        built.append(make_row(args.seed, i, used))
    rows = [public_row(row) for row in built]
    validate(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
