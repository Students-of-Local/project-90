import argparse
import hashlib
import json
import sys


class R:
    def __init__(self, key):
        self.k = key
        self.i = 0

    def f(self):
        h = hashlib.sha256((self.k + '-' + str(self.i)).encode()).digest()
        self.i += 1
        return int.from_bytes(h[:8], 'big') / 2.0 ** 64

    def ri(self, a, b):
        return a + int(self.f() * (b - a + 1))

    def ch(self, seq):
        return seq[int(self.f() * len(seq))]

    def p(self, x):
        return self.f() < x

    def shuf(self, seq):
        l = list(seq)
        for i in range(len(l) - 1, 0, -1):
            j = self.ri(0, i)
            l[i], l[j] = l[j], l[i]
        return l


MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
CP = ['Arm-Cell', 'Weld-Bay', 'Pick-Line', 'Cobot-Station', 'Pal-Cell', 'Fin-Cell', 'Paint-Booth', 'Lab-Arm']
CS = ['', '', 'KX', 'MX2', 'Pro', 'R2', 'Gen3', 'LT']
PA = ['Weld', 'Pick', 'Place', 'Palletize', 'Deburr', 'Sealant', 'Dispense', 'Inspect', 'Conveyor', 'Handoff',
      'Spray', 'Polish', 'Machine Tend', 'Screw Drive', 'Label', 'Depalletize', 'Glue Bead', 'Press Load',
      'Vision Scan', 'Rivet']
PB = ['Seam Path', 'Cycle', 'Sequence', 'Routine', 'Home Return', 'Station Loop', 'Main', 'Line Feed', 'Retract',
      'Approach', 'Pattern Alpha', 'Pattern Beta']
PP = ['Gripper Calibration', 'Tool Center Point', 'Joint Limits', 'Payload Data', 'Servo Gains', 'Work Object Frames',
      'Safety Zones', 'Speed Limits', 'Base Frame Offsets', 'Collision Thresholds', 'Encoder Offsets', 'IO Mapping',
      'Fieldbus Config', 'Torque Limits', 'Vision Calibration', 'Home Positions', 'Tool Mass Data',
      'Brake Test Settings']
WHO = ['T. Marsh', 'L. Quist', 'D. Verano', 'S. Holloway', 'P. Ansel', 'M. Orlov']
KT = {0: {'program': 'program', 'parameter_set': 'parameter set'},
      1: {'program': 'PRG', 'parameter_set': 'PARAM'},
      2: {'program': 'program', 'parameter_set': 'param set'}}
CHK = {0: {'yes': ['checksum ok'], 'no': ['checksum mismatch']},
       1: {'yes': ['verified'], 'no': ['checksum failed']},
       2: {'yes': ['checksum matches'], 'no': ['corrupt']},
       3: {'yes': ['checksum ok', 'verified', 'checksum matches'],
           'no': ['checksum mismatch', 'checksum failed', 'corrupt']}}


def date_s(r):
    return '%02d %s %d' % (r.ri(1, 28), r.ch(MON), r.ri(2023, 2025))


def time_s(r):
    return '%02d:%02d' % (r.ri(0, 23), r.ri(0, 59))


def cap(s):
    return s[0].upper() + s[1:]


def gen_name(r, kind, used):
    nm = ''
    for _ in range(60):
        if kind == 'program':
            nm = r.ch(PA) + ' ' + r.ch(PB)
        else:
            nm = r.ch(PP)
        low = nm.lower()
        if all(low not in u and u not in low for u in used):
            return nm
    return nm


def slug(nm):
    return '_'.join(x[:6] for x in nm.lower().split()[:2])


