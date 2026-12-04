import argparse
import hashlib
import json

SAMPLE_NO = 124
NL = chr(10)

ADJ = [
    'Bramble', 'Quarry', 'Lantern', 'Redcliff', 'Pember', 'Halden', 'Vesper', 'Ironwood',
    'Cinder', 'Mossbank', 'Fairledge', 'Stonekettle', 'Weldon', 'Ashmere', 'Brightkiln', 'Lowridge',
]
NOUN = [
    'Millwork', 'Bindery', 'Nurseries', 'Outfitters', 'Glassworks', 'Cartage', 'Foundry', 'Drygoods',
    'Tannery', 'Bookbinders', 'Sailcloth', 'Tinshop', 'Granary', 'Boatyard', 'Creamery', 'Toolroom',
]
FIRST = [
    'Ned', 'Lila', 'Otto', 'Sera', 'Edwin', 'Ruth', 'Paul', 'Ada',
    'Hugh', 'Mara', 'Carl', 'Willa', 'Jonas', 'Etta', 'Ross', 'Fern',
]
LAST = [
    'Harrow', 'Voss', 'Bram', 'Quill', 'Moss', 'Calder', 'Fenwick', 'Lang',
    'Pell', 'Odell', 'Brice', 'Keene', 'Sutter', 'Dalton', 'Yarrow', 'Peck',
]
SUF = {
    'c_corporation': ['Inc', 'Corp', 'Co'],
    's_corporation': ['Inc', 'Co'],
    'partnership': ['LLP', 'Partners'],
}
CUE = {
    'c_corporation': 'C corporation',
    's_corporation': 'S corporation',
    'partnership': 'Partnership',
    'sole_proprietorship': 'Sole proprietorship',
}
PREFIXES = ['CR', 'CD', 'GJ', 'AP', 'AR', 'SJ', 'PJ', 'VB', 'RV', 'WK']
LIMITS = [25000000, 26000000, 27000000, 28000000, 29000000, 30000000, 31000000, 32000000]
CAMPUSES = [
    'Cedar Campus', 'River Campus', 'Mill Campus', 'Prairie Campus', 'Quarry Campus',
    'Lantern Campus', 'Redcliff Campus', 'Pember Campus', 'Halden Campus', 'Vesper Campus',
]

# entity, inventory, method, size class, extra year offsets, entry offsets (event, cash, recorded)
PROFILES = [
    ('c_corporation', 'no', 'cash', 'under', (-4,), [(-1, 0, 0), (-1, 0, -1), (0, 0, 0)]),
    ('c_corporation', 'no', 'cash', 'over', (0,), [(-1, 0, 0), (-1, 0, -1), (0, 0, -1)]),
    ('s_corporation', 'no', 'accrual', 'over', (), [(-1, 0, -1), (-1, 0, 0)]),
    ('s_corporation', 'yes', 'cash', 'over', (), [(-2, -1, -1), (-1, 0, 0), (0, -1, 0)]),
    ('partnership', 'no', 'cash', 'over', (1,), [(-1, 0, 0), (0, -1, -2), (-2, -2, -2), (-1, -1, 0), (0, 0, -1)]),
    ('partnership', 'yes', 'accrual', 'over', (-4, 0), [(-1, 0, -1), (0, -1, 0)]),
    ('sole_proprietorship', 'no', 'cash', 'just_over', (-4, 0), [(-1, 0, 0), (-1, 0, -1), (0, 0, 0)]),
    ('sole_proprietorship', 'yes', 'cash', 'just_under', (), [(-1, 0, 0), (0, -1, -1), (-2, 0, 0), (-1, -1, -1)]),
    ('c_corporation', 'yes', 'accrual', 'exact', (-4,), [(-1, 0, -1), (-1, 0, 0), (0, 0, -2)]),
    ('sole_proprietorship', 'no', 'accrual', 'over', (-4, 0, 1), [(-1, 0, -1), (0, -1, -2)]),
]

