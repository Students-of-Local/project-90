import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

SAMPLE_NO = 819
PERIO = {
    'healthy': ['healthy', 'intact periodontium', 'stage 0'],
    'gingivitis': ['gingivitis', 'plaque-induced gingivitis', 'mild inflammation'],
    'perio_maintenance': ['perio_maintenance', 'periodontal maintenance', 'periodontitis maintenance']
}
CARIES = {
    'low': ['low caries risk', 'low risk', 'caries-free'],
    'moderate': ['moderate caries risk', 'moderate risk', 'medium risk'],
    'high': ['high caries risk', 'high risk', 'active decay']
}
CONTACT = {
    'sms': ['sms', 'text message', 'mobile text'],
    'call': ['call', 'phone call', 'telephone'],
    'email': ['email', 'e-mail', 'electronic mail'],
    'mail': ['mail', 'postcard', 'postal mail']
}
SCHED = {
    'yes': ['already scheduled', 'has booked appointment', 'appointment on calendar', 'yes'],
    'no': ['not scheduled', 'no appointment booked', 'unscheduled', 'no']
}
FIRST = ['Avery', 'Jordan', 'Riley', 'Morgan', 'Casey', 'Taylor', 'Quinn', 'Harper', 'Rowan', 'Sage', 'Blake', 'Drew', 'Emery', 'Finley', 'Gray', 'Hayes', 'Indigo', 'Jules', 'Kai', 'Lane', 'Marlowe', 'Noel', 'Oakley', 'Parker', 'Reese', 'Skyler', 'Tatum', 'Vale', 'Wren', 'Zion']
LAST = ['Alder', 'Birch', 'Cedar', 'Dale', 'Elm', 'Frost', 'Glen', 'Hale', 'Ivy', 'Juniper', 'Kestrel', 'Lark', 'Moss', 'North', 'Orchard', 'Pine', 'Quarry', 'Reed', 'Stone', 'Thorne', 'Umber', 'Vale', 'Willow', 'Yarrow', 'Zephyr']

def digest(seed, n, salt):
    return hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).digest()

def pick(seed, n, salt, seq):
    d = digest(seed, n, salt)
    return seq[int.from_bytes(d[:8], 'big') % len(seq)]