def make_display(r, c):
    cnt = r.ch([1, 2, 3, 3, 4, 4, 5, 5, 6, 7, 8])
    kstyle = r.ri(0, 2)
    cstyle = r.ri(0, 3)
    sst = r.ri(0, 2)
    est = r.ri(0, 3)
    upper = r.p(0.25)
    vfmt = r.ch(['{a}.{b:02d}', '{a}.{b}', '{a}.{b}.{c}'])
    vp = r.ch(['v', 'v', 'V'])
    kinds = ['program' if r.p(0.55) else 'parameter_set' for _ in range(cnt)]
    if cnt >= 2 and len(set(kinds)) == 1:
        kinds[r.ri(0, cnt - 1)] = 'parameter_set' if kinds[0] == 'program' else 'program'
    mode = r.f()
    if mode < 0.2:
        pno = 0.0
    elif mode < 0.85:
        pno = 0.3
    else:
        pno = 0.6
    oks = ['no' if r.p(pno) else 'yes' for _ in range(cnt)]
    if 0.2 <= mode < 0.85 and cnt >= 2 and 'no' not in oks:
        oks[r.ri(0, cnt - 1)] = 'no'
    used = []
    files = []
    D = []
    for i in range(cnt):
        kind = kinds[i]
        nm = gen_name(r, kind, used)
        used.append(nm.lower())
        ver = vp + vfmt.format(a=r.ri(1, 6), b=r.ri(0, 30), c=r.ri(0, 9))
        digits = ''.join(x for x in ver if x.isdigit())
        if kind == 'program':
            size = int(10 ** (3.3 + r.f() * 2.7))
        else:
            size = int(10 ** (2.3 + r.f() * 2.3))
        if est == 0:
            ext = '.bak'
        elif est == 1:
            ext = '.bak' if kind == 'program' else '.bkp'
        elif est == 2:
            ext = '.zip'
        else:
            ext = '.arc'
        fn = slug(nm) + '_v' + digits
        if fn + ext in files:
            fn = fn + '_' + str(i + 1)
        fl = fn + ext
        if upper:
            fl = fl.upper()
        files.append(fl)
        if sst == 1 or (sst == 2 and r.p(0.5)):
            ss = '{:,}'.format(size)
        else:
            ss = str(size)
        chk = r.ch(CHK[cstyle][oks[i]])
        D.append({'name': nm, 'kind': kind, 'kt': KT[kstyle][kind], 'ver': ver, 'file': fl,
                  'size_i': size, 'size': ss, 'ok': oks[i], 'chk': chk, 'abbr': kstyle == 1,
                  'slot': str(r.ri(1, 60)), 'saved': date_s(r) + ' ' + time_s(r)})
    return D


def kn(d):
    if d['abbr']:
        return '%s (%s)' % (d['name'], d['kt'])
    return 'the %s %s' % (d['name'], d['kt'])


def lay_table(r, c, D, cf):
    H = {'name': ['Name', 'Item', 'Entry', 'Title'], 'kind': ['Type', 'Kind', 'Class'],
         'ver': ['Version', 'Ver', 'Rev'], 'file': ['Backup file', 'File', 'Saved as', 'Target file'],
         'size': ['Size (bytes)', 'Bytes', 'Size B', 'Length (bytes)'],
         'chk': ['Integrity', 'Check result', 'Result'], 'slot': ['Slot', 'Idx', 'No.'],
         'saved': ['Saved', 'Last write', 'Timestamp']}
    ex = r.shuf(['slot', 'saved'])[:r.ri(1, 2)]
    order = r.shuf(['name', 'kind', 'ver', 'file', 'size', 'chk'] + ex)
    d0 = date_s(r)
    who = r.ch(WHO)
    lines = []
    if cf:
        lines.append(r.ch(['%s backup register', '%s: backup register']) % c)
        lines.append('Snapshot taken %s by %s.' % (d0, who))
    else:
        lines.append(r.ch(['Backup register pulled after the shift change. Source unit is %s; snapshot taken %s.',
                           'Register for the weekly sweep (%s); unit under backup: %s.']).replace('%s', '{}', 2)
                     .format(*([c, d0] if 'Source' in 'x' else [])) if False else
                     r.ch(['Backup register pulled after the shift change. Source unit is {c}; snapshot taken {d}.',
                           'Register for the weekly sweep on {d}; unit under backup: {c}, operator {w}.']).format(
                         c=c, d=d0, w=who))
    lead = r.p(0.5)
    hdr = [r.ch(H[k]) for k in order]
    key = {'name': 'name', 'kind': 'kt', 'ver': 'ver', 'file': 'file', 'size': 'size', 'chk': 'chk',
           'slot': 'slot', 'saved': 'saved'}

    def row(cells):
        s = ' | '.join(cells)
        return '| ' + s + ' |' if lead else s
    lines.append('')
    lines.append(row(hdr))
    lines.append(row(['---'] * len(hdr)))
    for d in D:
        lines.append(row([d[key[k]] for k in order]))
    lines.append('')
    lines.append('Entries above: %d. Tape copy goes off-site on Friday.' % len(D))
    return lines


