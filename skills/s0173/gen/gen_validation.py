import argparse
import hashlib
import json
import datetime

def join_names(names):
    if len(names) == 1:
        return names[0]
    return ', '.join(names[:-1]) + ' and ' + names[-1]

def row_pipe(d):
    return '%s | %s | %s | %s | %s' % (d['doc_id'], d['cue_type'], d['holder'], d['doc_date'], d['cue_status'])

def row_numbered(d, i):
    return '%d. %s - %s - %s - %s - %s' % (i + 1, d['doc_id'], d['cue_type'], d['holder'], d['doc_date'], d['cue_status'])

def row_dash(d):
    return '%s — %s — %s — %s — %s' % (d['doc_id'], d['cue_type'], d['holder'], d['doc_date'], d['cue_status'])

def row_semicolon(d):
    return '%s; %s; %s; %s; %s' % (d['doc_id'], d['cue_type'], d['holder'], d['doc_date'], d['cue_status'])

def row_comma(d):
    return '%s, %s, %s, %s, %s' % (d['doc_id'], d['cue_type'], d['holder'], d['doc_date'], d['cue_status'])

def row_slash(d):
    return '%s / %s / %s / %s / %s' % (d['doc_id'], d['cue_type'], d['holder'], d['doc_date'], d['cue_status'])

def row_paren(d):
    return '%s (%s) holder %s dated %s status %s' % (d['doc_id'], d['cue_type'], d['holder'], d['doc_date'], d['cue_status'])

