'''Blind validation cases for molecular dataset analysis.'''

import argparse
import hashlib
import json

SAMPLE_NO = 533
NL = chr(10)
TAB = chr(9)

TISSUES = ['Renal', 'Hepatic', 'Neural', 'Myeloid', 'Dermal', 'Cardiac', 'Pulmonary', 'Gastric', 'Adrenal', 'Thyroid', 'Splenic', 'Ocular']
KINDS = ['Panel', 'Cohort', 'Culture', 'Lysate', 'Biopsy', 'Lineage', 'Organoid', 'Explants']
TAGS = ['Batch', 'Run', 'Lane', 'Plate', 'Wave', 'Series', 'Round', 'Group']
SERIES = ['Alpha', 'Bravo', 'Cedar', 'Delta', 'Echo', 'Foxtrot', 'Granite', 'Indigo', 'Juniper', 'Kiln']
STAFF = ['L. Voss', 'H. Moreau', 'S. Pell', 'R. Okonkwo', 'M. Adeyemi', 'K. Sato', 'E. Berg', 'N. Ibarra']
PLACES = ['Northwing Core', 'East Annex Bench', 'Cedar Wing', 'Upland Suite', 'Maple Instrument Room', 'South Gallery Lab']
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
STEMS = ['BRD', 'KLF', 'ZXN', 'QOR', 'VMP', 'HLX', 'TNX', 'YRD', 'CQP', 'MFN', 'SLX', 'NWR', 'DPK', 'GZT', 'RBV', 'LQM']
MIN_H = [58, 67, 75, 83, 92, 108, 117, 125, 133, 142, 158, 167, 175, 183, 192, 225]
MAX_UNITS = [10, 50, 100, 125, 250, 500, 1000]
RIDERS = ['amber', 'birch', 'cobalt', 'dune', 'elm', 'flint', 'grove', 'hazel', 'iris', 'jade']
INSTR = {
    'microarray': ['slide scanner bay', 'cartridge reader'],
    'proteomics': ['orbitrap analyzer', 'tof analyzer'],
    'sequencing': ['short-read flowcell', 'patterned flowcell'],
}
BASE_ROLES = [
    ('pos', 1, 'big', 'low', 'present'),
    ('neg', -1, 'big', 'low', 'present'),
    ('pos', 1, 'exact', 'low', 'present'),
    ('pos', -1, 'big', 'equal', 'present'),
    ('pos', 1, 'big', 'low', 'absent'),
    ('pos', 1, 'small', 'low', 'present'),
    ('pos', -1, 'big', 'high', 'present'),
    ('pos', 1, 'small', 'high', 'absent'),
    ('pos', 1, 'big', 'low', 'present'),
    ('pos', -1, 'exact', 'low', 'present'),
    ('pos', 1, 'big', 'equal', 'absent'),
    ('pos', -1, 'small', 'equal', 'present'),
]
STYLES = [
    {'assay': 'microarray', 'cue': 'probe set', 'call': 'long', 'purpose': 'clinical', 'nfeat': 6, 'render': 'worksheet'},
    {'assay': 'proteomics', 'cue': 'mass spectrometry', 'call': 'short', 'purpose': 'basic', 'nfeat': 8, 'render': 'notebook'},
    {'assay': 'sequencing', 'cue': 'RNA-seq', 'call': 'long', 'purpose': 'clinical', 'nfeat': 5, 'render': 'memo'},
    {'assay': 'microarray', 'cue': 'microarray', 'call': 'short', 'purpose': 'basic', 'nfeat': 11, 'render': 'matrix'},
    {'assay': 'proteomics', 'cue': 'proteomics', 'call': 'long', 'purpose': 'clinical', 'nfeat': 7, 'render': 'delivery'},
    {'assay': 'sequencing', 'cue': 'sequencing', 'call': 'short', 'purpose': 'basic', 'nfeat': 9, 'render': 'blocks'},
    {'assay': 'microarray', 'cue': 'probe set', 'call': 'long', 'purpose': 'clinical', 'nfeat': 5, 'render': 'pathology'},
    {'assay': 'proteomics', 'cue': 'mass spectrometry', 'call': 'short', 'purpose': 'basic', 'nfeat': 12, 'render': 'appendix'},
    {'assay': 'sequencing', 'cue': 'RNA-seq', 'call': 'long', 'purpose': 'clinical', 'nfeat': 10, 'render': 'packet'},
    {'assay': 'sequencing', 'cue': 'sequencing', 'call': 'short', 'purpose': 'basic', 'nfeat': 6, 'render': 'letter'},
]


