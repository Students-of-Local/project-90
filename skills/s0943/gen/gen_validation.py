#!/usr/bin/env python3
'Blind validation cases for scheduling recreation facilities.'

import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 943

META = {
    'tennis_court': {
        'cues': ('Tennis Courts', 'tennis court'),
        'noun': 'Court',
        'blurb': 'tennis courts',
        'limit': 'two',
        'max_hours': 2,
    },
    'bowling_lane': {
        'cues': ('Bowling Alley', 'bowling lanes'),
        'noun': 'Lane',
        'blurb': 'bowling alleys',
        'limit': 'two',
        'max_hours': 2,
    },
    'softball_diamond': {
        'cues': ('Softball Diamonds', 'softball diamond'),
        'noun': 'Diamond',
        'blurb': 'softball diamonds',
        'limit': 'three',
        'max_hours': 3,
    },
    'golf_course': {
        'cues': ('Golf Course', 'golf courses'),
        'noun': 'Course',
        'blurb': 'golf courses',
        'limit': 'five',
        'max_hours': 5,
    },
}

PROFILES = [
    {
        'kind': 'tennis_court',
        'units': 3,
        'open': 8,
        'close': 18,
        'bookings': [(1, 8, 10), (2, 11, 13), (3, 14, 16)],
        'requests': [(10, 2), (13, 2), (16, 3), (16, 2)],
    },
    {
        'kind': 'bowling_lane',
        'units': 4,
        'open': 10,
        'close': 22,
        'bookings': [],
        'requests': [(18, 2), (18, 2), (18, 2), (18, 2), (18, 2), (20, 2), (21, 3)],
    },
    {
        'kind': 'softball_diamond',
        'units': 2,
        'open': 9,
        'close': 21,
        'bookings': [(1, 9, 12), (2, 12, 15), (1, 15, 18)],
        'requests': [(8, 2), (12, 3), (18, 3), (18, 3), (18, 3), (10, 4)],
    },
    {
        'kind': 'golf_course',
        'units': 2,
        'open': 7,
        'close': 19,
        'bookings': [(1, 7, 12), (2, 8, 13)],
        'requests': [(13, 5), (13, 5), (14, 4), (7, 6), (18, 1)],
    },
    {
        'kind': 'tennis_court',
        'units': 1,
        'open': 8,
        'close': 20,
        'bookings': [(1, 9, 11), (1, 13, 15), (1, 17, 19)],
        'requests': [(8, 1), (11, 2), (11, 2), (15, 2), (19, 2), (19, 1)],
    },
    {
        'kind': 'bowling_lane',
        'units': 5,
        'open': 12,
        'close': 22,
        'bookings': [(1, 12, 14), (2, 16, 18), (5, 18, 20)],
        'requests': [(12, 2), (16, 2), (18, 2), (20, 2), (15, 3), (21, 2)],
    },
    {
        'kind': 'softball_diamond',
        'units': 4,
        'open': 8,
        'close': 20,
        'bookings': [(2, 8, 11), (4, 14, 17)],
        'requests': [(8, 3), (11, 3), (17, 3), (9, 4), (18, 3)],
    },
    {
        'kind': 'golf_course',
        'units': 3,
        'open': 6,
        'close': 16,
        'bookings': [(1, 6, 11), (2, 6, 10), (3, 11, 16)],
        'requests': [(6, 5), (11, 5), (11, 5), (11, 5), (5, 5), (12, 5)],
    },
    {
        'kind': 'tennis_court',
        'units': 6,
        'open': 9,
        'close': 17,
        'bookings': [(1, 9, 11), (2, 9, 11), (6, 14, 16)],
        'requests': [(9, 2), (11, 2), (14, 2), (15, 2), (16, 2), (10, 3)],
    },
    {
        'kind': 'bowling_lane',
        'units': 3,
        'open': 13,
        'close': 23,
        'bookings': [(1, 13, 15), (1, 15, 17), (2, 18, 20), (3, 20, 22)],
        'requests': [(13, 2), (15, 2), (17, 2), (22, 1), (22, 2), (18, 2)],
    },
]

