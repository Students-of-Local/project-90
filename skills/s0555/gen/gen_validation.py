import argparse
import hashlib
import json

NL = chr(10)
SAMPLE_NO = 555

CUES = {
    'coordinate_format': {
        'decimal_degrees': ['decimal degrees', 'DD', 'decimal'],
        'dms': ['degrees minutes seconds', 'DMS', 'deg min sec'],
    },
    'hemisphere_ns': {
        'N': ['N', 'north'],
        'S': ['S', 'south'],
    },
    'hemisphere_ew': {
        'E': ['E', 'east'],
        'W': ['W', 'west'],
    },
    'datum': {
        'WGS84': ['WGS84', 'WGS 84'],
        'NAD83': ['NAD83', 'NAD 83'],
        'ETRS89': ['ETRS89'],
        'OTHER': ['datum'],
    },
    'fix_quality': {
        'rtk_fixed': ['RTK fixed', 'fixed'],
        'dgps': ['DGPS', 'differential'],
        'autonomous': ['autonomous', 'single'],
        'float': ['float'],
        'unknown': ['unknown', 'n/a'],
    },
}

PLAN = [
    ('decimal_degrees', 'N', 'W', 'WGS84', 'rtk_fixed', 'mid'),
    ('dms', 'S', 'E', 'NAD83', 'dgps', 'neg'),
    ('decimal_degrees', 'S', 'W', 'ETRS89', 'autonomous', 'zero'),
    ('dms', 'N', 'E', 'OTHER', 'float', 'small'),
    ('decimal_degrees', 'N', 'E', 'NAD83', 'unknown', 'large'),
    ('dms', 'S', 'W', 'WGS84', 'rtk_fixed', 'mid'),
    ('decimal_degrees', 'S', 'E', 'OTHER', 'dgps', 'neg'),
    ('dms', 'N', 'W', 'ETRS89', 'float', 'tenths'),
    ('decimal_degrees', 'N', 'W', 'NAD83', 'autonomous', 'small'),
    ('dms', 'S', 'E', 'WGS84', 'unknown', 'large'),
]

FARMS = [
    'Redcedar Lease',
    'Millrace Block',
    'Oakbend Pivot',
    'Lowbarn Flats',
    'Piper Draw',
    'Kettle Acre',
    'Stonegate Lease',
    'Brightrow Farm',
    'Cinder Terrace',
    'Lantern Hill Tract',
    'Mossbank Unit',
    'Copperline Bend',
]

SENSORS = [
    'Bandweaver 5',
    'Lumenfield M4',
    'Cropglass Mini',
    'Nimbus VNIR',
    'Harvestray 2',
]

RECEIVERS = [
    'Fieldline R2',
    'Anchorpoint A1',
    'Trailmark 600',
    'Harbor RX8',
    'Meadowlink 4',
]

MONTHS = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
]

TAGS = [
    'amber',
    'cobalt',
    'granite',
    'willow',
    'linen',
    'copper',
    'hazel',
    'ivory',
    'jasper',
    'maple',
]

FACT_ORDER = [
    'point_id',
    'coordinate_format',
    'raw_latitude',
    'raw_longitude',
    'hemisphere_ns',
    'hemisphere_ew',
    'datum',
    'fix_quality',
    'altitude_m',
]

FMT_CARRIERS = [
    'Angles are written as {cue}.',
    'The log style reads {cue}.',
    'Writing convention | {cue}',
    'Angle layout: {cue}.',
    'Notation token {cue}.',
    'Angle convention {cue}.',
    'Expressed with {cue}.',
    'Record form {cue}.',
    'Coordinate style {cue}.',
    'Layout field {cue}.',
]

DATUM_CARRIERS = [
    'Frame code: {cue}.',
    'The frame code was {cue}.',
    'Frame code | {cue}',
    'Terrestrial code: {cue}.',
    'Frame token {cue}.',
    'Reference code {cue}.',
    'Control frame {cue}.',
    'Frame label {cue}.',
    'Stamped frame {cue}.',
    'Frame field {cue}.',
]