def pack_h(h):
    h = int(h)
    if abs(h) % 10 == 0:
        return None
    sign = '-' if h < 0 else ''
    a = -h if h < 0 else h
    text = f'{sign}{a // 100}.{a % 100:02d}'
    val = json.loads(text)
    if json.dumps(val) != text:
        return None
    return text, val


def p_pack(units):
    units = int(units)
    if units < 1 or units > 9999:
        return None
    text = f'0.{units:04d}'.rstrip('0')
    if text.endswith('.'):
        text += '0'
    val = json.loads(text)
    if json.dumps(val) != text:
        return None
    return text, val


def make_draw(seed):
    state = {'n': 0}

    def draw():
        n = state['n']
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        state['n'] = n + 1
        return int.from_bytes(digest, 'big')

    def randint(a, b):
        if a > b:
            a, b = b, a
        return a + draw() % (b - a + 1)

    def pick(seq):
        return seq[draw() % len(seq)]

    return randint, pick


def choose_min(randint, i):
    start = randint(0, len(MIN_H) - 1)
    for k in range(len(MIN_H)):
        h = MIN_H[(start + i + k) % len(MIN_H)]
        packed = pack_h(h)
        if packed:
            return h, packed
    return 125, pack_h(125)


def choose_max(randint, i):
    start = randint(0, len(MAX_UNITS) - 1)
    for k in range(len(MAX_UNITS)):
        units = MAX_UNITS[(start + i + k) % len(MAX_UNITS)]
        packed = p_pack(units)
        if packed:
            return units, packed
    return 500, p_pack(500)


def delta_for(min_h, mag, sign, randint):
    if mag == 'exact':
        d = min_h
    elif mag == 'small':
        d = min_h // 3
        if d % 10 == 0:
            d += 3
        if d >= min_h or d < 13:
            d = 13
    else:
        d = min_h + 41 + randint(0, 6) * 13
    if sign < 0:
        d = -d
    return d


def bounds_for(assay, zone):
    if zone == 'neg':
        return -680, -20
    if assay == 'proteomics':
        return 1520, 2640
    if assay == 'microarray':
        return 210, 1480
    return 160, 1720


def pick_pair(randint, delta, lo, hi):
    c_lo = max(lo, lo - delta)
    c_hi = min(hi, hi - delta)
    if c_lo <= c_hi:
        for _ in range(40):
            c = randint(c_lo, c_hi)
            left = pack_h(c)
            right = pack_h(c + delta)
            if left and right:
                return left, right
        c = c_lo
        while c <= c_hi:
            left = pack_h(c)
            right = pack_h(c + delta)
            if left and right:
                return left, right
            c += 1
    return pack_h(237), pack_h(278)


def choose_p(pmode, max_units, max_pack, randint):
    if pmode == 'equal':
        return max_pack
    salt = randint(0, 9999)
    found = []
    if pmode == 'low':
        u = 1
        while u < max_units and len(found) < 24:
            packed = p_pack(u)
            if packed:
                found.append(packed)
            u += 1
    else:
        u = max_units + 1
        while u <= 9999 and len(found) < 24:
            packed = p_pack(u)
            if packed:
                found.append(packed)
            u += 1
    return found[salt % len(found)]


def roles_for(nfeat, assay):
    chosen = []
    for zone, sign, mag, pmode, call in BASE_ROLES[:nfeat]:
        if zone == 'neg' and assay == 'proteomics':
            zone = 'pos'
        chosen.append((zone, sign, mag, pmode, call))
    return chosen