NAMES = [
    'Cedar Hollow Clinic',
    'North Yard Crew',
    'Pell and Sons',
    'Mira Chen',
    'Oak Barrel Club',
    'Ridge Transit',
    'Lena Brooks',
    'West Fork Band',
    'Cobb Hardware',
    'Ivy Street Kids',
    'Marlow Accounting',
    'Red Kettle Catering',
    'Sutton Field Techs',
    'Nora Hale',
    'Bright Parcel Co',
    'Elm City Chorus',
    'Diaz Landscaping',
    'Quill and Paper',
    'Harlan Booth',
    'Pine Dock Union',
    'Voss Family',
    'Amber Glen PTA',
    'Kline Surveyors',
    'South Jetty Crew',
    'Bramwell Library',
    'Theo Marsh',
    'Copper Lantern',
    'Yates Welding',
    'Fern Street Neighbors',
    'Lyle Okonkwo',
    'Maple Street Bakery',
    'Harrow Insurance',
    'June Pell',
    'Dockside Printers',
    'Greta Solano',
    'Orchard Hill Club',
    'Samir Haddad',
    'Field Note Press',
    'Willow Bench Club',
    'Carter Millwork',
    'Rosa Delgado',
    'Finch Analytics',
    'Broad Acre Co',
    'Helen Cho',
    'Stone Arch Singers',
    'Piper Rowan',
    'Ned Alvarez',
    'Quiet Hour Readers',
    'Tess Nakamura',
    'Golden Staple Co',
    'Ivan Petrov',
    'Moss and Timber',
    'Adewale Burns',
    'Little Fork PTA',
    'Sera Quint',
    'Boxcar Coffee',
    'Naomi Feldman',
    'High Street Upholstery',
    'Jules Hart',
    'Bethany Crowe',
    'Osborne Grain',
    'Priya Raman',
    'West Annex Clerks',
    'Omar Farouk',
    'Kindling Press',
    'Daisy Nguyen',
]

SPECIALS = [
    ['RIVER CITY BAND', 'SOUTH DOCK CREW', 'GOLDEN PINE CLUB'],
    ['eastside night owls', 'little marsh readers', 'quiet hall potters'],
    ['McNair Labs', 'DeLaCruz Cartage', 'MacInnes Survey'],
]

PLACES = [
    'Riverbend',
    'Maple Hollow',
    'Cedar Point',
    'Larkspur',
    'Ironwood',
    'Silver Bend',
    'North Pier',
    'Hearthstone',
    'Lowell Green',
    'East Marsh',
]

SITUATIONS = [
    'The sprinklers stayed off, so the playing surface should be dry.',
    'The vending machine is taped shut and is not part of the schedule.',
    'A school bus may idle near the gate, so keep the turnaround clear.',
    'Lost and found is the bin under the window.',
    'Do not move the maintenance cones while you build the schedule.',
    'Restrooms by the entrance stay open for the players.',
    'The far lights flicker, and the repair is already logged.',
    'The water fountains are running.',
    'A photographer near the entrance is not a booking.',
    'Keep radio chatter down during play.',
]

CLOSINGS = [
    'Post the settled sheet on the public board and leave a copy in the drawer.',
    'Read each result back before you hang up the radio.',
    'Reply once every party has a yes or a no.',
    'Walk the grounds after the sheet is settled and confirm the locks.',
    'Pin this clipboard at the window when the schedule is finished.',
    'Hand the worksheet to the closer with the shift notes.',
    'Stamp each permit granted or refused and return it to the pile.',
    'Leave the finished note where the evening attendant will see it.',
    'File the grid in the day folder after scheduling is finished.',
    'Shut the desk lamp only after the last granted party is off the floor.',
]