FIX_CARRIERS = [
    'Rover solution: {cue}.',
    'The rover solution was {cue}.',
    'Rover solution | {cue}',
    'Link token: {cue}.',
    'Solution token {cue}.',
    'Receiver flag {cue}.',
    'Occupation flag {cue}.',
    'Stored flag {cue}.',
    'Solution word {cue}.',
    'Quality field {cue}.',
]


def mix(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest(), 'big')


class Seq:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def take(self):
        value = mix(self.seed, self.n)
        self.n += 1
        return value


def pick(seq, options):
    return options[seq.take() % len(options)]


def close(a, b):
    return abs(float(a) - float(b)) <= 1e-9


def contains_phrase(text, phrase):
    start = 0
    plen = len(phrase)
    tlen = len(text)
    while start <= tlen - plen:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before_ok = True if i == 0 else (not text[i - 1].isalnum())
        end = i + plen
        after_ok = True if end == tlen else (not text[end].isalnum())
        if before_ok and after_ok:
            return True
        start = i + 1
    return False


def number_tokens(text):
    found = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        signed = ch == '-' and i + 1 < n and text[i + 1].isdigit() and (i == 0 or not text[i - 1].isalnum())
        if ch.isdigit() or signed:
            k = i + 1 if signed else i
            while k < n and text[k].isdigit():
                k += 1
            if k < n and text[k] == '.' and k + 1 < n and text[k + 1].isdigit():
                k += 1
                while k < n and text[k].isdigit():
                    k += 1
            found.append(float(text[i:k]))
            i = k
        else:
            i += 1
    return found


def settle(text):
    value = float(text)
    canon = json.dumps(value)
    if 'e' in canon or 'E' in canon:
        return None
    return (value, canon)


def reserved_numbers(sensor, receiver, datum_cue):
    nums = []
    nums.extend(number_tokens(sensor))
    nums.extend(number_tokens(receiver))
    nums.extend(number_tokens(datum_cue))
    return nums


def choose_cue(seq, field, value):
    options = CUES[field][value]
    return options[seq.take() % len(options)]


def blocked(value, banned):
    return any(close(value, item) for item in banned)


def gen_fixed(seq, lo, hi, places, banned):
    span = hi - lo + 1
    cap = 10 ** places
    for _ in range(80):
        whole = lo + seq.take() % span
        frac = seq.take() % cap
        if frac % 10 == 0:
            continue
        text = str(whole) + '.' + str(frac).zfill(places)
        got = settle(text)
        if got is None or blocked(got[0], banned):
            continue
        return got
    raise RuntimeError('fixed')


def gen_dms(seq, lo, hi, banned):
    span = hi - lo + 1
    for _ in range(80):
        whole = lo + seq.take() % span
        got = settle(str(whole) + '.0')
        if got is None or blocked(got[0], banned):
            continue
        return got
    raise RuntimeError('dms')


def gen_alt(seq, kind, banned):
    if kind == 'zero':
        got = settle('0.0')
        if got is None or blocked(got[0], banned):
            raise RuntimeError('zero')
        return got
    for _ in range(80):
        if kind == 'neg':
            whole = 1 + seq.take() % 30
            frac = seq.take() % 10
            text = '-' + str(whole) + '.' + str(frac)
        elif kind == 'small':
            whole = seq.take() % 10
            frac = 1 + seq.take() % 9
            text = str(whole) + '.' + str(frac)
        elif kind == 'large':
            whole = 1500 + seq.take() % 490
            frac = seq.take() % 10
            text = str(whole) + '.' + str(frac)
        elif kind == 'tenths':
            whole = 10 + seq.take() % 71
            frac = seq.take() % 10
            text = str(whole) + '.' + str(frac)
        else:
            whole = 40 + seq.take() % 341
            frac = seq.take() % 10
            text = str(whole) + '.' + str(frac)
        got = settle(text)
        if got is None or blocked(got[0], banned):
            continue
        return got
    raise RuntimeError('alt')


