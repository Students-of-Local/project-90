import argparse, hashlib, json

SAMPLE_NO = 635
SUBJECTS = ['atmosphere', 'oceans', 'solid_earth', 'hydrology', 'paleoclimate', 'planetary']
CUES = {
    'atmosphere': ['atmospheric science', 'atmospheric dynamics'],
    'oceans': ['physical oceanography', 'ocean circulation'],
    'solid_earth': ['solid-earth geophysics', 'seismology and tectonics'],
    'hydrology': ['hydrology', 'surface and groundwater'],
    'paleoclimate': ['paleoclimatology', 'ancient climates'],
    'planetary': ['planetary science', 'space and planetary geology']
}
SOURCE_TYPES = ['journal_article', 'monograph', 'technical_report', 'dataset', 'news_article', 'web_page', 'textbook']
SOURCE_CUES = {
    'journal_article': ['journal article', 'peer-reviewed article'],
    'monograph': ['monograph', 'scholarly book'],
    'technical_report': ['technical report', 'agency report'],
    'dataset': ['dataset', 'data release'],
    'news_article': ['news article', 'magazine feature'],
    'web_page': ['web page', 'blog post'],
    'textbook': ['introductory textbook', 'general textbook']
}
ACCESSES = ['open_access', 'library_licensed', 'not_available']
ACCESS_CUES = {
    'open_access': ['open access', 'free full text'],
    'library_licensed': ['library license', 'subscription via library'],
    'not_available': ['not held', 'out of print']
}
COURSE_TITLES = ['GEOS 340 Climate and Ocean Systems', 'ASTR 410 Planetary Surfaces', 'HYDR 220 Water and Society', 'PALEO 305 Ancient Climates', 'SOLID 330 Earth Structure', 'ATMO 350 Atmospheric Dynamics', 'MARS 210 Planetary Mapping', 'OCEA 360 Ocean Circulation']
TITLES = {
    'atmosphere': ['Jet Stream Variability Under Warming', 'Storm Tracks Explained', 'Tropical Cyclone Intensity Trends', 'Atmospheric Blocking in a Warming Climate'],
    'oceans': ['Deep Water Formation in the Nordic Seas', 'Eddy Heat Transport in the Southern Ocean', 'Mixed Layer Heat Budgets', 'Ocean Circulation in a Changing Climate'],
    'solid_earth': ['Subduction Zone Seismicity', 'Mantle Convection and Plate Motion', 'Crustal Deformation in Fold Belts', 'Seismic Tomography of the Lower Mantle'],
    'hydrology': ['Monsoon Onset Records', 'Surface and Groundwater Exchange', 'Floodplain Storage Dynamics', 'Watershed Response to Drought'],
    'paleoclimate': ['Ancient Climates from Lake Sediments', 'Paleoclimatology of the Last Glacial', 'Orbital Forcing and Ice Ages', 'Deep Time Climate Proxies'],
    'planetary': ['Impact Crater Scaling on Icy Moons', 'Martian Dune Fields', 'A Tour of the Solar System', 'Space and Planetary Geology']
}
VENUES = ['Journal of Climate Dynamics', 'Marine Press', 'Climate Digest', 'Ocean Agency', 'Weather Notebook', 'Basin Data Center', 'National Weather Agency', 'Journal of Ocean Fluids', 'Icarus Letters', 'Tectonics Quarterly', 'Campus Science Books', 'Planetary Mapping Office', 'Hydrology Review', 'Solid Earth Letters', 'Paleoclimate Archive', 'Open Science Data', 'University Press', 'Field Notes Quarterly']
SURNAMES = ['Okafor', 'Lindqvist', 'Brandvold', 'Teague', 'Haddad', 'Mwangi', 'Vance', 'Ibarra', 'Sorensen', 'Abara', 'Nakamura', 'Delacroix', 'Petrov', 'Alvarez', 'Chen', 'Osei', 'Rahman', 'Kowalski', 'Silva', 'Novak']
INITIALS = ['A. J.', 'L. M.', 'P.', 'S.', 'R.', 'N.', 'T.', 'K.', 'C.', 'E.', 'Y.', 'M.', 'J. D.', 'F. R.']

def H(seed, n, salt):
    return int(hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).hexdigest(), 16)

def pick(seed, n, salt, seq):
    return seq[H(seed, n, salt) % len(seq)]

def ri(seed, n, salt, a, b):
    return a + H(seed, n, salt) % (b - a + 1)

def cue(val, seed, n, salt):
    return pick(seed, n, salt, CUES[val])

def scue(val, seed, n, salt):
    return pick(seed, n, salt, SOURCE_CUES[val])

def acue(val, seed, n, salt):
    return pick(seed, n, salt, ACCESS_CUES[val])