def render(n, facts, cues):
    office = facts['office_id']
    asof = facts['as_of_date']
    pts = facts['patients']
    t = n % 10
    lines = []
    if t == 0:
        lines.append('RECALL COORDINATOR WORKLIST')
        lines.append('Practice: ' + office)
        lines.append('Review date: ' + asof)
        lines.append('Prepared by front desk for hygiene recall review.')
        lines.append('')
        lines.append('Pt ID | Patient | Last hygiene | Perio note | Caries note | Contact pref | Appointment status')
        for p, c in zip(pts, cues):
            lines.append(' | '.join([p['patient_id'], p['patient_name'], p['last_visit_date'], c['perio'], c['caries'], c['contact'], c['sched']]))
    elif t == 1:
        lines.append('HYGIENE RECALL REGISTER')
        lines.append('office_id=' + office + '; review_date=' + asof)
        lines.append('record,patient_name,last_visit,periodontal,caries,contact,scheduled')
        for p, c in zip(pts, cues):
            lines.append(','.join([p['patient_id'], p['patient_name'], p['last_visit_date'], c['perio'], c['caries'], c['contact'], c['sched']]))
    elif t == 2:
        lines.append('FRONT DESK HUDDLE SHEET')
        lines.append('Clinic: ' + office)
        lines.append('As of: ' + asof)
        lines.append('Recall queue notes:')
        for p, c in zip(pts, cues):
            lines.append('- ' + p['patient_name'] + ' (' + p['patient_id'] + ') - last seen ' + p['last_visit_date'] + '; perio: ' + c['perio'] + '; caries: ' + c['caries'] + '; prefers ' + c['contact'] + '; appointment: ' + c['sched'] + '.')
    elif t == 3:
        lines.append('EHR RECALL REPORT')
        lines.append('Facility ' + office)
        lines.append('Report date ' + asof)
        lines.append('Patient recall evaluation')
        for p, c in zip(pts, cues):
            lines.append('Patient: ' + p['patient_name'])
            lines.append('Record: ' + p['patient_id'])
            lines.append('Last hygiene visit: ' + p['last_visit_date'])
            lines.append('Periodontal status: ' + c['perio'])
            lines.append('Caries assessment: ' + c['caries'])
            lines.append('Preferred contact: ' + c['contact'])
            lines.append('Future appointment: ' + c['sched'])
            lines.append('')
    elif t == 4:
        lines.append('MEMORANDUM')
        lines.append('To: Hygiene recall coordinator')
        lines.append('From: Practice manager')
        lines.append('Clinic: ' + office)
        lines.append('Date: ' + asof)
        lines.append('Subject: Recall review packet')
        lines.append('The following patients are on the recall list. Please verify intervals and outreach.')
        for i, (p, c) in enumerate(zip(pts, cues)):
            lines.append(str(i + 1) + '. ' + p['patient_id'] + ' ' + p['patient_name'] + '; last visit ' + p['last_visit_date'] + '; ' + c['perio'] + '; ' + c['caries'] + '; contact ' + c['contact'] + '; ' + c['sched'] + '.')
    elif t == 5:
        lines.append('TICKLER FILE EXPORT')
        lines.append('Office ' + office + ' | As-of ' + asof)
        lines.append('ID Name LastVisit Perio Caries Contact Appt')
        for p, c in zip(pts, cues):
            lines.append('  '.join([p['patient_id'], p['patient_name'], p['last_visit_date'], c['perio'], c['caries'], c['contact'], c['sched']]))
    elif t == 6:
        lines.append('SCHEDULING BACKLOG')
        lines.append('practice=' + office)
        lines.append('review=' + asof)
        lines.append('patient_id|patient|last_hygiene|perio|caries|contact|appointment')
        for p, c in zip(pts, cues):
            lines.append('|'.join([p['patient_id'], p['patient_name'], p['last_visit_date'], c['perio'], c['caries'], c['contact'], c['sched']]))
    elif t == 7:
        lines.append('PERIO RECALL REVIEW FORM')
        lines.append('Clinic ID: ' + office)
        lines.append('Review date: ' + asof)
        lines.append('For each patient below, record the recall inputs.')
        for p, c in zip(pts, cues):
            lines.append('Patient record ' + p['patient_id'] + ': ' + p['patient_name'])
            lines.append('Last hygiene date ' + p['last_visit_date'])
            lines.append('Perio ' + c['perio'])
            lines.append('Caries ' + c['caries'])
            lines.append('Contact ' + c['contact'])
            lines.append('Appointment ' + c['sched'])
            lines.append('')
    elif t == 8:
        lines.append('CLINIC RECALL DASHBOARD SNAPSHOT')
        lines.append('Office: ' + office)
        lines.append('Snapshot date: ' + asof)
        lines.append('Recall panel:')
        for p, c in zip(pts, cues):
            lines.append('[' + p['patient_id'] + '] ' + p['patient_name'] + ' | last ' + p['last_visit_date'] + ' | ' + c['perio'] + ' | ' + c['caries'] + ' | ' + c['contact'] + ' | ' + c['sched'])
    else:
        lines.append('RECALL OUTREACH QUEUE')
        lines.append('Site ' + office)
        lines.append('Queue date ' + asof)
        lines.append('Outreach coordinator use only.')
        for p, c in zip(pts, cues):
            lines.append('Queue entry ' + p['patient_id'] + ' - ' + p['patient_name'] + '. Last hygiene ' + p['last_visit_date'] + '. Perio ' + c['perio'] + '. Caries ' + c['caries'] + '. Contact ' + c['contact'] + '. Appointment ' + c['sched'] + '.')
    return chr(10).join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        d = digest(args.seed, n, 'office')
        office = 'CLINIC-' + str(int.from_bytes(d[:4], 'big') % 1000).zfill(3)
        asof_d = date(2025, 1, 1) + timedelta(days=int.from_bytes(digest(args.seed, n, 'asof')[:4], 'big') % 300)
        asof = asof_d.isoformat()
        count = 1 + int.from_bytes(digest(args.seed, n, 'count')[:4], 'big') % 4
        pts = []
        cues = []
        used_ids = set()
        used_names = set()
        perio_vals = ['healthy', 'gingivitis', 'perio_maintenance']
        caries_vals = ['low', 'moderate', 'high']
        contact_vals = ['sms', 'call', 'email', 'mail']
        sched_vals = ['yes', 'no']
        for j in range(count):
            k = 0
            while True:
                dd = digest(args.seed, n, 'pid-' + str(j) + '-' + str(k))
                pid = 'P-' + str(int.from_bytes(dd[:4], 'big') % 1000).zfill(3)
                if pid not in used_ids:
                    break
                k += 1
            used_ids.add(pid)
            k = 0
            while True:
                dd = digest(args.seed, n, 'name-' + str(j) + '-' + str(k))
                nm = FIRST[int.from_bytes(dd[:4], 'big') % len(FIRST)] + ' ' + LAST[int.from_bytes(dd[4:8], 'big') % len(LAST)]
                if nm not in used_names:
                    break
                k += 1
            used_names.add(nm)
            last_d = asof_d - timedelta(days=30 + int.from_bytes(digest(args.seed, n, 'last-' + str(j))[:4], 'big') % 400)
            perio = perio_vals[(int.from_bytes(digest(args.seed, n, 'perio-' + str(j))[:4], 'big') + n + j) % len(perio_vals)]
            caries = caries_vals[(int.from_bytes(digest(args.seed, n, 'caries-' + str(j))[:4], 'big') + n + 2 * j) % len(caries_vals)]
            contact = contact_vals[(int.from_bytes(digest(args.seed, n, 'contact-' + str(j))[:4], 'big') + n + j) % len(contact_vals)]
            sched = sched_vals[(int.from_bytes(digest(args.seed, n, 'sched-' + str(j))[:4], 'big') + n + j) % len(sched_vals)]
            pts.append({
                'patient_id': pid,
                'patient_name': nm,
                'last_visit_date': last_d.isoformat(),
                'periodontal_status': perio,
                'caries_risk': caries,
                'preferred_contact': contact,
                'scheduled_appointment': sched
            })
            cues.append({
                'perio': pick(args.seed, n, 'perio-cue-' + str(j), PERIO[perio]),
                'caries': pick(args.seed, n, 'caries-cue-' + str(j), CARIES[caries]),
                'contact': pick(args.seed, n, 'contact-cue-' + str(j), CONTACT[contact]),
                'sched': pick(args.seed, n, 'sched-cue-' + str(j), SCHED[sched])
            })
        facts = {
            'office_id': office,
            'as_of_date': asof,
            'patients': pts
        }
        row = {
            'id': 'v-819-' + str(n).zfill(2),
            'sample_no': SAMPLE_NO,
            'input': render(n, facts, cues),
            'facts': facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