POLICIES = [
    'Leave existing holds where they are. Schedule requests in the order listed. A hold occupies its start hour and every hour before its end hour, so the end hour is free. For a request, the end hour is the start hour plus the length, and that end hour is free. A length longer than {limit} hours is refused, while a length of {limit} hours is allowed. A start before the opening hour is refused. An end after the closing hour is refused, and an end equal to the closing hour is allowed. Units are numbered from one through the count with no gaps. Place each request on the lowest numbered free unit. If none is free, refuse it.',
    'Leave the holds already on the board. Take the requests from the top listed line downward and do not reorder them. A reserved span is busy from its start hour up to but not including its end hour. A request end hour is the start hour plus the length, and that hour is not busy. Refuse a length longer than {limit} hours. Allow a length of {limit} hours. Refuse a start earlier than the opening hour. Refuse an end later than the closing hour. Allow an end equal to the closing hour. Units run from one through the count. Assign the lowest numbered unit that is free for the busy hours. Say no when no unit is free.',
    'Do not change holds that are already promised. Work requests from top to bottom. A hold is busy at the start hour and free at the end hour, and the hours between are busy. Add the length to the request start hour to get the end hour, which is free. A length over {limit} hours is refused, and a length of {limit} hours is allowed. Do not begin before opening. Do not end after closing. Ending at the closing hour is allowed. Units are numbered from one through the count. Give the request the lowest numbered free unit, or refuse it.',
    'Keep every existing hold fixed. Arrival order is the request order. An existing block takes the start hour and leaves the end hour open. A new block lasts for the stated length from the stated start hour and leaves the hour at start plus length open. A length of more than {limit} hours is refused. A length of {limit} hours is accepted. A start before opening is refused. An end after closing is refused. An end that matches closing is accepted. Unit numbers run from one through the count without skips. Assign the lowest numbered unit that is free on the busy hours. Refuse the request when no unit works.',
    'Existing holds stay as written. The request order on this sheet is binding. From a hold start hour through the hour before the end hour, the unit is taken. A request is taken for its length from its start hour and is free again at start plus length. A length of {limit} hours is allowed and a longer length is refused. A start before opening is refused. An end after closing is refused. An end equal to closing is allowed. Units begin at one and stop at the count. Assign the lowest numbered clear unit. If none is clear, refuse the request.',
    'Do not reshuffle existing holds. Process requests in written order. A hold is busy at its start hour and free at its end hour, with the hours between busy. A request is busy at its start hour and free at the hour made by adding the length to the start hour. A length longer than {limit} hours is refused, and a length of exactly {limit} hours is allowed. A start before the opening hour is refused. An end after the closing hour is refused, and an end equal to the closing hour is allowed. A unit exists for every number from one through the count. Assign the lowest numbered free unit or refuse the line.',
    'Promised holds stay put. Stamp the requests in stacked order. A hold end hour is open, its start hour is taken, and the hours strictly between them are taken. For a request, add the length to the start hour and treat that sum as an open end hour. A length longer than {limit} hours is refused, and a length of {limit} hours is allowed. A request may not start before opening and may not end after closing. Ending on the closing hour is allowed. Units are numbered from one through the count. Assign the lowest numbered unit that is free on the taken hours. Refuse the request when no unit is free.',
    'The holds in this note stay fixed. Do not sort the requests. A hold releases the unit at the end hour and occupies the start hour and every hour before the end hour. A request releases the unit at the start hour plus the length. The longest allowed length is {limit} hours, so a longer request is refused and a length of {limit} hours is allowed. A request may start at the opening hour but not before it, and it may end at the closing hour but not after it. Units are the numbers from one through the count. Assign the lowest numbered unit that is free for the occupied hours, or refuse.',
    'Existing grid holds do not move. Fill requests from top to bottom. For a hold, every hour at or after the start and before the end is occupied. For a request, every hour at or after the start and before the start plus the length is occupied. A length longer than {limit} hours is refused, and a length of {limit} hours is allowed. Occupied hours must begin at or after opening, and the free end hour must fall at or before closing. Units run from one through the count with none missing. Assign the lowest numbered unit whose occupied hours are free. Refuse the request when no unit qualifies.',
    'Carry existing holds forward unchanged. Keep the written request order. The end hour is not part of the booking, whether it is listed on a hold or found by adding the length to a request start hour. A length longer than {limit} hours is refused. A length of {limit} hours is allowed. A booking that starts before opening is refused. A booking whose end hour is after closing is refused. A booking whose end hour equals closing is allowed. Units are numbered from one through the count. Assign the lowest numbered free unit. Refuse the booking if no unit is free.',
]

HOLD_INTRO = [
    'Holds already written on the sheet, in sheet order:',
    'Holds the day shift left on the board, in board order:',
    'Reservations already promised, in the order on the card:',
    'Blocks already inked on the chart, in chart order:',
    'Clipboard holds, in the order they were written:',
    'Worksheet holds, in sheet order:',
    'Permits already issued, in file order:',
    'Holds carried in this handover, in note order:',
    'Grid holds, in row order:',
    'Night board holds, in the order carried forward:',
]