def draw_int(seq, lo, hi, banned):
    span = hi - lo + 1
    for _ in range(80):
        n = lo + seq.take() % span
        if blocked(n, banned):
            continue
        return n
    raise RuntimeError('int')


def draw_pdop(seq, banned):
    for _ in range(40):
        whole = 1 + seq.take() % 3
        frac = 1 + seq.take() % 9
        got = settle(str(whole) + '.' + str(frac))
        if got is None or blocked(got[0], banned):
            continue
        return got[1]
    raise RuntimeError('pdop')


def make_point_id(style, seq, banned):
    for _ in range(80):
        if style == 0:
            n = 4000 + seq.take() % 5000
            text = 'FP-' + str(n).zfill(4)
        elif style == 1:
            n = 2 + seq.take() % 39
            text = 'Plot ' + str(n) + ' NE Corner'
        elif style == 2:
            n = 100 + seq.take() % 900
            text = 'GCP-' + str(n)
        elif style == 3:
            a = 2 + seq.take() % 39
            b = 2 + seq.take() % 30
            text = 'Block ' + str(a) + ' Stake ' + str(b)
        elif style == 4:
            n = 4000 + seq.take() % 5000
            text = 'RS-' + str(n).zfill(4)
        elif style == 5:
            n = 2 + seq.take() % 70
            text = 'BM-' + str(n)
        elif style == 6:
            n = 2 + seq.take() % 40
            text = 'Tiepoint ' + str(n)
        elif style == 7:
            n = 12 + seq.take() % 80
            text = 'Panel ' + str(n)
        elif style == 8:
            a = 2 + seq.take() % 50
            b = 2 + seq.take() % 9
            text = 'Row ' + str(a) + ' Mark ' + str(b)
        else:
            n = 2 + seq.take() % 20
            text = 'Vane ' + str(n)
        if text.strip() == '':
            continue
        if blocked_text(text, banned):
            continue
        return text
    raise RuntimeError('point id')


def blocked_text(text, banned):
    return any(blocked(num, banned) for num in number_tokens(text))


def coord_phrase(canon, cue, is_dms):
    if cue in ('N', 'S', 'E', 'W'):
        base = canon + ' ' + cue
    else:
        base = cue + ' ' + canon
    if is_dms:
        return base + ' with minutes 0 and seconds 0'
    return base


def show_datum(value, cue):
    if value == 'OTHER':
        return 'datum (lease local grid)'
    return cue


def t0(c):
    parts = [
        'RASTER DELIVERY COVER',
        'File tag {tag}.',
        'Farm {farm}. Date {day} {month} {year}. A multirotor carried {sensor} over a spray block.',
        'The remote sensing scene {scene} is the reflectance mosaic. Identify the spatial coordinates for this remote sensing scene from the Global Positioning System (GPS) occupation of mark {point_id}.',
        'The image header stores only shed grid x {gx} m and grid y {gy} m, which are not geographic angles.',
        'Exposures {photos}. Aircraft clearance {agl} m AGL. GSD {gsd} cm. Aircraft clearance is flight metadata and is not the mark height.',
        'The panel was still in the frame when the rover stored the occupation.',
        '',
        'ROVER LOG',
        'Receiver {receiver}. Satellites {sats}. PDOP {pdop}.',
        'Mark {point_id}',
        '{fmt_line}',
        'latitude {lat_phrase}',
        'longitude {lon_phrase}',
        '{height_word} height {alt_s} metres',
        '{fix_line}',
        '{datum_line}',
    ]
    return NL.join(parts).format(**c)


