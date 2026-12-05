import argparse
import datetime
import hashlib
import json

NL = chr(10)
SAMPLE_NO = 427

PROGRAMS = [
    'seam_east.ls',
    'tray_load.mod',
    'nut_run.jbi',
    'cap_check.tp',
    'home_safe.mod',
    'cycle_b.prg',
    'vision_pick.ls',
    'rivet_row.jbi',
    'deburr_edge.ls',
    'stack_layer.mod',
    'probe_bore.prg',
    'weld_stitch.tp',
]
PARAMETERS = [
    'tcp_offsets.dat',
    'payload_table.vr',
    'zone_map.cfg',
    'servo_gain.vr',
    'io_map.io',
    'frame_user.dt',
    'axis_zero.dat',
    'weld_schedule.dat',
    'gripper_force.vr',
    'user_frames.dt',
    'sys_macros.sv',
    'tool_frame.dt',
]
ROBOTS = [
    'Gantry Welder North',
    'Case Packer 12',
    'Trim Cell B',
    'Glass Load Station',
    'Stator Wind Cell',
    'Hood Hem Robot',
    'Crate Pallet Cell',
    'Sealant Bay 3',
    'Rotor Press Arm',
    'Bin Pick Station',
    'Door Line Robot 2',
    'Axle Paint Cell',
]
BAYS = ['Hall C', 'Dock 2', 'Aisle 4', 'Pit 1', 'Mezzanine West']
TECHS = ['N. Pell', 'C. Okonkwo', 'H. Sato', 'E. Marques', 'D. Feldman', 'A. Idris']
MODELS = ['NX100', 'RC9', 'C5G', 'E02', 'M40']
KIND_CUES = {
    'program': ['program', 'job'],
    'parameter': ['parameter', 'system variables', 'config', 'calibration'],
}
MODES = [
    'incremental',
    'full',
    'incremental',
    'incremental',
    'full',
    'incremental',
    'incremental',
    'full',
    'incremental',
    'incremental',
]
MODE_CUES = [
    'incremental backup',
    'full backup',
    'incremental',
    'changed files only',
    'copy everything',
    'incremental backup',
    'changed files only',
    'full back-up',
    'incremental',
    'incremental backup',
]
SCENARIOS = [
    ['newer', 'older', 'same', 'never', 'touched_today'],
    ['older', 'same', 'newer', 'archived_today', 'never', 'same'],
    ['same', 'older', 'same', 'older'],
    ['never', 'never', 'never', 'never'],
    ['newer', 'same', 'older'],
    ['touched_today', 'same', 'older', 'never'],
    ['same', 'newer', 'archived_today', 'older', 'touched_today'],
    ['never', 'older', 'same', 'newer', 'archived_today', 'touched_today', 'same'],
    ['newer', 'older', 'same', 'never'],
    ['archived_today', 'touched_today', 'same', 'newer', 'older'],
]
PATTERNS = ['mix', 'mix', 'mix', 'mix', 'prog', 'param', 'mix', 'mix', 'mix', 'mix']
TITLES = [
    'From: archive desk',
    'CMMS SHEET',
    'REGISTER EXPORT',
    'SHIFT HANDOVER',
    'PERMIT SLIP',
    'PENDANT DUMP',
    'FILES PRECEDE THE HEADER',
    'NUMBERED FORM',
    'MAINTENANCE LOG PAGE',
    'MEDIA LABEL SHEET',
]
ASIDES = [
    'Mailed from the archive desk after the pendant listing was saved.',
    'CMMS sheet retyped from a torn printout at the cell.',
    'Register export saved when the line stopped for break.',
    'Handover written on the cell laptop before the shift change.',
    'Permit signed in the maintenance office and walked to the cell.',
    'Pendant screen saved to the engineering laptop.',
    'The listing was captured first and the header was added after.',
    'Form filled at the cell, then typed in the office.',
    'Log page continues a visit that started on the previous sheet.',
    'Label text taken from the sleeve of the media stick.',
]
ASKS = [
    'Create the back-up of the robot programs or parameters on the pendant.',
    'Create the back-up of the robot programs or parameters shown on this sheet.',
    'Create the back-up of the robot programs or parameters in this register.',
    'Create the back-up of the robot programs or parameters before the shift change.',
    'Create the back-up of the robot programs or parameters authorized here.',
    'Create the back-up of the robot programs or parameters from this dump.',
    'Create the back-up of the robot programs or parameters listed above.',
    'Create the back-up of the robot programs or parameters on this form.',
    'Create the back-up of the robot programs or parameters for this visit.',
    'Create the back-up of the robot programs or parameters onto the media.',
]
FOLDERS = [
    'md:/hold/archive',
    'md:/cmms/cells',
    'md:/register/vault',
    'md:/shift/drop',
    'md:/permit/media',
    'md:/pendant/export',
    'md:/queue/above',
    'md:/forms/box',
    'md:/log/visit',
    'md:/label/stick',
]
HEADS = [
    ['cell', 'bay', 'day', 'permit', 'model', 'tech', 'ticket', 'folder'],
    ['day', 'permit', 'ticket', 'cell', 'model', 'bay', 'folder', 'tech'],
    ['ticket', 'tech', 'bay', 'cell', 'model', 'folder', 'permit', 'day'],
    ['bay', 'tech', 'cell', 'folder', 'day', 'model', 'permit', 'ticket'],
    ['permit', 'day', 'cell', 'bay', 'ticket', 'model', 'tech', 'folder'],
    ['model', 'folder', 'tech', 'ticket', 'bay', 'permit', 'cell', 'day'],
    ['cell', 'day', 'model', 'permit', 'folder', 'ticket', 'tech', 'bay'],
    ['ticket', 'day', 'permit', 'model', 'cell', 'tech', 'bay', 'folder'],
    ['tech', 'ticket', 'folder', 'bay', 'model', 'cell', 'day', 'permit'],
    ['folder', 'bay', 'model', 'tech', 'day', 'cell', 'ticket', 'permit'],
]
FILE_ORDERS = [
    ['object', 'holds', 'mod', 'bk', 'octets', 'note'],
    ['bk', 'holds', 'object', 'mod', 'note', 'octets'],
    ['note', 'octets', 'object', 'holds', 'bk', 'mod'],
    ['object', 'bk', 'mod', 'holds', 'octets', 'note'],
    ['holds', 'mod', 'object', 'note', 'bk', 'octets'],
    ['mod', 'note', 'bk', 'object', 'octets', 'holds'],
    ['octets', 'object', 'note', 'holds', 'mod', 'bk'],
    ['object', 'note', 'mod', 'octets', 'holds', 'bk'],
    ['bk', 'mod', 'note', 'holds', 'octets', 'object'],
    ['holds', 'bk', 'note', 'mod', 'object', 'octets'],
]