TITLES = [
    'REVENUE AGENT ACTIVITY LOG',
    'GROUP MANAGER CASE REFERRAL',
    'CONTROLLER RESPONSE TO THE DOCUMENT REQUEST',
    'BOOKS AND RECORDS INTERVIEW MEMORANDUM',
    'APPEALS PROTEST EXHIBIT',
    'ACCOUNTING METHOD SPECIALIST REFERRAL',
    'EXAMINATION BINDER INDEX AND EXHIBITS',
    'CASE CHRONOLOGY',
    'JOURNAL NARRATIVE WORKPAPER',
    'ADMINISTRATIVE FILE TRANSMITTAL',
]
TASKS = [
    'Assignment: examine this accounting system and these records and determine whether the accounting method used was appropriate and in compliance with the statutory provisions in the excerpt.',
    'The group manager asks the agent to examine the accounting system and the records and to determine whether the method used was appropriate and whether it complies with the statutory provisions.',
    'Examine the accounting system described here and the records attached, and determine whether the accounting method used was appropriate and in compliance with those statutory provisions.',
    'From the interview and the pages below, examine the accounting system and the records to determine whether the method used was appropriate and in compliance with the statutory provisions.',
    'Appeals asks exam to examine the accounting system and the records and determine whether the method used was appropriate and in compliance with the statutory provisions.',
    'Specialist request: examine the accounting system and the accompanying records and determine whether the accounting method used was appropriate and in compliance with the statutory provisions cited.',
    'Use the binder to examine the accounting system and the records and determine whether the method used was appropriate and in compliance with the statutory provisions.',
    'The chronology is the case file for this work. Examine the accounting system and the records and determine whether the accounting method used was appropriate and in compliance with the statutory provisions.',
    'Read the narrative as the exam file. Examine the accounting system and the records and determine whether the method used was appropriate and in compliance with the statutory provisions.',
    'The administrative file is what the agent examines. Examine the accounting system and the records and determine whether the accounting method used was appropriate and in compliance with the statutory provisions.',
]
SYSTEMS = [
    'Accounting system under exam: a double-entry ledger fed by a sales journal and a cash journal, with the method election kept on the permanent file.',
    'System notes from the opening interview: postings run through a general ledger, a receipts journal, and a disbursements journal, and the method election sits in the accounting manual.',
    'The controller describes the system as a general ledger with subsidiary journals for billings and for cash, and points to the method checked on the return.',
    'Bookkeeper description of the system: source papers enter a receipts book and a purchases book, then post to the general ledger under the method on the return.',
    'The protest describes the accounting system as the general ledger and its journal support, kept under the method the return elected.',
    'Referral note on the system: billings, collections, and vendor bills hit the general ledger through the journals, and the return states the method.',
    'The binder describes the system as a chart of accounts, a general ledger, and the books of original entry that feed it.',
    'Chronology of the system: journals for sales and for cash post to the ledger, and the return reports the method.',
    'Narrative of the system: a receipts journal, a disbursements journal, and a general ledger, with the method election on the signed return.',
    'File memo on the system: original entries are journalized, posted to the ledger, and summarized on the return under the method the return reports.',
]
IDENTS = [
    'Examination jacket for {name}. Legal form printed on the face of the return: {cue}. The merchandise line is printed as {inv}. Overall method checked on that return: {method}. The exam year is the calendar period ending in {exam}.',
    'The exam year is the period that closes in {exam}. The method box the preparer checked is {method}. Case caption on the revenue agent folder is {name}. The organizer affidavit states the filer is a {cue}. Return answer on merchandise reads {inv}.',
    'Box for legal form on the filed return is marked {cue}. Controller letterhead names the taxpayer {name}. The letter identifies the exam year as the period ending in {exam}. Merchandise question copied from the return: {inv}. Method the controller says the books follow: {method}.',
    'Method the bookkeeper said is on the return: {method}. The bookkeeper answered the merchandise question with {inv}. Entity classification the campus transcribed: {cue}. The exam year discussed is the period that ends in {exam}. Interview memorandum, taxpayer {name}.',
    'Merchandise statement in the protest: {inv}. The protest names the exam year as the period ending in {exam}. Method the protest says the return used: {method}. Appeals protest caption: {name}. The charter summary in the protest calls the taxpayer a {cue}.',
    'Specialist referral, taxpayer {name}. Method listed on the referral: {method}. The referral sets the exam year as the period that ends in {exam}. Return heading for entity classification reads {cue}. Merchandise flag transcribed on the referral: {inv}.',
    'The method specialist noted the legal form {cue} on the classification sheet. Inventory line copied onto the index: {inv}. Binder index for {name}. Method line copied onto the index: {method}. The index stamps the exam year as the period that ends in {exam}.',
    'The chronology marks the exam year as the period that ends in {exam}. Group chronology, subject {name}. Chronology copies the method line {method}. Chronology copies the merchandise line {inv}. Classification sheet, legal form line, states {cue}.',
    'Method taken from the signed return: {method}. Journal narrative for {name}. The narrative treats the exam year as the period ending in {exam}. Merchandise line taken from that same return: {inv}. Filer type taken from the signed return: {cue}.',
    'The file copies this merchandise line: {inv}. The file identifies the legal form as {cue}. The file copies this method line: {method}. The file marks the exam year as the period that ends in {exam}. Administrative file for {name}.',
]
STATUTES = [
    'Statute clip from the accounting-method provisions. The excerpt prints {limit} as the gross receipts limit in the test the agent applies to the method.',
    'Code excerpt fastened to the referral. That page prints {limit} as the gross receipts limit inside the accounting-method test.',
    'The statutory provision copied into the response prints {limit} as the gross receipts limit.',
    'Statute page the bookkeeper was shown. The page prints {limit} as the gross receipts limit for accounting methods.',
    'Excerpt the appeals officer marked. It prints {limit} as the gross receipts limit in the accounting-method test.',
    'Provision cited on the specialist referral. The citation prints {limit} as the gross receipts limit.',
    'Permanent-file copy of the accounting-method statute. The copy prints {limit} as the gross receipts limit.',
    'Jacket copy of the method statute. The copy prints {limit} as the gross receipts limit for this exam.',
    'Statute page beside the journal narrative. It prints {limit} as the gross receipts limit.',
    'The statutory provision in the administrative file prints {limit} as the gross receipts limit.',
]
RECEIPT_INTRO = [
    'Gross receipts captions copied from the filed returns, in the order the clerk stacked the pages:',
    'Transcripts the referral attaches, stacked as the files room handed them over:',
    'Schedule the controller enclosed, in the order printed on that schedule:',
    'Returns the bookkeeper read from, in the order they were on the desk:',
    'Protest exhibits for gross receipts, in the order stapled to the protest:',
    'Attachments to the referral, in the order clipped behind the cover:',
    'Index exhibits for gross receipts, in binder order rather than date order:',
    'Source pages cited in the chronology, in the order the agent pulled them:',
    'Source lines for the narrative, copied in printout order:',
    'Transcripts in the administrative file, in the order the clerk filed them:',
]
RECEIPT_LINE = [
    'Return transcript for the tax year ending in {y} shows gross receipts {m}.',
    'Filed page for the tax year ending in {y} lists gross receipts {m}.',
    'Controller schedule for the tax year ending in {y} carries gross receipts {m}.',
    'The return for the tax year ending in {y} lists gross receipts {m}.',
    'Protest exhibit for the tax year ending in {y} shows gross receipts {m}.',
    'Referral attachment for the tax year ending in {y} lists gross receipts {m}.',
    'Index exhibit for the tax year ending in {y} carries gross receipts {m}.',
    'Chronology source for the tax year ending in {y} shows gross receipts {m}.',
    'Narrative source for the tax year ending in {y} lists gross receipts {m}.',
    'File transcript for the tax year ending in {y} carries gross receipts {m}.',
]
ENTRY_INTRO = [
    'Journal sample pulled from the general ledger, in the order on the edit list:',
    'Vouchers attached to the referral, in the order the agent ticked them:',
    'Entries the controller copied from the ledger, in that printed order:',
    'Lines the bookkeeper walked through, in the order of the interview:',
    'Vouchers annexed to the protest, in the order on the exhibit list:',
    'Voucher sample on the referral, in the order printed:',
    'Vouchers behind the index, in the order the tabs run:',
    'Vouchers mentioned in the chronology, in the order discussed:',
    'Vouchers in the narrative, in the order the journal lists them:',
    'Vouchers in the file, in the order the folder holds them:',
]
ENTRY_LINE = [
    'Journal {id} shows {m}. Earned or incurred during {ev}. Cash received or paid during {cash}. Booked during {rec}.',
    'Voucher {id} lists {m}. The line was earned or incurred during {ev}. Cash was received or paid during {cash}. The line was booked during {rec}.',
    'Entry {id} carries {m}. Earned or incurred during {ev}. Cash received or paid during {cash}. Booked on the ledger during {rec}.',
    'Sample line {id} shows {m}. The bookkeeper said it was earned or incurred during {ev}, cash was received or paid during {cash}, and it was booked during {rec}.',
    'Protest voucher {id} lists {m}. Earned or incurred during {ev}. Cash received or paid during {cash}. Booked during {rec}.',
    'Referral voucher {id} carries {m}. Earned or incurred during {ev}. Cash received or paid during {cash}. Booked in the journal during {rec}.',
    'Index voucher {id} shows {m}. Earned or incurred during {ev}. Cash received or paid during {cash}. Booked during {rec}.',
    'Chronology voucher {id} lists {m}. Earned or incurred during {ev}. Cash received or paid during {cash}. Booked on the chronology during {rec}.',
    'Narrative voucher {id} carries {m}. Earned or incurred during {ev}. Cash received or paid during {cash}. Booked in the narrative during {rec}.',
    'File voucher {id} shows {m}. Earned or incurred during {ev}. Cash received or paid during {cash}. Booked in the file during {rec}.',
]
NOTES = [
    'The clerk stacked the transcripts as they came off the shelf, not by period.',
    'A page from the examined period was left in the same clip as older returns.',
    'Recognition, cash, and posting are separate dates on these entries.',
    'The interview followed the printout, and the printout is not in date order.',
    'Handwriting in the margin is a bookkeeper note, not an exam change.',
    'The sample is a sample of the ledger, not a trial balance.',
    'Pages came from both the system manual and the filed returns.',
    'The ceiling figure in the excerpt is a statutory test, separate from the captions.',
    'A caption on a return can show the same dollars the excerpt prints as its ceiling.',
    'Staples were removed for this copy, and every line is readable.',
]
ORDERS = [
    ['head', 'task', 'ident', 'system', 'statute', 'receipts', 'entries', 'note'],
    ['head', 'entries', 'receipts', 'statute', 'system', 'ident', 'note', 'task'],
    ['head', 'ident', 'entries', 'note', 'receipts', 'system', 'statute', 'task'],
    ['head', 'statute', 'system', 'receipts', 'note', 'entries', 'task', 'ident'],
    ['head', 'note', 'system', 'entries', 'ident', 'receipts', 'task', 'statute'],
    ['head', 'receipts', 'ident', 'entries', 'statute', 'note', 'task', 'system'],
    ['head', 'system', 'statute', 'ident', 'task', 'note', 'entries', 'receipts'],
    ['head', 'entries', 'ident', 'note', 'system', 'receipts', 'task', 'statute'],
    ['head', 'receipts', 'statute', 'entries', 'note', 'system', 'task', 'ident'],
    ['head', 'task', 'receipts', 'entries', 'ident', 'note', 'system', 'statute'],
]