def make_facts(seed, n, i):
    if i == 0:
        u1, u2 = 'atmosphere', 'oceans'
    elif i == 1:
        u1, u2 = 'planetary', 'solid_earth'
    else:
        u1 = SUBJECTS[(i + H(seed, n, 'u1')) % len(SUBJECTS)]
        u2 = SUBJECTS[(i + 1 + H(seed, n, 'u2')) % len(SUBJECTS)]
        if u2 == u1:
            u2 = SUBJECTS[(SUBJECTS.index(u1) + 1) % len(SUBJECTS)]
    facts = {
        'course_title': pick(seed, n, f'course{i}', COURSE_TITLES),
        'assignment': {
            'unit_1_subject': u1,
            'unit_2_subject': u2,
            'earliest_year': ri(seed, n, f'year{i}', 2000, 2018),
            'max_pages': ri(seed, n, f'pages{i}', 20, 60)
        },
        'items': []
    }
    count = ri(seed, n, f'count{i}', 4, 8)
    for j in range(count):
        if i == 0 and j == 0:
            subj, st, ac = 'atmosphere', 'journal_article', 'open_access'
        elif i == 1 and j == 0:
            subj, st, ac = 'oceans', 'monograph', 'library_licensed'
        else:
            subj = pick(seed, n, f'subj{i}-{j}', SUBJECTS)
            st = pick(seed, n, f'st{i}-{j}', SOURCE_TYPES)
            ac = pick(seed, n, f'ac{i}-{j}', ACCESSES)
        sur = pick(seed, n, f'sur{i}-{j}', SURNAMES)
        ini = pick(seed, n, f'ini{i}-{j}', INITIALS)
        facts['items'].append({
            'author': f'{sur}, {ini}',
            'year': ri(seed, n, f'yr{i}-{j}', 1995, 2024),
            'title': pick(seed, n, f'title{i}-{j}', TITLES[subj]),
            'venue': pick(seed, n, f'venue{i}-{j}', VENUES),
            'subject': subj,
            'source_type': st,
            'access': ac,
            'pages': ri(seed, n, f'pg{i}-{j}', 2, 450)
        })
    return facts

