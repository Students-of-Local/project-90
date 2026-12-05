import argparse
import hashlib
import json
import sys

SAMPLE_NO = 512

THEMES = (
    'hydrography',
    'land_cover',
    'roads',
    'parcels',
    'elevation',
    'soils',
)

THEME_CUES = {
    'hydrography': ('hydrography', 'streams and lakes', 'watercourses'),
    'land_cover': ('land cover', 'land use and land cover'),
    'roads': ('road centerlines', 'street network', 'roads'),
    'parcels': ('parcels', 'cadastral'),
    'elevation': ('elevation', 'DEM', 'lidar terrain'),
    'soils': ('soils', 'soil survey'),
}

FORMATS = (
    'shapefile',
    'geopackage',
    'file_geodatabase',
    'geotiff',
    'csv_points',
    'pdf_map',
)

FORMAT_CUES = {
    'shapefile': ('shapefile',),
    'geopackage': ('GeoPackage',),
    'file_geodatabase': ('file geodatabase',),
    'geotiff': ('GeoTIFF',),
    'csv_points': ('CSV with X/Y',),
    'pdf_map': ('PDF map',),
}

ACCESSES = (
    'open_download',
    'api_service',
    'request_form',
    'paid_license',
    'agreement_required',
)

ACCESS_CUES = {
    'open_download': ('open download', 'direct download', 'free download'),
    'api_service': ('web service', 'REST API', 'API endpoint'),
    'request_form': ('request form', 'order form', 'by request'),
    'paid_license': ('paid license', 'fee-based', 'purchase'),
    'agreement_required': ('data sharing agreement', 'signed agreement', 'MOU'),
}

STATUSES = ('current', 'retired')

STATUS_CUES = {
    'current': ('current', 'active', 'in service'),
    'retired': ('retired', 'withdrawn', 'archived'),
}

LADDER = (2400, 4800, 5000, 10000, 12000, 24000, 50000, 63360, 100000, 250000, 500000)
SCALE_CHOICES = (12000, 24000, 50000, 100000)

PLACES = (
    ('Marlow County', 'Tessen State', 'Orrin County'),
    ('Harbor Point Township', 'Calder Province', 'Severn Township'),
    ('Red Cedar Parish', 'Northumbra Region', 'Blue Ash Parish'),
    ('Quinlan Borough', 'Veldt Commonwealth', 'Sable Borough'),
    ('Eastwick Ward', 'Ostara Territory', 'Westwick Ward'),
    ('Pellam Crossing', 'Brindle State', 'Harrow Crossing'),
    ('Ivor Township', 'Halden Province', 'Joss Township'),
    ('Glass Hollow', 'Quorra Region', 'Mill Hollow'),
    ('Bream County', 'Siltwater State', 'Cinder County'),
    ('Lumen Parish', 'Pellin Territory', 'Docket Parish'),
)

SERIES = (
    'Base Series',
    'Grid Atlas',
    'Sheet Index',
    'Frame Set',
    'Library Edition',
    'Work Copy',
    'Planimetric File',
    'Compiled Holdings',
)

OFFICES = (
    'Survey Office',
    'Mapping Bureau',
    'Land Office',
    'Planning Desk',
    'Records Unit',
    'Chart Branch',
    'Drafting Room',
    'Boundary Desk',
)

PATHS = ('layers', 'grid', 'base', 'series', 'holdings', 'sheets', 'frames', 'library')
TAGS = ('kite', 'lark', 'mink', 'newt', 'puma', 'quoll', 'raven', 'stork')

MARKS = (
    'kite', 'lark', 'mink', 'newt', 'puma', 'quoll', 'raven', 'stork', 'trout', 'viper',
    'wren', 'yarrow', 'zebra', 'amber', 'birch', 'cedar', 'drift', 'ember', 'flint', 'grove',
    'hazel', 'ivy', 'juniper', 'kelp', 'lilac', 'moss', 'olive', 'pine', 'quartz', 'reed',
    'thistle', 'umber', 'violet', 'willow', 'yew', 'basalt', 'cobble', 'dune', 'fjord', 'gneiss',
)

THEME_SEQUENCE = (
    'hydrography',
    'land_cover',
    'roads',
    'parcels',
    'elevation',
    'soils',
    'hydrography',
    'parcels',
    'roads',
    'elevation',
)