def fill(text, mapping):
    keys = sorted(mapping, key=len, reverse=True)
    for key in keys:
        text = text.replace('{' + key + '}', str(mapping[key]))
    return text


class Bag:
    def __init__(self, seed, n):
        self.h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.i = 0

    def _b(self):
        if self.i >= len(self.h):
            self.h = hashlib.sha256(self.h).digest()
            self.i = 0
        b = self.h[self.i]
        self.i += 1
        return b

    def u(self, mod):
        x = 0
        for _ in range(4):
            x = (x << 8) | self._b()
        return x % mod


def commas(n):
    s = str(n)
    parts = []
    while s:
        parts.append(s[-3:])
        s = s[:-3]
    return ','.join(reversed(parts))


def money(n, style):
    if style == 0:
        return '$' + commas(n)
    if style == 1:
        return commas(n)
    if style == 2:
        return '$' + str(n)
    return str(n)


def core_amounts(size, limit):
    if size == 'under':
        return [limit - 8000000, limit - 6000000, limit - 4000000]
    if size == 'over':
        return [limit + 2000000, limit + 5000000, limit + 8000000]
    if size == 'exact':
        return [limit - 3000000, limit, limit + 3000000]
    if size == 'just_over':
        return [limit - 3000000, limit, limit + 3000001]
    return [limit - 3000000, limit, limit + 2999999]


