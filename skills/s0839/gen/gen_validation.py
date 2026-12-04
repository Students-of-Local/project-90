# Blind validation cases for sample 839, beam-modifier planning.

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 839
NL = chr(10)

PAIRS = [
    ('Left Breast', 'Left Lung'),
    ('Right Breast', 'Right Lung'),
    ('Nasal Cavity', 'Left Eye'),
    ('Oral Tongue', 'Mandible'),
    ('Larynx', 'Spinal Cord'),
    ('Right Lung', 'Esophagus'),
    ('Left Parotid', 'Brainstem'),
    ('Chest Wall', 'Pericardium'),
    ('Prostate', 'Rectum'),
    ('Cervix', 'Bladder'),
    ('Whole Brain', 'Left Lens'),
    ('Pancreas', 'Left Kidney'),
    ('Scalp', 'Brain'),
    ('Hypopharynx', 'Spinal Cord'),
    ('Mediastinum', 'Heart'),
    ('Anal Canal', 'Femoral Head'),
]

PHYSICIANS = [
    'Helen Cho',
    'Marcus Hale',
    'Adele Voss',
    'Peter Lang',
    'Ruth Keene',
    'Omar Farid',
    'Claire Nguyen',
    'Simon Pell',
    'Nora Blake',
    'Edith Marsh',
]
DOSIMETRISTS = [
    'Priya Shah',
    'Owen Drake',
    'Nina Cole',
    'Luis Ortega',
    'Grace Feldman',
    'Jonah Adler',
    'Maya Trent',
    'Caleb Ruiz',
    'Irene Solano',
    'Felix Drummond',
]
PHYSICISTS = [
    'Leah Ortiz',
    'Thomas Greer',
    'Paula Nguyen',
    'Evan Brooks',
    'Rita Solomon',
    'Carl Mendoza',
    'Hope Ellison',
    'Victor Ames',
    'June Harlow',
    'Seth Barlow',
]
CLINICS = [
    'Northline Cancer Center',
    'Harbor Glen Radiation Oncology',
    'Cedar Post Therapy',
    'Millwork Regional Cancer',
    'Quarry Hill Cancer Clinic',
    'Westmere Radiation Oncology',
    'Red Lantern Oncology',
    'Brightwater Cancer Pavilion',
    'Oakmere Oncology',
    'Lowridge Therapy Center',
]

ENERGIES = [6, 10, 15, 18]
FRACTIONS = [5, 8, 16, 20, 23, 25, 28, 30, 33, 35]
DPF = [180, 200, 250]
WIDTHS = [4, 7, 9, 11, 12, 13, 14, 17, 19, 21, 22, 24, 28]
WEDGES_NZ = [15, 30, 45, 60]
LIMITS = [700, 900, 1000, 1200, 1500, 1800, 2000, 2200, 2600, 3000, 3400, 4000, 4500, 5000, 5400]

CUES = {
    'yes': ['uneven surface', 'contour irregular'],
    'no': ['flat surface', 'contour regular'],
}
ALL_CUES = ['uneven surface', 'contour irregular', 'flat surface', 'contour regular']