# cov, year, scale, status, theme, format index, access index
PLANS = (
    (
        ('study', 'eq', 'eq', 'current', 'same', 0, 0),
        ('study', 'before', 'finer', 'current', 'same', 1, 1),
        ('parent', 'after', 'coarser', 'current', 'same', 2, 2),
        ('other', 'after', 'finer', 'current', 'same', 3, 3),
        ('study', 'after', 'eq', 'retired', 'other', 4, 4),
    ),
    (
        ('study', 'after', 'finer', 'current', 'other', 5, 2),
        ('parent', 'eq', 'finer', 'current', 'same', 0, 4),
        ('study', 'before', 'eq', 'retired', 'same', 2, 0),
        ('other', 'after', 'coarser', 'current', 'same', 1, 3),
    ),
    (
        ('study', 'after', 'eq', 'retired', 'same', 3, 1),
        ('other', 'eq', 'finer', 'current', 'same', 4, 0),
        ('parent', 'eq', 'eq', 'current', 'same', 5, 2),
    ),
    (
        ('study', 'eq', 'eq', 'current', 'same', 2, 3),
    ),
    (
        ('study', 'before', 'finer', 'current', 'same', 0, 0),
        ('parent', 'after', 'coarser', 'current', 'same', 1, 1),
        ('other', 'after', 'eq', 'current', 'same', 5, 2),
        ('study', 'after', 'finer', 'current', 'other', 3, 4),
    ),
    (
        ('study', 'after', 'finer', 'current', 'same', 4, 1),
        ('parent', 'eq', 'eq', 'current', 'same', 0, 4),
    ),
    (
        ('parent', 'before', 'finer', 'retired', 'same', 1, 3),
        ('study', 'after', 'coarser', 'current', 'other', 2, 2),
        ('other', 'eq', 'eq', 'current', 'same', 5, 0),
        ('study', 'eq', 'finer', 'current', 'same', 3, 1),
        ('parent', 'after', 'eq', 'retired', 'other', 4, 4),
    ),
    (
        ('other', 'eq', 'finer', 'current', 'same', 0, 2),
        ('study', 'before', 'eq', 'current', 'same', 1, 0),
        ('parent', 'eq', 'eq', 'current', 'same', 5, 3),
    ),
    (
        ('study', 'after', 'coarser', 'current', 'same', 2, 0),
        ('parent', 'before', 'finer', 'retired', 'same', 4, 1),
        ('other', 'after', 'finer', 'current', 'other', 1, 3),
        ('study', 'after', 'eq', 'current', 'same', 3, 4),
    ),
    (
        ('parent', 'after', 'finer', 'current', 'same', 5, 2),
        ('study', 'eq', 'finer', 'retired', 'same', 0, 0),
    ),
)

LEADS = (
    'Hit',
    'Result',
    'Source',
    'Holding',
    'Card',
    'Export line',
    'Remark',
    'Log line',
    'Stack item',
    'Jotting',
)

INTROS = (
    'Work packet from the map unit for a bridge replacement study. A technician ran the regional clearinghouse this morning and pasted every hit for the geographer. File token {mark}.',
    'Message from the clearinghouse desk to the project geographer about a trail corridor plan. The desk sent every hit it saw. File token {mark}.',
    'Exhibit filed with a habitat review. The catalog clerk copied the shelf list with no edits. File token {mark}.',
    'Transcription of a call with the data desk about an annexation packet. The clerk read each holding in catalog sequence. File token {mark}.',
    'Cards copied in the agency reading room for a school site file. One card is one database. File token {mark}.',
    'Paper print of a catalog export for a drainage study. Lines stayed as the export left them. File token {mark}.',
    'Notes from a geographic data call about a shoreline file. Each database the search returned was written down. File token {mark}.',
    'Map-unit worksheet for a lease map packet. The search log is taped under the header. File token {mark}.',
    'Letter draft plus the stack a librarian printed for a wildfire break plan. File token {mark}.',
    'Field notebook page for a utility corridor file. Entries were copied from a terminal. File token {mark}.',
)