def row_tab(d):
    sep = chr(9)
    return sep.join([d['doc_id'], d['cue_type'], d['holder'], d['doc_date'], d['cue_status']])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    seed = args.seed
    nl = chr(10)

    subjects = [
        'Harbor Supply Co',
        'Cinder Lane Foods',
        'Blue Kestrel Logistics',
        'Morrow Street Market',
        'Pine and Vale Imports',
        'Alder Row Trading',
        'Quarry Point Services',
        'Linden Bay Produce'
    ]

    related_pool = [
        'Dale Quist',
        'Quist Holdings LLC',
        'Mara Voss',
        'Talon Ridge LLC',
        'Ivo Mercer',
        'Mercer and Sons',
        'Nadia Pell',
        'Pell and Rowe LLC',
        'Owen Tarrant',
        'Tarrant Freight',
        'June Halloway',
        'Halloway Foods',
        'Rex Calder',
        'Calder Supply',
        'Sable Finch',
        'Finch Office Co'
    ]

    doc_types = [
        ('bank_statement', ['bank statement']),
        ('invoice', ['invoice']),
        ('cancelled_check', ['cancelled check', 'check image']),
        ('payroll_register', ['payroll register']),
        ('tax_return', ['tax return']),
        ('general_ledger', ['general ledger']),
        ('expense_report', ['expense report']),
        ('wire_record', ['wire transfer record']),
        ('email', ['email correspondence']),
        ('meeting_notes', ['meeting notes'])
    ]

    statuses = [
        ('in_file', ['RECEIVED', 'on file']),
        ('not_in_file', ['OUTSTANDING', 'not yet obtained'])
    ]

    for n in range(args.per_task):
        h = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
        subject = subjects[h[0] % len(subjects)]
        start = datetime.date(2021 + h[1] % 4, 1 + h[2] % 12, 1 + h[3] % 28)
        end = start + datetime.timedelta(days=30 + h[4] % 300)
        span = (end - start).days + 1
        start_s = start.isoformat()
        end_s = end.isoformat()

        related_count = 1 + h[6] % 3
        selected = []
        for j in range(related_count):
            idx = (h[7 + j] + j * 5) % len(related_pool)
            while related_pool[idx] in selected:
                idx = (idx + 1) % len(related_pool)
            selected.append(related_pool[idx])
        related_text = join_names(selected)

        doc_count = 3 + h[5] % 4
        docs = []
        facts_docs = []
        for i in range(doc_count):
            type_idx = (n + i * 3 + h[10]) % len(doc_types)
            status_idx = (n + i) % 2
            type_name, type_cues = doc_types[type_idx]
            status_name, status_cues = statuses[status_idx]
            cue_type = type_cues[h[11 + i] % len(type_cues)]
            cue_status = status_cues[h[12 + i] % len(status_cues)]
            holder_pool = [subject] + selected + ['Northgate Foods', 'Pell and Rowe LLC']
            holder = holder_pool[h[13 + i] % len(holder_pool)]
            doc_date = start + datetime.timedelta(days=h[14 + i] % span)
            doc_id = f'D-{i + 1:02d}'
            docs.append({
                'doc_id': doc_id,
                'cue_type': cue_type,
                'holder': holder,
                'doc_date': doc_date.isoformat(),
                'cue_status': cue_status
            })
            facts_docs.append({
                'doc_id': doc_id,
                'doc_type': type_name,
                'holder': holder,
                'doc_date': doc_date.isoformat(),
                'status': status_name
            })

        rows_pipe = nl.join(row_pipe(d) for d in docs)
        rows_numbered = nl.join(row_numbered(d, i) for i, d in enumerate(docs))
        rows_dash = nl.join(row_dash(d) for d in docs)
        rows_semicolon = nl.join(row_semicolon(d) for d in docs)
        rows_comma = nl.join(row_comma(d) for d in docs)
        rows_slash = nl.join(row_slash(d) for d in docs)
        rows_paren = nl.join(row_paren(d) for d in docs)
        rows_tab = nl.join(row_tab(d) for d in docs)

        template = n % 10
        if template == 0:
            input_text = f'MEMORANDUM{nl}To: Evidence Unit{nl}From: Case Intake{nl}Re: Investigation file for {subject}{nl}Review period {start_s} through {end_s}. Related parties whose records are also in scope: {related_text}.{nl}Document tracker:{nl}ID | Kind | Holder | Date | Status{nl}{rows_pipe}{nl}Please gather missing items and file the rest.'
        elif template == 1:
            input_text = f'From: records.desk@example.test{nl}To: examiner@example.test{nl}Subject: Records request - {subject}{nl}The review runs {start_s} to {end_s}. Also in scope are {related_text}.{nl}Attached schedule:{nl}{rows_numbered}{nl}Send copies of missing items.'
        elif template == 2:
            input_text = f'CASE INTAKE - FINANCIAL DOCUMENTS{nl}Matter concerning {subject}. Period {start_s} through {end_s}.{nl}Persons/entities linked: {related_text}.{nl}Line items received or requested:{nl}{rows_dash}'
        elif template == 3:
            input_text = f'LEGAL HOLD NOTICE{nl}Matter: {subject}{nl}Hold period: {start_s} to {end_s}{nl}Custodians and related parties: {related_text}{nl}Document control entries:{nl}{rows_semicolon}'
        elif template == 4:
            input_text = f'AUDIT COMMITTEE MEMO{nl}The committee asked for the investigation file on {subject}. The scope is {start_s} through {end_s}. Records for {related_text} are included.{nl}Schedule of documents:{nl}{rows_comma}'
        elif template == 5:
            input_text = f'VENDOR PACKET COVER SHEET{nl}Engagement: {subject}{nl}Review window: {start_s} - {end_s}{nl}Additional parties: {related_text}{nl}Enclosures listed in tracker order:{nl}ID | Kind | Holder | Date | Status{nl}{rows_pipe}'
        elif template == 6:
            input_text = f'DOCUMENT CONTROL LOG{nl}Case: {subject}{nl}Period: {start_s} through {end_s}{nl}Linked records: {related_text}{nl}Log entries:{nl}ID / Type / Holder / Date / Status{nl}{rows_slash}'
        elif template == 7:
            input_text = f'DELIVERY LOG - EVIDENCE ROOM{nl}Re: {subject}{nl}Dates covered: {start_s} to {end_s}{nl}Related parties: {related_text}{nl}Items:{nl}{rows_paren}'
        elif template == 8:
            input_text = f'INVESTIGATION REQUEST FORM{nl}Subject of inquiry: {subject}{nl}Review period: {start_s} through {end_s}{nl}Related parties: {related_text}{nl}Requested and held documents:{nl}{rows_numbered}'
        else:
            input_text = f'TRANSMITTAL{nl}To: Case File{nl}Re: {subject}{nl}Scope: {start_s} through {end_s}{nl}Also named: {related_text}{nl}Contents:{nl}{rows_tab}'

        facts = {
            'subject_name': subject,
            'related_parties': selected,
            'scope_start': start_s,
            'scope_end': end_s,
            'documents': facts_docs
        }
        row = {
            'id': f'v-{n:02d}-{h[:5].hex()}',
            'sample_no': 173,
            'input': input_text,
            'facts': facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
