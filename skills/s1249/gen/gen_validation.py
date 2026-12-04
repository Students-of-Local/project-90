import argparse
import hashlib
import json
import sys

def _digest(seed, i, field):
    return hashlib.sha256(f'{seed}-{i}-{field}'.encode()).digest()

def _pick(seed, i, field, values):
    d = _digest(seed, i, field)
    return values[int.from_bytes(d[:4], 'big') % len(values)]

def _money(x):
    return f'${x:,.2f}'

def _years(x):
    return f'{x:.1f}'

def make_case(seed, i):
    names = ['Mara Ellison', 'Jonas Pike', 'Lena Ortiz', 'Caleb Wynn', 'Priya Nand', 'Owen Marsh', 'Talia Brooks', 'Felix Ardent', 'Nora Voss', 'Ivo Calder', 'Sana Whitlock', 'Milo Fenn', 'Rhea Colton', 'Dane Mercer', 'Elise Harrow', 'Kian Doyle', 'Vera Larkin', 'Arun Patel', 'June Halloway', 'Bram Sutter']
    licenses = ['Business License', 'Marriage License', 'Residential Rental License', 'Food Service Permit', 'Sidewalk Vendor License', 'Hunting License', 'Peddler License', 'Taxi Driver License', 'Charitable Solicitation License', 'Outdoor Dining Permit']
    ages = [17, 18, 19, 21, 24, 27, 31, 34, 38, 42, 45, 51, 58, 63]
    missings = [0, 0, 1, 2, 3]
    inconsistents = [0, 0, 1, 2]
    resids = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0]
    reqs = [0.0, 0.5, 1.0, 2.0, 3.0]
    paids = [0.0, 25.0, 35.0, 50.0, 75.0, 100.0, 150.0, 200.0]
    feereqs = [0.0, 25.0, 35.0, 50.0, 75.0, 100.0, 150.0, 200.0]
    name = _pick(seed, i, 'name', names)
    lic = _pick(seed, i, 'lic', licenses)
    age = _pick(seed, i, 'age', ages)
    missing = _pick(seed, i, 'missing', missings)
    inconsistent = _pick(seed, i, 'inconsistent', inconsistents)
    res = _pick(seed, i, 'res', resids)
    req = _pick(seed, i, 'req', reqs)
    paid = _pick(seed, i, 'paid', paids)
    fee_req = _pick(seed, i, 'feereq', feereqs)
    status = 'submitted' if i % 2 == 0 else 'withdrawn'
    if status == 'submitted':
        cue = _pick(seed, i, 'cue', ['submitted', 'filed'])
    else:
        cue = _pick(seed, i, 'cue', ['withdrawn', 'cancelled by applicant'])
    facts = {'applicant_name': name, 'license_type': lic, 'age': age, 'required_fields_missing': missing, 'fields_inconsistent': inconsistent, 'residency_years': res, 'residency_required': req, 'fee_paid': paid, 'fee_required': fee_req, 'status': status}
    t = i % 10
    if t == 0:
        input_text = f'''MUNICIPAL LICENSING INTAKE WORKSHEET
Case file: LIC-{i:02d}
Applicant: {name}
License category: {lic}
Age at application: {age}
Required fields left blank: {missing}
Conflicting entries noted: {inconsistent}
Residency in jurisdiction: {res:.1f} years
Fee tendered: {_money(paid)} (receipt {i})
Status: {cue}
Rules excerpt: {lic} requires minimum {req:.1f} years residency and a {_money(fee_req)} fee.'''
    elif t == 1:
        input_text = f'''CLERK REVIEW QUEUE — 14 MAY
Row {i + 7} | Applicant {name} | Type {lic} | Age {age} | Blank required fields {missing} | Conflicts {inconsistent} | Residency {res:.1f} yr | Fee paid {_money(paid)} | Status {cue}
Policy note: {lic}: residency minimum {req:.1f} yr; fee {_money(fee_req)}.'''
    elif t == 2:
        input_text = f'''APPLICATION COVER SHEET
Name: {name}
Requested license: {lic}
Age stated: {age}
Checklist: required fields missing = {missing}; inconsistent fields = {inconsistent}
Residency statement: {res:.1f} years
Payment: {_money(paid)} paid; fee schedule {_money(fee_req)} required
Status box: {cue}'''
    elif t == 3:
        input_text = f'''PERMIT PACKET — FRONT DESK
Applicant {name} seeks a {lic}.
Age {age}; completeness review found {missing} required fields blank and {inconsistent} fields in conflict.
Residency claimed: {res:.1f} years.
Treasurer receipt: {_money(paid)} paid.
Fee ordinance: {_money(fee_req)} required.
Disposition: {cue}.'''
    elif t == 4:
        input_text = f'''LICENSING REGISTER EXTRACT
No. {i + 101} Name {name} License {lic} Age {age} ReqMissing {missing} Inconsistent {inconsistent} Residency {res:.1f} Fee paid {_money(paid)} Status {cue}
Fee schedule: {lic} required {_money(fee_req)}; residency rule {req:.1f} years.'''
    elif t == 5:
        input_text = f'''TO: Licensing Counter
RE: {name} — {lic}
The applicant is {age} years old. The file shows {missing} required fields left blank and {inconsistent} inconsistent entries. Residency is {res:.1f} years. Payment received: {_money(paid)}. The required fee is {_money(fee_req)} and the residency minimum is {req:.1f} years. Status: {cue}.'''
    elif t == 6:
        input_text = f'''COUNTER SCREENING LOG
Time 09:{i:02d} | {name} | {lic} | age {age} | required blanks {missing} | conflicts {inconsistent} | residency {res:.1f} yr | paid {_money(paid)} | {cue}
Ordinance table: {lic} — min residency {req:.1f} yr, fee {_money(fee_req)}.'''
    elif t == 7:
        input_text = f'''FRONT COUNTER NOTE — {i + 400}
The clerk recorded {name} as the applicant for a {lic}. Age on the form is {age}. The completeness check marked {missing} required fields missing and {inconsistent} fields inconsistent. The residency line reads {res:.1f} years. The receipt shows {_money(paid)} paid. The desk copy notes status {cue}. The posted rule for {lic} sets {req:.1f} years minimum residency and a {_money(fee_req)} fee.'''
    elif t == 8:
        input_text = f'''MUNICIPAL PERMIT DESK — DAILY BATCH
Batch {i + 20}. Applicant {name}. Requested {lic}. Age {age}. Review: {missing} required fields blank; {inconsistent} conflicting fields. Residency {res:.1f} years. Fee tendered {_money(paid)}. Status {cue}.
Reference: {lic} requires {req:.1f} years residency and {_money(fee_req)} fee.'''
    else:
        input_text = f'''APPLICATION FILE {i + 300}
Name on form: {name}
Category: {lic}
Age entered: {age}
Blank required items: {missing}
Conflicting items: {inconsistent}
Residency entered: {res:.1f} years
Amount paid: {_money(paid)}
Record status: {cue}
Schedule: {lic} — residency {req:.1f} years minimum; fee {_money(fee_req)}.'''
    return {'id': f'v-s1249-{i:02d}', 'sample_no': 1249, 'input': input_text, 'facts': facts}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    for i in range(args.per_task):
        row = make_case(args.seed, i)
        sys.stdout.write(json.dumps(row, separators=(',', ':')) + '\n')

if __name__ == '__main__':
    main()