EMPTY_HOLDS = [
    'No holds are written on the sheet.',
    'The board has no current holds.',
    'Nothing is reserved yet.',
    'The chart is clear of holds.',
    'No unit is spoken for yet.',
    'The worksheet lists no existing use.',
    'No permit is already out.',
    'There are no holds to work around.',
    'The hold grid is empty.',
    'No holds were carried over.',
]

REQ_INTRO = [
    'Requests in the order received. Each length is a number of whole hours:',
    'Calls in the order they came in. Each length is a number of whole hours:',
    'New slips from the top of the stack. Each length is a number of whole hours:',
    'Parties waiting, in arrival order. Each length is a number of whole hours:',
    'Fresh clipboard slips, top to bottom. Each length is a number of whole hours:',
    'Request lines, in written order. Each length is a number of whole hours:',
    'Permit pile, top slip first. Each length is a number of whole hours:',
    'Handover requests, in stack order. Each length is a number of whole hours:',
    'Grid requests, top to bottom. Each length is a number of whole hours:',
    'Night requests, in the order they were written. Each length is a number of whole hours:',
]

ORDERS = [
    ['ref', 'duty', 'situation', 'board', 'count', 'window', 'policy', 'holds', 'reqs', 'closing'],
    ['ref', 'duty', 'reqs', 'board', 'count', 'window', 'holds', 'policy', 'situation', 'closing'],
    ['ref', 'duty', 'board', 'reqs', 'holds', 'count', 'window', 'policy', 'situation', 'closing'],
    ['ref', 'duty', 'holds', 'reqs', 'board', 'window', 'count', 'policy', 'closing', 'situation'],
    ['ref', 'duty', 'situation', 'holds', 'board', 'window', 'count', 'reqs', 'policy', 'closing'],
    ['ref', 'window', 'count', 'board', 'duty', 'policy', 'reqs', 'holds', 'closing', 'situation'],
    ['ref', 'duty', 'reqs', 'policy', 'holds', 'situation', 'board', 'window', 'count', 'closing'],
    ['ref', 'situation', 'duty', 'holds', 'policy', 'reqs', 'closing', 'board', 'count', 'window'],
    ['ref', 'board', 'count', 'window', 'holds', 'reqs', 'duty', 'policy', 'situation', 'closing'],
    ['ref', 'duty', 'board', 'reqs', 'policy', 'window', 'count', 'holds', 'situation', 'closing'],
]


def draw(seed, n, lo, hi):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    n += 1
    if hi <= lo:
        return lo, n
    span = hi - lo + 1
    val = int.from_bytes(digest[:4], 'big') % span
    return lo + val, n


def shuffle(seed, n, items):
    items = list(items)
    i = len(items) - 1
    while i > 0:
        j, n = draw(seed, n, 0, i)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items, n


def ref_code(index):
    letters = 'abcdefghijklmnopqrstuvwxyz'
    chars = []
    value = index
    for _ in range(3):
        chars.append(letters[value % 26])
        value //= 26
    return ''.join(chars)


def has_number(text, num):
    token = str(num)
    start = 0
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        end = found + len(token)
        left_ok = found == 0 or not text[found - 1].isdigit()
        right_ok = end == len(text) or not text[end].isdigit()
        if left_ok and right_ok:
            return True
        start = found + 1


def has_phrase(text, phrase):
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        end = found + len(phrase)
        left_ok = found == 0 or not text[found - 1].isalnum()
        right_ok = end == len(text) or not text[end].isalnum()
        if left_ok and right_ok:
            return True
        start = found + 1


def digit_comma(text):
    for i in range(len(text) - 2):
        if text[i].isdigit() and text[i + 1] == ',' and text[i + 2].isdigit():
            return True
    return False


def fold_input(text):
    return ' '.join(text.lower().split())


def fold_wording(text):
    buf = []
    i = 0
    size = len(text)
    while i < size:
        ch = text[i]
        if ch.isdigit():
            buf.append('0')
            while i < size and text[i].isdigit():
                i += 1
            continue
        if ch.isspace():
            if buf and buf[-1] != ' ':
                buf.append(' ')
            while i < size and text[i].isspace():
                i += 1
            continue
        buf.append(ch)
        i += 1
    return ''.join(buf).strip()