def flag_for(kind, call):
    if kind == 'long':
        if call == 'present':
            return 'detected above background'
        return 'below background'
    if call == 'present':
        return 'present'
    return 'absent'


def aim_sentence(assay, purpose):
    if assay == 'microarray':
        material = 'raw microarray data'
    elif assay == 'proteomics':
        material = 'proteomics data'
    else:
        material = 'genomic sequence data'
    if purpose == 'clinical':
        purpose_text = 'clinical research purposes'
    else:
        purpose_text = 'basic research purposes'
    return 'Analyze large molecular datasets, including this ' + material + ', for ' + purpose_text + '.'


def text_of(lines):
    return NL.join(lines)


def ctx_bits(ctx):
    return (
        ctx['date'],
        ctx['staff'],
        ctx['place'],
        ctx['instrument'],
        ctx['min_text'],
        ctx['max_text'],
        ctx['cue'],
        ctx['aim'],
        ctx['dataset_id'],
        ctx['features'],
    )


def render_worksheet(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Northwing Genomics Core worksheet',
        f'Logged {date} by {staff} at {place} for the record.',
        aim,
        'Context: tumor and matched adjacent tissue on paired slides.',
        f'Platform wording on the request: {cue}.',
        'Header line of the worksheet:',
        dataset_id,
        f'Scanner: {instrument}.',
        'Control means come from the vehicle group and treated means come from the compound group.',
        'Scanner traces were inspected and the slide was kept.',
        f'Methods note: keep a row when the absolute log2 fold change is at least {min_text} and the adjusted p-value is at most {max_text} for this packet.',
        'The sheet does not mark hits. Raw intensities sit in the two rightmost columns and stay out of the contrast.',
        'Every probe under review is listed in file order.',
        'Column order: probe, detection, treated log2 mean, control log2 mean, adjusted p-value, raw treated intensity, raw control intensity.',
    ]
    for feat in features:
        lines.append(' | '.join([feat['fid'], feat['flag'], feat['t'], feat['c'], feat['p'], feat['raw_t'], feat['raw_c']]))
    lines.append('End of clinical worksheet.')
    return text_of(lines)


def render_notebook(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Bench notebook extract',
        f'Written {date} by {staff} at {place} for the record.',
        aim,
        'Context: vehicle lysate compared with dosed lysate.',
        f'Readout named in the header: {cue}.',
        'Header line of the notebook:',
        dataset_id,
        f'Instrument: {instrument}.',
        'Control means come from the vehicle lysate and treated means come from the dosed lysate.',
        'The digest looked ordinary and the run was kept.',
        f'Screen rule written before unblinding sets the absolute log2 fold change cutoff to {min_text} and the adjusted p-value cutoff to {max_text} for the lysate contrast.',
        'No hit column was added.',
        'Every accession under review is listed in file order.',
    ]
    for feat in features:
        fid = feat['fid']
        flag = feat['flag']
        t = feat['t']
        c = feat['c']
        p = feat['p']
        peps = feat['peps']
        lines.append(f'Entry for accession {fid} with control log2 mean {c} versus treated log2 mean {t} with adjusted p-value {p} and detection {flag} and peptides {peps} in this entry.')
    lines.append('Notebook extract ends.')
    return text_of(lines)


def render_memo(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Oncology data-lock memorandum',
        f'Released {date} by {staff} at {place} for the record.',
        aim,
        'Context: oncology cohort arm comparison.',
        f'Library chemistry: {cue}.',
        'Header line of the memorandum:',
        dataset_id,
        f'Instrument: {instrument}.',
        'Control means come from the untreated arm and treated means come from the therapy arm.',
        'Library traces were inspected and the lane was kept.',
        f'Filters recorded at lock use an absolute log2 fold change minimum of {min_text} and an adjusted p-value maximum of {max_text} for the cohort.',
        'Counts are retained for the archive and the contrast uses the normalized log2 mean.',
        'The table does not mark hits.',
        'Every gene under review is listed in file order.',
        'Field order: gene, detection, control log2 mean, treated log2 mean, adjusted p-value, control count, treated count.',
    ]
    for feat in features:
        lines.append(TAB.join([feat['fid'], feat['flag'], feat['c'], feat['t'], feat['p'], feat['raw_c'], feat['raw_t']]))
    lines.append('Memorandum closed.')
    return text_of(lines)


