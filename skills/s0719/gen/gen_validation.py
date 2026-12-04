import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE = 719

SITE_A = [
    'Ashford', 'Belmont', 'Copperfield', 'Dunbar', 'Elmwood', 'Foxhollow',
    'Glenpark', 'Highline', 'Juniper', 'Kingswell', 'Lantern', 'Millrace',
    'Northpier', 'Orchard', 'Quarry', 'Redcliff', 'Sable', 'Thornbury',
    'Upland', 'Valleyview',
]
SITE_B = [
    'Field House', 'Playhouse', 'Newsroom', 'Ballroom', 'Chapel Hall',
    'Ice Rink', 'Lecture Hall', 'Opera House', 'Rehearsal Hall',
    'Screening Room', 'Sports Bowl', 'Television Plant',
]
FIRST = [
    'Adele', 'Brooks', 'Carmen', 'Deepa', 'Ellis', 'Farah', 'Gideon',
    'Helena', 'Jonah', 'Keiko', 'Lila', 'Mateo', 'Noor', 'Omar', 'Paloma',
    'Quinn', 'Rhea', 'Soren', 'Tara', 'Uma', 'Wesley', 'Ximena', 'Yusuf', 'Zora',
]
LAST = [
    'Alden', 'Bekker', 'Cho', 'Elwood', 'Farrow', 'Ghosh', 'Ibrahim',
    'Janssen', 'Krueger', 'Lang', 'Moretti', 'Nilsen', 'Okonkwo', 'Pell',
    'Quintero', 'Rinaldi', 'Sato', 'Tremain', 'Ueda', 'Varga', 'Wolff',
    'Yeung', 'Zahir',
]
ROOMS = [
    'Announce Booth', 'Audio Cage', 'Band Shell', 'Camera Left', 'Chorus Riser',
    'Dimmer Loft', 'Followspot Rail', 'Graphics Desk', 'Headphone Bay',
    'Isolation Room', 'Jury Box', 'Kiosk Wall', 'Lighting Bridge',
    'Master Control', 'Orchestra Pit', 'Playback Rack', 'Quiet Room',
    'Record Booth', 'Scoreboard Catwalk', 'Translator Desk', 'Uplink Rack',
    'Video Shack', 'Wireless Closet', 'Yards Line',
]
GEAR = [
    'Announce Mixer', 'Compressor Frame', 'Cue Light Panel', 'Delay Server',
    'Encoder Pair', 'Fiber Tray', 'Graphics Engine', 'Headset Base',
    'Iso Splitter', 'Joystick Panel', 'KVM Drawer', 'Loudspeaker Hang',
    'Matrix Frame', 'News Ticker', 'Optic Converter', 'Playback Deck',
    'Queue Monitor', 'Recorder Chassis', 'Sync Generator', 'Talkback Box',
    'Uplink Modem', 'Vector Scope', 'Waveform Monitor', 'XLR Patch',
]
EXTRAS = ['Nearside', 'Farside', 'Upper', 'Lower', 'Inner', 'Outer']
FALLBACK = [
    'Northwall', 'Southwall', 'Eastwall', 'Westwall', 'Daylight', 'Nightfall',
    'Primary', 'Secondary', 'Spare', 'Backup',
]
ST_CUES = {
    'working': ['still working', 'operational', 'in service'],
    'degraded': ['degraded', 'intermittent', 'limited use'],
    'down': ['down', 'out of service', 'dead'],
}
SV_CUES = {
    'in_house': ['in-house', 'bench repair', 'reseat', 'cable swap'],
    'vendor_required': ['factory depot', 'manufacturer service', 'send to vendor'],
}
THRESHOLDS = [400, 750, 1500, 2500, 5000, 8000, 12000, 17500, 20000, 25000]
FRACS = [12, 37, 63, 88]
BUMPS = [20, 75, 180, 450, 1100, 2600]
NOTES = [
    'the hum showed up after rehearsal',
    'front of house flagged it during soundcheck',
    'found while walking the rack before doors',
    'the guest engineer mentioned it at intermission',
    'it sat on the punch list from last weekend',
    'lighting asked us to look during focus',
    'the truck crew left it on the yellow pad',
    'it came up while patching the orchestra',
]
ASIDES = [
    'The coffee urn in the shop was empty again.',
    'Someone left a roll of gaff tape on the console.',
    'The loading dock was loud during the check.',
    'A guest player asked about the spare handheld.',
    'The house lights were at half when we started.',
    'The orchestra librarian stopped by with a question.',
    'Rain was hitting the roof over the booth.',
    'The freight elevator was slow all evening.',
    'A spare snake was coiled by the patch wall.',
    'The green room monitor hummed until we pulled the plug.',
]
COUNT_WORD = {1: 'one', 2: 'two', 3: 'three'}
SCENARIOS = [
    [('working', 'in_house', 'below', False),
     ('degraded', 'in_house', 'equal', False),
     ('down', 'vendor_required', 'above', False)],
    [('down', 'in_house', 'below', False),
     ('working', 'in_house', 'below', False)],
    [('working', 'vendor_required', 'below', False),
     ('degraded', 'in_house', 'below', False)],
    [('down', 'in_house', 'above', False),
     ('degraded', 'vendor_required', 'equal', False),
     ('working', 'in_house', 'zero', False)],
    [('degraded', 'in_house', 'above', False),
     ('down', 'vendor_required', 'below', False)],
    [('working', 'in_house', 'equal', False),
     ('down', 'in_house', 'below', True)],
    [('down', 'vendor_required', 'equal', False),
     ('degraded', 'vendor_required', 'above', False),
     ('working', 'vendor_required', 'below', False)],
    [('down', 'in_house', 'equal', False)],
    [('degraded', 'in_house', 'below', False)],
    [('working', 'vendor_required', 'above', True),
     ('down', 'in_house', 'below', True),
     ('degraded', 'in_house', 'above', False)],
]
CLOSINGS = [
    'End of purchasing register.',
    'End of radio log.',
    'End of bill packet.',
    'End of whiteboard photo.',
    'End of show report.',
    'End of work-request forms.',
    'End of card file.',
    'End of handoff notes.',
    'End of discrepancy sheet.',
    'End of gear-binder memorandum.',
]


