import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

SAMPLE_NO = 577
NL = chr(10)

CUE_FOR_LAYOUT = (
    'streamflow',
    'precipitation',
    'water quality',
    'discharge',
    'rainfall',
    'turbidity',
    'streamflow',
    'precipitation',
    'water quality',
    'discharge',
)

PARTY_FOR_LAYOUT = (
    'contractor',
    'government entity',
    'member of the public',
    'government entity',
    'contractor',
    'member of the public',
    'contractor',
    'government entity',
    'member of the public',
    'government entity',
)

CUES = {
    'streamflow': ('streamflow', 'discharge'),
    'precipitation': ('precipitation', 'rainfall'),
    'water_quality': ('water quality', 'turbidity'),
}

CONTRACTORS = (
    'Oakridge Contractors LLC',
    'Pine Hollow Builders Inc',
    'Red Mesa Earthworks',
    'Lantern Bridge Company',
    'Northline Paving LLC',
    'Copper Bend Contractors',
    'High Fork Excavation LLC',
    'Bright Span Builders Inc',
)

GOVERNMENTS = (
    'Cedar County Flood Control',
    'Millford Public Works',
    'Harbor District Commission',
    'Bureau of Basin Studies',
    'Elm Parish Drainage Board',
    'West Ridge Levee Authority',
    'County of Pine Survey Office',
    'Graylock Water Authority',
)

PEOPLE = (
    'Elena Voss',
    'Marcus Hale',
    'Priya Nandakumar',
    'Joel Brenner',
    'Helen Cho',
    'Andre Pell',
    'Ruth Okonkwo',
    'Simon Adler',
)

MARK_A = (
    'amber', 'birch', 'cedar', 'dune', 'elm',
    'flint', 'grove', 'harbor', 'iris', 'juniper',
)
MARK_B = (
    'lane', 'mesa', 'notch', 'orchard', 'prairie',
    'ridge', 'spur', 'trail', 'vale', 'ward',
)
MARK_C = (
    'copy', 'file', 'folder', 'jacket', 'packet',
    'sleeve', 'wallet', 'binder', 'folio', 'sheaf',
)


def draw(seed, n):
    digest = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    return int.from_bytes(digest[:8], 'big')


def type_for_cue(cue):
    for name, pair in CUES.items():
        if cue in pair:
            return name
    raise ValueError(cue)


def pool_for(party):
    if party == 'contractor':
        return CONTRACTORS
    if party == 'government entity':
        return GOVERNMENTS
    return PEOPLE


def group_thousands(digits):
    parts = []
    rest = digits
    while len(rest) > 3:
        parts.append(rest[-3:])
        rest = rest[:-3]
    parts.append(rest)
    return ','.join(reversed(parts))


def format_count(n, commas):
    text = str(n)
    if commas and n >= 1000:
        text = group_thousands(text)
    return text


def format_volume(negative, whole, frac, commas):
    if frac is None:
        body = str(whole)
        value = float(whole)
    else:
        digits = str(whole)
        if commas and whole >= 1000:
            digits = group_thousands(digits)
        body = digits + '.' + frac
        value = float(str(whole) + '.' + frac)
    if negative:
        body = '-' + body
        value = -value
    return body, value


def make_station(layout, h):
    if layout in (1, 5):
        return f'USGS-{10000000 + (h % 90000000):08d}'
    if layout in (2, 8):
        return f'SG-{100 + (h % 900):03d}'
    return f'GS-{1000 + (h % 9000):04d}'


def other_station(h, banned):
    n = h % 9000
    step = 0
    while step < 30:
        station = f'GS-{1000 + ((n + step * 17) % 9000):04d}'
        if station not in banned:
            return station
        step += 1
    return 'GS-2501'


def choose_period(layout, year_h, month_h, day_h, span_h, leap_h):
    if layout == 1:
        year = (2012, 2016, 2020, 2024)[leap_h % 4]
        return date(year, 2, 27), date(year, 3, 2)
    if layout == 7:
        year = 2015 + (year_h % 10)
        return date(year, 12, 28), date(year + 1, 1, 5)
    year = 2015 + (year_h % 10)
    month = 1 + (month_h % 12)
    day = 1 + (day_h % 28)
    start = date(year, month, day)
    if layout == 0:
        return start, start
    return start, start + timedelta(days=6 + (span_h % 80))


def choose_count(layout, h, start, end):
    if layout == 0:
        return 1
    if layout == 1:
        return (end - start).days + 1
    if layout == 2:
        return 2400 + (h % 3000)
    if layout == 4:
        return 4 + (h % 12)
    if layout == 6:
        return 1100 + (h % 800)
    if layout == 9:
        return 1500 + (h % 2000)
    return 8 + (h % 40)


