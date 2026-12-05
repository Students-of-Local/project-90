import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 719

COND_CUES = {
    'working': ['in service', 'operating normally'],
    'degraded': ['intermittent', 'degraded'],
    'failed': ['out of service', 'not powering up'],
}

REPAIR_CUES = {
    'none': ['no repair needed', 'no action'],
    'cleaning_adjustment': ['clean and adjust', 'recalibrate'],
    'part_swap': ['swap part in house', 'replace card or cable in house'],
    'vendor_service': ['send to vendor', 'vendor repair'],
    'replace_unit': ['replace unit', 'replace whole unit'],
}

# supervisor letter, condition, repair, cost band, day band
PLANS = [
    [
        ('A', 'failed', 'vendor_service', 'over', 'soon'),
        ('B', 'working', 'none', 'zero', 'later'),
        ('C', 'degraded', 'cleaning_adjustment', 'under', 'soon'),
    ],
    [
        ('A', 'degraded', 'replace_unit', 'at', 'later'),
        ('B', 'working', 'part_swap', 'under', 'today'),
    ],
    [
        ('A', 'failed', 'part_swap', 'over', 'today'),
        ('B', 'degraded', 'vendor_service', 'over', 'soon'),
        ('A', 'working', 'none', 'zero', 'later'),
        ('C', 'working', 'cleaning_adjustment', 'under', 'later'),
    ],
    [
        ('A', 'failed', 'replace_unit', 'over', 'today'),
    ],
    [
        ('A', 'working', 'none', 'zero', 'later'),
        ('B', 'degraded', 'cleaning_adjustment', 'under', 'soon'),
        ('C', 'failed', 'part_swap', 'under', 'soon'),
        ('B', 'degraded', 'replace_unit', 'over', 'later'),
        ('A', 'working', 'none', 'zero', 'today'),
    ],
    [
        ('A', 'degraded', 'vendor_service', 'at', 'soon'),
        ('A', 'failed', 'replace_unit', 'over', 'today'),
        ('B', 'working', 'cleaning_adjustment', 'under', 'later'),
        ('B', 'degraded', 'part_swap', 'under', 'soon'),
    ],
    [
        ('A', 'failed', 'cleaning_adjustment', 'under', 'today'),
        ('B', 'working', 'none', 'zero', 'later'),
        ('A', 'degraded', 'part_swap', 'under', 'soon'),
    ],
    [
        ('A', 'degraded', 'cleaning_adjustment', 'at', 'soon'),
        ('B', 'failed', 'vendor_service', 'at', 'later'),
        ('C', 'working', 'replace_unit', 'over', 'today'),
    ],
    [
        ('A', 'working', 'none', 'zero', 'later'),
        ('B', 'working', 'cleaning_adjustment', 'under', 'soon'),
        ('C', 'degraded', 'part_swap', 'over', 'today'),
        ('A', 'degraded', 'vendor_service', 'under', 'later'),
        ('B', 'working', 'part_swap', 'under', 'soon'),
        ('C', 'failed', 'replace_unit', 'over', 'later'),
        ('A', 'degraded', 'cleaning_adjustment', 'under', 'today'),
    ],
    [
        ('A', 'failed', 'vendor_service', 'under', 'today'),
        ('B', 'degraded', 'part_swap', 'over', 'soon'),
        ('A', 'working', 'none', 'zero', 'later'),
        ('C', 'degraded', 'replace_unit', 'at', 'today'),
    ],
]

FACILITIES = [
    'Cedar Mill Civic Auditorium',
    'Northline Public Media',
    'Westfield Convention Hall',
    'Red Clay Performing Arts',
    'Quarry Street Worship Room',
    'Brightwater Aquarium Theater',
    'Milemarker Sports Pavilion',
    'Oak Street Lecture Hall',
    'Pine Barrens Community Radio',
    'Sable Court Event House',
    'Ironworks Museum Gallery',
    'Fairgrounds Grandstand Booth',
    'Hearthside Community Theater',
    'Glassworks Lecture Studio',
    'Riverbend Youth Arena',
    'Lantern Hill City Channel',
]

THRESHOLDS = [480, 640, 875, 1000, 1250, 1500, 1860, 2400, 2750, 3600, 4200, 5100]

FIRSTS = [
    'Helen', 'Marcus', 'Amina', 'Luis', 'Ruth', 'Owen', 'Nadia', 'Caleb',
    'June', 'Elliot', 'Sofia', 'Patrick', 'Rosa', 'Henry', 'Lila', 'Grant',
    'Naomi', 'Victor', 'Celeste', 'Andre', 'Yara', 'Colin', 'Beatrice', 'Hugo',
    'Irene', 'Felix', 'Wanda', 'Oscar', 'Clara', 'Miles',
]