def render(i, facts, seed, n):
    a = facts['assignment']
    items = facts['items']
    c1 = cue(a['unit_1_subject'], seed, n, f'r{i}c1')
    c2 = cue(a['unit_2_subject'], seed, n, f'r{i}c2')
    ey = a['earliest_year']
    mp = a['max_pages']
    ct = facts['course_title']
    t = i % 10
    if t == 0:
        lines = [f'COURSE READING REQUEST: {ct}', f'Outside reading assignment covers Unit 1 ({c1}) and Unit 2 ({c2}).', f'Accept only sources published in {ey} or later and no longer than {mp} pages.', '', 'CATALOG EXPORT', 'Author | Year | Title | Venue | Subject | Type | Access | Pages']
        for j, it in enumerate(items):
            au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
            su = cue(it['subject'], seed, n, f'r{i}i{j}')
            ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
            ac = acue(it['access'], seed, n, f'r{i}a{j}')
            pg = it['pages']
            lines.append(f'{au} | {yr} | {ti} | {ve} | {su} | {ty} | {ac} | {pg}')
        return '\n'.join(lines)
    if t == 1:
        lines = ['Reading request memo', f'Course: {ct}', f'Unit 1 topic: {c1}', f'Unit 2 topic: {c2}', f'Earliest publication year: {ey}', f'Maximum pages per required reading: {mp}', '', 'CATALOG RECORDS (TAB-SEPARATED)', 'author :: year :: title :: venue :: subject :: type :: access :: pages']
        for j, it in enumerate(items):
            au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
            su = cue(it['subject'], seed, n, f'r{i}i{j}')
            ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
            ac = acue(it['access'], seed, n, f'r{i}a{j}')
            pg = it['pages']
            lines.append(f'{au} :: {yr} :: {ti} :: {ve} :: {su} :: {ty} :: {ac} :: {pg}')
        return '\n'.join(lines)
    if t == 2:
        lines = [f'READING PACKET — {ct}', f'Unit 1: {c1}. Unit 2: {c2}.', f'Use sources from {ey} onward; keep each required reading at or below {mp} pages.', '', 'Candidate sources']
        for j, it in enumerate(items):
            au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
            su = cue(it['subject'], seed, n, f'r{i}i{j}')
            ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
            ac = acue(it['access'], seed, n, f'r{i}a{j}')
            pg = it['pages']
            lines.append(f'{j+1}. {au} ({yr}). {ti} {ve} [{su}; {ty}; {ac}; pages {pg}]')
        return '\n'.join(lines)
    if t == 3:
        lines = [f'LIBRARY SEARCH EXPORT / {ct}', f'Assignment units: {c1} / {c2}', f'Filters: year >= {ey}; pages <= {mp}', '', 'RECORD | AUTHOR | YEAR | TITLE | VENUE | SUBJECT | TYPE | ACCESS | PAGES']
        for j, it in enumerate(items):
            au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
            su = cue(it['subject'], seed, n, f'r{i}i{j}')
            ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
            ac = acue(it['access'], seed, n, f'r{i}a{j}')
            pg = it['pages']
            lines.append(f'{j+1:03d} | {au} | {yr} | {ti} | {ve} | {su} | {ty} | {ac} | {pg}')
        return '\n'.join(lines)
    if t == 4:
        lines = ['Outside Reading Assignment Form', f'Course title: {ct}', f'Unit 1 subject: {c1}', f'Unit 2 subject: {c2}', f'Earliest acceptable year: {ey}', f'Largest page count allowed: {mp}', '', 'Attached catalog list']
        for j, it in enumerate(items):
            au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
            su = cue(it['subject'], seed, n, f'r{i}i{j}')
            ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
            ac = acue(it['access'], seed, n, f'r{i}a{j}')
            pg = it['pages']
            lines.append(f'- Author: {au}; Year: {yr}; Title: {ti}; Venue: {ve}; Subject: {su}; Material: {ty}; Access: {ac}; Pages: {pg}')
        return '\n'.join(lines)
    if t == 5:
        lines = [f'Course {ct}', f'Unit 1 {c1}', f'Unit 2 {c2}', f'Earliest {ey}', f'Max pages {mp}', '', 'CATALOG ROWS']
        for j, it in enumerate(items):
            au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
            su = cue(it['subject'], seed, n, f'r{i}i{j}')
            ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
            ac = acue(it['access'], seed, n, f'r{i}a{j}')
            pg = it['pages']
            lines.append(f'{au} || {yr} || {ti} || {ve} || {su} || {ty} || {ac} || {pg}')
        return '\n'.join(lines)
    if t == 6:
        lines = [f'SYLLABUS EXCERPT — {ct}', f'The outside reading assignment pairs {c1} with {c2}.', f'Sources must date from {ey} or later and may not exceed {mp} pages.', '', 'Bibliography candidates']
        for j, it in enumerate(items):
            au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
            su = cue(it['subject'], seed, n, f'r{i}i{j}')
            ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
            ac = acue(it['access'], seed, n, f'r{i}a{j}')
            pg = it['pages']
            lines.append(f'[{j+1}] {au}, {yr}, {ti}, {ve}; {su}; {ty}; {ac}; {pg} pages')
        return '\n'.join(lines)
    if t == 7:
        lines = ['ACQUISITION WORKSHEET', f'Requesting course: {ct}', f'Reading units: {c1}; {c2}', f'Year floor: {ey}; page ceiling: {mp}', '', 'Vendor catalog rows']
        for j, it in enumerate(items):
            au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
            su = cue(it['subject'], seed, n, f'r{i}i{j}')
            ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
            ac = acue(it['access'], seed, n, f'r{i}a{j}')
            pg = it['pages']
            lines.append(f'Row {j+1}: {au} / {yr} / {ti} / {ve} / {su} / {ty} / {ac} / {pg}')
        return '\n'.join(lines)
    if t == 8:
        lines = [f'SPREADSHEET PRINTOUT: {ct}', f'Assignment: Unit 1 {c1}; Unit 2 {c2}', f'Constraints: earliest {ey}; max {mp} pages', '', 'AUTHOR | YEAR | TITLE | VENUE | SUBJECT | TYPE | ACCESS | PAGES']
        for j, it in enumerate(items):
            au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
            su = cue(it['subject'], seed, n, f'r{i}i{j}')
            ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
            ac = acue(it['access'], seed, n, f'r{i}a{j}')
            pg = it['pages']
            lines.append(f'{au} | {yr} | {ti} | {ve} | {su} | {ty} | {ac} | {pg}')
        return '\n'.join(lines)
    lines = [f'Database printout for {ct}', f'Outside reading: {c1} and {c2}', f'Publication year not before {ey}; page limit {mp}.', '', 'Results']
    for j, it in enumerate(items):
        au = it['author']; yr = it['year']; ti = it['title']; ve = it['venue']
        su = cue(it['subject'], seed, n, f'r{i}i{j}')
        ty = scue(it['source_type'], seed, n, f'r{i}t{j}')
        ac = acue(it['access'], seed, n, f'r{i}a{j}')
        pg = it['pages']
        lines.append(f'{j+1}. {au} | {yr} | {ti} | {ve} | {su} | {ty} | {ac} | {pg}')
    return '\n'.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    for i in range(args.per_task):
        facts = make_facts(args.seed, args.per_task, i)
        inp = render(i, facts, args.seed, args.per_task)
        row = {'id': f'v-{SAMPLE_NO}-{i:02d}', 'sample_no': SAMPLE_NO, 'input': inp, 'facts': facts}
        print(json.dumps(row, ensure_ascii=False, separators=(',', ':')))

if __name__ == '__main__':
    main()