def hold_line(style, noun, unit, start_hour, end_hour):
    if style == 0:
        return f'{noun} {unit} is held from hour {start_hour} until hour {end_hour}.'
    if style == 1:
        return f'Hold on {noun} {unit}: starting hour {start_hour}, ending hour {end_hour}.'
    if style == 2:
        return f'Already promised {noun} {unit} with start hour {start_hour} and end hour {end_hour}.'
    if style == 3:
        return f'End hour {end_hour} releases {noun} {unit}, which was taken at hour {start_hour}.'
    if style == 4:
        return f'Occupied {noun} {unit} begins at hour {start_hour} and frees at hour {end_hour}.'
    if style == 5:
        return f'Sheet line for {noun} {unit} runs from hour {start_hour} and is done at hour {end_hour}.'
    if style == 6:
        return f'Existing use of {noun} {unit} covers hour {start_hour} up to hour {end_hour}.'
    if style == 7:
        return f'The hold on {noun} {unit} starts at hour {start_hour} and ends at hour {end_hour}.'
    if style == 8:
        return f'{noun} {unit} | start hour {start_hour} | end hour {end_hour}'
    return f'Keep {noun} {unit} blocked from hour {start_hour} through the hour before hour {end_hour}.'


def request_line(style, group, start_hour, length):
    if style == 0:
        return f'Request from {group}: start at hour {start_hour} for length {length}.'
    if style == 1:
        return f'{group} called for length {length} beginning at hour {start_hour}.'
    if style == 2:
        return f'Slip from {group} shows length {length} and start hour {start_hour}.'
    if style == 3:
        return f'Start hour {start_hour}, length {length}, party {group}.'
    if style == 4:
        return f'{group} | start hour {start_hour} | length {length}'
    if style == 5:
        return f'Length {length} for {group}, starting at hour {start_hour}.'
    if style == 6:
        return f'Permit for {group} names start hour {start_hour} and length {length}.'
    if style == 7:
        return f'Next in the stack is {group}, asking for hour {start_hour} and length {length}.'
    if style == 8:
        return f'Party {group} filed start hour {start_hour} with length {length}.'
    return f'At hour {start_hour}, {group} wants a block of length {length}.'


def clocks_of(profile):
    clocks = [profile['open'], profile['close']]
    for _unit, start_hour, end_hour in profile['bookings']:
        clocks.append(start_hour)
        clocks.append(end_hour)
    for start_hour, _length in profile['requests']:
        clocks.append(start_hour)
    return clocks


def build_facts(seed, index):
    profile = PROFILES[index % len(PROFILES)]
    meta = META[profile['kind']]
    n = index * 500
    cue_at, n = draw(seed, n, 0, len(meta['cues']) - 1)
    cue = meta['cues'][cue_at]
    clocks = clocks_of(profile)
    delta, n = draw(seed, n, 6 - min(clocks), 23 - max(clocks))
    labels, n = shuffle(seed, n, range(1, profile['units'] + 1))
    pool, n = shuffle(seed, n, NAMES)
    special_at, n = draw(seed, n, 0, 2)
    special = SPECIALS[index % 3][special_at]
    needed = len(profile['requests'])
    names = [special]
    for name in pool:
        if name == special:
            continue
        names.append(name)
        if len(names) == needed:
            break
    if len(names) != needed:
        raise RuntimeError('not enough group names')
    bookings = []
    for unit, start_hour, end_hour in profile['bookings']:
        bookings.append({
            'unit': labels[unit - 1],
            'start_hour': start_hour + delta,
            'end_hour': end_hour + delta,
        })
    requests = []
    for name, pair in zip(names, profile['requests']):
        start_hour, length = pair
        requests.append({
            'group': name,
            'start_hour': start_hour + delta,
            'hours': length,
        })
    facts = {
        'facility_kind': profile['kind'],
        'unit_count': profile['units'],
        'open_hour': profile['open'] + delta,
        'close_hour': profile['close'] + delta,
        'existing_bookings': bookings,
        'requests': requests,
    }
    return facts, cue