def shuffle(items, bag):
    items = list(items)
    i = len(items) - 1
    while i > 0:
        j = bag.u(i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def taxpayer(entity, bag, used):
    name = ''
    for _ in range(48):
        if entity == 'sole_proprietorship':
            name = FIRST[bag.u(len(FIRST))] + ' ' + LAST[bag.u(len(LAST))] + ' ' + NOUN[bag.u(len(NOUN))]
        else:
            name = ADJ[bag.u(len(ADJ))] + ' ' + NOUN[bag.u(len(NOUN))] + ' ' + SUF[entity][bag.u(len(SUF[entity]))]
        if name not in used:
            used.add(name)
            return name
    name = name + ' ' + ADJ[bag.u(len(ADJ))]
    used.add(name)
    return name


def entry_amounts(count, bag):
    base = 18000 + bag.u(15000)
    found = []
    for i in range(count):
        a = base + i * 1375 + bag.u(90)
        if a > 99999:
            a = 18000 + (a % 70000)
        while a in found:
            a += 17
        found.append(a)
    return found


def build(seed, n, used_names):
    k = n % 10
    bag = Bag(seed, n)
    entity, inv, method, size, extras, plans = PROFILES[k]
    exam = 2018 + bag.u(8)
    limit = LIMITS[bag.u(len(LIMITS))]
    name = taxpayer(entity, bag, used_names)
    style = k % 4
    amts = core_amounts(size, limit)
    rot = k % 3
    amts = amts[rot:] + amts[:rot]
    rows = []
    taken = set()
    for off, amt in zip((-1, -2, -3), amts):
        rows.append({'year': exam + off, 'amount': amt})
        taken.add(amt)
    for slot, off in enumerate(extras):
        decoy = limit * 3 + (slot + 1) * 250000
        while decoy in taken:
            decoy += 111000
        taken.add(decoy)
        rows.append({'year': exam + off, 'amount': decoy})
    rows = shuffle(rows, bag)
    amounts = entry_amounts(len(plans), bag)
    prefix = PREFIXES[k]
    start = 5200 + bag.u(2500)
    entries = []
    for i, (ev, cash, rec) in enumerate(plans):
        entries.append({
            'entry_id': '%s-%d' % (prefix, start + i * 7),
            'amount': amounts[i],
            'event_year': exam + ev,
            'cash_year': exam + cash,
            'recorded_year': exam + rec,
        })
    inv_cue = 'Inventory held for sale: ' + ('Yes' if inv == 'yes' else 'No')
    method_cue = 'Cash method' if method == 'cash' else 'Accrual method'
    mapping = {
        'name': name,
        'cue': CUE[entity],
        'inv': inv_cue,
        'method': method_cue,
        'exam': str(exam),
        'limit': money(limit, style),
    }
    blocks = {
        'head': TITLES[k] + ', ' + CAMPUSES[k] + '.',
        'task': TASKS[k],
        'system': SYSTEMS[k],
        'ident': fill(IDENTS[k], mapping),
        'statute': fill(STATUTES[k], mapping),
        'note': NOTES[k],
    }
    rec_lines = [RECEIPT_INTRO[k]]
    for row in rows:
        rec_lines.append(fill(RECEIPT_LINE[k], {'y': str(row['year']), 'm': money(row['amount'], style)}))
    blocks['receipts'] = NL.join(rec_lines)
    ent_lines = [ENTRY_INTRO[k]]
    for ent in entries:
        ent_lines.append(fill(ENTRY_LINE[k], {
            'id': ent['entry_id'],
            'm': money(ent['amount'], style),
            'ev': str(ent['event_year']),
            'cash': str(ent['cash_year']),
            'rec': str(ent['recorded_year']),
        }))
    blocks['entries'] = NL.join(ent_lines)
    text = NL.join(NL.join(['', '']) if False else blocks[key] for key in ORDERS[k])
    text = (NL + NL).join(blocks[key] for key in ORDERS[k])
    facts = {
        'taxpayer': name,
        'entity_type': entity,
        'sells_inventory': inv,
        'method_used': method,
        'exam_year': exam,
        'gross_receipts_limit': limit,
        'gross_receipts': rows,
        'entries': entries,
    }
    return {
        'id': 'v-5299-%02d' % n,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    used = set()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n, used), ensure_ascii=False))


if __name__ == '__main__':
    main()