def render_matrix(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Supplementary matrix and codebook',
        f'Compiled {date} by {staff} at {place} for the record.',
        aim,
        'Context: fibroblast time course in culture.',
        f'Assay named on the file: {cue}.',
        'Header line of the matrix:',
        dataset_id,
        f'Reader: {instrument}.',
        'Control means come from the unstimulated culture and treated means come from the stimulated culture.',
        'Slide images were inspected and the scan was kept.',
        'Codebook: detection is the scanner call, treated mean is the treated normalized log2 mean, probe is the feature, adjusted p-value is the multiplicity-adjusted probability, and control mean is the control normalized log2 mean.',
        f'Retention written beside the codebook keeps a probe when the absolute log2 fold change reaches {min_text} and the adjusted p-value does not exceed {max_text} for the time course.',
        'Intensities are archive-only and the contrast uses the normalized log2 mean.',
        'Hits are not marked in the matrix.',
        'Every probe under review is listed in file order.',
        'Column order: detection, treated mean, probe, adjusted p-value, control mean, raw treated intensity, raw control intensity.',
    ]
    for feat in features:
        lines.append(', '.join([feat['flag'], feat['t'], feat['fid'], feat['p'], feat['c'], feat['raw_t'], feat['raw_c']]))
    lines.append('End of supplementary matrix.')
    return text_of(lines)


def render_delivery(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Core delivery packet',
        f'Signed {date} by {staff} at {place} for the record.',
        aim,
        'Context: baseline plasma and a later draw.',
        f'Platform on the cover: {cue}.',
        'Header line of the packet:',
        dataset_id,
        f'Instrument: {instrument}.',
        'Control means come from the baseline draw and treated means come from the follow-up draw.',
        'Chromatograms were inspected and the injection was kept.',
        'Reporter areas are archive-only and the contrast uses the normalized log2 mean.',
        'No hit column was added to the table.',
        'Every accession under review is listed in file order.',
        'Column order: adjusted p-value, detection, treated log2 mean, accession, control log2 mean, reporter area treated, reporter area control.',
    ]
    for feat in features:
        lines.append('  '.join([feat['p'], feat['flag'], feat['t'], feat['fid'], feat['c'], feat['raw_t'], feat['raw_c']]))
    lines.append(f'Cover rule copied from the signed plan uses an absolute log2 fold change no smaller than {min_text} and an adjusted p-value no larger than {max_text} for release.')
    lines.append('Packet complete.')
    return text_of(lines)


def render_blocks(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Supplement block export',
        f'Filed {date} by {staff} at {place} for the record.',
        aim,
        'Context: kinase pathway cultures with an inhibitor.',
        f'Method name on the export: {cue}.',
        'Header line of the export:',
        dataset_id,
        f'Instrument: {instrument}.',
        'Control means come from the vehicle culture and treated means come from the inhibitor culture.',
        'Read quality was inspected and the lane was kept.',
        f'Thresholds stored with the export use an absolute log2 fold change of {min_text} or greater and an adjusted p-value no greater than {max_text} for the pathway study.',
        'Fragment counts are archive-only and the contrast uses the normalized log2 mean.',
        'The export does not mark hits.',
        'Every feature under review is listed in file order.',
    ]
    for feat in features:
        fid = feat['fid']
        flag = feat['flag']
        t = feat['t']
        c = feat['c']
        p = feat['p']
        peps = feat['peps']
        lines.append(f'Feature {fid}')
        lines.append(f'adjusted p-value {p} for the block')
        lines.append(f'detection {flag} for the block')
        lines.append(f'treated log2 mean {t} for the block')
        lines.append(f'control log2 mean {c} for the block')
        lines.append(f'assigned fragments {peps} for the block')
    lines.append('Blocks end.')
    return text_of(lines)