class Bag:
    def __init__(self, seed, n):
        self.seed = str(seed)
        self.n = n
        self.k = 0
        digest = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self._first = int.from_bytes(digest[:8], 'big')

    def u(self, mod):
        if self._first is not None:
            value = self._first
            self._first = None
        else:
            raw = f'{self.seed}-{self.n}-{self.k}'.encode()
            value = int.from_bytes(hashlib.sha256(raw).digest()[:8], 'big')
            self.k += 1
        return value % mod

    def pick(self, seq):
        return seq[self.u(len(seq))]

    def shuffle(self, seq):
        seq = list(seq)
        for i in range(len(seq) - 1, 0, -1):
            j = self.u(i + 1)
            seq[i], seq[j] = seq[j], seq[i]
        return seq


def shift(day, days):
    return day + datetime.timedelta(days=days)


def dates_for(h, day, scenario):
    if scenario == 'never':
        return shift(day, -h.u(90)).isoformat(), 'never'
    if scenario == 'newer':
        gap = 2 + h.u(70)
        backed = shift(day, -gap)
        modified = shift(backed, 1 + h.u(gap - 1))
        return modified.isoformat(), backed.isoformat()
    if scenario == 'older':
        gap = 1 + h.u(40)
        backed = shift(day, -gap)
        modified = shift(backed, -(1 + h.u(50)))
        return modified.isoformat(), backed.isoformat()
    if scenario == 'same':
        backed = shift(day, -h.u(45))
        text = backed.isoformat()
        return text, text
    if scenario == 'touched_today':
        backed = shift(day, -(1 + h.u(30)))
        return day.isoformat(), backed.isoformat()
    modified = shift(day, -(1 + h.u(30)))
    return modified.isoformat(), day.isoformat()


def make_file(h, day, name, kind, cue, scenario):
    modified, backed = dates_for(h, day, scenario)
    return {
        'name': name,
        'kind': kind,
        'cue': cue,
        'mod': modified,
        'bk': backed,
        'octets': f'{1500 + h.u(1800000):,}',
        'decoy': shift(day, -(220 + h.u(300))).isoformat(),
    }