def bag_numbers(seed, n, salt):
    base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    k = 0
    while True:
        k += 1
        digest = hashlib.sha256(base + f'{salt}-{k}'.encode()).digest()
        yield int.from_bytes(digest[:8], 'big')


class Bag:
    def __init__(self, seed, n, salt):
        self._it = bag_numbers(seed, n, salt)

    def num(self):
        return next(self._it)

    def pick(self, seq):
        return seq[self.num() % len(seq)]


def fmt_amount(value, mode):
    if isinstance(value, float):
        plain = f'{value:.1f}'
        comma = f'{value:,.1f}'
    else:
        plain = str(int(value))
        comma = f'{int(value):,}'
    if mode == 1:
        return '$' + plain
    if mode == 2:
        return '$' + comma
    if mode == 3:
        return comma + ' dollars'
    if mode == 4:
        return plain + ' dollars'
    return plain


def cost_for(kind, thr, half, frac, bump):
    if kind == 'zero':
        return 0
    if kind == 'equal':
        return int(thr)
    if kind == 'below':
        val = int(thr) * int(frac) // 100
        if val >= thr:
            val = thr - 1
        if val < 0:
            val = 0
        if half and val + 0.5 < thr:
            return val + 0.5
        return val
    add = int(thr) + int(bump)
    if half:
        return add + 0.5
    return add


def clashes(label, used):
    for other in used:
        if label == other or label.startswith(other + ' ') or other.startswith(label + ' '):
            return True
    return False


def unique_label(bag, used):
    for attempt in range(60):
        label = bag.pick(ROOMS) + ' ' + bag.pick(GEAR)
        if bag.num() % 3 == 0:
            label = label + ' ' + bag.pick(EXTRAS)
        if attempt > 20:
            label = label + ' ' + FALLBACK[attempt % len(FALLBACK)]
        if not clashes(label, used):
            used.add(label)
            return label
    label = bag.pick(ROOMS) + ' ' + bag.pick(GEAR) + ' ' + bag.pick(FALLBACK)
    used.add(label)
    return label