def choose_volume(layout, h, count):
    if layout == 0:
        whole = 1 + (h % 9)
        if whole == count:
            whole += 1
        return format_volume(False, whole, '5', False)
    if layout == 1:
        whole = 20 + (h % 400)
        return format_volume(False, whole, '25', False)
    if layout == 2:
        whole = 5000 + (h % 20000)
        if whole == count:
            whole += 1
        return format_volume(False, whole, '5', True)
    if layout == 3:
        whole = 15 + (h % 300)
        return format_volume(True, whole, '5', False)
    if layout == 4:
        return '0.0', 0.0
    if layout == 5:
        whole = 2 + (h % 80)
        if whole == count:
            whole += 1
        return format_volume(False, whole, '75', False)
    if layout == 6:
        whole = 2500 + (h % 7000)
        if whole == count:
            whole += 1
        return format_volume(False, whole, '0', True)
    if layout == 7:
        whole = 30 + (h % 200)
        if whole == count:
            whole += 1
        return format_volume(False, whole, None, False)
    if layout == 8:
        whole = 5 + (h % 50)
        if whole == count:
            whole += 1
        return format_volume(False, whole, '25', False)
    whole = 800 + (h % 2500)
    if whole == count:
        whole += 1
    return format_volume(False, whole, '5', True)