def t1(c):
    parts = [
        'Field book, {day} {month} {year}, {farm}. File tag {tag}.',
        'Soil-sample station for remote sensing scene {scene} ({sensor} on an airplane). The scene names mark {point_id} and stores no geographic angles of its own. GPS occupation below is the reading to carry onto the biomass mosaic.',
        'Shed grid x {gx} m and grid y {gy} m belong to the barn pad.',
        'Exposures {photos}, aircraft clearance {agl} m AGL, GSD {gsd} cm. The clearance figure is the aircraft, not the ground mark.',
        'Mud on the antenna was wiped before the occupation was stored.',
        'Receiver {receiver} tracked {sats} satellites with PDOP {pdop}. The {height_word} height was {alt_s} metres. longitude came in as {lon_phrase}. latitude came in as {lat_phrase}. {fix_line} {datum_line} {fmt_line} The mark string is {point_id}.',
    ]
    return NL.join(parts).format(**c)


def t2(c):
    parts = [
        'MOSAIC JOB TICKET',
        'When: {day} {month} {year}',
        'Where: {farm}',
        'File tag {tag}.',
        'What flew: satellite pass, sensor {sensor}, remote sensing scene {scene}',
        'The canopy tile is tied to mark {point_id}. GPS block from {receiver} holds the ground position.',
        'Rejected pad position: grid x {gx} m, grid y {gy} m.',
        'Support counts: satellites {sats}, PDOP {pdop}, exposures {photos}, aircraft clearance {agl} m AGL, GSD {gsd} cm.',
        'Do not copy the aircraft clearance into the mark height.',
        'A short breeze moved the crop during the pass.',
        'Adopted row | {fmt_line} | {datum_line} | {fix_line} | longitude {lon_phrase} | latitude {lat_phrase} | mark {point_id} | {height_word} height {alt_s} metres',
    ]
    return NL.join(parts).format(**c)


def t3(c):
    parts = [
        'To the mapping desk',
        'From the night shift',
        'Re: {farm} irrigation target',
        'File tag {tag}. Date {day} {month} {year}.',
        'On this shift the remote sensing collect (sensor {sensor}, scene {scene}) parked its location on mark {point_id}. Pull the matching GPS occupation and treat that pair as the position of the target cloth.',
        'Ignore pad grid x {gx} m and grid y {gy} m.',
        'Receiver {receiver}. Satellites {sats}. PDOP {pdop}. Exposures {photos}. Aircraft clearance {agl} m AGL. GSD {gsd} cm. Clearance stays with the flight, separate from the mark height.',
        'The target cloth was folded after the reading.',
        'Matched GPS occupation',
        'mark: {point_id}',
        'latitude: {lat_phrase}',
        '{height_word} height: {alt_s} m',
        'longitude: {lon_phrase}',
        '{datum_line}',
        '{fix_line}',
        '{fmt_line}',
    ]
    return NL.join(parts).format(**c)


def t4(c):
    parts = [
        'TILE REGISTER',
        'Farm {farm}. File tag {tag}. {day} {month} {year}.',
        'The remote sensing tile {scene} ({sensor}, multirotor) references mark {point_id} and nothing else for the yield check position. The GPS table is the source of the angles.',
        'Pad grid x {gx} m and grid y {gy} m is a storage note.',
        'Receiver {receiver}. Satellites {sats}. PDOP {pdop}. Exposures {photos}. Aircraft clearance {agl} m AGL. GSD {gsd} cm.',
        'Flight clearance is not the ground height of the mark.',
        'Rows were still damp from the overnight watering.',
        'GPS table: longitude={lon_phrase} | latitude={lat_phrase} | {height_word} height={alt_s} m | mark={point_id} | {fix_line} | {fmt_line} | {datum_line}',
    ]
    return NL.join(parts).format(**c)