def check_facts(facts):
    meta = META[facts['facility_kind']]
    keys = [
        'facility_kind',
        'unit_count',
        'open_hour',
        'close_hour',
        'existing_bookings',
        'requests',
    ]
    if list(facts.keys()) != keys:
        raise RuntimeError('facts keys')
    if facts['unit_count'] < 1:
        raise RuntimeError('unit count')
    if not (0 <= facts['open_hour'] < facts['close_hour'] <= 23):
        raise RuntimeError('window')
    by_unit = {}
    for booking in facts['existing_bookings']:
        if list(booking.keys()) != ['unit', 'start_hour', 'end_hour']:
            raise RuntimeError('booking keys')
        unit = booking['unit']
        start_hour = booking['start_hour']
        end_hour = booking['end_hour']
        if not (1 <= unit <= facts['unit_count']):
            raise RuntimeError('booking unit')
        if not (facts['open_hour'] <= start_hour < end_hour <= facts['close_hour']):
            raise RuntimeError('booking window')
        if end_hour - start_hour > meta['max_hours']:
            raise RuntimeError('booking length')
        by_unit.setdefault(unit, []).append(booking)
    for items in by_unit.values():
        ordered = sorted(items, key=lambda item: item['start_hour'])
        for left, right in zip(ordered, ordered[1:]):
            if left['end_hour'] > right['start_hour']:
                raise RuntimeError('booking overlap')
    seen = set()
    if not facts['requests']:
        raise RuntimeError('no requests')
    for request in facts['requests']:
        if list(request.keys()) != ['group', 'start_hour', 'hours']:
            raise RuntimeError('request keys')
        group = request['group']
        if not isinstance(group, str) or group.strip() != group or group == '':
            raise RuntimeError('group')
        if group in seen:
            raise RuntimeError('duplicate group')
        seen.add(group)
        if request['hours'] <= 0:
            raise RuntimeError('hours')


def render(index, facts, cue):
    style = index % 10
    meta = META[facts['facility_kind']]
    noun = meta['noun']
    blurb = meta['blurb']
    place = PLACES[style]
    count = facts['unit_count']
    open_hour = facts['open_hour']
    close_hour = facts['close_hour']
    code = ref_code(index)
    duties = [
        f'Schedule the use of {blurb} at {place}.',
        f'Schedule the use of {blurb}. This radio log is for {place}.',
        f'Schedule the use of {blurb}. This email is for {place}.',
        f'Schedule the use of {blurb}. This chart is for {place}.',
        f'Schedule the use of {blurb}. This clipboard is for {place}.',
        f'Schedule the use of {blurb}. This worksheet is for {place}.',
        f'Schedule the use of {blurb}. This permit stack is for {place}.',
        f'Schedule the use of {blurb}. This handover is for {place}.',
        f'Schedule the use of {blurb}. This grid is for {place}.',
        f'Schedule the use of {blurb}. This night sheet is for {place}.',
    ]
    boards = [
        f'The board name on the wall is {cue}.',
        f'The supervisor called the place {cue}.',
        f'Subject facility: {cue}.',
        f'The sign over the gate reads {cue}.',
        f'Clipboard heading: {cue}.',
        f'Worksheet facility: {cue}.',
        f'Permit header: {cue}.',
        f'The handover names the facility {cue}.',
        f'Grid title: {cue}.',
        f'The night sheet is for {cue}.',
    ]
    counts = [
        f'Bookable unit count: {count}.',
        f'Plain count of bookable units: {count}.',
        f'The count of units available to book is {count}.',
        f'Use this count of bookable units: {count}.',
        f'Bookable unit count on the clipboard: {count}.',
        f'Entered bookable unit count: {count}.',
        f'Bookable unit count for permits: {count}.',
        f'Handover bookable unit count: {count}.',
        f'Grid bookable unit count: {count}.',
        f'Night bookable unit count: {count}.',
    ]
    windows = [
        f'It opens at hour {open_hour} and closes at hour {close_hour}.',
        f'Door hours list open hour {open_hour} and close hour {close_hour}.',
        f'Open hour {open_hour}. Close hour {close_hour}.',
        f'The opening hour is {open_hour} and the closing hour is {close_hour}.',
        f'Posted open hour {open_hour} with posted close hour {close_hour}.',
        f'Staff unlock at hour {open_hour} and lock at hour {close_hour}.',
        f'Permits may run only from open hour {open_hour} through close hour {close_hour}.',
        f'Open is hour {open_hour} and close is hour {close_hour} on this handover.',
        f'Open hour {open_hour} and close hour {close_hour} head the grid.',
        f'We open at hour {open_hour} and we close at hour {close_hour}.',
    ]
    pieces = {
        'ref': f'{place} desk code {code}.',
        'duty': duties[style],
        'situation': SITUATIONS[style],
        'board': boards[style],
        'count': counts[style],
        'window': windows[style],
        'policy': POLICIES[style].replace('{limit}', meta['limit']),
        'closing': CLOSINGS[style],
    }
    if facts['existing_bookings']:
        lines = []
        for item in facts['existing_bookings']:
            lines.append(hold_line(style, noun, item['unit'], item['start_hour'], item['end_hour']))
        hold_body = NL.join(lines)
    else:
        hold_body = EMPTY_HOLDS[style]
    pieces['holds'] = HOLD_INTRO[style] + NL + hold_body
    req_lines = []
    for item in facts['requests']:
        req_lines.append(request_line(style, item['group'], item['start_hour'], item['hours']))
    pieces['reqs'] = REQ_INTRO[style] + NL + NL.join(req_lines)
    ordered = []
    for key in ORDERS[style]:
        ordered.append(pieces[key])
    return (NL + NL).join(ordered).strip()