def header(genre, site, sup, thr_s, aside, note, count_word):
    if genre == 0:
        lines = [
            site,
            'Purchasing register for the audio and video shop, pulled after the spring load-in.',
            'The cover names ' + sup + ' as the person who receives a major-repair notice.',
            'The cover sheet marks ' + thr_s + ' beside the words major repair.',
            'The marked figure itself still counts, and so does any job our own crew cannot do.',
            aside,
            'Units on this register: ' + count_word + '.',
            'Shop note: ' + note + '.',
        ]
    elif genre == 1:
        lines = [
            site,
            'Radio log from the board operator, night of the orchestra rehearsal.',
            'Major-repair radio notes go to ' + sup + '.',
            'The card taped under the log reads ' + thr_s + ' as the point a repair becomes major.',
            'That marked figure itself still counts, and so does any job our own crew cannot finish.',
            aside,
            'Calls on this log: ' + count_word + '.',
            'Board note: ' + note + '.',
        ]
    elif genre == 2:
        lines = [
            site,
            'Clipped packet of shop bills and outside-shop bills from the weekend shows.',
            'The call sheet on top names ' + sup + '.',
            'A red stamp on the packet says paperwork becomes a major repair once it reaches ' + thr_s + '.',
            'Reaching that marked figure still counts, and so does any job our own crew cannot do.',
            aside,
            'Bills clipped here: ' + count_word + '.',
            'Clerk note: ' + note + '.',
        ]
    elif genre == 3:
        lines = [
            site,
            'Photograph of the engineering whiteboard, taken after the final bow.',
            'The notify column at the top lists ' + sup + '.',
            'Someone circled ' + thr_s + ' in the corner and wrote major repair next to the circle.',
            'The circled figure itself still counts, and so does any job our own crew cannot take.',
            aside,
            'Rows on the board: ' + count_word + '.',
            'Photo note: ' + note + '.',
        ]
    elif genre == 4:
        lines = [
            site,
            'Show report filed by the audio and video crew after the second house.',
            'Major gear on this report goes to ' + sup + '.',
            'The posted house rule puts a major repair at ' + thr_s + ' and up.',
            'The posted figure itself still counts, and a job our own crew cannot finish is major as well.',
            aside,
            'Gear paragraphs below: ' + count_word + '.',
            'Crew note: ' + note + '.',
        ]
    elif genre == 5:
        lines = [
            site,
            'Facilities work-request forms carried up from the bowl.',
            'Return any major form to ' + sup + '.',
            'Each form footer says major begins at ' + thr_s + '.',
            'That footer figure itself still counts, and any job our own crew cannot do is major too.',
            aside,
            'Forms in the stack: ' + count_word + '.',
            'Facilities note: ' + note + '.',
        ]
    elif genre == 6:
        lines = [
            site,
            'Card file from the AV cage, pulled for the weekly gear walk.',
            'The drawer label says major cards go to ' + sup + '.',
            'The drawer card has ' + thr_s + ' written where major starts.',
            'That written figure itself still counts, and work our own crew cannot take is major too.',
            aside,
            'Cards pulled: ' + count_word + '.',
            'Cage note: ' + note + '.',
        ]
    elif genre == 7:
        lines = [
            site,
            'Handoff notes from the audio assistant, written after rehearsal let out.',
            sup + ' receives the major-repair handoff.',
            'The rehearsal note treats ' + thr_s + ' as the start of a major repair.',
            'That same figure still counts, and any job our own crew cannot finish is major too.',
            aside,
            'Notes in the handoff: ' + count_word + '.',
            'Assistant note: ' + note + '.',
        ]
    elif genre == 8:
        lines = [
            site,
            'Control-room discrepancy sheet for the broadcast truck.',
            'Notify ' + sup + ' when a line on this sheet is a major repair.',
            'The rule printed under the logo uses ' + thr_s + ' for a major repair.',
            'That printed figure itself still counts, and a job our own crew cannot do is major as well.',
            aside,
            'Lines on the sheet: ' + count_word + '.',
            'Truck note: ' + note + '.',
        ]
    else:
        lines = [
            site,
            'Memorandum kept in the gear binder beside the rack drawings.',
            'The binder tab names ' + sup + '.',
            'The front flap has ' + thr_s + ' written as the major-repair mark.',
            'That written mark itself still counts, and work past what our own crew can do is major too.',
            aside,
            'Binder entries: ' + count_word + '.',
            'Binder note: ' + note + '.',
        ]
    return NL.join(lines)