LASTS = [
    'Cho', 'Pell', 'Shah', 'Ortega', 'Keller', 'Briggs', 'Frost', 'Harlow',
    'Marsh', 'Nguyen', 'Keene', 'Delgado', 'Walsh', 'Okonkwo', 'Ivers', 'Berg',
    'Lang', 'Ward', 'Brooks', 'Okada', 'Bennett', 'Crowley', 'Duval', 'Espinoza',
    'Fenn', 'Gallagher', 'Haddad', 'Ibarra', 'Jensen', 'Kline',
]

GEAR = [
    'Front of House Console',
    'Center Cluster Amplifier',
    'Followspot Left',
    'Broadcast Camera Chain',
    'Replay Server',
    'Earpiece Monitor Transmitter',
    'Projection Lens Assembly',
    'Dimmer Rack A',
    'Intercom Base Station',
    'Record Deck',
    'LED Wall Processor',
    'Choir Mic Splitter',
    'Press Box Mixer',
    'Gallery Display Player',
    'Scoreboard Controller',
    'Lectern Confidence Monitor',
    'Wireless Handheld Set',
    'Stage Box Snake',
    'Hearing Loop Amp',
    'Waveform Monitor',
    'House Light Console',
    'Playback Dock',
    'Catwalk Wash Bar',
    'Orchestra Pit Wedge',
    'Green Room Display',
    'Booth Comms Panel',
    'Main Curtain Motor',
    'Aisle Paging Speaker',
    'Crypt Gallery Player',
    'Pool Deck Camera',
    'Judges Table Mixer',
    'Field Interview Recorder',
    'Choir Loft Speaker',
    'Narthex Display Screen',
    'Lab Bench Recorder',
    'Concourse Zone Amp',
    'Dugout Announce Mic',
    'Mezzanine Delay Speaker',
    'Loading Dock Intercom',
    'Balcony Fill Speaker',
    'Control Room Patchbay',
    'Side Stage Monitor',
    'Ticket Lobby Display',
    'Rehearsal Piano Pickup',
    'Trap Room Comms Pack',
    'Fly Rail Cue Light',
    'Vomitory Fill Speaker',
]


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def u32(self):
        digest = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:4], 'big')

    def randint(self, lo, hi):
        return lo + self.u32() % (hi - lo + 1)


def shuffled(rng, seq):
    items = list(seq)
    i = len(items) - 1
    while i > 0:
        j = rng.randint(0, i)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def fmt_money(n, style):
    if style == 'usd':
        return f'${n}'
    if style == 'dollars':
        return f'{n} dollars'
    raise RuntimeError('bad money style')


def day_phrase(days):
    if days == 1:
        return '1 day'
    return f'{days} days'


def rule_text(tid, thr):
    if tid == 0:
        return (
            f'The bench card for this building says an estimate at or above {thr} is a major repair. '
            f'When a repair is major, tell the area supervisor named on that line.'
        )
    if tid == 1:
        return (
            f'Posted dollar line for a major repair: an estimate at or above {thr}. '
            f'Major repairs are called up to the area supervisor on the ticket.'
        )
    if tid == 2:
        return (
            f'Shop card: a major repair is an estimate at or above {thr}. '
            f'Whoever is listed as area supervisor gets the word on a major repair.'
        )
    if tid == 3:
        return (
            f'From the rate card copied onto this log, a major repair is an estimate at or above {thr}. '
            f'A major repair on this sheet goes to the area supervisor named below.'
        )
    if tid == 4:
        return (
            f'Footer rule for this room: an estimate at or above {thr} is a major repair. '
            f'Tell the area supervisor in the note when the repair is major.'
        )
    if tid == 5:
        return (
            f'Budget office mark for a major repair: an estimate at or above {thr}. '
            f'The audio office sends major repairs to the area supervisor on the line.'
        )
    if tid == 6:
        return (
            f'Standing figure for this hall: an estimate at or above {thr} is a major repair. '
            f'Pass a major repair to the area supervisor written on the line.'
        )
    if tid == 7:
        return (
            f'Pasted from the engineering handbook: a major repair is an estimate at or above {thr}. '
            f'Handbook step: the area supervisor on the gear is notified when the repair is major.'
        )
    if tid == 8:
        return (
            f'The binder tab says a major repair is an estimate at or above {thr}. '
            f'Book practice: notify the area supervisor on the line about a major repair.'
        )
    if tid == 9:
        return (
            f'Banner on the call sheet: a major repair is an estimate at or above {thr}. '
            f'Call-sheet rule: a major repair is passed to the area supervisor for that gear.'
        )
    raise RuntimeError('bad rule')