def state_facts(text, facts, cue):
    if digit_comma(text):
        raise RuntimeError('digit comma')
    if not has_phrase(text, cue):
        raise RuntimeError('cue missing')
    if cue not in META[facts['facility_kind']]['cues']:
        raise RuntimeError('cue mismatch')
    if not has_phrase(text, META[facts['facility_kind']]['blurb']):
        raise RuntimeError('blurb missing')
    for num in (facts['unit_count'], facts['open_hour'], facts['close_hour']):
        if not has_number(text, num):
            raise RuntimeError('window number missing')
    for booking in facts['existing_bookings']:
        for num in (booking['unit'], booking['start_hour'], booking['end_hour']):
            if not has_number(text, num):
                raise RuntimeError('booking number missing')
    for request in facts['requests']:
        if not has_phrase(text, request['group']):
            raise RuntimeError('group missing')
        if not has_number(text, request['start_hour']) or not has_number(text, request['hours']):
            raise RuntimeError('request number missing')


def make_row(seed, index):
    facts, cue = build_facts(seed, index)
    check_facts(facts)
    text = render(index, facts, cue)
    state_facts(text, facts, cue)
    if 'expected' in text.lower():
        raise RuntimeError('expected in input')
    return {
        'id': f'v-943-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def check_batch(rows):
    seen_ids = set()
    seen_inputs = set()
    wordings = {}
    kinds = set()
    for row in rows:
        if set(row.keys()) != {'id', 'sample_no', 'input', 'facts'}:
            raise RuntimeError('row keys')
        if 'expected' in row:
            raise RuntimeError('expected key')
        body = row['id'][2:]
        if not (row['id'].startswith('v-') and 1 <= len(body) <= 40):
            raise RuntimeError('id shape')
        for ch in body:
            if not (ch.isalnum() or ch == '-'):
                raise RuntimeError('id char')
        if row['id'] in seen_ids:
            raise RuntimeError('duplicate id')
        seen_ids.add(row['id'])
        if row['sample_no'] != SAMPLE_NO:
            raise RuntimeError('sample')
        folded = fold_input(row['input'])
        if folded in seen_inputs:
            raise RuntimeError('duplicate input')
        seen_inputs.add(folded)
        wording = fold_wording(row['input'])
        wordings[wording] = wordings.get(wording, 0) + 1
        kinds.add(row['facts']['facility_kind'])
    count = len(rows)
    if count >= 2 and max(wordings.values()) * 2 > count:
        raise RuntimeError('wording variety')
    if count >= 2 and len(kinds) < 2:
        raise RuntimeError('kind variety')


def rows_for(seed, per_task):
    rows = []
    for index in range(per_task):
        rows.append(make_row(seed, index))
    check_batch(rows)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in rows_for(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
