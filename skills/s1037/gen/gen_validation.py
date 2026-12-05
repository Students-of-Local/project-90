import argparse
import hashlib
import json
import sys

SORTS = ['name_a_to_z', 'amount_high_to_low', 'record_no']
SORT_CUES = {
    'name_a_to_z': ['alphabetically by name', 'A to Z by name'],
    'amount_high_to_low': ['largest amount first', 'highest amount first'],
    'record_no': ['by record number', 'in record number order']
}
DEPTS = ['Accounting', 'Sales', 'Operations']
NAMES = ['Harbor Supply Co', 'Delta Print Works', 'Birch Lane Cafe', 'Orion Freight', 'Alder Tools', 'Quartz Dental', 'Pine Ridge Clinic', 'Cobalt Media', 'Mesa Grill', 'Tidewater Labs', 'Juniper Books', 'Maple Street Deli', 'Cedar Point Realty', 'Summit Office Supply', 'Willow Creek Studio', 'Granite Peak Metals', 'Silver Birch Cafe', 'Redwood Legal', 'Blue Harbor Logistics', 'Greenfield Nursery']
ORDERS = [
    ['record_no', 'name', 'dept', 'amount'],
    ['amount', 'dept', 'name', 'record_no'],
    ['name', 'amount', 'record_no', 'dept'],
    ['record_no', 'amount', 'name', 'dept'],
    ['dept', 'record_no', 'amount', 'name'],
    ['name', 'dept', 'amount', 'record_no'],
    ['amount', 'name', 'dept', 'record_no'],
    ['record_no', 'dept', 'name', 'amount'],
    ['dept', 'amount', 'record_no', 'name'],
    ['name', 'record_no', 'amount', 'dept']
]

def digest(seed, i):
    return hashlib.sha256((seed + '-' + str(i)).encode()).digest()

def pick(d, off, mod):
    k = off % 28
    return int.from_bytes(d[k:k+4], 'big') % mod

def money(amount, style):
    if style == 0:
        return '$' + format(amount, ',.2f')
    if style == 1:
        return format(amount, ',.2f') + ' dollars'
    if style == 2:
        return 'USD ' + format(amount, ',.2f')
    return format(amount, '.2f')

def mrow(r, order, style, sep):
    vals = []
    for k in order:
        if k == 'amount':
            vals.append(money(r['amount'], style))
        else:
            vals.append(r[k])
    return sep.join(vals)

def make_facts(seed, i):
    d = digest(seed, i)
    sort_order = SORTS[i % len(SORTS)]
    retrieve_dept = DEPTS[(i + 1) % len(DEPTS)]
    master_n = 3 + pick(d, 0, 6)
    updates_n = 1 + pick(d, 2, 5)
    if updates_n > master_n:
        updates_n = master_n
    merge_n = 1 + pick(d, 4, 5)
    base = 100 + pick(d, 6, 800)
    master = []
    for j in range(master_n):
        rec = 'R-' + format(base + j, '03d')
        name = NAMES[(pick(d, 8, len(NAMES)) + j) % len(NAMES)]
        dept = DEPTS[(i + j) % len(DEPTS)]
        cents = 100 + pick(d, 10 + 2 * j, 900000)
        amount = round(cents / 100.0, 2)
        master.append({'record_no': rec, 'name': name, 'dept': dept, 'amount': amount})
    updates = []
    used = set()
    for u in range(updates_n):
        idx = (pick(d, 30 + 2 * u, master_n) + u) % master_n
        while idx in used:
            idx = (idx + 1) % master_n
        used.add(idx)
        rec = master[idx]['record_no']
        cents = 100 + pick(d, 40 + 2 * u, 900000)
        new_amount = round(cents / 100.0, 2)
        updates.append({'record_no': rec, 'new_amount': new_amount})
    merge = []
    used_new = set()
    for m in range(merge_n):
        repeat = (d[(50 + m) % 32] % 3 == 0) and m > 0
        if repeat:
            src = master[pick(d, 60 + m, master_n)]
            merge.append({'record_no': src['record_no'], 'name': src['name'], 'dept': src['dept'], 'amount': src['amount']})
        else:
            recnum = base + 20 + m
            rec = 'R-' + format(recnum, '03d')
            while rec in used_new or any(x['record_no'] == rec for x in master):
                recnum += 1
                rec = 'R-' + format(recnum, '03d')
            used_new.add(rec)
            name = NAMES[(pick(d, 70 + m, len(NAMES)) + m) % len(NAMES)]
            dept = DEPTS[(i + m + 1) % len(DEPTS)]
            cents = 100 + pick(d, 80 + 2 * m, 900000)
            amount = round(cents / 100.0, 2)
            merge.append({'record_no': rec, 'name': name, 'dept': dept, 'amount': amount})
    return {'sort_order': sort_order, 'retrieve_dept': retrieve_dept, 'master': master, 'updates': updates, 'merge_file': merge}