REQUESTS = (
    'Locate existing geographic databases and obtain them for {study}. {study} lies in {parent}. The scope names {theme}. Keep a reference year of {min_year} or later. The coarsest acceptable map scale is {max_scale}.',
    'The geographer must locate and obtain geographic databases covering the job in {parent}, specifically {study}. Theme on the scope sheet: {theme}. Do not go earlier than reference year {min_year}. Stop at map scale {max_scale} as the coarsest.',
    'Acquisition ask: obtain geographic databases after you locate them for {study} inside {parent}. Theme requested: {theme}. Oldest usable reference year is {min_year}. Map scale limit {max_scale}.',
    'Please locate geographic databases for {study} ({parent} is the larger area) and obtain the copies. They want {theme}. Reference year starts at {min_year}. Coarsest map scale allowed is {max_scale}.',
    'Job ticket: locate and obtain existing databases. Study area on the ticket is {study}, parent area {parent}, theme {theme}, earliest reference year {min_year}, coarsest map scale {max_scale}.',
    'Search target for this drainage study is {study} in {parent}. Locate geographic databases and obtain them. The theme to search is {theme}. Years from {min_year} forward are in range. Map scale no coarser than {max_scale}.',
    'Data call notes say we still have to locate and obtain databases. Area under discussion is {study}, within {parent}. Call topic is {theme}. Earliest year the room would accept is {min_year}. They wrote the map scale ceiling as {max_scale}.',
    'Worksheet header reads study area {study}; larger area {parent}; theme {theme}; minimum reference year {min_year}; maximum coarseness {max_scale}. Use the header while you locate and obtain the databases.',
    'Librarian letter: I need to locate and obtain databases for {study}. Our office works under {parent}. Please limit the stack to {theme}. I can use reference year {min_year} and anything newer. Stay at {max_scale} or a finer map scale.',
    'Notebook header: pull for {study}. Region written beside it is {parent}. Topic {theme}. Year floor {min_year}. The coarsest map scale written is {max_scale}. Next, locate and obtain what matches.',
)

BRIDGES = (
    'Clearinghouse hits follow in the order returned.',
    'Desk hits follow in the order sent.',
    'Shelf list follows in the order copied.',
    'Holdings read during the call follow.',
    'Cards follow in the order copied from the drawer.',
    'Export rows follow in the order printed.',
    'Remarks follow in the order spoken.',
    'Search log follows in the order taped down.',
    'Stack list follows in the order printed.',
    'Notebook lines follow in the order copied.',
)

PROSE = (
    '{lead} {n}. Catalog title {title}, publishing body {publisher}, obtain at {access_point}. Classed as {theme}, footprint {coverage}, reference year {year}, map scale {scale}, file format {format}, release {access}, marked {status}.',
    '{lead} {n}. Issuing office {publisher} lists what they call it, {title}. Vintage {year}, drawn at {scale}, covers {coverage}, layer class {theme}. Packaging {format}. Handed out as {access}. Desk mark {status}. Fetch from {access_point}.',
    '{lead} {n}. Copy location {access_point}, terms {access}, shelf state {status}, container {format}, ratio {scale}, edition year {year}, subject line {theme}, mapped place {coverage}, series name {title}, agency {publisher}.',
    '{lead} {n}. The clerk named the place {coverage} and the subject {theme}, then the name {title}, year {year}, and office {publisher}. Scale they named {scale}. Kind of file {format}. Where to get it {access_point}. Whether they still keep it {status}. How a person gets it {access}.',
    '{lead} {n}. Status stamp {status}; access stamp {access}; format stamp {format}; scale stamp {scale}; year stamp {year}; subject stamp {theme}. Agency on the card {publisher}. Card heading {title}. Place stamp {coverage}. Pickup {access_point}.',
    '{lead} {n}. Column year {year}, column scale {scale}, column container {format}, column release {access}, column upkeep {status}, column name {title}, column place {coverage}, column subject {theme}, column agency {publisher}, column location {access_point}.',
    '{lead} {n}. The speaker called it {theme} for {coverage}, gave year {year}, gave scale {scale}, cited {title}, credited {publisher}, gave container {format}, gave terms {access}, gave upkeep {status}, and said to go to {access_point}.',
    '{lead} {n}. Line scale {scale} comes first, then line year {year}, line upkeep {status}, line terms {access}, line container {format}, line location {access_point}, line agency {publisher}, line subject {theme}, line place {coverage}, and line title {title}.',
    '{lead} {n}. Saved as {format}, available as {access}, held at {access_point}, kept as {status}, printed by {publisher}, extent {coverage}, described as {theme}, dated {year}, plotted at {scale}, stack title {title}.',
    '{lead} {n}. Notebook terms {access} and notebook upkeep {status} sit beside notebook title {title}. Notebook location {access_point}. Notebook agency {publisher}. Notebook place {coverage}. Notebook year {year}. Notebook subject {theme}. Notebook scale {scale}. Notebook container {format}.',
)