def shelf_mark(index):
    return (
        MARK_A[index % 10]
        + ' '
        + MARK_B[(index // 10) % 10]
        + ' '
        + MARK_C[(index // 100) % 10]
    )


def block(lines):
    return NL.join(lines) + NL


def render(layout, c):
    party = c['party']
    requester = c['requester']
    cue = c['cue']
    station = c['station']
    start = c['start']
    end = c['end']
    count_s = c['count_s']
    vol_s = c['vol_s']
    d_station = c['d_station']
    d_start = c['d_start']
    d_end = c['d_end']
    d_count_s = c['d_count_s']
    d_vol_s = c['d_vol_s']
    wo = c['wo']
    mark = c['mark']
    if layout == 0:
        return block([
            'Red Cedar Field Office',
            f'Work order {wo}',
            '',
            (
                'Request from customers, including contractors. The contractor, '
                + requester
                + ', asked the office to locate '
                + cue
                + ' information for gauge '
                + station
                + '. The note covers a single field day, with start '
                + start
                + ' and end '
                + end
                + '.'
            ),
            '',
            (
                'The duty hydrologic technician opened the daily drawer and left the neighboring gauge '
                + d_station
                + ' ('
                + d_start
                + ' through '
                + d_end
                + ', '
                + d_count_s
                + ' observations, summed '
                + d_vol_s
                + ') on the shelf. That file is not the data the customer requested.'
            ),
            '',
            (
                'What we deliver to '
                + requester
                + ' is the sheet for '
                + station
                + ': '
                + count_s
                + ' observation, measured values adding to '
                + vol_s
                + '.'
            ),
            'Shelf mark ' + mark + '.',
        ])
    if layout == 1:
        return block([
            'North Annex routing slip',
            f'Work order {wo}',
            '',
            (
                'Item we deliver for customers. A government entity called '
                + requester
                + ' is on the list of government entities that receive gauge information. The '
                + cue
                + ' printout holds '
                + count_s
                + ' daily values and a measured total of '
                + vol_s
                + '. The gauge stamped on the printout is '
                + station
                + '. Ending day '
                + end
                + '; beginning day '
                + start
                + '.'
            ),
            '',
            (
                'To locate the right span, staff set aside '
                + d_station
                + ' ('
                + d_start
                + ' to '
                + d_end
                + ', '
                + d_count_s
                + ' daily values, total '
                + d_vol_s
                + ') and kept only the dates the customer requested. The printout of that data was released the same morning.'
            ),
            'Shelf mark ' + mark + '.',
        ])
    if layout == 2:
        return block([
            'Front counter, basin desk',
            f'Work order {wo}',
            '',
            (
                'Counter sheet for customers who are members of the public. Dates on the card run from '
                + start
                + ' to '
                + end
                + '. The customer is a member of the public, '
                + requester
                + '. The card asks the desk to locate '
                + cue
                + ' data at station '
                + station
                + '.'
            ),
            '',
            (
                'A clerk first pulled the wrong box, '
                + d_station
                + ' for '
                + d_start
                + ' to '
                + d_end
                + ' ('
                + d_count_s
                + ' entries totaling '
                + d_vol_s
                + '), and put that box back.'
            ),
            '',
            (
                'Entry count on the copy we deliver: '
                + count_s
                + '. Sum of the measured readings: '
                + vol_s
                + '. The information was handed across the counter to '
                + requester
                + ', as requested.'
            ),
            'Shelf mark ' + mark + '.',
        ])
    if layout == 3:
        return block([
            'River section memorandum',
            f'Work order {wo}',
            '',
            (
                'Note from customers in government entities. This one is the government entity '
                + requester
                + '. Site '
                + station
                + ' is the gauge they named. Please locate '
                + cue
                + ' information and deliver the period summary they requested. Their note lists start '
                + start
                + ' and end '
                + end
                + '. The gauge sits on a tidal reach, so the summed series can fall below zero.'
            ),
            '',
            (
                'Index reject line: '
                + d_station
                + ' | '
                + d_start
                + ' | '
                + d_end
                + ' | count '
                + d_count_s
                + ' | total '
                + d_vol_s
                + '.'
            ),
            (
                'Index accept line: '
                + station
                + ' | '
                + start
                + ' | '
                + end
                + ' | count '
                + count_s
                + ' | total '
                + vol_s
                + '.'
            ),
            'Only the accept line was copied into the outgoing data packet.',
            'Shelf mark ' + mark + '.',
        ])
    if layout == 4:
        return block([
            'Culvert review desk, written reply',
            f'Work order {wo}',
            '',
            (
                'Written reply for customers. Contractors use this desk. To the contractor '
                + requester
                + ': we locate the requested '
                + cue
                + ' data for gauge '
                + station
                + ' and deliver the sheet with this note. Asked window beginning '
                + start
                + ', ending '
                + end
                + '.'
            ),
            '',
            (
                'A spare sheet for '
                + d_station
                + ' ('
                + d_start
                + ' to '
                + d_end
                + ') shows count '
                + d_count_s
                + ' and total '
                + d_vol_s
                + '. It stays in the drawer.'
            ),
            '',
            (
                'Figures on the sheet being delivered: count '
                + count_s
                + ', measured total '
                + vol_s
                + '. Gauges along that dry stretch showed nothing measurable, and the information packet says so.'
            ),
            'Shelf mark ' + mark + '.',
        ])
    if layout == 5:
        return block([
            'Phone desk, records room',
            f'Work order {wo}',
            '',
            (
                'Phone log for customers. Members of the public call this desk. The customer, a member of the public named '
                + requester
                + ', phoned and asked the desk to locate '
                + cue
                + ' data. Station read aloud: '
                + station
                + '. Period read aloud: '
                + start
                + ' through '
                + end
                + '.'
            ),
            '',
            (
                'The probe cabinet also holds '
                + d_station
                + ', '
                + d_start
                + ' through '
                + d_end
                + ', '
                + d_count_s
                + ' samples summing to '
                + d_vol_s
                + '. That folder stayed in the cabinet.'
            ),
            '',
            (
                'We deliver the information by mail to '
                + requester
                + ': '
                + count_s
                + ' samples from '
                + station
                + ', measured readings summing to '
                + vol_s
                + '. The mail copy is what was requested.'
            ),
            'Shelf mark ' + mark + '.',
        ])
    if layout == 6:
        return block([
            'Contract file room',
            f'Work order {wo}',
            '',
            (
                'Two exports were pulled for customers. Contractors file these letters here. The contractor is '
                + requester
                + '. Letter dates start '
                + start
                + ', finish '
                + end
                + '. Series requested: '
                + cue
                + ' information.'
            ),
            '',
            (
                'Staff locate the export whose site is '
                + station
                + ' and deliver that data. Summed measurements '
                + vol_s
                + '. Observation count '
                + count_s
                + '.'
            ),
            '',
            (
                'A discarded export covers '
                + d_station
                + ', '
                + d_start
                + ' to '
                + d_end
                + ', count '
                + d_count_s
                + ', sum '
                + d_vol_s
                + '. It names the wrong site, so it was not sent.'
            ),
            'Shelf mark ' + mark + '.',
        ])
    if layout == 7:
        return block([
            'Flood incident desk diary',
            f'Work order {wo}',
            '',
            (
                'Morning entry. Tasking from customers in government entities. The government entity '
                + requester
                + ' asked the desk to locate '
                + cue
                + ' data recorded at '
                + station
                + '.'
            ),
            (
                'Next entry. A wrong week was opened for '
                + d_station
                + ', '
                + d_start
                + ' to '
                + d_end
                + ', '
                + d_count_s
                + ' values, sum '
                + d_vol_s
                + ', and then closed.'
            ),
            (
                'Next entry. The span requested on the tasking is '
                + start
                + ' to '
                + end
                + '.'
            ),
            (
                'Last entry. We deliver '
                + count_s
                + ' values, total '
                + vol_s
                + ', back to '
                + requester
                + ' as the information packet for that tasking.'
            ),
            'Shelf mark ' + mark + '.',
        ])
    if layout == 8:
        return block([
            'Public download desk, fulfillment page',
            f'Work order {wo}',
            '',
            (
                'Fulfillment page for customers who are members of the public. Account '
                + requester
                + ' belongs to a member of the public.'
            ),
            'Product requested: ' + cue + ' information.',
            'Sensor ' + station + '.',
            'Window typed on the form ' + start + ' / ' + end + '.',
            '',
            (
                'The page had to locate an archive object and skipped cached object '
                + d_station
                + ' ('
                + d_start
                + ' / '
                + d_end
                + ', '
                + d_count_s
                + ' points, sum '
                + d_vol_s
                + ').'
            ),
            '',
            (
                'We deliver this file manifest: point count '
                + count_s
                + '; measured-value sum '
                + vol_s
                + '. That file is the data sent to the account.'
            ),
            'Shelf mark ' + mark + '.',
        ])
    return block([
        'Archive codebook bench',
        f'Work order {wo}',
        '',
        (
            'Requests from customers in government entities land on this bench. The codebook is the information pasted to the raw extract that staff locate for the government entity '
            + requester
            + '.'
        ),
        'Column site holds the gauge code. Column day holds an ISO day. Column reading holds one measured value.',
        '',
        (
            'Gauge in the request '
            + station
            + '. Parameter requested: '
            + cue
            + ' data. First day '
            + start
            + '. Last day '
            + end
            + '.'
        ),
        '',
        (
            'A header preview from '
            + d_station
            + ' ('
            + d_start
            + ' to '
            + d_end
            + ', '
            + d_count_s
            + ' lines, preview sum '
            + d_vol_s
            + ') was clipped off before release.'
        ),
        '',
        (
            'We deliver the kept extract: '
            + count_s
            + ' lines, measured values total '
            + vol_s
            + '.'
        ),
        'Shelf mark ' + mark + '.',
    ])


def build_row(seed, index):
    layout = index % 10
    base = index * 100
    req_h = draw(seed, base + 0)
    st_h = draw(seed, base + 1)
    year_h = draw(seed, base + 2)
    month_h = draw(seed, base + 3)
    day_h = draw(seed, base + 4)
    span_h = draw(seed, base + 5)
    whole_h = draw(seed, base + 6)
    count_h = draw(seed, base + 7)
    dst_h = draw(seed, base + 8)
    doff_h = draw(seed, base + 9)
    dspan_h = draw(seed, base + 10)
    dcount_h = draw(seed, base + 11)
    dwhole_h = draw(seed, base + 12)
    wo_h = draw(seed, base + 13)
    leap_h = draw(seed, base + 14)
    cue = CUE_FOR_LAYOUT[layout]
    party = PARTY_FOR_LAYOUT[layout]
    names = pool_for(party)
    requester = names[req_h % len(names)]
    station = make_station(layout, st_h)
    start, end = choose_period(layout, year_h, month_h, day_h, span_h, leap_h)
    count = choose_count(layout, count_h, start, end)
    commas = layout in (2, 6, 9)
    count_s = format_count(count, commas)
    vol_s, volume = choose_volume(layout, whole_h, count)
    d_station = other_station(dst_h, {station})
    d_start = end + timedelta(days=40 + (doff_h % 200))
    d_end = d_start + timedelta(days=3 + (dspan_h % 15))
    d_count = 3 + (dcount_h % 30)
    if d_count == count:
        d_count += 1
    d_whole = 9 + (dwhole_h % 400)
    d_vol_s = str(d_whole) + '.0'
    d_value = float(d_vol_s)
    if d_vol_s == vol_s or d_value == volume or d_value == float(count):
        d_whole += 11
        d_vol_s = str(d_whole) + '.0'
    d_count_s = str(d_count)
    if d_count_s == count_s:
        d_count += 2
        d_count_s = str(d_count)
    wo_n = 100000 + (wo_h % 900000)
    if wo_n == count or wo_n == d_count:
        wo_n += 3
    wo = 'WO-' + str(wo_n)
    text = render(layout, {
        'party': party,
        'requester': requester,
        'cue': cue,
        'station': station,
        'start': start.isoformat(),
        'end': end.isoformat(),
        'count_s': count_s,
        'vol_s': vol_s,
        'd_station': d_station,
        'd_start': d_start.isoformat(),
        'd_end': d_end.isoformat(),
        'd_count_s': d_count_s,
        'd_vol_s': d_vol_s,
        'wo': wo,
        'mark': shelf_mark(index),
    })
    id_hash = hashlib.sha256(f'{seed}-{50000000 + index}'.encode()).hexdigest()
    row_id = f'v-{id_hash[:10]}-{index:02d}'
    facts = {
        'requester': requester,
        'request_type': type_for_cue(cue),
        'station': station,
        'period_start': start.isoformat(),
        'period_end': end.isoformat(),
        'record_count': count,
        'total_volume': volume,
    }
    return {
        'id': row_id,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.stderr.write('per-task must be non-negative' + NL)
        return 2
    for index in range(args.per_task):
        sys.stdout.write(json.dumps(build_row(args.seed, index)) + NL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