def pick_names(h, pattern, count):
    progs = h.shuffle(PROGRAMS)
    params = h.shuffle(PARAMETERS)
    if pattern == 'prog':
        return [(progs[i], 'program') for i in range(count)]
    if pattern == 'param':
        return [(params[i], 'parameter') for i in range(count)]
    chosen = [(progs[0], 'program'), (params[0], 'parameter')]
    pool = [(progs[i], 'program') for i in range(1, len(progs))]
    pool += [(params[i], 'parameter') for i in range(1, len(params))]
    chosen += h.shuffle(pool)[:count - 2]
    return h.shuffle(chosen)


def header_lines(ctx, order):
    robot = ctx['robot']
    bay = ctx['bay']
    model = ctx['model']
    tech = ctx['tech']
    ticket = ctx['ticket']
    date = ctx['date']
    cue = ctx['cue']
    folder = ctx['folder']
    fields = {
        'cell': f'Cell: {robot}',
        'bay': f'Bay: {bay}',
        'model': f'Pendant family: {model}',
        'tech': f'Tech: {tech}',
        'ticket': f'Ticket: RB-{ticket}',
        'day': f'Backup date: {date}',
        'permit': f'Backup mode: {cue}',
        'folder': f'Folder: {folder}',
    }
    return [fields[key] for key in order]


def file_block(item, order, backup_label):
    fields = {
        'object': f'Object: {item["name"]}',
        'holds': f'Holds: {item["cue"]}',
        'mod': f'Last modified: {item["mod"]}',
        'bk': f'{backup_label}: {item["bk"]}',
        'octets': f'Octets: {item["octets"]}',
        'note': f'Shop note: {item["decoy"]}',
    }
    return [fields[key] for key in order]


def render(slot, ctx):
    backup_label = 'Last backup' if slot % 2 == 0 else 'Last backed up'
    note = 'The shop note is an earlier visit. Read ' + backup_label.lower() + ' and last modified.'
    head = header_lines(ctx, HEADS[slot])
    records = []
    for i, item in enumerate(ctx['files'], 1):
        records.append('Record ' + str(i))
        records.extend(file_block(item, FILE_ORDERS[slot], backup_label))
    opening = [TITLES[slot]]
    if slot == 0:
        opening.append('To: cell controls')
    if slot == 6:
        parts = opening + [note, 'Pendant order follows.'] + records
        parts.append(ASIDES[slot])
        parts.append(ASKS[slot])
        parts.extend(head)
        return NL.join(parts)
    parts = opening + [ASIDES[slot], ASKS[slot], note]
    parts.extend(head)
    parts.append('Pendant order follows.')
    parts.extend(records)
    return NL.join(parts)


def build(seed, n):
    slot = n % 10
    h = Bag(seed, n)
    day = datetime.date(2022, 2, 1) + datetime.timedelta(days=h.u(1400))
    picked = pick_names(h, PATTERNS[slot], len(SCENARIOS[slot]))
    files = []
    for i, pair in enumerate(picked):
        name, kind = pair
        cue = KIND_CUES[kind][(slot + i) % len(KIND_CUES[kind])]
        files.append(make_file(h, day, name, kind, cue, SCENARIOS[slot][i]))
    if slot == 0:
        for item in files:
            if item['kind'] == 'parameter':
                item['name'] = 'weld_tip.tp'
                item['cue'] = 'calibration'
                break
    if slot == 5:
        files.append(make_file(h, day, 'latch_set.tp', 'parameter', 'config', 'newer'))
    if slot == 8:
        host = files[0]
        files.append(make_file(h, day, host['name'], host['kind'], host['cue'], 'older'))
    ctx = {
        'robot': h.pick(ROBOTS),
        'bay': h.pick(BAYS),
        'tech': h.pick(TECHS),
        'model': h.pick(MODELS),
        'ticket': 10000 + h.u(80000),
        'date': day.isoformat(),
        'cue': MODE_CUES[slot],
        'folder': FOLDERS[slot],
        'files': files,
    }
    facts = {
        'robot_name': ctx['robot'],
        'backup_date': ctx['date'],
        'backup_mode': MODES[slot],
        'files': [
            {
                'file_name': item['name'],
                'kind': item['kind'],
                'last_modified': item['mod'],
                'last_backup': item['bk'],
            }
            for item in files
        ],
    }
    return {
        'id': f'v-t16516-{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': render(slot, ctx),
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n), ensure_ascii=False))


if __name__ == '__main__':
    main()