COMP_YES = [
    'Design a compensator for the missing tissue and show it on the beam.',
    'A compensator belongs in the modifier set for this entrance.',
    'Put a compensator on the plan so the slope does not leave hot and cold spots.',
    'Compensator work is open: shape one to match the entrance.',
    'Include a compensator among the devices you submit.',
    'The beam needs a compensator before it is called ready.',
    'Draw the compensator in the planning system and save the thickness map.',
    'Specify a compensator rather than leaving the slope uncorrected.',
    'Add a compensator to the device list for this course.',
    'Compensator planning is part of the work for this entrance.',
]
COMP_NO = [
    'Do not design a compensator; note that the entrance needs none.',
    'Leave every compensator off this plan and record the reason.',
    'No compensator belongs in the modifier set for this entrance.',
    'The plan uses no compensator, and that choice should be explicit.',
    'Skip compensator construction and document the omission.',
    'A compensator is not indicated, so do not invent one.',
    'Keep the compensator slot empty on purpose.',
    'State that compensator thickness is not required here.',
    'Omit the compensator and move on to the other devices.',
    'Compensator planning ends with a clear note that none will be used.',
]
WEDGE_POS = [
    'Plan a wedge filter of %s degrees on the primary beam.',
    'The wedge filter to mount is %s degrees.',
    'Set a wedge filter at %s degrees so the gradient matches the order.',
    'A %s degree wedge filter is part of the requested modifier set.',
    'Use a wedge filter of %s degrees rather than an open beam.',
    'The physician asked for a wedge filter of %s degrees, and the plan should carry it.',
    'Place a %s degree wedge filter in the beam path.',
    'Wedge filter angle for planning is %s degrees.',
    'Include a wedge filter of %s degrees with the other devices.',
    'Dosimetry will apply a wedge filter of %s degrees.',
]
WEDGE_ZERO = [
    'A wedge filter was not requested, so the wedge angle on the plan is 0 degrees.',
    'Record the wedge filter as 0 degrees and treat the beam as open.',
    'The wedge filter line should read 0 degrees because the order leaves it off.',
    'Plan an open beam and write 0 degrees for the wedge filter.',
    'Wedge filter angle is 0 degrees, and wedge hardware stays out of the tray.',
    'Leave the wedge filter unused and enter 0 degrees.',
    'An open field was ordered, which means a wedge filter of 0 degrees.',
    'Do not insert a wedge filter; document 0 degrees instead.',
    'The modifier set includes a wedge filter angle of 0 degrees.',
    'Write 0 degrees on the wedge filter row to show that a wedge was not requested.',
]
SHIELDS = [
    'Shields for the %s are limited to %s cGy.',
    'A shield has to keep the %s from passing %s cGy.',
    'Plan shields around the %s with a cap of %s cGy.',
    'The shield aperture for the %s respects %s cGy.',
    'Custom shields cover the %s, and the cap is %s cGy.',
    'The shield for the %s stops at %s cGy.',
    'The organ to shield is the %s, and its limit is %s cGy.',
    'Place shields for the %s, whose limit is %s cGy.',
    'A poured shield for the %s is capped at %s cGy.',
    'Shield placement for the %s holds the line at %s cGy.',
]

REQUIRED = [
    'treatment_site',
    'prescribed_dose_cgy',
    'fractions',
    'beam_energy_mv',
    'field_width_cm',
    'sensitive_organ',
    'organ_dose_limit_cgy',
    'surface_contour_irregular',
    'wedge_angle_deg',
]
KEYWORDS = [
    'plan',
    'compensator',
    'shield',
    'wedge filter',
    'safe',
    'effective',
    'delivery',
    'radiation treatment',
    'beam modifying',
    'ensure',
]


def digest(seed, n):
    return hashlib.sha256(f'{seed}-{n}'.encode()).digest()


def rng(seed, n, tag):
    raw = digest(seed, n)
    mixed = hashlib.sha256(raw + chr(10).encode() + str(tag).encode()).digest()
    return int.from_bytes(mixed[:8], 'big')


def shuffled(seed, tag, items):
    pool = list(items)
    out = []
    step = 0
    while pool:
        step += 1
        idx = rng(seed, step, tag) % len(pool)
        out.append(pool.pop(idx))
    return out


def fail(msg):
    sys.stderr.write(msg + NL)
    raise SystemExit(1)


def pick_from(seed, n, tag, options, banned):
    opts = [x for x in options if x not in banned]
    if not opts:
        fail('empty ' + tag)
    return opts[rng(seed, n, tag) % len(opts)]


def word_char(ch):
    return ch.isalnum()


def count_phrase(text, phrase):
    count = 0
    start = 0
    while True:
        j = text.find(phrase, start)
        if j < 0:
            return count
        before = text[j - 1] if j else ''
        after_i = j + len(phrase)
        after = text[after_i] if after_i < len(text) else ''
        if (before == '' or not word_char(before)) and (after == '' or not word_char(after)):
            count += 1
        start = j + 1


def standalone_numbers(text):
    found = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            j = i
            while j < n and text[j].isdigit():
                j += 1
            prev = text[i - 1] if i else ''
            nxt = text[j] if j < n else ''
            if prev != '.' and nxt != '.' and prev != '-':
                found.append(int(text[i:j]))
            i = j
        else:
            i += 1
    return found