def lay_prose(r, c, D, cf):
    d0 = date_s(r)
    if cf:
        intro = r.ch(['{c} was backed up this morning by the night shift ({d}).',
                      '{c} went through the weekly backup run on {d}.']).format(c=c, d=d0)
    else:
        intro = r.ch(['Night shift backed up {c} this morning ({d}), and here is what came off it.',
                      'On {d} the team ran the weekly sweep against {c}; the copies are described below.']).format(
                          c=c, d=d0)
    sents = []
    for d in D:
        t = r.ri(1, 4)
        k = kn(d)
        if t == 1:
            s = '%s %s was written to %s (%s bytes) and came back %s.' % (cap(k), d['ver'], d['file'], d['size'], d['chk'])
        elif t == 2:
            s = 'For %s, tagged %s, the copy is %s at %s bytes; integrity result: %s.' % (k, d['ver'], d['file'], d['size'], d['chk'])
        elif t == 3:
            s = '%s holds %s at %s, %s bytes on disk, and the check showed %s.' % (d['file'], k, d['ver'], d['size'], d['chk'])
        else:
            s = 'We pulled %s at %s into %s: %s bytes, %s.' % (k, d['ver'], d['file'], d['size'], d['chk'])
        sents.append(s)
        if r.p(0.2):
            sents.append(r.ch(['Nothing else was changed on the pendant.', 'The cell stayed idle during the copy.']))
    outro = r.ch(['The next sweep is due in 30 days.', 'Spare media is in drawer 3 of the tool crib.'])
    return [intro + ' ' + ' '.join(sents) + ' ' + outro]


def lay_packet(r, c, D, cf):
    d0 = date_s(r)
    lines = []
    if cf:
        lines += ['=== DOC 1: Controller export header ===', 'Controller: %s' % c,
                  'Export date: %s' % d0, 'Entries in export: %d' % len(D)]
    else:
        lines += ['=== DOC 1: Transmittal ===',
                  'From the cell engineer: attached are the export listing and the job log for %s; please file with the weekly pack.' % c,
                  'Export date: %s' % d0]
    lines.append('')
    lines.append('=== DOC 2: Export listing ===')
    f2 = r.ri(0, 2)
    for i, d in enumerate(D):
        if f2 == 0:
            lines.append('%d. %s / %s / %s' % (i + 1, d['name'], d['kt'], d['ver']))
        elif f2 == 1:
            lines.append('- %s (%s), %s' % (d['name'], d['kt'], d['ver']))
        else:
            lines.append('%s: %s, version %s' % (d['name'], d['kt'], d['ver']))
    lines.append('')
    lines.append('=== DOC 3: Backup job log ===')
    f3 = r.ri(0, 1)
    for d in D:
        if f3 == 0:
            lines.append('%s <- %s: %s bytes, %s' % (d['file'], d['name'], d['size'], d['chk']))
        else:
            lines.append('%s saved to %s, %s bytes, %s' % (d['name'], d['file'], d['size'], d['chk']))
    lines.append('')
    lines.append('=== DOC 4: Note ===')
    lines.append(r.ch(['Note from the shift lead: the USB stick stays in the key cabinet.',
                       'Reminder: tape rotation is Thursday and the spare card lives in drawer 3.',
                       'Cell was idle during the whole export window, no operator was at the pendant.']))
    return lines