def render_block(tid, it):
    eq = it['equipment']
    sup = it['supervisor']
    cond = it['cue_c']
    rep = it['cue_r']
    cost = it['cost_s']
    when = day_phrase(it['days'])
    if tid == 0:
        return (
            f'{eq}. Observed {cond}. Next use in {when}. '
            f'Shop ask: {rep}. Estimate {cost}. Area supervisor {sup}.'
        )
    if tid == 1:
        return (
            f'Area supervisor {sup}. Hold is in {when}. Gear on the tag: {eq}. '
            f'Estimate {cost}. Work asked: {rep}. Running state: {cond}.'
        )
    if tid == 2:
        return f'{when} | {cost} | {rep} | {cond} | {sup} | {eq}'
    if tid == 3:
        return (
            f'Gear booked in {when}: {eq}. {sup} logged the state as {cond}. '
            f'Request on the line: {rep}. Shop wrote {cost} on the line for that job.'
        )
    if tid == 4:
        return (
            f'Walked past {eq}. Area supervisor for the room: {sup}. '
            f'Call from the crew: {rep}. State on the tag: {cond}. '
            f'Pencil figure {cost}. Booking comes up in {when}.'
        )
    if tid == 5:
        return (
            f'Found {cond} on {eq}. The quote brought back is {cost}. '
            f'Area supervisor {sup}. Crew request reads: {rep}. It is booked in {when}.'
        )
    if tid == 6:
        return (
            f'{eq} / {sup}. State: {cond}. Request: {rep}. '
            f'Next booking in {when}. Quoted {cost}.'
        )
    if tid == 7:
        return (
            f'Request {rep}, quoted {cost}, and the next booking is in {when}. '
            f'State tonight: {cond}. Responsible area supervisor: {sup}. Piece: {eq}.'
        )
    if tid == 8:
        return (
            f'Entry. Booking in {when} for {eq}. {cond}; crew request is {rep}. '
            f'Quote {cost}. Supervisor on the book line: {sup}.'
        )
    if tid == 9:
        return (
            f'Hold in {when} for {eq}, area supervisor {sup}. '
            f'Board note {cond}. Next step: {rep}. Quoted {cost}.'
        )
    raise RuntimeError('bad block')


def assemble(tid, facility, rule, blocks):
    gap = NL + NL
    listed = gap.join(blocks)
    if tid == 0:
        head = facility + NL + 'Morning shift handoff from the engineering shop.'
        tail = 'End of handoff. The clipboard copy stays in the shop.'
        return gap.join([head, rule, listed, tail])
    if tid == 1:
        head = facility + NL + 'Open ticket packet for the control-room bench.'
        tail = 'Packet ends. Leave the tickets in the bench drawer.'
        return gap.join([head, rule, listed, tail])
    if tid == 2:
        head = facility + NL + 'Weekend changeover gear register.'
        note = 'Read each register row as one piece of gear, from the booking column through the gear name.'
        header = 'Days to next booking | Estimate USD | Crew request | Running state | Area supervisor | Gear'
        tail = 'Register ends at the last row above. File it with the changeover pack.'
        return gap.join([head, rule, note, header, listed, tail])
    if tid == 3:
        head = facility + NL + 'Transmitter hut log, single open line.'
        mid = 'Power at the hut stayed steady overnight. This page is only the open gear line.'
        tail = 'Hut log stops there.'
        return gap.join([head, rule, mid, listed, tail])
    if tid == 4:
        head = facility + NL + 'Gallery walk-through diary.'
        intro = 'Notes were taken in the order the rooms were walked.'
        tail = 'Diary stops. The page goes back in the gallery binder.'
        return gap.join([head, intro, listed, rule, tail])
    if tid == 5:
        head = facility + NL + 'Show advance from the audio office.'
        intro = 'The advance lists gear the crew opened during load-in.'
        tail = 'Advance closes. The office keeps this with the show file.'
        return gap.join([head, intro, listed, rule, tail])
    if tid == 6:
        head = facility + NL + 'Weekly room check before the lecture block.'
        intro = 'Lines below are the pieces that were opened on this pass.'
        tail = 'Room check ends. Slide the page under the lectern clipboard.'
        return gap.join([head, rule, intro, listed, tail])
    if tid == 7:
        head = facility + NL + 'Note to the shop file after rehearsal.'
        tail = 'End of note. It stays in the shop file, not in an outbox.'
        if len(blocks) == 1:
            return gap.join([head, listed, rule, tail])
        first = blocks[0]
        rest = gap.join(blocks[1:])
        return gap.join([head, first, rule, rest, tail])
    if tid == 8:
        head = facility + NL + 'Binder page copied from the fault book.'
        intro = 'Entries stay in book order.'
        tail = 'Binder page ends. Return it behind the fault tab.'
        return gap.join([head, intro, listed, rule, tail])
    if tid == 9:
        head = facility + NL + 'Booking board for the next hold dates.'
        intro = 'Boards are listed in hold order.'
        tail = 'Booking board ends. Wipe nothing. The next crew reads this page.'
        if len(blocks) >= 3:
            top = gap.join(blocks[:2])
            bot = gap.join(blocks[2:])
            return gap.join([head, intro, top, rule, bot, tail])
        return gap.join([head, intro, listed, rule, tail])
    raise RuntimeError('bad template')


