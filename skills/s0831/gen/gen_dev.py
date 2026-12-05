import argparse
import hashlib
import json

RANGES = {
    'male': {'IVSd': (6, 10), 'LVPWd': (6, 10), 'LVIDd': (42, 58), 'LVIDs': (25, 40), 'LA diameter': (30, 40), 'RV basal diameter': (25, 41)},
    'female': {'IVSd': (6, 9), 'LVPWd': (6, 9), 'LVIDd': (38, 52), 'LVIDs': (22, 35), 'LA diameter': (27, 38), 'RV basal diameter': (25, 41)},
}
STRUCTS = ['IVSd', 'LVPWd', 'LVIDd', 'LVIDs', 'LA diameter', 'RV basal diameter']
NOTES = {
    'IVSd': ['parasternal long axis, end-diastole', 'septum, 2D guided M-mode', 'septal wall at end-diastole'],
    'LVPWd': ['posterior wall, end-diastole', 'parasternal long axis', 'inferolateral wall at end-diastole'],
    'LVIDd': ['LV cavity, end-diastole', 'parasternal long axis, leading edge', 'cavity at largest frame'],
    'LVIDs': ['LV cavity, end-systole', 'parasternal long axis', 'cavity at smallest frame'],
    'LA diameter': ['parasternal long axis, end-systole', 'anteroposterior, aortic root level', 'atrium, M-mode'],
    'RV basal diameter': ['apical view, RV-focused', 'basal third of the ventricle', 'apical four-chamber, end-diastole'],
}
CLINICS = ['Northfield Heart Clinic', 'Larch Valley Cardiology', 'Brightwater Medical Imaging', 'Corvin Street Echo Lab', 'Harbor Point Hospital', 'Elmstead Cardiac Diagnostics', 'Quillon Regional Medical Center']
INDICATIONS = ['dyspnea on exertion', 'routine follow-up', 'hypertension review', 'palpitations', 'pre-operative assessment', 'murmur on examination', 'leg swelling', 'family history of cardiomyopathy', 'chest tightness']
DOCS = ['Dr. Ilsa Voronin', 'Dr. Tomas Aldeway', 'Dr. Priya Kestrel', 'Dr. Marek Oyelaran', 'Dr. Hana Brightmoor', 'Dr. Luca Venn']
TECHS = ['R. Dunmore', 'S. Okafar', 'M. Teller', 'J. Haskin', 'L. Prewitt']
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def build(seed, n):
    def r(tag, m):
        return H(seed, n, tag) % m

    # study id
    f = r('idf', 5)
    if f == 0:
        sid = 'ECHO-%04d' % (1000 + r('id', 9000))
    elif f == 1:
        sid = 'E-%04d-%s' % (1000 + r('id', 9000), 'ABCDEFGH'[r('idl', 8)])
    elif f == 2:
        sid = 'TTE%06d' % (100000 + r('id', 900000))
    elif f == 3:
        sid = 'TTE-%05d' % (10000 + r('id', 90000))
    else:
        sid = 'EC%02d-%04d' % (20 + r('idy', 6), 1000 + r('id', 9000))

    sex = 'male' if r('sex', 2) == 0 else 'female'
    if sex == 'male':
        sex_txt = ['Sex: Male', 'Sex: M'][r('sexc', 2)]
    else:
        sex_txt = ['Sex: Female', 'Sex: F'][r('sexc', 2)]

    # structures
    cnt = 3 + r('cnt', 4)
    if r('ord', 3) == 0:
        order = list(STRUCTS)[:cnt] if r('ord2', 2) == 0 else list(STRUCTS)
    else:
        order = sorted(STRUCTS, key=lambda s: H(seed, n, 'o' + s))[:cnt]
    allnorm = (n % 5 == 0)
    unit_mode = r('u', 3)
    meas = []  # (struct, vmm, unit, valstr, factval)
    for s in order:
        lo, hi = RANGES[sex][s]
        k = r('st' + s, 10)
        if allnorm:
            k = 0 if k < 8 else 1
        if k < 4:
            v = lo + r('v' + s, hi - lo + 1)
            b = r('b' + s, 5)
            if b == 0:
                v = lo
            elif b == 1:
                v = hi
        elif k < 7 and not allnorm:
            v = hi + 1 + r('v' + s, 5)
            if r('b' + s, 3) == 0:
                v = hi + 1
        elif not allnorm:
            v = lo - 1 - r('v' + s, 3)
            if s in ('IVSd', 'LVPWd'):
                v = max(v, 3)
            if r('b' + s, 3) == 0:
                v = lo - 1
        else:
            v = hi
        if unit_mode == 0:
            u = 'mm'
        elif unit_mode == 1:
            u = 'cm'
        else:
            u = 'cm' if r('uu' + s, 2) == 0 else 'mm'
        if u == 'mm':
            vs = str(v)
            fv = v
        else:
            vs = '%.1f' % (v / 10.0)
            fv = float(vs)
        meas.append((s, v, u, vs, fv))

    facts = {
        'study_id': sid,
        'sex': sex,
        'measurements': [{'structure': s, 'value': fv, 'unit': u} for (s, v, u, vs, fv) in meas],
    }

    clinic = CLINICS[r('cl', len(CLINICS))]
    ind = INDICATIONS[r('ind', len(INDICATIONS))]
    doc = DOCS[r('doc', len(DOCS))]
    tech = TECHS[r('tech', len(TECHS))]
    age = 28 + r('age', 55)
    hr = 54 + r('hr', 50)
    bp = '%d/%d' % (108 + r('bps', 50), 64 + r('bpd', 28))
    if r('dt', 2) == 0:
        date = '2024-%02d-%02d' % (1 + r('m', 12), 1 + r('d', 28))
    else:
        date = '%d %s 2024' % (1 + r('d', 28), MONTHS[r('m', 12)])
    note_i = lambda s: NOTES[s][r('nt' + s, 3)]

    layout = (n + seed) % 3
    lines = []
    if layout == 0:
        idlabel = ['Study ID', 'Echo Study ID', 'Study ID'][r('il', 3)]
        hdr_id = '%s: %s' % (idlabel, sid)
        if r('first', 2) == 0:
            lines.append(hdr_id + '    Date: ' + date)
            lines.append(clinic + ' - Echocardiography Laboratory')
        else:
            lines.append(clinic + ' - Echocardiography Laboratory')
            lines.append(hdr_id + '    Date: ' + date)
        if r('hdr', 2) == 0:
            lines.append('%s    Age: %d    HR %d bpm    BP %s' % (sex_txt, age, hr, bp))
        else:
            lines.append('Age: %d    %s    BP %s' % (age, sex_txt, bp))
        lines.append('Indication: ' + ind + '    Reader: ' + doc)
        lines.append('')
        head = ['Structure', 'Value', 'Unit', 'Note']
        merged = r('mg', 2) == 0
        mh = ['Structure', 'Meas.', 'Note'] if merged else head
        lines.append(' | '.join(mh))
        for (s, v, u, vs, fv) in meas:
            if merged:
                lines.append('%s | %s %s | %s' % (s, vs, u, note_i(s)))
            else:
                lines.append('%s | %s | %s | %s' % (s, vs, u, note_i(s)))
        lines.append('')
        lines.append('Rhythm: ' + ['sinus', 'sinus, occasional ectopy', 'regular'][r('rh', 3)] + '. Images technically ' + ['adequate', 'good', 'limited'][r('iq', 3)] + '.')
        text = '\n'.join(lines)
    elif layout == 1:
        v = r('pv', 3)
        phr = []
        for i, (s, vv, u, vs, fv) in enumerate(meas):
            form = r('pf%d' % i, 4)
            if form == 0:
                phr.append('%s %s %s' % (s, vs, u))
            elif form == 1:
                phr.append('%s of %s %s' % (s, vs, u))
            elif form == 2:
                phr.append('%s measured %s %s' % (s, vs, u))
            else:
                phr.append('%s: %s %s' % (s, vs, u))
        if len(phr) > 1:
            body = ', '.join(phr[:-1]) + ', and ' + phr[-1]
        else:
            body = phr[0]
        if v == 0:
            s1 = '%s is the Study ID for this transthoracic echo done at %s on %s.' % (sid, clinic, date)
        elif v == 1:
            s1 = 'This transthoracic echo was done at %s on %s under Study ID %s.' % (clinic, date, sid)
        else:
            s1 = '%s, reader %s: Study ID %s, requested for %s.' % (clinic, doc, sid, ind)
        s2 = 'The report header reads %s, age %d, resting HR %d bpm.' % (sex_txt, age, hr)
        s3 = 'On the M-mode and 2D images, %s.' % body
        s4 = 'Indication was ' + ind + '; ' + ['no pericardial effusion was seen', 'rhythm was regular', 'image quality was adequate'][r('s4', 3)] + '.'
        text = ' '.join([s1, s2, s3, s4])
    else:
        half = (len(meas) + 1) // 2
        a, b = meas[:half], meas[half:]
        lines.append('--- REQUISITION ---')
        lines.append('Study ID: ' + sid)
        lines.append('%s | Age %d | Ordered by %s' % (sex_txt, age, doc))
        lines.append('Reason: ' + ind + ' | Site: ' + clinic)
        lines.append('')
        lines.append('--- SONOGRAPHER WORKSHEET (' + tech + ', ' + date + ') ---')
        for (s, vv, u, vs, fv) in a:
            lines.append('%s %s %s - %s' % (s, vs, u, note_i(s)))
        if b:
            lines.append('')
            lines.append('--- WORKSHEET PAGE 2 ---')
            for (s, vv, u, vs, fv) in b:
                lines.append('%s %s %s - %s' % (s, vs, u, note_i(s)))
        lines.append('')
        lines.append('--- TECH NOTE ---')
        lines.append('HR %d bpm, BP %s at scan. ' % (hr, bp) + ['Patient cooperative.', 'Breath-hold limited on some views.', 'Good acoustic windows.'][r('tn', 3)])
        text = '\n'.join(lines)

    return {'id': 'd-s%d-t831-%02d' % (seed, n), 'sample_no': 831, 'input': text, 'facts': facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == '__main__':
    main()
