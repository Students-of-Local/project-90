'''Validation case generator for geographer cartography task 5503.'''

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 511

PRODUCTS = ('thematic_map', 'profile_graph', 'schematic_diagram')
PRODUCT_CUES = {
    'thematic_map': ('thematic map', 'base map'),
    'profile_graph': ('profile graph', 'elevation profile'),
    'schematic_diagram': ('schematic diagram', 'schematic'),
}
HEMS = (
    ('west', 'north'),
    ('east', 'north'),
    ('east', 'south'),
    ('west', 'south'),
)
HEM_LON = {'west': ('West', 'W'), 'east': ('East', 'E')}
HEM_LAT = {'north': ('North', 'N'), 'south': ('South', 'S')}
EDIT_CUES = {
    'new': ('new point', 'add', 'digitize'),
    'revise': ('revise', 'correct', 'relocate'),
    'remove': ('remove', 'retire', 'delete'),
}
PATTERNS = (
    ('new', 'revise'),
    ('new', 'remove'),
    ('new', 'revise', 'remove'),
    ('revise', 'new', 'remove'),
    ('new', 'remove', 'revise'),
    ('remove', 'revise', 'new'),
    ('new', 'revise'),
    ('new', 'revise', 'remove', 'revise'),
    ('remove', 'new'),
    ('new', 'new', 'revise', 'remove'),
)
STYLE_FOR = (
    'plain', 'plain', 'unit', 'label', 'plain',
    'unit', 'label', 'plain', 'unit', 'label',
)
PLACES = (
    'Alden', 'Bramble', 'Cinder', 'Darrow', 'Fennel', 'Grayling', 'Kelso',
    'Juniper', 'Rook', 'Tindal', 'Willa', 'Yates', 'Briscoe', 'Calder',
    'Dunlow', 'Elko', 'Fremont', 'Gable', 'Holt', 'Innis',
)
LANDS = (
    'Bench', 'Hollow', 'Mesa', 'Oxbow', 'Prairie', 'Reach', 'Spur', 'Terrace',
    'Wash', 'Creek', 'Bluff', 'Basin', 'Flats', 'Glen', 'Knoll', 'Marsh',
)
JOBS = (
    'Trail Sheet', 'Soil Notes', 'Parcel Study', 'Transect Log', 'Yard Layout',
    'Range Study', 'Canal File', 'Levee File', 'Dock Notes', 'Field Notes',
)
NAMES = (
    'Millrace Mark', 'Kiln Yard', 'Tank Pad', 'Lower Dock', 'Saddle Rock',
    'Culvert Mouth', 'Spillway Post', 'Section Corner', 'Staff Gauge', 'Rock Cairn',
    'Flume End', 'Pump House', 'Gravel Pit', 'Valve Box', 'Switch Panel',
    'Fence Corner', 'River Bend', 'Cedar Post', 'Grit Bin', 'Sluice Gate',
)


def fmt(number):
    if isinstance(number, float):
        return json.dumps(number, allow_nan=False)
    return str(number)


def dms(deg, minute, sec, hem, style):
    a = fmt(deg)
    b = fmt(minute)
    c = fmt(sec)
    if style == 'plain':
        return f'{a}, {b}, {c} {hem}'
    if style == 'unit':
        return f'{a} deg, {b} min, {c} sec {hem}'
    if style == 'label':
        return f'degrees {a}, minutes {b}, seconds {c}, side {hem}'
    raise ValueError(style)


def pack(lines):
    cleaned = [line.rstrip() for line in lines]
    return '\n'.join(cleaned).strip()


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def draw(self):
        digest = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], 'big')


def pick_paper(draw, rowk):
    base = 18 + draw.draw() % 22
    if rowk == 2:
        return base + 0.5
    return base


def pick_ground(draw, rowk):
    roll = draw.draw() % 2
    span = 2 + draw.draw() % 12
    if rowk == 6:
        return 0.5
    if rowk == 7:
        extra = draw.draw() % 16
        return 30.5 + extra
    if roll == 0:
        return span
    return span + 0.5


def pick_base(draw, lon_h, lat_h):
    if lon_h == 'west':
        lon_deg = 104 + draw.draw() % 30
    else:
        lon_deg = 112 + draw.draw() % 24
    if lat_h == 'north':
        lat_deg = 31 + draw.draw() % 14
    else:
        lat_deg = 16 + draw.draw() % 18
    lon_min0 = draw.draw() % 36
    lat_min0 = draw.draw() % 36
    return lon_deg, lat_deg, lon_min0, lat_min0


def take_names(draw, count):
    pool = list(NAMES)
    last = len(pool) - 1
    while last > 0:
        swap = draw.draw() % (last + 1)
        pool[last], pool[swap] = pool[swap], pool[last]
        last -= 1
    return pool[:count]