def build_input(seed, i, facts):
    sort_cue = SORT_CUES[facts['sort_order']][i % 2]
    dept = facts['retrieve_dept']
    master = facts['master']
    updates = facts['updates']
    merge = facts['merge_file']
    style = i % 4
    order = ORDERS[i % len(ORDERS)]
    sep = ' | '
    lines = []
    if i % 10 == 0:
        lines.append('WORK ORDER PACKET - DOCUMENT CONTROL')
        lines.append('Request: compile the ' + dept + ' list ' + sort_cue + '.')
        lines.append('MASTER RECORD LIST (printed order):')
        for r in master:
            lines.append(mrow(r, order, style, sep))
        lines.append('UPDATE MEMO:')
        for u in updates:
            lines.append('Correction ' + u['record_no'] + ': replace amount with ' + money(u['new_amount'], style) + '.')
        lines.append('MERGE FILE (second file):')
        for r in merge:
            lines.append(mrow(r, order, style, sep))
        lines.append('End of packet.')
    elif i % 10 == 1:
        lines.append('VENDOR INVOICE PACKET')
        lines.append('Note: pull ' + dept + ' records and compile ' + sort_cue + '.')
        lines.append('Invoice register:')
        for r in master:
            lines.append(mrow(r, order, style, ' ; '))
        lines.append('Memo corrections:')
        for u in updates:
            lines.append(u['record_no'] + ' corrected to ' + money(u['new_amount'], style))
        lines.append('Second file rows:')
        for r in merge:
            lines.append(mrow(r, order, style, ' ; '))
        lines.append('Packet closes.')
    elif i % 10 == 2:
        lines.append('BUDGET APPROPRIATION AND PURCHASING REGISTER')
        lines.append('Tasking: retrieve ' + dept + ' entries, apply memo, merge second file, sort ' + sort_cue + '.')
        lines.append('Appropriation schedule:')
        for r in master:
            lines.append(mrow(r, order, style, sep))
        lines.append('Adjustment memo:')
        for u in updates:
            lines.append('Line ' + u['record_no'] + ' new amount ' + money(u['new_amount'], style))
        lines.append('Merge schedule:')
        for r in merge:
            lines.append(mrow(r, order, style, sep))
        lines.append('Register ends.')
    elif i % 10 == 3:
        lines.append('RAW DATA FILE WITH CODEBOOK')
        lines.append('Codebook: record_no = R-###; name = account name; dept = department; amount = dollars.')
        lines.append('Query: ' + dept + ' only, ' + sort_cue + '.')
        lines.append('Data rows:')
        for r in master:
            lines.append(mrow(r, order, style, sep))
        lines.append('Update lines:')
        for u in updates:
            lines.append(u['record_no'] + ' -> ' + money(u['new_amount'], style))
        lines.append('Merge rows:')
        for r in merge:
            lines.append(mrow(r, order, style, sep))
        lines.append('File terminator.')
    elif i % 10 == 4:
        lines.append('DELIVERY LOG')
        lines.append('Dispatch request: compile ' + dept + ' accounts ' + sort_cue + '.')
        lines.append('Log entries:')
        for r in master:
            lines.append(mrow(r, order, style, sep))
        lines.append('Revisions:')
        for u in updates:
            lines.append('Revision for ' + u['record_no'] + ' sets amount to ' + money(u['new_amount'], style))
        lines.append('Additional manifest:')
        for r in merge:
            lines.append(mrow(r, order, style, sep))
        lines.append('Log closed.')
    elif i % 10 == 5:
        lines.append('COMMERCIAL INVOICE AND RECORDS EXCERPT')
        lines.append('Instruction: retrieve ' + dept + ', merge attachment, update amounts, output ' + sort_cue + '.')
        lines.append('Master excerpt:')
        for r in master:
            lines.append(mrow(r, order, style, sep))
        lines.append('Credit memo:')
        for u in updates:
            lines.append('Credit line ' + u['record_no'] + ' amount ' + money(u['new_amount'], style))
        lines.append('Attachment rows:')
        for r in merge:
            lines.append(mrow(r, order, style, sep))
        lines.append('Excerpt ends.')
    elif i % 10 == 6:
        lines.append('PAYROLL REGISTER')
        lines.append('Payroll request: ' + dept + ' records, ' + sort_cue + '.')
        lines.append('Register:')
        for r in master:
            lines.append(mrow(r, order, style, sep))
        lines.append('Payroll adjustments:')
        for u in updates:
            lines.append('Adjustment ' + u['record_no'] + ' to ' + money(u['new_amount'], style))
        lines.append('New hires file:')
        for r in merge:
            lines.append(mrow(r, order, style, sep))
        lines.append('Register closed.')
    elif i % 10 == 7:
        lines.append('RECORDS REQUEST FORM')
        lines.append('Form field 1: department ' + dept + '.')
        lines.append('Form field 2: order ' + sort_cue + '.')
        lines.append('Master table:')
        for r in master:
            lines.append(mrow(r, order, style, sep))
        lines.append('Update memo:')
        for u in updates:
            lines.append('Memo item ' + u['record_no'] + ' new value ' + money(u['new_amount'], style))
        lines.append('Merge file:')
        for r in merge:
            lines.append(mrow(r, order, style, sep))
        lines.append('Form submitted.')
    elif i % 10 == 8:
        lines.append('SPREADSHEET EXPORT WITH NOTES')
        lines.append('Filter: ' + dept + '. Sort: ' + sort_cue + '.')
        lines.append('Sheet1 master:')
        for r in master:
            lines.append(mrow(r, order, style, sep))
        lines.append('Sheet2 updates:')
        for u in updates:
            lines.append(u['record_no'] + ' new amount ' + money(u['new_amount'], style))
        lines.append('Sheet3 merge:')
        for r in merge:
            lines.append(mrow(r, order, style, sep))
        lines.append('Export note ends.')
    else:
        lines.append('DOCUMENT CONTROL LOG')
        lines.append('Control instruction: merge second file, update memo, retrieve ' + dept + ', compile ' + sort_cue + '.')
        lines.append('Control log master:')
        for r in master:
            lines.append(mrow(r, order, style, sep))
        lines.append('Control log updates:')
        for u in updates:
            lines.append('Control update ' + u['record_no'] + ' amount ' + money(u['new_amount'], style))
        lines.append('Control log merge:')
        for r in merge:
            lines.append(mrow(r, order, style, sep))
        lines.append('Control log ends.')
    return chr(10).join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    for i in range(n):
        facts = make_facts(args.seed, i)
        inp = build_input(args.seed, i, facts)
        row = {'id': 'v-s1037-' + format(i, '02d'), 'sample_no': 1037, 'input': inp, 'facts': facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + chr(10))

if __name__ == '__main__':
    main()