ENDS = (
    'End of clearinghouse paste.',
    'End of desk message.',
    'End of exhibit.',
    'End of call transcription.',
    'End of card set.',
    'End of export.',
    'End of data-call notes.',
    'End of worksheet.',
    'End of letter stack.',
    'End of notebook page.',
)

PROSE_TOKENS = (
    '{lead}', '{n}', '{title}', '{publisher}', '{access_point}', '{theme}',
    '{coverage}', '{year}', '{scale}', '{format}', '{access}', '{status}',
)
REQUEST_TOKENS = ('{study}', '{parent}', '{theme}', '{min_year}', '{max_scale}')
FACT_KEYS = (
    'study_area', 'parent_area', 'required_theme', 'min_year', 'max_scale_denominator', 'datasets',
)
DATASET_KEYS = (
    'title', 'publisher', 'access_point', 'theme', 'coverage_area',
    'year', 'scale_denominator', 'format', 'access', 'status',
)


def fail(message):
    sys.stderr.write(message + '\n')
    sys.exit(1)


def has_token(text, token):
    if token is None or token == '' or token != token.strip():
        return False
    start = 0
    size = len(token)
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        left_ok = found == 0 or not (text[found - 1].isalnum() or text[found - 1] == '_')
        end = found + size
        right_ok = end == len(text) or not (text[end].isalnum() or text[end] == '_')
        if left_ok and right_ok:
            return True
        start = found + 1


def fold_input(text):
    return ' '.join(text.lower().split())


def fold_wording(text):
    flat = ' '.join(text.split())
    chars = []
    index = 0
    while index < len(flat):
        if flat[index].isdigit():
            while index < len(flat) and flat[index].isdigit():
                index += 1
            chars.append('0')
        else:
            chars.append(flat[index])
            index += 1
    return ''.join(chars)


def slug(text):
    return ''.join(ch.lower() for ch in text if ch.isalpha())