def t5(c):
    parts = [
        'FLIGHT SHEET',
        'Global Positioning System (GPS) record paired with remote sensing scene {scene}.',
        'Farm {farm} on {day} {month} {year}. File tag {tag}.',
        'Sensor {sensor} flew on an airplane. The scene calls out mark {point_id}. Weed flags from the scout were left in place.',
        'Pad grid x {gx} m and grid y {gy} m were logged by the pilot and are not for the raster.',
        'Keep the aircraft clearance off the ground coordinate. Clearance {agl} m AGL. Exposures {photos}. GSD {gsd} cm. Satellites {sats}. PDOP {pdop}. Receiver {receiver}.',
        '{datum_line}',
        '{fmt_line}',
        '{fix_line}',
        'Mark {point_id}',
        'latitude {lat_phrase}',
        'longitude {lon_phrase}',
        '{height_word} height {alt_s} metres',
    ]
    return NL.join(parts).format(**c)


def t6(c):
    parts = [
        'QA HOLD',
        'The remote sensing scene {scene} at {farm} ({day} {month} {year}, sensor {sensor}, satellite pass) stays unpublished until the GPS mark {point_id} is read from the rover file.',
        'File tag {tag}.',
        'Pad grid x {gx} m and grid y {gy} m failed the hold.',
        'The clearance number belongs to the aircraft. Aircraft clearance {agl} m AGL. Exposures {photos}. GSD {gsd} cm. Satellites {sats}. PDOP {pdop}. Receiver {receiver}.',
        'Classified raster for a weed-scout location.',
        '{fix_line}',
        '{fmt_line}',
        '{height_word} height {alt_s} m',
        'longitude {lon_phrase}',
        'latitude {lat_phrase}',
        '{datum_line}',
        'mark {point_id}',
    ]
    return NL.join(parts).format(**c)


def t7(c):
    parts = [
        'SAMPLE DISPATCH',
        'Tissue sample for a nitrogen map on {farm}, collected {day} {month} {year}, goes with remote sensing scene {scene} from {sensor}.',
        'File tag {tag}. The dispatch clerk left the ground position on the GPS slip for mark {point_id}.',
        'Pad grid x {gx} m and grid y {gy} m refer to the shed.',
        'Aircraft clearance is logged only for the pass: {agl} m AGL. Exposures {photos}. GSD {gsd} cm. Satellites {sats}. PDOP {pdop}. Receiver {receiver}.',
        'The tissue bag was sealed before the rover powered down.',
        'GPS slip',
        'latitude {lat_phrase}',
        'mark {point_id}',
        '{datum_line}',
        'longitude {lon_phrase}',
        '{fix_line}',
        '{height_word} height {alt_s} metres',
        '{fmt_line}',
    ]
    return NL.join(parts).format(**c)


def t8(c):
    parts = [
        'BLOCK PACKET',
        'Purpose: wetness index from remote sensing scene {scene}.',
        'Operator note: identify spatial coordinates using the GPS rows, not the pad.',
        'Farm {farm}. Date {day} {month} {year}. Sensor {sensor}. Platform multirotor.',
        'File tag {tag}.',
        'Pad grid x {gx} m. Pad grid y {gy} m.',
        'Clearance is not part of the ground position. Aircraft clearance {agl} m AGL. Exposures {photos}. GSD {gsd} cm. Satellites {sats}. PDOP {pdop}. Receiver {receiver}.',
        'Standing water sat in the low furrow beside the tile outlet.',
        'longitude {lon_phrase}',
        '{datum_line}',
        'mark {point_id}',
        '{fmt_line}',
        '{height_word} height {alt_s} m',
        'latitude {lat_phrase}',
        '{fix_line}',
        'Scene mark repeated: {point_id}',
    ]
    return NL.join(parts).format(**c)


def t9(c):
    parts = [
        'CODEBOOK AND RAW ROWS',
        'The remote sensing granule {scene} ({sensor}) over {farm} on {day} {month} {year} is placed with GPS mark {point_id}.',
        'File tag {tag}.',
        'The codebook says layout is the angle convention, frame is the terrestrial code, quality is the rover solution, height is the mark height in metres, longitude is the meridian magnitude and side, latitude is the parallel magnitude and side, and mark is the engraved identifier.',
        'Pad grid x {gx} m and grid y {gy} m are not in the geographic row.',
        'The pass clearance is separate from the mark height. Aircraft clearance {agl} m AGL. Exposures {photos}. GSD {gsd} cm. Satellites {sats}. PDOP {pdop}. Receiver {receiver}.',
        'The lease line was walked after the calibration panel was picked up.',
        'RAW',
        '{fmt_line}',
        'longitude: {lon_phrase}',
        '{fix_line}',
        '{height_word} height {alt_s} metres',
        '{datum_line}',
        'mark: {point_id}',
        'latitude: {lat_phrase}',
    ]
    return NL.join(parts).format(**c)


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]


