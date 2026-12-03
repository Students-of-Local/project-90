import argparse
import hashlib
import json


SAMPLE_NO = 555

SITES = [
    'Harbor Ridge Field',
    'Cedar Bottom Field',
    'Dry Creek Field',
    'North Lease',
    'Willow Bend Field',
    'Red Oak Pasture',
    'Prairie Gate',
    'Elm Terrace Field',
    'South Pivot',
    'Lark Meadow Field',
    'Stone Ford',
    'Blue Heron Field',
]

DATUMS = ['WGS84', 'NAD83', 'ITRF2014', 'NAD27', 'ETRS89']

FIX_CUES = {
    'rtk_fixed': ('RTK fixed', 'fixed solution'),
    'dgps': ('DGPS', 'differential'),
    'autonomous': ('autonomous', 'standalone'),
}

SRC_CUES = {
    'satellite': ('satellite scene',),
    'drone': ('UAS', 'drone'),
    'aerial': ('aerial flight',),
}

FIX_ORDER = [
    'autonomous',
    'rtk_fixed',
    'dgps',
    'autonomous',
    'rtk_fixed',
    'dgps',
    'rtk_fixed',
    'dgps',
    'autonomous',
    'rtk_fixed',
]

SRC_ORDER = [
    'satellite',
    'drone',
    'aerial',
    'drone',
    'satellite',
    'aerial',
    'aerial',
    'satellite',
    'drone',
    'aerial',
]

POINT_STEM = ['P', 'CP', 'ST', 'GP', 'VM', 'BK', 'PT', 'MK', 'OB', 'WP']
SCENE_STEM = ['SCN', 'IMG', 'AQ', 'TILE', 'FLT', 'RS', 'SEN', 'CAP', 'ORB', 'MS']
DECOY_MARK = ['float', 'void', 'held', 'check', 'spare', 'skip', 'aside', 'extra', 'omit', 'park']

NL = chr(10)