def valid_id(ident):
    if not ident.startswith('v-'):
        return False
    rest = ident[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def check_templates():
    if not (len(INTROS) == len(REQUESTS) == len(BRIDGES) == len(PROSE) == len(ENDS) == len(LEADS) == 10):
        fail('layout count')
    for template in PROSE:
        for token in PROSE_TOKENS:
            if token not in template:
                fail('prose token ' + token)
    for template in REQUESTS:
        for token in REQUEST_TOKENS:
            if token not in template:
                fail('request token ' + token)
    for intro in INTROS:
        if '{mark}' not in intro:
            fail('intro token')


def shuffle(items, take):
    pool = list(items)
    picked = []
    while pool:
        picked.append(pool.pop(take() % len(pool)))
    return picked


def choose_cue(take, value, table):
    options = table[value]
    return options[take() % len(options)]


def extra_place(index):
    shift = index - len(PLACES)
    left = MARKS[shift % len(MARKS)].capitalize()
    mid = MARKS[(shift + 9) % len(MARKS)].capitalize()
    right = MARKS[(shift + 17) % len(MARKS)].capitalize()
    return (left + ' County', mid + ' State', right + ' County')


def place_for(index, places):
    if index < len(places):
        return places[index]
    return extra_place(index)


def mark_for(index):
    if index < len(MARKS):
        return MARKS[index]
    return MARKS[index % len(MARKS)] + ' ' + MARKS[(index // len(MARKS)) % len(MARKS)]


def locations_ok(study, parent, other):
    names = (study, parent, other)
    if len(set(names)) != 3:
        return False
    for left in names:
        for right in names:
            if left is not right and left in right:
                return False
    return True


def build_dataset(take, spec, required, min_year, max_scale, coverage_of, slot):
    coverage = coverage_of[spec[0]]
    year_kind = spec[1]
    scale_kind = spec[2]
    if year_kind == 'eq':
        year = min_year
    elif year_kind == 'before':
        year = min_year - 1 - (take() % 4)
    else:
        year = min_year + 1 + (take() % 5)
    if scale_kind == 'eq':
        scale = max_scale
    elif scale_kind == 'finer':
        options = [item for item in LADDER if item < max_scale]
        scale = options[take() % len(options)]
    else:
        options = [item for item in LADDER if item > max_scale]
        scale = options[take() % len(options)]
    if spec[4] == 'same':
        theme = required
    else:
        options = [item for item in THEMES if item != required]
        theme = options[take() % len(options)]
    status = spec[3]
    fmt = FORMATS[spec[5]]
    access = ACCESSES[spec[6]]
    if access in ('request_form', 'paid_license', 'agreement_required'):
        access_point = TAGS[slot] + ' window, ' + coverage + ' Annex'
    else:
        access_point = 'https://gis.' + slug(coverage) + '.' + TAGS[slot] + '.example/' + PATHS[slot]
    title = coverage + ' ' + SERIES[slot] + ' ' + str(year)
    publisher = coverage + ' ' + OFFICES[slot]
    return {
        'title': title,
        'publisher': publisher,
        'access_point': access_point,
        'theme': theme,
        'theme_cue': choose_cue(take, theme, THEME_CUES),
        'coverage_area': coverage,
        'year': year,
        'scale_denominator': scale,
        'format': fmt,
        'format_cue': choose_cue(take, fmt, FORMAT_CUES),
        'access': access,
        'access_cue': choose_cue(take, access, ACCESS_CUES),
        'status': status,
        'status_cue': choose_cue(take, status, STATUS_CUES),
    }


def render_row(style, mark, study, parent, theme_cue, min_year, max_scale, shows):
    chunks = [
        INTROS[style].format(mark=mark),
        REQUESTS[style].format(
            study=study,
            parent=parent,
            theme=theme_cue,
            min_year=min_year,
            max_scale='1:' + str(max_scale),
        ),
        BRIDGES[style],
    ]
    lead = LEADS[style]
    for number, show in enumerate(shows, 1):
        chunks.append(PROSE[style].format(
            lead=lead,
            n=number,
            title=show['title'],
            publisher=show['publisher'],
            access_point=show['access_point'],
            theme=show['theme_cue'],
            coverage=show['coverage_area'],
            year=show['year'],
            scale='1:' + str(show['scale_denominator']),
            format=show['format_cue'],
            access=show['access_cue'],
            status=show['status_cue'],
        ))
    chunks.append(ENDS[style])
    return '\n'.join(chunks)


def facts_from(study, parent, required, min_year, max_scale, shows):
    datasets = []
    for show in shows:
        datasets.append({
            'title': show['title'],
            'publisher': show['publisher'],
            'access_point': show['access_point'],
            'theme': show['theme'],
            'coverage_area': show['coverage_area'],
            'year': show['year'],
            'scale_denominator': show['scale_denominator'],
            'format': show['format'],
            'access': show['access'],
            'status': show['status'],
        })
    return {
        'study_area': study,
        'parent_area': parent,
        'required_theme': required,
        'min_year': min_year,
        'max_scale_denominator': max_scale,
        'datasets': datasets,
    }


def check_stated(text, facts, theme_cue, shows):
    if not has_token(text, facts['study_area']):
        return 'study_area'
    if not has_token(text, facts['parent_area']):
        return 'parent_area'
    if theme_cue not in THEME_CUES[facts['required_theme']]:
        return 'required cue list'
    if not has_token(text, theme_cue):
        return 'required theme'
    if not has_token(text, str(facts['min_year'])):
        return 'min_year'
    if not has_token(text, str(facts['max_scale_denominator'])):
        return 'max_scale'
    if len(shows) != len(facts['datasets']) or not shows:
        return 'dataset count'
    for show, dataset in zip(shows, facts['datasets']):
        for key in ('title', 'publisher', 'access_point', 'coverage_area'):
            if not isinstance(dataset[key], str) or dataset[key].strip() == '':
                return key
            if not has_token(text, dataset[key]):
                return key
        if not has_token(text, str(dataset['year'])):
            return 'year'
        if not has_token(text, str(dataset['scale_denominator'])):
            return 'scale'
        if show['theme_cue'] not in THEME_CUES[dataset['theme']] or not has_token(text, show['theme_cue']):
            return 'theme'
        if show['format_cue'] not in FORMAT_CUES[dataset['format']] or not has_token(text, show['format_cue']):
            return 'format'
        if show['access_cue'] not in ACCESS_CUES[dataset['access']] or not has_token(text, show['access_cue']):
            return 'access'
        if show['status_cue'] not in STATUS_CUES[dataset['status']] or not has_token(text, show['status_cue']):
            return 'status'
    return ''


def check_facts(facts):
    if tuple(facts.keys()) != FACT_KEYS:
        return 'fact keys'
    if not isinstance(facts['study_area'], str) or facts['study_area'].strip() == '':
        return 'study type'
    if not isinstance(facts['parent_area'], str) or facts['parent_area'].strip() == '':
        return 'parent type'
    if facts['required_theme'] not in THEMES:
        return 'required theme type'
    if type(facts['min_year']) is not int or type(facts['max_scale_denominator']) is not int:
        return 'limit type'
    if not isinstance(facts['datasets'], list) or len(facts['datasets']) < 1:
        return 'datasets type'
    for dataset in facts['datasets']:
        if tuple(dataset.keys()) != DATASET_KEYS:
            return 'dataset keys'
        for key in ('title', 'publisher', 'access_point', 'coverage_area'):
            if not isinstance(dataset[key], str) or dataset[key].strip() == '':
                return 'dataset string'
        if dataset['theme'] not in THEMES or dataset['format'] not in FORMATS:
            return 'dataset enum'
        if dataset['access'] not in ACCESSES or dataset['status'] not in STATUSES:
            return 'dataset enum'
        if type(dataset['year']) is not int or type(dataset['scale_denominator']) is not int:
            return 'dataset int'
    return ''


def generate(seed, count):
    check_templates()
    counter = [0]

    def take():
        n = counter[0]
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        counter[0] = n + 1
        return int.from_bytes(digest, 'big')

    places = shuffle(PLACES, take)
    rows = []
    seen_ids = set()
    seen_inputs = set()
    wording_counts = {}
    required_seen = set()
    theme_seen = set()
    format_seen = set()
    access_seen = set()
    status_seen = set()
    for index in range(count):
        study, parent, other = place_for(index, places)
        if not locations_ok(study, parent, other):
            fail('place overlap')
        style = index % 10
        required = THEME_SEQUENCE[style]
        required_cue = THEME_CUES[required][(index // 6) % len(THEME_CUES[required])]
        min_year = 2008 + (take() % 8)
        max_scale = SCALE_CHOICES[take() % len(SCALE_CHOICES)]
        coverage_of = {'study': study, 'parent': parent, 'other': other}
        shows = []
        for slot, spec in enumerate(PLANS[style]):
            shows.append(build_dataset(take, spec, required, min_year, max_scale, coverage_of, slot))
        text = render_row(style, mark_for(index), study, parent, required_cue, min_year, max_scale, shows)
        facts = facts_from(study, parent, required, min_year, max_scale, shows)
        ident = 'v-t512-' + f'{index:02d}'
        if not valid_id(ident) or ident in seen_ids:
            fail('id ' + ident)
        missing = check_stated(text, facts, required_cue, shows)
        if missing:
            fail(ident + ' missing ' + missing)
        broken = check_facts(facts)
        if broken:
            fail(ident + ' ' + broken)
        folded = fold_input(text)
        if folded in seen_inputs:
            fail(ident + ' duplicate input')
        wording = fold_wording(text)
        wording_counts[wording] = wording_counts.get(wording, 0) + 1
        seen_ids.add(ident)
        seen_inputs.add(folded)
        required_seen.add(required)
        for dataset in facts['datasets']:
            theme_seen.add(dataset['theme'])
            format_seen.add(dataset['format'])
            access_seen.add(dataset['access'])
            status_seen.add(dataset['status'])
        rows.append({
            'id': ident,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    if count >= 2:
        if len(required_seen) < 2 or len(theme_seen) < 2 or len(format_seen) < 2:
            fail('enum variety')
        if len(access_seen) < 2 or len(status_seen) < 2:
            fail('enum variety')
        for amount in wording_counts.values():
            if amount * 2 > count:
                fail('wording variety')
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args(argv)
    if args.per_task < 1:
        fail('per-task')
    for row in generate(args.seed, args.per_task):
        if 'expected' in row or 'expected' in row['facts']:
            fail('expected')
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main(sys.argv[1:])