def item_block(genre, it):
    eq = it['eq']
    st = it['st']
    sv = it['sv']
    cost = it['cost_s']
    note = it['note']
    if genre == 0:
        lines = [
            'Request sheet',
            'Gear written on the sheet: ' + eq,
            'What the crew saw: ' + st,
            'Who is supposed to do it: ' + sv,
            'The paperwork on that sheet shows ' + cost,
            'Aside: ' + note + '.',
        ]
    elif genre == 1:
        lines = [
            'Log line',
            'Condition called as ' + st,
            'Heard about ' + eq,
            'The shop estimate shows ' + cost,
            'Work route called as ' + sv,
            '(' + note + ').',
        ]
    elif genre == 2:
        lines = [
            'Bill',
            'Routing printed on the bill: ' + sv,
            'This bill names the gear ' + eq,
            'Condition printed on the bill: ' + st,
            'The amount column shows ' + cost,
            'Clerk scribble: ' + note + '.',
        ]
    elif genre == 3:
        lines = [
            'Board row',
            'Pencil mark shows ' + cost,
            'Seen as ' + st,
            'Unit ' + eq,
            'Route listed as ' + sv,
            'Marker note: ' + note + '.',
        ]
    elif genre == 4:
        lines = [
            'Crew paragraph. Paperwork shows ' + cost + ' for the job on ' + eq + '. '
            'They marked the condition as ' + st + '. The route they want is ' + sv + '. ' + note + '.',
        ]
    elif genre == 5:
        lines = [
            'Form',
            'Path requested: ' + sv,
            'Paperwork shows ' + cost,
            'Condition seen: ' + st,
            'Gear name: ' + eq,
            'Margin: ' + note + '.',
        ]
    elif genre == 6:
        lines = [
            'Index card',
            'Observation ' + st,
            'Gear ' + eq,
            'Route ' + sv,
            'The card shows ' + cost,
            'Foot of the card: ' + note + '.',
        ]
    elif genre == 7:
        lines = [
            'I looked at ' + eq + '. I marked it as ' + st + '. '
            'Counted parts and the sheet shows ' + cost + '. The route on that note is ' + sv + '. ' + note + '.',
        ]
    elif genre == 8:
        lines = [
            'Discrepancy',
            '    paperwork shows ' + cost,
            '    observation on the line ' + st,
            '    route on the line ' + sv,
            '    gear on the line ' + eq,
            '    scribble: ' + note + '.',
        ]
    else:
        lines = [
            'Binder entry. Route first: ' + sv + '. Then the sheet shows ' + cost + '. '
            'Condition next: ' + st + '. Gear last: ' + eq + '. ' + note + '.',
        ]
    return NL.join(lines)


def build(seed, n, salt):
    bag = Bag(seed, n, salt)
    genre = (n + salt) % 10
    site = bag.pick(SITE_A) + ' ' + bag.pick(SITE_B)
    sup = bag.pick(FIRST) + ' ' + bag.pick(LAST)
    thr = THRESHOLDS[bag.num() % len(THRESHOLDS)]
    thr_s = fmt_amount(thr, bag.num() % 5)
    aside = bag.pick(ASIDES)
    head_note = bag.pick(NOTES)
    spec = SCENARIOS[n % len(SCENARIOS)]
    shift = bag.num() % len(FRACS)
    used = set()
    packed = []
    fact_items = []
    for i, (status, service, kind, half) in enumerate(spec):
        frac = FRACS[(i + shift) % len(FRACS)]
        bump = BUMPS[(i + shift) % len(BUMPS)]
        cost = cost_for(kind, thr, half, frac, bump)
        label = unique_label(bag, used)
        cost_s = fmt_amount(cost, bag.num() % 5)
        st = bag.pick(ST_CUES[status])
        sv = bag.pick(SV_CUES[service])
        note = bag.pick(NOTES)
        packed.append({'eq': label, 'st': st, 'sv': sv, 'cost_s': cost_s, 'note': note})
        fact_items.append({
            'equipment': label,
            'status': status,
            'service': service,
            'repair_cost': cost,
        })
    head = header(genre, site, sup, thr_s, aside, head_note, COUNT_WORD[len(spec)])
    blocks = [item_block(genre, it) for it in packed]
    text = (NL + NL).join([head, *blocks, CLOSINGS[genre]])
    facts = {
        'site': site,
        'supervisor': sup,
        'major_threshold': thr,
        'items': fact_items,
    }
    return text, facts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    seen = set()
    for n in range(args.per_task):
        salt = 0
        while True:
            text, facts = build(args.seed, n, salt)
            key = ' '.join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            salt += 1
        row = {'id': f'v-t719-{n:02d}', 'sample_no': SAMPLE, 'input': text, 'facts': facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + NL)


if __name__ == '__main__':
    main()