def roll(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def lines(parts):
    return NL.join(parts)


def join_with(sep, items):
    return sep.join(str(item) for item in items)


def mint(sign, deg, frac):
    sign_ch = '-' if sign < 0 else ''
    raw = f'{sign_ch}{int(deg)}.{int(frac):05d}'
    val = json.loads(raw)
    return val, json.dumps(val)


def bounded(needle, hay):
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return False
        left = hay[at - 1] if at else ''
        right_at = at + len(needle)
        right = hay[right_at] if right_at < len(hay) else ''
        if (not left.isdigit()) and (not right.isdigit()):
            return True
        start = at + 1


def coords_distinct(tokens):
    for i, left in enumerate(tokens):
        for right in tokens[i + 1:]:
            if left == right or left in right or right in left:
                return False
    return True


def pack_ok(lat_tok, lon_tok, dlat_tok, dlon_tok, sats, dsats):
    coords = [lat_tok, lon_tok, dlat_tok, dlon_tok]
    if not coords_distinct(coords):
        return False
    counts = [str(sats), str(dsats)]
    for tok in counts:
        for coord in coords:
            if bounded(tok, coord):
                return False
    return True


def shift_deg(sign, deg, delta):
    moved = deg + delta
    if moved > 170:
        moved = deg - delta
    return sign, moved


def lat_spec(i, digest):
    slot = i % 10
    if slot == 2:
        return -1, 18 + digest[4] % 12
    if slot == 5:
        return 1, 0
    return 1, 31 + digest[4] % 15


def lon_spec(i, digest):
    slot = i % 10
    if slot == 3:
        return 1, 12 + digest[5] % 18
    if slot == 4:
        return -1, 179
    return -1, 81 + digest[5] % 34


def satellites_for(i, digest):
    forced = {0: 4, 1: 24, 7: 9, 9: 6}
    slot = i % 10
    if slot in forced:
        return forced[slot]
    return 6 + digest[6] % 12


def point_ids(i, digest, sats, dsats):
    stem = POINT_STEM[i % 10]
    blocked = {sats, dsats}
    pn = 21 + (digest[7] % 50)
    if pn in blocked:
        pn = 71
    decoy_pn = 73 if pn != 73 else 74
    if decoy_pn in blocked or decoy_pn == pn:
        decoy_pn = 75
    return f'{stem}-{pn:02d}', f'{stem}-{decoy_pn:02d}'


def scene_for(i, digest):
    body = 2400 + int.from_bytes(digest[8:10], 'big') % 6500
    return f'{SCENE_STEM[i % 10]}-{body}'


def number_pack(seed, i, sats, dsats):
    base = roll(seed, 3000 + i)
    lat_sign, lat_deg = lat_spec(i, base)
    lon_sign, lon_deg = lon_spec(i, base)
    dlat_sign, dlat_deg = shift_deg(lat_sign, lat_deg, 6)
    if lon_sign > 0 or lon_deg >= 170:
        dlon_sign, dlon_deg = -1, 102
    else:
        dlon_sign, dlon_deg = shift_deg(lon_sign, lon_deg, 16)
    found = None
    for attempt in range(48):
        digest = roll(seed, 40000 + i * 50 + attempt)
        lat_frac = 13579 + int.from_bytes(digest[0:2], 'big') % 70000
        lon_frac = 24681 + int.from_bytes(digest[2:4], 'big') % 70000
        dlat_frac = 35791 + int.from_bytes(digest[4:6], 'big') % 60000
        dlon_frac = 46813 + int.from_bytes(digest[6:8], 'big') % 50000
        lat, lat_tok = mint(lat_sign, lat_deg, lat_frac)
        lon, lon_tok = mint(lon_sign, lon_deg, lon_frac)
        dlat, dlat_tok = mint(dlat_sign, dlat_deg, dlat_frac)
        dlon, dlon_tok = mint(dlon_sign, dlon_deg, dlon_frac)
        if pack_ok(lat_tok, lon_tok, dlat_tok, dlon_tok, sats, dsats):
            found = (lat, lat_tok, lon, lon_tok, dlat, dlat_tok, dlon, dlon_tok)
            break
    if found is None:
        lat, lat_tok = mint(lat_sign, lat_deg, 13579)
        lon, lon_tok = mint(lon_sign, lon_deg, 24681)
        dlat, dlat_tok = mint(dlat_sign, dlat_deg, 35791)
        dlon, dlon_tok = mint(dlon_sign, dlon_deg, 46813)
        found = (lat, lat_tok, lon, lon_tok, dlat, dlat_tok, dlon, dlon_tok)
    return found


def other_datum(datum):
    for item in ('NAD27', 'WGS84', 'NAD83'):
        if item != datum:
            return item
    return 'NAD27'


def ordered_sites(seed, count):
    pool = list(SITES)
    n = 10000
    for i in range(len(pool) - 1, 0, -1):
        digest = roll(seed, n)
        n += 1
        j = digest[0] % (i + 1)
        pool[i], pool[j] = pool[j], pool[i]
    names = []
    k = 0
    while len(names) < count:
        if k < len(pool):
            names.append(pool[k])
        else:
            extra = k - len(pool)
            names.append('Range ' + chr(65 + extra % 26) + ' Ground')
        k += 1
    return names


def template_0(c):
    return lines([
        'OCCUPATION PACKET',
        'Prairie Survey Cooperative crew log.',
        'Block on the work order: ' + c['site'] + '.',
        'Remote sensing delivery cover',
        'Use frame ' + c['scene'] + '. Platform note ' + c['src_cue'] + '.',
        'Control point printed on the frame: ' + c['point'] + '.',
        'The office default ' + c['other_datum'] + ' is not the datum on this occupation.',
        'Rover file header datum ' + c['datum'] + '.',
        'point lat lon sv solution',
        join_with(' ', [c['decoy'], c['dlat_tok'], c['dlon_tok'], c['dsats'], c['mark']]),
        join_with(' ', [c['point'], c['lat_tok'], c['lon_tok'], c['sats'], c['fix_cue']]),
        'Identify the spatial coordinates of the frame control from the GPS occupations and the remote sensing delivery.',
        'Leave the other stake out.',
    ])


def template_1(c):
    return lines([
        'ROVER EXPORT',
        'Job datum ' + c['datum'] + ' stored in the GPS receiver project for ' + c['site'] + '.',
        'Columns run point, lon, lat, solution, sv.',
        join_with(', ', [c['decoy'], c['dlon_tok'], c['dlat_tok'], c['mark'], c['dsats']]),
        join_with(', ', [c['point'], c['lon_tok'], c['lat_tok'], c['fix_cue'], c['sats']]),
        'Imagery index card filed behind the export',
        'Scene ' + c['scene'] + ' covers stake ' + c['point'] + ' on ' + c['site'] + '.',
        'Collection platform reads ' + c['src_cue'] + '.',
        'The spatial coordinates to identify are the GPS row named by the remote sensing card.',
    ])


def template_2(c):
    return lines([
        'CODEBOOK PAIR',
        'File gnss.txt columns: solution, sv, point, lat, lon.',
        'File scene.txt columns: block, frame, platform, control.',
        'A row tagged ' + c['mark'] + ' in gnss.txt is not the control.',
        'gnss.txt',
        join_with('|', [c['mark'], c['dsats'], c['decoy'], c['dlat_tok'], c['dlon_tok']]),
        join_with('|', [c['fix_cue'], c['sats'], c['point'], c['lat_tok'], c['lon_tok']]),
        'scene.txt',
        join_with('|', [c['site'], c['scene'], c['src_cue'], c['point']]),
        'Datum line kept in the GPS header rather than a column: ' + c['datum'] + '.',
        'Identify spatial coordinates by matching the remote sensing register to the GPS file.',
    ])


def template_3(c):
    return lines([
        'DESK MESSAGE',
        'From: imagery.desk@linden-mapping.example',
        'To: field.tech@linden-mapping.example',
        'Subject: frame ' + c['scene'] + ' for ' + c['site'],
        'We published ' + c['scene'] + ' this morning. Platform note ' + c['src_cue'] + '.',
        'Please tie it to stake ' + c['point'] + ' only.',
        'Header datum on the GPS paste is ' + c['datum'] + '.',
        'Ignore the office default ' + c['other_datum'] + '.',
        'Paste columns: stake lat lon sv tag',
        join_with(' ', [c['decoy'], c['dlat_tok'], c['dlon_tok'], c['dsats'], c['mark']]),
        join_with(' ', [c['point'], c['lat_tok'], c['lon_tok'], c['sats'], c['fix_cue']]),
        'Identify the spatial coordinates of the stake using the remote sensing frame and the GPS paste.',
    ])


def template_4(c):
    return lines([
        'CHANNEL LOG',
        'Operator: Which block is the crew on?',
        'Tech: ' + c['site'] + '. Standing at ' + c['point'] + '.',
        'Operator: What datum is loaded in the GPS rover?',
        'Tech: ' + c['datum'] + '. Not the office default ' + c['other_datum'] + '.',
        'Operator: Read the tag, the sv count, and the stored position for ' + c['point'] + '.',
        'Tech: Tag ' + c['fix_cue'] + '. SV ' + str(c['sats']) + '. Position ' + c['lat_tok'] + ' ' + c['lon_tok'] + '.',
        'Operator: The log also shows ' + c['decoy'] + '.',
        'Tech: That one is ' + c['mark'] + ', position ' + c['dlat_tok'] + ' ' + c['dlon_tok'] + ', SV ' + str(c['dsats']) + '.',
        'Operator: The remote sensing package is ' + c['scene'] + '. Cover line says ' + c['src_cue'] + '.',
        'Tech: I will identify spatial coordinates for ' + c['point'] + ' from the GPS read and that remote sensing package.',
    ])


def template_5(c):
    return lines([
        'NOTEBOOK PAGE',
        'Open page for ' + c['site'] + '.',
        'Datum copied from the GPS job card before the walk: ' + c['datum'] + '.',
        'Ruled lines, written as point then sv then tag then lon then lat.',
        join_with('  ', [c['point'], c['sats'], c['fix_cue'], c['lon_tok'], c['lat_tok']]),
        join_with('  ', [c['decoy'], c['dsats'], c['mark'], c['dlon_tok'], c['dlat_tok']]),
        'Remote sensing strip taped to the bottom of the page',
        'Strip id ' + c['scene'] + '. Platform note ' + c['src_cue'] + '. Strip calls out ' + c['point'] + '.',
        'Identify spatial coordinates for the point the remote sensing strip names, using that strip and the GPS line.',
    ])


def template_6(c):
    return lines([
        'DAILY SHEET',
        'Linden Mapping afternoon route.',
        'Grower block ' + c['site'] + '.',
        'Remote sensing desk',
        'Assigned frame ' + c['scene'] + ' with platform note ' + c['src_cue'] + '.',
        'Frame control ' + c['point'] + '.',
        'GPS receiver',
        'Project datum ' + c['datum'] + '. Office default ' + c['other_datum'] + ' was cleared off the screen.',
        'Grid header: control, tag, sv, lon, lat',
        join_with(' | ', [c['point'], c['fix_cue'], c['sats'], c['lon_tok'], c['lat_tok']]),
        join_with(' | ', [c['decoy'], c['mark'], c['dsats'], c['dlon_tok'], c['dlat_tok']]),
        'The second grid row is not the frame control.',
        'Identify spatial coordinates for the frame control from the GPS grid and the remote sensing desk.',
    ])


def template_7(c):
    return lines([
        'STATUS AND TABLE',
        'GPS receiver status for the occupation we will keep on ' + c['site'] + '.',
        'Datum ' + c['datum'] + '.',
        'Solution banner ' + c['fix_cue'] + '.',
        'SV counter ' + str(c['sats']) + '.',
        'Position table follows. The kept point is the one the remote sensing card names.',
        'point lat lon',
        join_with(' ', [c['decoy'], c['dlat_tok'], c['dlon_tok']]),
        join_with(' ', [c['point'], c['lat_tok'], c['lon_tok']]),
        'Remote sensing card: frame ' + c['scene'] + ', platform note ' + c['src_cue'] + ', names ' + c['point'] + '.',
        'A spare sv reading of ' + str(c['dsats']) + ' belonged to ' + c['decoy'] + ' and is not the counter above.',
        'Identify spatial coordinates from the GPS status, the position table, and the remote sensing card.',
    ])


def template_8(c):
    return lines([
        'COLUMN DUMP',
        'Widths are visual only. Read the tokens between bars.',
        'SITE|' + c['site'] + '|',
        'DATUM|' + c['datum'] + '|',
        'Remote sensing record',
        'FRAME|' + c['scene'] + '|',
        'PLATFORM|' + c['src_cue'] + '|',
        'NAMES|' + c['point'] + '|',
        'GPS record',
        'KEEP|' + join_with('|', [c['point'], c['fix_cue'], c['sats'], c['lat_tok'], c['lon_tok']]) + '|',
        'DROP|' + join_with('|', [c['decoy'], c['mark'], c['dsats'], c['dlat_tok'], c['dlon_tok']]) + '|',
        'Identify spatial coordinates for the named point from the GPS keep row and the remote sensing record.',
    ])


def template_9(c):
    return lines([
        'ORDER WITH ATTACHMENT',
        'Work order from the precision agriculture desk.',
        'Location written on the order: ' + c['site'] + '.',
        'Remote sensing scene ordered: ' + c['scene'] + '.',
        'Platform note ' + c['src_cue'] + '.',
        'Point the scene is meant to control: ' + c['point'] + '.',
        'Attachment is the GPS occupation export.',
        'Export datum ' + c['datum'] + '.',
        'The export lists a kept occupation and a parked occupation.',
        'parked ' + join_with(' ', [c['decoy'], 'sv', c['dsats'], 'tag', c['mark'], 'lat', c['dlat_tok'], 'lon', c['dlon_tok']]),
        'kept ' + join_with(' ', [c['point'], 'sv', c['sats'], 'tag', c['fix_cue'], 'lat', c['lat_tok'], 'lon', c['lon_tok']]),
        'Do not apply the office default ' + c['other_datum'] + '.',
        'Identify spatial coordinates of the point the remote sensing order controls, using the kept GPS occupation.',
    ])


TEMPLATES = [
    template_0,
    template_1,
    template_2,
    template_3,
    template_4,
    template_5,
    template_6,
    template_7,
    template_8,
    template_9,
]


def build_context(seed, i, site):
    digest = roll(seed, 5000 + i)
    quality = FIX_ORDER[i % 10]
    source = SRC_ORDER[i % 10]
    fix_cue = FIX_CUES[quality][i % len(FIX_CUES[quality])]
    src_cue = SRC_CUES[source][i % len(SRC_CUES[source])]
    datum = DATUMS[i % len(DATUMS)]
    sats = satellites_for(i, digest)
    dsats = 16 if sats == 8 else 8
    point, decoy = point_ids(i, digest, sats, dsats)
    scene = scene_for(i, digest)
    lat, lat_tok, lon, lon_tok, dlat, dlat_tok, dlon, dlon_tok = number_pack(seed, i, sats, dsats)
    return {
        'site': site,
        'point': point,
        'decoy': decoy,
        'datum': datum,
        'other_datum': other_datum(datum),
        'lat': lat,
        'lon': lon,
        'lat_tok': lat_tok,
        'lon_tok': lon_tok,
        'dlat_tok': dlat_tok,
        'dlon_tok': dlon_tok,
        'quality': quality,
        'source': source,
        'fix_cue': fix_cue,
        'src_cue': src_cue,
        'sats': sats,
        'dsats': dsats,
        'scene': scene,
        'mark': DECOY_MARK[i % 10],
    }


def build_row(seed, i, site):
    ctx = build_context(seed, i, site)
    text = TEMPLATES[i % 10](ctx)
    facts = {
        'site_name': ctx['site'],
        'target_point': ctx['point'],
        'datum': ctx['datum'],
        'fix_latitude': ctx['lat'],
        'fix_longitude': ctx['lon'],
        'fix_quality': ctx['quality'],
        'satellites_used': ctx['sats'],
        'scene_id': ctx['scene'],
        'scene_source': ctx['source'],
    }
    return {
        'id': 'v-s555-{:02d}'.format(i),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    sites = ordered_sites(args.seed, args.per_task)
    for i in range(args.per_task):
        row = build_row(args.seed, i, sites[i])
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