def lay_csv(r, c, D, cf):
    H = {'name': ['name', 'item', 'label'], 'kind': ['type', 'kind', 'cls'], 'ver': ['ver', 'version', 'rev'],
         'file': ['file', 'backup_file', 'dest'], 'size': ['bytes', 'size_b', 'length'],
         'chk': ['integrity', 'check', 'result'], 'slot': ['slot', 'idx'], 'saved': ['mtime', 'saved']}
    key = {'name': 'name', 'kind': 'kt', 'ver': 'ver', 'file': 'file', 'size': 'size', 'chk': 'chk',
           'slot': 'slot', 'saved': 'saved'}
    ex = r.shuf(['slot', 'saved'])[:r.ri(1, 2)]
    order = r.shuf(['name', 'kind', 'ver', 'file', 'size', 'chk'] + ex)
    d0 = date_s(r)
    lines = []
    if cf:
        lines.append('%s export, read-only snapshot' % c)
        lines.append('# exported %s' % d0)
    else:
        lines.append('# snapshot from %s, exported %s' % (c, d0))
        lines.append('# fields separated by semicolons')
    lines.append('; '.join(r.ch(H[k]) for k in order))
    for d in D:
        lines.append('; '.join(d[key[k]] for k in order))
    lines.append('# end of export, %d rows' % len(D))
    return lines


def lay_log(r, c, D, cf):
    lines = []
    if cf:
        lines.append('%s backupd session log' % c)
    else:
        lines.append('backupd session log, target unit %s' % c)
    fmt = r.ri(0, 2)
    h = r.ri(0, 5)
    m = 0
    date = date_s(r)
    job = r.ri(100, 900)
    lines.append('%02d:%02d:00 INFO session opened' % (h, m))
    noise = ['INFO scheduler tick', 'NOTE operator badge scan at cell door', 'INFO pendant card free space 5120 MB',
             'INFO drive unit idle']
    for d in D:
        m += r.ri(1, 7)
        if m >= 60:
            h += 1
            m -= 60
        t = '%02d:%02d:%02d' % (h % 24, m, r.ri(0, 59))
        if fmt == 0:
            lines.append('[%s %s] BACKUP %s [%s] %s -> %s size=%s B chk: %s' % (date, t, d['name'], d['kt'], d['ver'], d['file'], d['size'], d['chk']))
        elif fmt == 1:
            job += 1
            lines.append('%s job %d: saved %s (%s, %s) as %s, %s bytes - %s' % (t, job, d['name'], d['kt'], d['ver'], d['file'], d['size'], d['chk']))
        else:
            lines.append("%s %s INFO export %s '%s' rev %s file=%s bytes=%s result=%s" % (date, t, d['kt'], d['name'], d['ver'], d['file'], d['size'], d['chk']))
        if r.p(0.3):
            lines.append('%s %s' % (t, r.ch(noise)))
    lines.append('%02d:%02d:59 INFO session closed' % ((h + 1) % 24, m))
    return lines


LAYS = [lay_table, lay_prose, lay_packet, lay_csv, lay_log]


def norm(s):
    return ' '.join(s.lower().split())


def check(inp, facts, D):
    if facts['controller'] not in inp:
        return False
    for it, d in zip(facts['items'], D):
        for v in (it['name'], it['version'], it['backup_file'], d['size'], d['kt'], d['chk']):
            if v not in inp:
                return False
        if not it['name'].strip():
            return False
    return True


def make_case(seed, n, nonce):
    r = R('%d-%d-%d' % (seed, n, nonce))
    c = '%s %d' % (r.ch(CP), r.ri(1, 48))
    suf = r.ch(CS)
    if suf:
        c += ' ' + suf
    D = make_display(r, c)
    cf = r.p(0.5)
    lay = LAYS[(n + 3 * seed) % 5]
    lines = lay(r, c, D, cf)
    inp = '\n'.join(lines)
    facts = {'controller': c, 'items': [
        {'name': d['name'], 'kind': d['kind'], 'version': d['ver'], 'backup_file': d['file'],
         'size_bytes': d['size_i'], 'checksum_ok': d['ok']} for d in D]}
    return inp, facts, D


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    seen = set()
    out = []
    for n in range(a.per_task):
        for nonce in range(50):
            inp, facts, D = make_case(a.seed, n, nonce)
            k = norm(inp)
            if k in seen or not check(inp, facts, D):
                continue
            seen.add(k)
            out.append({'id': 'd-s%d-t427-%02d' % (a.seed, n), 'sample_no': 427, 'input': inp, 'facts': facts})
            break
    for row in out:
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