def assert_row(text, values, chosen, facts):
    if 'remote sensing' not in text or 'GPS' not in text:
        raise RuntimeError('coverage')
    if 'latitude' not in text or 'longitude' not in text or 'height' not in text:
        raise RuntimeError('labels')
    if not contains_phrase(text, facts['point_id']):
        raise RuntimeError('pid')
    for key in ('raw_latitude', 'raw_longitude', 'altitude_m'):
        canon = json.dumps(facts[key])
        if canon not in text:
            raise RuntimeError('canon')
        if not any(close(tok, facts[key]) for tok in number_tokens(text)):
            raise RuntimeError('token')
        if type(facts[key]) is not float:
            raise RuntimeError('type')
    if facts['altitude_m'] < 0:
        canon = json.dumps(facts['altitude_m'])
        if not (canon.startswith('-') and canon[1].isdigit()):
            raise RuntimeError('sign')
    for cue in chosen:
        if not contains_phrase(text, cue):
            raise RuntimeError('cue')
    for field, mapping in CUES.items():
        current = values[field]
        for val, cues in mapping.items():
            if val == current:
                continue
            for cue in cues:
                if contains_phrase(text, cue):
                    raise RuntimeError('foreign')
    if list(facts.keys()) != FACT_ORDER:
        raise RuntimeError('keys')
    for key in ('coordinate_format', 'hemisphere_ns', 'hemisphere_ew', 'datum', 'fix_quality'):
        if facts[key] not in CUES[key]:
            raise RuntimeError('enum')
    if not isinstance(facts['point_id'], str) or facts['point_id'].strip() == '':
        raise RuntimeError('pid empty')