def render_pathology(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Molecular pathology comment',
        f'Noted {date} by {staff} at {place} for the record.',
        aim,
        'Context: biopsy tissue compared with adjacent tissue.',
        f'The request names the platform as {cue}.',
        'Header line of the comment:',
        dataset_id,
        f'Instrument: {instrument}.',
        'Control means come from the adjacent tissue and treated means come from the biopsy tissue.',
        'Slide images were inspected and the biopsy scan was kept.',
        f'The analysis plan uses an absolute log2 fold change cutoff of {min_text} and an adjusted p-value cutoff of {max_text} for this review.',
        'I did not mark which rows pass.',
        'Every probe under review is listed in file order.',
    ]
    for feat in features:
        fid = feat['fid']
        flag = feat['flag']
        t = feat['t']
        c = feat['c']
        p = feat['p']
        raw_t = feat['raw_t']
        raw_c = feat['raw_c']
        lines.append(f'Treated normalized log2 mean {t} with adjusted p-value {p} belongs to probe {fid} in this comment.')
        lines.append(f'Control normalized log2 mean {c} for that probe.')
        lines.append(f'Scanner intensities {raw_t} and {raw_c} before scaling.')
        lines.append(f'Detection {flag} for that probe.')
    lines.append('Comment closed.')
    return text_of(lines)


def render_appendix(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Methods appendix for the lysate study',
        f'Assembled {date} by {staff} at {place} for the record.',
        aim,
        'Context: resting lysate compared with stressed lysate.',
        f'Acquisition described as {cue}.',
        'Header line of the appendix:',
        dataset_id,
        f'Instrument: {instrument}.',
        'Control means come from the resting lysate and treated means come from the stressed lysate.',
        'Spectra were inspected and the injection was kept.',
        f'The plan put the absolute log2 fold change bar at {min_text} and the adjusted p-value bar at {max_text} before the table was opened.',
        'The appendix does not mark hits.',
        'Every accession under review is listed in file order.',
        'Table order: control log2 mean, accession, adjusted p-value, detection, treated log2 mean, spectral counts.',
    ]
    for feat in features:
        lines.append(' ; '.join([feat['c'], feat['fid'], feat['p'], feat['flag'], feat['t'], feat['peps']]))
    lines.append('Appendix ends.')
    return text_of(lines)


def render_packet(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Sequence counts packet',
        f'Delivered {date} by {staff} at {place} for the record.',
        aim,
        'Context: oncology cohort arm comparison from a second freezer.',
        f'Assay line: {cue}.',
        'Header line of the counts file:',
        dataset_id,
        f'Instrument: {instrument}.',
        'Control means come from the untreated arm and treated means come from the treated arm.',
        'Read quality was inspected and the flowcell was kept.',
        'Counts stay on the row and the contrast uses the normalized log2 mean.',
        'The packet does not mark hits.',
        'Every gene under review is listed in file order.',
        'Row order: treated log2 mean, control log2 mean, gene, detection, adjusted p-value, treated count, control count.',
    ]
    for feat in features:
        lines.append(' / '.join([feat['t'], feat['c'], feat['fid'], feat['flag'], feat['p'], feat['raw_t'], feat['raw_c']]))
    lines.append(f'Part B keeps a contrast when the absolute log2 fold change is {min_text} or more and the adjusted p-value is {max_text} or less in this packet.')
    lines.append('Packet ends without a hit list.')
    return text_of(lines)


def render_letter(ctx):
    date, staff, place, instrument, min_text, max_text, cue, aim, dataset_id, features = ctx_bits(ctx)
    lines = [
        'Note to the project folder',
        f'Entered {date} by {staff} at {place} for the record.',
        aim,
        'Context: undifferentiated culture compared with differentiated culture.',
        f'The run is labeled {cue}.',
        'Header line of the note:',
        dataset_id,
        f'Instrument: {instrument}.',
        'Control means come from the undifferentiated culture and treated means come from the differentiated culture.',
        'Read quality was inspected and the culture lane was kept.',
        'The note does not mark hits.',
        'Every gene under review is listed in file order.',
    ]
    for feat in features:
        fid = feat['fid']
        flag = feat['flag']
        t = feat['t']
        c = feat['c']
        p = feat['p']
        peps = feat['peps']
        lines.append(f'Call {flag} on {fid} with adjusted p-value {p} and control log2 mean {c} and treated log2 mean {t} and fragments {peps} in this note.')
    lines.append(f'The signed plan holds the absolute log2 fold change to a floor of {min_text} and the adjusted p-value to a ceiling of {max_text} for the culture study.')
    lines.append('Filed for the project folder.')
    return text_of(lines)