def make_title(draw, index, used):
    title = 'Annex'
    for _ in range(16):
        k = draw.draw()
        title = (
            PLACES[(k + index) % len(PLACES)]
            + ' '
            + LANDS[((k // 5) + index * 2) % len(LANDS)]
            + ' '
            + JOBS[((k // 13) + index) % len(JOBS)]
        )
        if title.casefold() not in used:
            used.add(title.casefold())
            return title
    while title.casefold() in used:
        title = title + ' Annex'
    used.add(title.casefold())
    return title


def noun_line(product, cue):
    words = cue.split()
    if product == 'profile_graph' and 'graph' not in words:
        return 'Read the stations as a graph along the line.'
    if product == 'schematic_diagram' and 'diagram' not in words:
        return 'Treat the sheet as a diagram of the works.'
    return ''


def t0(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Lark County Mapping Office',
        'Parcel hearing exhibit for the county clerk.',
        'Clerk Hale signed the request.',
        'Follow ordinary cartography practice on this job.',
        '',
        c['title'],
        '',
        f'Create the {cue} for the hearing exhibit.',
        f'Modify the {cue} where features are already stored against this job.',
        'Do the compilation using the geographical information software.',
        'The related equipment for the job is a GNSS rover and a large-format plotter.',
        'The coordinate system is geographic, with longitude and latitude in degrees, minutes, and seconds.',
        'Spot heights give the elevation, and the topography comes from the contour plate.',
        f'Set the scale from the neatline: {paper} cm on the sheet covers {ground} km of ground.',
        '',
        'Control register',
        'Station | Longitude | Latitude | Elevation m | Edit',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(f'{name} | {lon} | {lat} | {elev} | {edit}')
    rows.append('')
    rows.append('Return the checked plot to the survey archive.')
    return pack(rows)


def t1(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Memorandum',
        'Pellham Conservation Desk',
        'To the cartography bench',
        '',
        c['title'],
        '',
        f'Create the {cue} from the control below.',
        f'Modify the {cue} wherever a station must change or come off the layer.',
        'Staff will be using the geographical information software on the shared workstation.',
        'Related equipment: a digitizing tablet and a survey rod.',
        'Stay in one coordinate system.',
        'Read longitude and latitude from the columns, and read elevation in metres.',
        'The topography is the relief behind the linework.',
        f'Scale depends on a frame {paper} cm wide that spans {ground} km.',
        '',
        'Register',
        'Station ; Latitude ; Longitude ; Elevation m ; Edit',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(f'{name} ; {lat} ; {lon} ; {elev} ; {edit}')
    rows.append('')
    rows.append('Send the finished plot back to the conservation desk.')
    return pack(rows)


def t2(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Shift handoff',
        'Sable River Authority',
        'Night plot ahead of the levee walk.',
        'Use ordinary cartography practice.',
        '',
        'Crew is using the geographical information software before dawn.',
        'The equipment on the bench is a field data collector and an inkjet plotter.',
        f'Frame width {paper} cm. Ground span {ground} km. That pair fixes the scale.',
        'Topography is taken from the spot-height model, including every elevation listed.',
        'Hold the coordinate system fixed. Longitude and latitude stay in degrees, minutes, and seconds.',
        '',
        'Stations to enter',
        'Edit ; Station ; Elevation m ; Latitude ; Longitude',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(f'{edit} ; {name} ; {elev} ; {lat} ; {lon}')
    rows.append('')
    rows.append(c['title'])
    rows.append('')
    rows.append(f'Create the {cue} during the night shift.')
    rows.append(f'Modify the {cue} for stations already in the layer.')
    rows.append('Leave the signed sheet on the night shelf.')
    return pack(rows)


def t3(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Umber Range Survey Unit',
        'Transcription from the latest field book.',
        'The clerk copied these stations for the cartography desk.',
        '',
        'Stations',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(f'Station {name}')
        rows.append(f'Edit {edit}')
        rows.append(f'Elevation m {elev}')
        rows.append(f'Longitude {lon}')
        rows.append(f'Latitude {lat}')
        rows.append('')
    rows.append(f'Sheet frame {paper} cm.')
    rows.append(f'Ground across the frame {ground} km.')
    rows.append('Use those two measures for the scale.')
    rows.append('The coordinate system remains geographic.')
    rows.append('Longitude and latitude are the control, and elevation feeds the topography.')
    rows.append('Build the job using the geographical information software.')
    rows.append('The equipment is a stereo viewing station and a steel scale bar.')
    rows.append(f'Create the {cue} from this transcription.')
    rows.append(f'Modify the {cue} for the stations named above.')
    rows.append('')
    rows.append(c['title'])
    rows.append('')
    rows.append('File the transcription with the range survey.')
    return pack(rows)


def t4(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Quill Orchard Cooperative',
        'Transect requested by the orchard board.',
        'Apply cartography practice to the transect.',
        '',
        c['title'],
        '',
        f'Create the {cue} along the walked line.',
        f'Modify the {cue} for stations that are already drawn.',
        'Work using the geographical information software, with a total station download and a drum plotter for equipment.',
        'The coordinate system for the walk is geographic.',
        'Each station records longitude, latitude, and elevation.',
        'Use the elevation values to shape the topography.',
        f'Horizontal scale: the paper frame is {paper} cm and the ground line is {ground} km.',
        '',
        'Station | Longitude | Elevation m | Latitude | Edit',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(f'{name} | {lon} | {elev} | {lat} | {edit}')
    rows.append('Leave the plot with the orchard board.')
    return pack(rows)


def t5(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Marrow Canal Board',
        'Yard layout for the pump replacement.',
        'Follow cartography practice for the line weights.',
        '',
        'Operators want a clean line drawing.',
        f'Create the {cue} from this packet.',
        f'Modify the {cue} where symbols are already inked.',
        'Do the tracing using the geographical information software, with a handheld GNSS unit and a light table as the equipment.',
        'Keep the geographic coordinate system.',
        'Longitude and latitude locate the symbols, and elevation is written beside each one.',
        'Show topography only as a note beside the linework.',
        f'The reference frame measures {paper} cm across the sheet and {ground} km across the yard, and that pair is the scale record.',
        '',
        'Edit | Longitude | Latitude | Elevation m | Station',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(f'{edit} | {lon} | {lat} | {elev} | {name}')
    rows.append('')
    rows.append(c['title'])
    rows.append('')
    rows.append('Pin the drawing to the pump folder.')
    return pack(rows)


def t6(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Ivor Trail Council',
        'Overlay for the trail alignment.',
        'Checklist for the cartography desk',
        '',
        c['title'],
        '',
        'Confirm the coordinate system is geographic.',
        'Confirm longitude and latitude are complete on every row.',
        'Confirm elevation is in metres and matches the topography source.',
        f'The scale is fixed by a sheet opening of {paper} cm and a ground coverage of {ground} km.',
        'Confirm the job will be done using the geographical information software.',
        'Confirm the equipment, a scanning workstation and a pen plotter, is booked.',
        f'Create the {cue}.',
        f'Modify the {cue} for rows that are already on the layer.',
        '',
        'Latitude | Longitude | Elevation m | Edit | Station',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(f'{lat} | {lon} | {elev} | {edit} | {name}')
    rows.append('Initial the checklist and file it with the trail packet.')
    return pack(rows)


def t7(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Harrow Levee District',
        'Letter to the cartography desk',
        '',
        'Colleagues,',
        'This is the crest record for the levee district.',
        'The sheet we need follows.',
        c['title'],
        f'Please create the {cue} for the inspection.',
        f'Please modify the {cue} for the stations this letter names.',
        'You will be using the geographical information software.',
        'The equipment is a paired GNSS rover kit and the office plotter.',
        'Our coordinate system is geographic.',
        'Each station below gives longitude and latitude, then elevation, so the topography can be drawn.',
        f'For the scale, the frame on the sheet is {paper} cm and the ground it stands for is {ground} km.',
        '',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(
            f'Station {name} is recorded at longitude {lon} and latitude {lat}, elevation {elev} metres, edit {edit}.'
        )
    rows.append('')
    rows.append('Thanks for turning this around before the inspection.')
    rows.append('Clerk Soto')
    return pack(rows)


def t8(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Osprey Harbor Works',
        'Line drawing of the dock piping.',
        'Follow cartography practice for the line drawing.',
        '',
        'Station | Edit | Latitude | Longitude | Elevation m',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(f'{name} | {edit} | {lat} | {lon} | {elev}')
    rows.append('')
    rows.append('Column notes')
    rows.append('The edit cell is the instruction for that station.')
    rows.append('Latitude and longitude use the geographic coordinate system.')
    rows.append('Elevation is metres above sea level and supports the topography.')
    rows.append('Sheet name')
    rows.append(c['title'])
    rows.append(f'Create the {cue} from the rows above.')
    rows.append(f'Modify the {cue} for any station already plotted.')
    rows.append('Do that work using the geographical information software.')
    rows.append('The equipment is a rangefinder and a flatbed tracing table.')
    rows.append(
        f'The scale is controlled by a sheet that is {paper} cm wide and a ground distance of {ground} km.'
    )
    rows.append('Archive the drawing with the dock file.')
    return pack(rows)


def t9(c):
    cue = c['cue']
    paper = c['paper']
    ground = c['ground']
    rows = [
        'Vesper Field Office',
        'Compilation for the annual range file.',
        'Follow cartography practice for the annual file.',
        '',
        'Part one. Stations',
        'Elevation m | Station | Edit | Longitude | Latitude',
    ]
    for point in c['points']:
        name = point['name']
        lon = point['lon']
        lat = point['lat']
        elev = point['elev']
        edit = point['edit']
        rows.append(f'{elev} | {name} | {edit} | {lon} | {lat}')
    rows.append('')
    rows.append('Part two. Frame')
    rows.append(f'The sheet is cut to {paper} cm.')
    rows.append(f'The ground to cover is {ground} km.')
    rows.append('Those figures set the scale.')
    rows.append('Topography comes from the latest contour tracing, and elevation in the table is the spot check.')
    rows.append('')
    rows.append('Part three. Job')
    rows.append(c['title'])
    rows.append(f'Create the {cue} for the annual file.')
    rows.append(f'Modify the {cue} for stations already on the layer or due to come off.')
    rows.append('Complete the job using the geographical information software.')
    rows.append('The equipment is a survey controller and a wide-format printer.')
    rows.append('The coordinate system is geographic, so longitude and latitude are both required.')
    rows.append('Deliver the plot to the field office shelf.')
    return pack(rows)


TEMPLATES = (t0, t1, t2, t3, t4, t5, t6, t7, t8, t9)


def render(rowk, ctx):
    body = TEMPLATES[rowk](ctx)
    extra = ctx['extra']
    if extra:
        return body + '\n' + extra
    return body


def build_row(draw, index, used_titles):
    rowk = index % 10
    product = PRODUCTS[index % 3]
    cue = PRODUCT_CUES[product][index % 2]
    lon_h, lat_h = HEMS[index % 4]
    use_letter = index % 2 == 1
    lon_word = HEM_LON[lon_h][1 if use_letter else 0]
    lat_word = HEM_LAT[lat_h][1 if use_letter else 0]
    title = make_title(draw, index, used_titles)
    paper = pick_paper(draw, rowk)
    ground = pick_ground(draw, rowk)
    lon_deg, lat_deg, lon_min0, lat_min0 = pick_base(draw, lon_h, lat_h)
    if rowk == 1:
        lon_min0 = 0
    pattern = PATTERNS[rowk]
    names = take_names(draw, len(pattern))
    style = STYLE_FOR[rowk]
    fact_points = []
    show_points = []
    for p_i, edit in enumerate(pattern):
        name = names[p_i]
        if rowk == 1:
            lon_min = 0
        else:
            lon_min = (lon_min0 + (p_i % 2)) % 60
        lat_min = (lat_min0 + (p_i % 2)) % 60
        lon_sec_v = draw.draw() % 60
        lat_sec_v = draw.draw() % 60
        if rowk == 1 and p_i == 0:
            lon_sec_v = 0
        if rowk == 4 and p_i == 0:
            lon_sec_v = lon_sec_v + 0.5
        if rowk == 8 and p_i == 1:
            lat_sec_v = lat_sec_v + 0.5
        elev_roll = draw.draw()
        if rowk == 0 and p_i == 0:
            elev = -(6 + elev_roll % 25)
        elif rowk == 3 and p_i == 0:
            elev = 40 + (elev_roll % 50) + 0.5
        elif rowk == 5 and p_i == 0:
            elev = 1200 + (elev_roll % 700)
        elif rowk == 9 and p_i == 0:
            elev = 0
        else:
            elev = 20 + (elev_roll % 600)
        edit_cue = EDIT_CUES[edit][(index + p_i) % 3]
        fact_points.append({
            'name': name,
            'lon_deg': lon_deg,
            'lon_min': lon_min,
            'lon_sec': lon_sec_v,
            'lon_hem': lon_h,
            'lat_deg': lat_deg,
            'lat_min': lat_min,
            'lat_sec': lat_sec_v,
            'lat_hem': lat_h,
            'elevation_m': elev,
            'edit': edit,
        })
        show_points.append({
            'name': name,
            'lon': dms(lon_deg, lon_min, lon_sec_v, lon_word, style),
            'lat': dms(lat_deg, lat_min, lat_sec_v, lat_word, style),
            'elev': fmt(elev),
            'edit': edit_cue,
        })
    ctx = {
        'title': title,
        'cue': cue,
        'paper': fmt(paper),
        'ground': fmt(ground),
        'points': show_points,
        'extra': noun_line(product, cue),
    }
    facts = {
        'map_title': title,
        'product': product,
        'paper_width_cm': paper,
        'ground_width_km': ground,
        'points': fact_points,
    }
    return {
        'id': f'v-511-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': render(rowk, ctx),
        'facts': facts,
    }


def generate(seed, per_task):
    draw = Draw(seed)
    used_titles = set()
    return [build_row(draw, index, used_titles) for index in range(per_task)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