def build_row(seed, i, template):
    plan = PLAN[i % 10]
    fmt, ns, ew, datum, fix, alt_kind = plan
    seq = Seq(seed, i * 10000)
    farm = pick(seq, FARMS)
    sensor = pick(seq, SENSORS)
    receiver = pick(seq, RECEIVERS)
    month = pick(seq, MONTHS)
    fmt_cue = choose_cue(seq, 'coordinate_format', fmt)
    ns_cue = choose_cue(seq, 'hemisphere_ns', ns)
    ew_cue = choose_cue(seq, 'hemisphere_ew', ew)
    datum_cue = choose_cue(seq, 'datum', datum)
    fix_cue = choose_cue(seq, 'fix_quality', fix)
    banned = reserved_numbers(sensor, receiver, datum_cue)
    places = 5 if (i % 3 == 2) else 4
    if fmt == 'dms':
        lat_v, lat_s = gen_dms(seq, 11, 52, banned)
    else:
        lat_v, lat_s = gen_fixed(seq, 11, 52, places, banned)
    banned2 = banned + [lat_v]
    if fmt == 'dms':
        lon_v, lon_s = gen_dms(seq, 16, 149, banned2)
    else:
        lon_v, lon_s = gen_fixed(seq, 16, 149, places, banned2)
    banned3 = banned2 + [lon_v]
    alt_v, alt_s = gen_alt(seq, alt_kind, banned3)
    banned4 = banned3 + [alt_v]
    point_id = make_point_id(i % 10, seq, banned4)
    day = draw_int(seq, 2, 28, banned4)
    scene_n = draw_int(seq, 4000, 8999, banned4)
    photos = draw_int(seq, 250, 450, banned4)
    agl = draw_int(seq, 90, 140, banned4)
    sats = draw_int(seq, 12, 22, banned4)
    gsd = draw_int(seq, 3, 12, banned4)
    gx = draw_int(seq, 300, 900, banned4)
    gy = draw_int(seq, 300, 900, banned4)
    pdop = draw_pdop(seq, banned4)
    c = {
        'tag': TAGS[i % 10],
        'farm': farm,
        'day': str(day),
        'month': month,
        'year': '2026',
        'sensor': sensor,
        'scene': 'SC-' + str(scene_n),
        'point_id': point_id,
        'gx': str(gx),
        'gy': str(gy),
        'photos': str(photos),
        'agl': str(agl),
        'gsd': str(gsd),
        'sats': str(sats),
        'pdop': pdop,
        'receiver': receiver,
        'height_word': 'ellipsoidal' if i % 2 == 0 else 'orthometric',
        'alt_s': alt_s,
        'lat_phrase': coord_phrase(lat_s, ns_cue, fmt == 'dms'),
        'lon_phrase': coord_phrase(lon_s, ew_cue, fmt == 'dms'),
        'fmt_line': FMT_CARRIERS[template].format(cue=fmt_cue),
        'fix_line': FIX_CARRIERS[template].format(cue=fix_cue),
        'datum_line': DATUM_CARRIERS[template].format(cue=show_datum(datum, datum_cue)),
    }
    text = TEMPLATES[template](c)
    facts = {
        'point_id': point_id,
        'coordinate_format': fmt,
        'raw_latitude': lat_v,
        'raw_longitude': lon_v,
        'hemisphere_ns': ns,
        'hemisphere_ew': ew,
        'datum': datum,
        'fix_quality': fix,
        'altitude_m': alt_v,
    }
    values = {
        'coordinate_format': fmt,
        'hemisphere_ns': ns,
        'hemisphere_ew': ew,
        'datum': datum,
        'fix_quality': fix,
    }
    chosen = [fmt_cue, ns_cue, ew_cue, datum_cue, fix_cue]
    assert_row(text, values, chosen, facts)
    return {
        'id': row_id(i),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def row_id(i):
    body = 's555-' + str(i).zfill(2)
    if len(body) > 40:
        body = 'r' + str(i)
    return 'v-' + body


def valid_id(text):
    if not text.startswith('v-'):
        return False
    rest = text[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def template_indices(seed, count):
    order = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
    for i in range(9, 0, -1):
        j = mix(seed, 10**12 + i) % (i + 1)
        order[i], order[j] = order[j], order[i]
    return [order[i % 10] for i in range(count)]


def soft_fold(text):
    return ' '.join(text.lower().split())


def digit_fold(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append('0')
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(' ')
        else:
            out.append(text[i])
            i += 1
    return ''.join(out).strip()


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', dest='per_task', type=int, required=True)
    args = parser.parse_args()
    count = args.per_task
    indices = template_indices(args.seed, count)
    rows = []
    seen_soft = set()
    seen_ids = set()
    for i in range(count):
        row = build_row(args.seed, i, indices[i])
        if (not valid_id(row['id'])) or row['id'] in seen_ids:
            raise RuntimeError('id')
        if row['sample_no'] != SAMPLE_NO or 'expected' in row:
            raise RuntimeError('row')
        folded = soft_fold(row['input'])
        if folded in seen_soft:
            raise RuntimeError('dup')
        seen_ids.add(row['id'])
        seen_soft.add(folded)
        rows.append(row)
    if count >= 2:
        fields = [
            'coordinate_format',
            'hemisphere_ns',
            'hemisphere_ew',
            'datum',
            'fix_quality',
        ]
        for field in fields:
            seen = set(row['facts'][field] for row in rows)
            if len(seen) < 2:
                raise RuntimeError('enum coverage')
        counts = {}
        for row in rows:
            key = digit_fold(row['input'])
            counts[key] = counts.get(key, 0) + 1
        for value in counts.values():
            if value * 2 > count:
                raise RuntimeError('variety')
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