def wording_key(text):
    out = []
    digit = False
    space = False
    for ch in text:
        if ch.isdigit():
            if not digit:
                out.append('0')
            digit = True
            space = False
        elif ch.isspace():
            digit = False
            if not space:
                out.append(' ')
            space = True
        else:
            digit = False
            space = False
            out.append(ch)
    return ''.join(out).strip()


def fold_key(text):
    out = []
    space = False
    for ch in text.lower():
        if ch.isspace():
            if not space:
                out.append(' ')
            space = True
        else:
            space = False
            out.append(ch)
    return ''.join(out).strip()


def valid_id(ident):
    if not ident.startswith('v-'):
        return False
    rest = ident[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def article_phrase(cue):
    if cue.startswith('uneven'):
        return 'an uneven surface'
    if cue.startswith('flat'):
        return 'a flat surface'
    return cue


def emphasis(irregular, wedge, limit, dose):
    if irregular == 'yes':
        comp = 'The compensator is the piece that keeps the entrance from tilting dose across the target.'
    else:
        comp = 'The compensator is a deliberate omission because the entrance does not need fill.'
    if wedge == 0:
        wed = 'The wedge filter decision is an open field, which still has to be written on the plan.'
    else:
        wed = 'The wedge filter decision is what produces the dose gradient the physician asked for.'
    if limit < dose:
        shield = 'The shield is required so the organ at risk stays under its cap during delivery.'
    else:
        shield = 'The shield is still drawn so the organ at risk is protected even though the cap sits above the prescription.'
    return comp + ' ' + wed + ' ' + shield


def choose_numbers(seed, i, wedge):
    if i == 4:
        energy_opts = [6]
    elif i == 5:
        energy_opts = [18]
    else:
        energy_opts = ENERGIES
    energy = pick_from(seed, i, 'energy', energy_opts, set())
    if i == 0:
        frac_opts = [5, 8]
    elif i == 1:
        frac_opts = [33, 35]
    else:
        frac_opts = FRACTIONS
    fractions = pick_from(seed, i, 'fractions', frac_opts, {energy})
    if i == 2:
        width_opts = [4, 7]
    elif i == 3:
        width_opts = [24, 28]
    else:
        width_opts = WIDTHS
    width = pick_from(seed, i, 'width', width_opts, {energy, fractions})
    banned = {energy, fractions, width}
    if wedge != 0:
        opts = [w for w in WEDGES_NZ if w not in banned]
        if wedge not in opts:
            wedge = opts[rng(seed, i, 'wedgefix') % len(opts)]
    banned.add(wedge)
    start = rng(seed, i, 'dpf') % len(DPF)
    dose = None
    for k in range(len(DPF)):
        cand = DPF[(start + k) % len(DPF)] * fractions
        if cand not in banned:
            dose = cand
            break
    if dose is None:
        dose = DPF[0] * fractions
        while dose in banned:
            dose += 1
    banned.add(dose)
    mode = 'below' if i % 2 == 0 else 'above'
    if mode == 'below':
        pool = [x for x in LIMITS if x not in banned and x < dose]
    else:
        pool = [x for x in LIMITS if x not in banned and x > dose]
    if not pool:
        pool = [x for x in LIMITS if x not in banned]
    if pool:
        limit = pool[rng(seed, i, 'limit') % len(pool)]
    else:
        limit = dose + 750
        while limit in banned:
            limit += 750
    return {
        'energy': energy,
        'fractions': fractions,
        'width': width,
        'wedge': wedge,
        'dose': dose,
        'limit': limit,
        'banned': banned,
    }


def lower_than(dose, banned):
    pool = [x for x in LIMITS if x < dose and x not in banned]
    if pool:
        return pool[-1]
    cand = dose - 100
    if cand <= 0 or cand in banned:
        cand = 700
    return cand


def higher_than(dose, banned):
    pool = [x for x in LIMITS if x > dose and x not in banned]
    if pool:
        return pool[0]
    cand = dose + 750
    if cand in banned:
        cand = dose + 800
    return cand


def force_limit_edges(plans):
    if not any(p['limit'] < p['dose'] for p in plans):
        plans[0]['limit'] = lower_than(plans[0]['dose'], plans[0]['banned'])
    if len(plans) > 1 and not any(p['limit'] > p['dose'] for p in plans):
        host = None
        for p in plans[1:]:
            realistic = [x for x in LIMITS if x > p['dose'] and x not in p['banned']]
            if realistic:
                host = p
                break
        if host is None:
            host = plans[1]
        host['limit'] = higher_than(host['dose'], host['banned'])


def t01(c):
    return NL.join([
        'MEMORANDUM',
        'To: dosimetry at ' + c['clinic'],
        'From: Dr. ' + c['physician'],
        'Planner: ' + c['dosimetrist'],
        'Physics: ' + c['physicist'],
        'Subject: plan the use of beam modifying devices, such as compensators, shields, and wedge filters, to ensure safe and effective delivery of radiation treatment.',
        'Treat the ' + c['site'] + ' with ' + str(c['energy']) + ' MV photons through a field width of ' + str(c['width']) + ' cm.',
        'The signed prescription is ' + str(c['dose']) + ' cGy in ' + str(c['fractions']) + ' fractions.',
        c['shield'],
        'The simulation writeup describes the entrance as ' + c['art'] + '.',
        c['comp'],
        c['wedge'],
        c['emphasis'],
    ])


def t02(c):
    return ' '.join([
        'At the ' + c['clinic'] + ' chart-round, ' + c['physicist'] + ' said radiation treatment stays off the machine until the group can plan beam modifying devices.',
        'The group has to ensure safe and effective delivery, which depends on compensators, shields, and wedge filters.',
        'Dr. ' + c['physician'] + ' assigned ' + c['dosimetrist'] + ' to the case.',
        'The target they named is the ' + c['site'] + '.',
        'Fractionation is ' + str(c['fractions']) + ' fractions carrying ' + str(c['dose']) + ' cGy.',
        'The opening is ' + str(c['width']) + ' cm wide at ' + str(c['energy']) + ' MV.',
        'Everyone agreed the entrance should be called ' + c['art'] + '.',
        c['wedge'],
        c['comp'],
        c['shield'],
        c['emphasis'],
    ])


def t03(c):
    return ' '.join([
        'Simulation handoff from ' + c['clinic'] + ' to ' + c['dosimetrist'] + '.',
        'Plan compensators, shields, and wedge filters as the beam modifying devices to ensure safe and effective delivery of radiation treatment.',
        c['emphasis'],
        'The CT note characterizes the entrance as ' + c['art'] + '.',
        'Field width is ' + str(c['width']) + ' cm and beam energy is ' + str(c['energy']) + ' MV.',
        c['wedge'],
        c['comp'],
        'Dr. ' + c['physician'] + ' prescribed ' + str(c['dose']) + ' cGy to the ' + c['site'] + ' over ' + str(c['fractions']) + ' fractions, and ' + c['physicist'] + ' will confirm the modifier plan.',
        c['shield'],
    ])


def t04(c):
    return NL.join([
        'PHYSICS QUEUE',
        'Clinic: ' + c['clinic'],
        'Planner: ' + c['dosimetrist'],
        'Reviewer: ' + c['physicist'],
        'Physician: Dr. ' + c['physician'],
        'Task: plan the use of beam modifying devices to ensure safe and effective delivery of radiation treatment.',
        'Devices in scope: compensators, shields, and wedge filters.',
        c['shield'],
        'Entrance check on the form is ' + c['art'] + '.',
        c['comp'],
        'Target site ' + c['site'] + ' receives ' + str(c['dose']) + ' cGy in ' + str(c['fractions']) + ' fractions.',
        'Use ' + str(c['energy']) + ' MV and a field width of ' + str(c['width']) + ' cm.',
        c['wedge'],
        c['emphasis'],
    ])


def t05(c):
    return ' '.join([
        'Inbox note from Dr. ' + c['physician'] + ' to ' + c['dosimetrist'] + ', with ' + c['physicist'] + ' copied, ' + c['clinic'] + '.',
        'Before radiation treatment starts, plan the use of beam modifying devices.',
        'Choose compensators, shields, and wedge filters to ensure delivery stays safe and effective.',
        'We are treating the ' + c['site'] + '.',
        'The prescription I signed is ' + str(c['dose']) + ' cGy spread through ' + str(c['fractions']) + ' fractions.',
        'I asked the machine for ' + str(c['energy']) + ' MV and a ' + str(c['width']) + ' cm field.',
        c['shield'],
        'I looked at the beam entry and it is ' + c['art'] + '.',
        c['comp'],
        c['wedge'],
        c['emphasis'],
    ])


def t06(c):
    return NL.join([
        'NIGHT-SHIFT DELIVERY LOG, not yet treated, ' + c['clinic'] + '.',
        'Planner on duty: ' + c['dosimetrist'] + '. Physics on call: ' + c['physicist'] + '.',
        'Dr. ' + c['physician'] + ' will not release the case until someone plans the beam modifying devices.',
        'Compensators, shields, and wedge filters are in scope to ensure safe and effective delivery of radiation treatment.',
        c['emphasis'],
        'Geometry left on the console is ' + str(c['energy']) + ' MV through ' + str(c['width']) + ' cm.',
        c['wedge'],
        'The setup photo shows an entrance that is ' + c['art'] + '.',
        c['comp'],
        'The signed course is ' + str(c['dose']) + ' cGy in ' + str(c['fractions']) + ' fractions for the ' + c['site'] + '.',
        c['shield'],
    ])


def t07(c):
    return ' '.join([
        'Tumor-board scrap for ' + c['clinic'] + ', speaker Dr. ' + c['physician'] + '.',
        'The board asked for a plan that uses beam modifying devices during radiation treatment.',
        c['dosimetrist'] + ' takes compensators.',
        c['physicist'] + ' takes the check on shields and the wedge filter.',
        'Together those choices ensure safe and effective delivery.',
        'Agreed target is the ' + c['site'] + ' to ' + str(c['dose']) + ' cGy across ' + str(c['fractions']) + ' fractions.',
        'Agreed beam is ' + str(c['energy']) + ' MV with a field width of ' + str(c['width']) + ' cm.',
        c['shield'],
        'Board members heard that the entrance is ' + c['art'] + '.',
        c['comp'],
        c['wedge'],
        c['emphasis'],
    ])


def t08(c):
    return NL.join([
        'TRAY CHECK inside the plan packet at ' + c['clinic'] + '.',
        'Use this packet to plan beam modifying devices to ensure safe and effective delivery of radiation treatment.',
        'Work the compensators, the shields, and the wedge filter as one set.',
        c['comp'],
        c['wedge'],
        c['shield'],
        'Field geometry sits at ' + str(c['width']) + ' cm and ' + str(c['energy']) + ' MV.',
        'The packet quotes the entrance as ' + c['art'] + '.',
        'Dr. ' + c['physician'] + ' wrote ' + str(c['fractions']) + ' fractions and ' + str(c['dose']) + ' cGy for the ' + c['site'] + '.',
        c['dosimetrist'] + ' drafts the devices and ' + c['physicist'] + ' signs them.',
        c['emphasis'],
    ])


def t09(c):
    return ' '.join([
        'Pretreatment paragraph for radiation treatment at ' + c['clinic'] + '.',
        c['physicist'] + ' will not release the beam until ' + c['dosimetrist'] + ' plans the beam modifying devices.',
        'That plan covers compensators, shields, and wedge filters and is meant to ensure safe and effective delivery.',
        c['wedge'],
        c['shield'],
        c['comp'],
        'Release waits on staff accepting that the entrance is ' + c['art'] + '.',
        'Width on the beam film is ' + str(c['width']) + ' cm.',
        'Energy on the chart is ' + str(c['energy']) + ' MV.',
        'Dr. ' + c['physician'] + ' signed ' + str(c['fractions']) + ' fractions to deliver ' + str(c['dose']) + ' cGy to the ' + c['site'] + '.',
        c['emphasis'],
    ])


def t10(c):
    return ' '.join([
        'Annotated simulation read-back at ' + c['clinic'] + '.',
        'Annotations were read aloud to ' + c['dosimetrist'] + ' so the modifier plan would be complete.',
        'Dr. ' + c['physician'] + ' and ' + c['physicist'] + ' were in the room.',
        'The job is to plan compensators, shields, and wedge filters, the beam modifying devices that ensure safe and effective delivery of radiation treatment.',
        'They named ' + c['site'] + ' as the site and ' + str(c['width']) + ' cm as the field width.',
        'They named ' + str(c['energy']) + ' MV as the energy and ' + str(c['dose']) + ' cGy in ' + str(c['fractions']) + ' fractions as the course.',
        'The read-back called the entrance ' + c['art'] + '.',
        c['comp'],
        c['wedge'],
        c['shield'],
        c['emphasis'],
    ])


TEMPLATES = [t01, t02, t03, t04, t05, t06, t07, t08, t09, t10]


def assign_cues(seed, flags):
    cues = [None] * len(flags)
    for value, phrases in CUES.items():
        idxs = [i for i, flag in enumerate(flags) if flag == value]
        start = rng(seed, 0, 'cue' + value) % len(phrases)
        for k, i in enumerate(idxs):
            cues[i] = phrases[(start + k) % len(phrases)]
    return cues


def take_bank(seed, tag, indexes, bank):
    order = shuffled(seed, tag, list(range(len(bank))))
    out = {}
    for k, i in enumerate(indexes):
        out[i] = bank[order[k % len(bank)]]
    return out


def place_wedge(wedges, n):
    if n >= 2 and 0 not in wedges[:n]:
        for j in range(n, len(wedges)):
            if wedges[j] == 0:
                wedges[0], wedges[j] = wedges[j], wedges[0]
                break
    if n >= 2 and all(w == 0 for w in wedges[:n]):
        for j in range(n, len(wedges)):
            if wedges[j] != 0:
                wedges[1], wedges[j] = wedges[j], wedges[1]
                break
    return wedges[:n]


def build(seed, n):
    if not (1 <= n <= len(TEMPLATES)):
        fail('per-task out of range')
    if len(PAIRS) < n or len(PHYSICIANS) < n or len(DOSIMETRISTS) < n:
        fail('pool too small')
    if len(PHYSICISTS) < n or len(CLINICS) < n:
        fail('pool too small')
    for site, organ in PAIRS:
        if site.strip() == '' or organ.strip() == '':
            fail('blank name')
        if count_phrase(site, organ) or count_phrase(organ, site):
            fail('overlapping pair')
    pairs = shuffled(seed, 'pairs', PAIRS)[:n]
    flag_pool = ['yes', 'no'] * (n // 2)
    if n % 2:
        flag_pool.append('yes')
    flags = shuffled(seed, 'surface', flag_pool)
    wedge_pool = [0, 0, 15, 30, 45, 60, 15, 30, 45, 60]
    wedges = place_wedge(shuffled(seed, 'wedgeplan', wedge_pool), n)
    templates = shuffled(seed, 'tmpl', TEMPLATES)[:n]
    physicians = shuffled(seed, 'md', PHYSICIANS)[:n]
    dosimetrists = shuffled(seed, 'dos', DOSIMETRISTS)[:n]
    physicists = shuffled(seed, 'phy', PHYSICISTS)[:n]
    clinics = shuffled(seed, 'cli', CLINICS)[:n]
    cues = assign_cues(seed, flags)
    plans = []
    for i in range(n):
        nums = choose_numbers(seed, i, wedges[i])
        site, organ = pairs[i]
        plans.append({
            'site': site,
            'organ': organ,
            'irregular': flags[i],
            'cue': cues[i],
            'physician': physicians[i],
            'dosimetrist': dosimetrists[i],
            'physicist': physicists[i],
            'clinic': clinics[i],
            'template': templates[i],
            'energy': nums['energy'],
            'fractions': nums['fractions'],
            'width': nums['width'],
            'wedge': nums['wedge'],
            'dose': nums['dose'],
            'limit': nums['limit'],
            'banned': nums['banned'],
        })
    force_limit_edges(plans)
    yes_idx = [i for i, p in enumerate(plans) if p['irregular'] == 'yes']
    no_idx = [i for i, p in enumerate(plans) if p['irregular'] == 'no']
    zero_idx = [i for i, p in enumerate(plans) if p['wedge'] == 0]
    pos_idx = [i for i, p in enumerate(plans) if p['wedge'] != 0]
    comp_yes = take_bank(seed, 'compyes', yes_idx, COMP_YES)
    comp_no = take_bank(seed, 'compno', no_idx, COMP_NO)
    wed_pos = take_bank(seed, 'wedpos', pos_idx, WEDGE_POS)
    wed_zero = take_bank(seed, 'wedzero', zero_idx, WEDGE_ZERO)
    shields = take_bank(seed, 'shields', list(range(n)), SHIELDS)
    rows = []
    for i, p in enumerate(plans):
        comp = comp_yes[i] if p['irregular'] == 'yes' else comp_no[i]
        if p['wedge'] == 0:
            wedge_s = wed_zero[i]
        else:
            wedge_s = wed_pos[i] % p['wedge']
        shield_s = shields[i] % (p['organ'], p['limit'])
        ctx = {
            'clinic': p['clinic'],
            'physician': p['physician'],
            'dosimetrist': p['dosimetrist'],
            'physicist': p['physicist'],
            'site': p['site'],
            'dose': p['dose'],
            'fractions': p['fractions'],
            'energy': p['energy'],
            'width': p['width'],
            'art': article_phrase(p['cue']),
            'comp': comp,
            'wedge': wedge_s,
            'shield': shield_s,
            'emphasis': emphasis(p['irregular'], p['wedge'], p['limit'], p['dose']),
        }
        text = p['template'](ctx)
        frag = digest(seed, i).hex()[:6]
        ident = 'v-t839-%02d-%s' % (i, frag)
        facts = {
            'treatment_site': p['site'],
            'prescribed_dose_cgy': p['dose'],
            'fractions': p['fractions'],
            'beam_energy_mv': p['energy'],
            'field_width_cm': p['width'],
            'sensitive_organ': p['organ'],
            'organ_dose_limit_cgy': p['limit'],
            'surface_contour_irregular': p['irregular'],
            'wedge_angle_deg': p['wedge'],
        }
        rows.append({
            'id': ident,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    return rows


def validate(rows, n):
    if len(rows) != n:
        fail('row count')
    ids = []
    folds = []
    words = []
    enums = []
    wedges = []
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            fail('keys')
        if 'expected' in row:
            fail('expected')
        if row['sample_no'] != SAMPLE_NO or type(row['sample_no']) is not int:
            fail('sample')
        if not valid_id(row['id']):
            fail('id')
        ids.append(row['id'])
        facts = row['facts']
        if list(facts) != REQUIRED:
            fail('fact keys')
        text = row['input']
        if type(text) is not str or text.strip() == '':
            fail('input')
        site = facts['treatment_site']
        organ = facts['sensitive_organ']
        if type(site) is not str or site.strip() == '' or count_phrase(text, site) < 1:
            fail('site')
        if type(organ) is not str or organ.strip() == '' or count_phrase(text, organ) < 1:
            fail('organ')
        for key in facts:
            if '_' in key and key in text:
                fail('snake')
        if 'expected' in text or 'sample_no' in text:
            fail('banned word')
        if 'irregular surface' in text or 'regular surface' in text:
            fail('colliding cue')
        nums = [
            facts['prescribed_dose_cgy'],
            facts['fractions'],
            facts['beam_energy_mv'],
            facts['field_width_cm'],
            facts['organ_dose_limit_cgy'],
            facts['wedge_angle_deg'],
        ]
        for num in nums:
            if type(num) is not int:
                fail('type')
        if len(set(nums)) != len(nums):
            fail('dup num')
        flag = facts['surface_contour_irregular']
        if flag not in ('yes', 'no'):
            fail('enum')
        cue_hits = [c for c in ALL_CUES if count_phrase(text, c) > 0]
        if len(cue_hits) != 1 or cue_hits[0] not in CUES[flag]:
            fail('cue')
        if sorted(standalone_numbers(text)) != sorted(nums):
            fail('numbers')
        low = text.lower()
        for kw in KEYWORDS:
            if kw not in low:
                fail('kw')
        enums.append(flag)
        wedges.append(facts['wedge_angle_deg'])
        folds.append(fold_key(text))
        words.append(wording_key(text))
    if len(set(ids)) != len(ids):
        fail('dup id')
    if len(set(folds)) != len(folds):
        fail('dup input')
    freq = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1
    if n >= 2 and any(v * 2 > n for v in freq.values()):
        fail('variety')
    if n >= 2 and set(enums) != {'yes', 'no'}:
        fail('enum coverage')
    if n >= 2 and (0 not in wedges or all(w == 0 for w in wedges)):
        fail('wedge coverage')
    below = False
    above = False
    for row in rows:
        dose = row['facts']['prescribed_dose_cgy']
        limit = row['facts']['organ_dose_limit_cgy']
        if limit < dose:
            below = True
        if limit > dose:
            above = True
    if n >= 2 and not (below and above):
        fail('limit edges')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    rows = build(args.seed, args.per_task)
    validate(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