RENDERS = {
    'worksheet': render_worksheet,
    'notebook': render_notebook,
    'memo': render_memo,
    'matrix': render_matrix,
    'delivery': render_delivery,
    'blocks': render_blocks,
    'pathology': render_pathology,
    'appendix': render_appendix,
    'packet': render_packet,
    'letter': render_letter,
}


def build_case(i, randint, pick):
    style = STYLES[i % len(STYLES)]
    assay = style['assay']
    nfeat = style['nfeat']
    dataset_id = ' '.join([
        SERIES[i % len(SERIES)],
        pick(TISSUES),
        pick(KINDS),
        pick(TAGS),
        str(randint(3, 28)),
    ])
    date = ' '.join([
        str(randint(2, 27)),
        MONTHS[randint(0, 11)],
        str(randint(2017, 2026)),
    ])
    staff = pick(STAFF)
    place = pick(PLACES)
    instrument = pick(INSTR[assay])
    min_h, min_pack = choose_min(randint, i)
    max_units, max_pack = choose_max(randint, i)
    min_text, min_val = min_pack
    max_text, max_val = max_pack
    stems = list(STEMS)
    used = set()
    features = []
    views = []
    for zone, sign, mag, pmode, call in roles_for(nfeat, assay):
        stem = stems.pop(randint(0, len(stems) - 1))
        if assay == 'proteomics':
            fid = None
            for _attempt in range(30):
                cand = 'P' + str(randint(10000, 99999))
                if cand not in used:
                    fid = cand
                    used.add(cand)
                    break
            if fid is None:
                serial = 10000
                while ('P' + str(serial)) in used:
                    serial += 1
                fid = 'P' + str(serial)
                used.add(fid)
        else:
            fid = stem + str(randint(11, 89))
            used.add(fid)
        delta = delta_for(min_h, mag, sign, randint)
        lo, hi = bounds_for(assay, zone)
        left, right = pick_pair(randint, delta, lo, hi)
        c_text, c_val = left
        t_text, t_val = right
        p_shown, p_val = choose_p(pmode, max_units, max_pack, randint)
        flag = flag_for(style['call'], call)
        raw_t = str(randint(12000, 98000))
        raw_c = str(randint(12000, 98000))
        peps = str(randint(2, 48))
        features.append({
            'feature_id': fid,
            'log2_control': c_val,
            'log2_treated': t_val,
            'adj_p': p_val,
            'call': call,
        })
        views.append({
            'fid': fid,
            'c': c_text,
            't': t_text,
            'p': p_shown,
            'flag': flag,
            'raw_t': raw_t,
            'raw_c': raw_c,
            'peps': peps,
        })
    facts = {
        'dataset_id': dataset_id,
        'assay': assay,
        'min_abs_log2fc': min_val,
        'max_adj_p': max_val,
        'features': features,
    }
    ctx = {
        'dataset_id': dataset_id,
        'date': date,
        'staff': staff,
        'place': place,
        'instrument': instrument,
        'min_text': min_text,
        'max_text': max_text,
        'cue': style['cue'],
        'aim': aim_sentence(assay, style['purpose']),
        'features': views,
    }
    text = RENDERS[style['render']](ctx)
    if i >= len(STYLES):
        rider = RIDERS[i % len(RIDERS)]
        text = 'Rider ' + rider + ' copy ' + str(i // len(STYLES)) + ' of the packet.' + NL + text
    return facts, text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    randint, pick = make_draw(args.seed)
    for i in range(args.per_task):
        facts, text = build_case(i, randint, pick)
        row = {
            'id': f'v-t16795-{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