def pick_days(rng, band, row_i, item_i):
    if row_i == 0 and item_i == 0 and band == 'soon':
        return 1
    if row_i == 0 and item_i == 1 and band == 'later':
        return 20
    if band == 'today':
        return 0
    if band == 'soon':
        return rng.randint(1, 5)
    if band == 'later':
        return rng.randint(7, 20)
    raise RuntimeError('bad day band')


def choose_cost(rng, band, threshold, used, row_state, global_state):
    if band == 'zero':
        return 0
    if band == 'at':
        return threshold
    if band == 'under':
        if not row_state['under']:
            cost = threshold - 1
            row_state['under'] = True
        else:
            cost = rng.randint(40, threshold - 1)
            tries = 0
            while cost in used and tries < 60:
                cost = rng.randint(40, threshold - 1)
                tries += 1
            if cost in used:
                cost = threshold - 2
                while cost in used and cost > 40:
                    cost -= 1
        used.add(cost)
        return cost
    if band == 'over':
        if not global_state['over']:
            cost = threshold + 1
            global_state['over'] = True
        else:
            cost = threshold + rng.randint(150, 3800)
            while cost in used:
                cost += 23
        used.add(cost)
        return cost
    raise RuntimeError('bad cost band')


def build(seed, per_task):
    rng = Bag(seed)
    facilities = shuffled(rng, FACILITIES)
    thresholds = shuffled(rng, THRESHOLDS)
    firsts = shuffled(rng, FIRSTS)
    lasts = shuffled(rng, LASTS)
    people = [f'{a} {b}' for a, b in zip(firsts, lasts)]
    gear = shuffled(rng, GEAR)
    person_at = 0
    gear_at = 0
    global_state = {'over': False}
    rows = []
    for i in range(per_task):
        tid = i % 10
        plan = PLANS[tid]
        facility = facilities[i % len(facilities)]
        threshold = thresholds[i % len(thresholds)]
        style = 'dollars' if tid % 2 == 0 else 'usd'
        local = {}
        blocks = []
        facts_items = []
        used = set()
        row_state = {'under': False}
        for item_i, (letter, condition, repair, band, day_band) in enumerate(plan):
            if letter not in local:
                local[letter] = people[person_at % len(people)]
                person_at += 1
            cue_opts = COND_CUES[condition]
            cue_c = cue_opts[(rng.randint(0, 1) + i + item_i) % len(cue_opts)]
            rep_opts = REPAIR_CUES[repair]
            cue_r = rep_opts[(rng.randint(0, 1) + i + item_i) % len(rep_opts)]
            days = pick_days(rng, day_band, i, item_i)
            cost = choose_cost(rng, band, threshold, used, row_state, global_state)
            equipment = gear[gear_at % len(gear)]
            gear_at += 1
            supervisor = local[letter]
            blocks.append(render_block(tid, {
                'equipment': equipment,
                'supervisor': supervisor,
                'cue_c': cue_c,
                'cue_r': cue_r,
                'cost_s': fmt_money(cost, style),
                'days': days,
            }))
            facts_items.append({
                'equipment': equipment,
                'supervisor': supervisor,
                'condition': condition,
                'repair_type': repair,
                'estimated_cost': cost,
                'days_until_needed': days,
            })
        text = assemble(tid, facility, rule_text(tid, fmt_money(threshold, style)), blocks)
        rows.append({
            'id': f'v-t719-{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': {
                'facility': facility,
                'major_threshold': threshold,
                'items': facts_items,
            },
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
