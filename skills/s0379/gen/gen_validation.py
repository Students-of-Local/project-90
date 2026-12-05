'''Blind validation cases for architectural design packets, sample 379.'''
import argparse
import hashlib
import json
import sys

SAMPLE = 379

TYPES = ['steel_frame', 'timber_frame', 'concrete_frame', 'masonry_bearing']
CUES = {
    'steel_frame': ['steel frame', 'steel moment frame'],
    'timber_frame': ['timber frame', 'glulam'],
    'concrete_frame': ['concrete frame', 'reinforced concrete'],
    'masonry_bearing': ['masonry bearing', 'load-bearing masonry'],
}
PLACES = [
    'Millrace', 'Northline', 'Quarry', 'Larkspur', 'Ironwood', 'Westfield',
    'Brookmere', 'Ashford', 'Pinegate', 'Redcliff', 'Stoneferry', 'Lowridge',
    'Elmhurst', 'Fairwind', 'Marlow', 'Hearth', 'Dunlin', 'Kelso',
]
KINDS = [
    'Civic', 'School', 'Clinic', 'Library', 'Depot', 'Archive', 'Works',
    'Gallery', 'Market', 'Parish', 'Studio', 'Transit',
]
TAILS = [
    'Wing', 'Addition', 'Center', 'Block', 'House', 'Pavilion', 'Building', 'Hall',
]
MATS = [
    'Corten panel', 'Brick veneer', 'Zinc panel', 'Terracotta rainscreen',
    'Limestone cladding', 'Fiber-cement board', 'Copper shingle', 'Granite veneer',
    'Aluminum plate', 'Slate shingle',
]
COLORS = [
    'Slate Grey', 'Warm White', 'Iron Black', 'Sandstone Buff', 'Olive Bronze',
    'Clay Red', 'Fog Blue', 'Pearl Smoke', 'Bone White', 'Copper Patina',
]
DESIGNS = [
    'The plan is a long bar. Public rooms face the street and support rooms face the court. The entrance sits at the near corner.',
    'Massing is a low box with a deep porch. People move from the porch into a lobby, then into rooms around a small court.',
    'Rooms are paired along a central passage. The tall room at the far end holds gatherings, and storage sits at the near end.',
    'The place reads as two volumes joined by a short link. Daylight enters from the long sides.',
    'One level wraps an open yard. The yard is for occupants and is closed off from the street by the ring of rooms.',
    'The street face is quiet, with the door set in a recess. Larger rooms occupy the corners.',
    'Reception, the main room, and a service cluster sit under one roof. Circulation is short and direct.',
    'Quiet work is upstairs and public use is downstairs. One stair near the door connects the levels.',
    'The footprint is an ell. The short leg holds service and the long leg holds everyday rooms.',
    'The main room faces the view and utilities sit against the blank neighbor wall. A canopy marks the door.',
]
TEMPLATES = [
'''[[project]]

Office letter for the architectural file.

This letter gathers the design, the structure specifications, the materials, the color, the equipment, the estimated costs, and the construction time.

Design. [[design]]

An earlier cladding idea was dropped before pricing. The hydrant comment from the fire department stays outside this package.

Structure specifications. The structure specification calls the system [[cue]]. Sizes and connections remain on the structural sheets.

Materials. The primary cladding sample locked for the exterior is [[material]].

Color. The chip locked beside that sample is [[color]].

Equipment. The equipment schedule names [[eq]] equipment units.

Estimated costs. Installation quantity, taken from the takeoff, shows [[qty]] assemblies. Unit cost, taken from the installed-assembly allowance, reads [[unit]]. Fixed overhead, posted once for the package, shows [[oh]].

Construction time. Crew weeks per unit are assigned as [[weeks]] crew weeks. Staffing puts [[crews]] crews in parallel.

Code summary, not part of the allowance. Gross floor area is [[area]] square feet. Occupancy at the main door is [[occ]] persons.

Copied to the owner, the engineer, and the estimator.
''',
'''Minutes of the design coordination meeting

Job recorded on the cover:
[[project]]

The room walked construction time, estimated costs, equipment, color, materials, structure specifications, and design, in that order.

Construction time came first. The superintendent has booked [[weeks]] crew weeks for each assembly. He will send [[crews]] crews in parallel so the enclosure can move on two faces at once.

Estimated costs were read from the surveyor sheet, not from memory. Installation quantity on that sheet comes to [[qty]] assemblies. Unit cost on that sheet is carried at [[unit]]. Fixed overhead on that sheet is carried at [[oh]]. Furniture was refused.

Equipment was checked against the mechanical register. That register carries [[eq]] equipment units, with no spare written in the margin.

Color was checked at the window. The approved chip is [[color]]. A substitute finish was sent back to the sample library.

Materials were checked on the same board. Primary cladding stays [[material]].

Structure specifications were confirmed with the engineer by phone. The system he confirmed is [[cue]].

Design. [[design]]

Gross floor area in the code block is [[area]] square feet. Occupancy posted at the door is [[occ]] persons. Neither one was priced in the room.

Minutes end. No vote was taken on loose furniture.
''',
'''OUTLINE SPECIFICATION NARRATIVE

[[project]]

Part on materials. Specify the primary cladding as [[material]]. Do not substitute a different skin after bidding.

Part on color. The finish color to call in the schedule is [[color]].

Part on structure specifications. Under structure, the narrative names [[cue]] and sends the reader to the structural sheets for sizes.

Part on design. [[design]]

Part on equipment. Mechanical equipment is scheduled on its own sheets. The schedule length given here is [[eq]] equipment units.

Part on construction time. Field duration allocates [[weeks]] crew weeks to each assembly. Parallel work uses [[crews]] crews on that same activity.

Part on estimated costs. Installation quantity for the assemblies is shown as [[qty]]. Unit cost in the allowance is shown as [[unit]]. Fixed overhead in the allowance is shown as [[oh]].

Area note, leave both out of the allowance. The code sheet area is [[area]] square feet. The posted occupancy is [[occ]] persons.

Bidder questions on door hardware are excluded. End of this narrative. Division requirements follow in the full manual.
''',
'''Field observation, architectural

Re: [[project]]

Walked the exterior with the drawings under one arm. [[design]] The superintendent had the mockup standing. Color in daylight matches [[color]]. The skin on the mockup is [[material]], and that skin is the primary cladding.

Structure specifications were next. What is built matches [[cue]], which is what the structural set shows. No field change was written on the spot.

Construction time was the loud part of the visit. They have [[crews]] crews in parallel on the enclosure already. Each assembly is taking [[weeks]] crew weeks, and that agrees with the duration note in the trailer.

Equipment crates in the yard were checked against the equipment schedule. The schedule holds [[eq]] equipment units. Crates for a future phase sat off to the side and were not in that schedule.

Estimated costs stayed on the surveyor sheet carried out to the yard. Installation quantity in the scope totals [[qty]] assemblies. Unit cost for one assembly is carried at [[unit]]. Fixed overhead sits on its own line at [[oh]].

Gross floor area of [[area]] square feet and an occupancy of [[occ]] persons are on the code sheet and were not part of the walk.

Report ends. Photographs stay in the field folder. A leaking leader at the north eave is a separate punch item with no price in this note.
''',
'''OWNER DECISION RECORD

Project named on this record:
[[project]]

Decision on estimated costs. The owner accepted the surveyor figures. Accepted installation quantity is marked [[qty]] assemblies. Accepted unit cost reads [[unit]]. Accepted fixed overhead reads [[oh]]. Loose furniture is outside that acceptance.

Decision on construction time. The owner accepted [[weeks]] crew weeks for every assembly and accepted [[crews]] crews in parallel. A shorter calendar was requested and refused.

Decision on equipment. The owner accepted the equipment schedule as issued. It lists [[eq]] equipment units and no alternates.

Decision on design. [[design]]

Decision on structure specifications. The owner accepted [[cue]] and declined a redesign of the lateral system.

Decision on materials and color. The owner accepted primary cladding [[material]] and accepted the color [[color]]. A darker chip was viewed and rejected.

Side figures left out of the decisions: gross floor area [[area]] square feet, and occupancy [[occ]] persons.

Record closed by the project architect and filed with the drawing roll.
''',
'''SUBMITTAL REVIEW COMMENTS

[[project]]

Comment on equipment. The equipment submittal matches the equipment schedule. The schedule records [[eq]] equipment units. Shop drawings for controls are a separate open comment.

Comment on structure specifications. Keep the system described as [[cue]]. Do not resubmit a different system under this review.

Comment on materials. Primary cladding in the submittal is [[material]].

Comment on color. The color sample in the folder is [[color]].

Comment on construction time. The narrative gives [[weeks]] crew weeks to each assembly and fields [[crews]] crews in parallel. The architect has no objection to that staffing.

Comment on estimated costs. The price backup shows [[qty]] assemblies as the installation quantity. It marks [[unit]] as the unit cost for one assembly. It posts [[oh]] as the fixed overhead. Tax is excluded from the backup.

Comment on design. [[design]]

Not reviewed under this stamp: gross floor area [[area]] square feet and occupancy [[occ]] persons.

Review status: accepted as noted. Resubmit only the controls drawings.
''',
'''To the project file
Subject: packet to file for the job named below

[[project]]

Filing the design, the structure specifications, the materials, the color, the equipment, the estimated costs, and the construction time in one note, because the roll and the backup had drifted apart.

Design note. [[design]]

Estimated costs, copied from the surveyor in words. He shows [[qty]] as the installation quantity. He marks [[unit]] as the unit cost. He posts [[oh]] as the fixed overhead.

Construction time, copied from the builder. He allocates [[weeks]] crew weeks to each assembly. He runs [[crews]] crews in parallel. The calendar taped in the trailer is not the contract duration.

Equipment, copied from the engineer. The equipment schedule covers [[eq]] equipment units.

Finish note. Primary cladding specified for the exterior is [[material]]. Color specified for that cladding is [[color]].

Structure note. He calls the system [[cue]], and that is the structure specifications to file.

The code sheet still says gross floor area [[area]] square feet and occupancy [[occ]] persons. Those stay on the code sheet only.

This note replaces the loose slip that was clipped to the roll.
''',
'''ADDENDUM, architectural items only

[[project]]

Item on construction time. Replace the duration sentence so each assembly gets [[weeks]] crew weeks, with [[crews]] crews in parallel. No other duration change is intended.

Item on structure specifications. Restate the system as [[cue]]. The structural sheets issued with this addendum use that same wording.

Item on estimated costs. Replace the installation quantity so the takeoff shows [[qty]] assemblies. Replace the unit cost so the backup reads [[unit]]. Replace the one-time burden so the backup posts [[oh]] as fixed overhead. No other money change is intended.

Item on materials. Restate the primary cladding as [[material]].

Item on color. Restate the chip as [[color]].

Item on equipment. The equipment schedule is unchanged and still covers [[eq]] equipment units.

Item on design. [[design]]

Unchanged code data, not revised by this addendum: gross floor area [[area]] square feet, occupancy [[occ]] persons.

End of the architectural addendum. Piping notes are in a different addendum.
''',
'''FINISH BOARD LOG

[[project]]

Pinned samples, top to bottom.

Primary cladding pinned at the top: [[material]].
Color chip pinned under it: [[color]].
A rejected chip sits in the envelope and is not pinned.

Design intent card. [[design]]

Structure card. The card repeats the structure specifications, and the system is written as [[cue]].

Estimator card, estimated costs. Installation quantity is marked [[qty]] assemblies. Unit cost is marked [[unit]]. Fixed overhead is marked [[oh]].

Builder card, construction time. Crew weeks for one assembly are marked [[weeks]] crew weeks. The parallel crew figure is marked [[crews]] crews in parallel.

Equipment card. The equipment schedule is marked [[eq]] equipment units.

Code card, not for pricing. Gross floor area [[area]] square feet. Occupancy [[occ]] persons.

Log signed at the board. The board goes back on the hook in the conference room.
''',
'''PERMIT NARRATIVE

Applicant project:
[[project]]

Describe the design. [[design]]

Describe the structure specifications. The building system in this application is given as [[cue]]. Calculations sit in the structural set, not in this narrative.

Describe the materials and the color. Exterior primary cladding is given as [[material]]. Exterior color is given as [[color]].

Describe construction time. The enclosure plan gives [[weeks]] crew weeks for each assembly and runs [[crews]] crews in parallel.

Describe the equipment. Gear shown on the mechanical schedule covers [[eq]] equipment units.

Describe estimated costs for the enclosure package only. The application fee is already paid and is separate. The enclosure takeoff shows [[qty]] assemblies as the installation quantity. The unit cost for one is marked [[unit]]. Fixed overhead for the package is marked [[oh]].

Code description, separate from that package. Gross floor area [[area]] square feet. Occupancy [[occ]] persons.

The narrative does not request a variance. Site drainage is described on the civil sheet.
''',
]


def seed_digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def digest(seed, n):
    cur = seed_digest(seed, n)
    parts = [cur]
    k = 0
    while k < 7:
        cur = hashlib.sha256(cur).digest()
        parts.append(cur)
        k += 1
    return b''.join(parts)


def pick(blob, i, lo, hi):
    j = (i * 3) % (len(blob) - 2)
    return lo + int.from_bytes(blob[j:j + 2], 'big') % (hi - lo + 1)


def words(text):
    return set(text.lower().replace('-', ' ').split())


def clash(a, b):
    return bool(words(a) & words(b))


def money(n, style):
    if style == 0:
        return str(n) + ' dollars'
    if style == 1:
        return '$' + str(n)
    if style == 2:
        return f'{n:,} dollars'
    return f'${n:,}'


def separate(vals, protected):
    keys = [
        'unit_cost_usd', 'overhead_usd', 'quantity', 'equipment_count',
        'crew_weeks_per_unit', 'parallel_crews',
    ]
    order = [k for k in keys if k in protected] + [k for k in keys if k not in protected]
    out = {}
    seen = set()
    for key in order:
        value = vals[key]
        while value in seen:
            value += 1
        out[key] = value
        seen.add(value)
    return out


def choose_words(blob, n, cue, design, used):
    t = 0
    while t < 600:
        project = (
            PLACES[(blob[0] + n + t) % len(PLACES)] + ' '
            + KINDS[(blob[1] + 2 * n + t) % len(KINDS)] + ' '
            + TAILS[(blob[2] + 3 * n + t) % len(TAILS)]
        )
        mat = MATS[(blob[3] + n + 2 * t) % len(MATS)]
        col = COLORS[(blob[4] + 3 * n + t) % len(COLORS)]
        t += 1
        if project in used or project == 'Harbor Annex Hall':
            continue
        bag = [project, mat, col, cue, design]
        bad = False
        i = 0
        while i < len(bag):
            j = i + 1
            while j < len(bag):
                if clash(bag[i], bag[j]):
                    bad = True
                j += 1
            i += 1
        if not bad:
            return project, mat, col
    project = 'Hearth Civic Pavilion'
    while project in used:
        project = project + ' Wing'
    return project, 'Corten panel', 'Slate Grey'


def base_numbers(blob, n):
    vals = {
        'equipment_count': pick(blob, 0, 2, 12),
        'quantity': pick(blob, 1, 2, 24),
        'unit_cost_usd': pick(blob, 2, 3500, 16000),
        'overhead_usd': pick(blob, 3, 1500, 20000),
        'crew_weeks_per_unit': pick(blob, 4, 1, 5),
        'parallel_crews': pick(blob, 5, 1, 4),
    }
    edge = n % 10
    protected = set()
    if edge == 0:
        vals['parallel_crews'] = 1
        protected.add('parallel_crews')
    elif edge == 1:
        vals['quantity'] = 1
        protected.add('quantity')
    elif edge == 2:
        vals['overhead_usd'] = 0
        protected.add('overhead_usd')
    elif edge == 3:
        vals['equipment_count'] = 1
        protected.add('equipment_count')
    elif edge == 4:
        vals['crew_weeks_per_unit'] = 1
        protected.add('crew_weeks_per_unit')
    elif edge == 5:
        vals['unit_cost_usd'] = 20000 + pick(blob, 6, 0, 9999)
        protected.add('unit_cost_usd')
    elif edge == 6:
        vals['quantity'] = 13
        vals['parallel_crews'] = 4
        vals['crew_weeks_per_unit'] = 3
        protected.update(['quantity', 'parallel_crews', 'crew_weeks_per_unit'])
    elif edge == 7:
        vals['crew_weeks_per_unit'] = 6
        vals['parallel_crews'] = 5
        protected.update(['crew_weeks_per_unit', 'parallel_crews'])
    elif edge == 8:
        vals['equipment_count'] = 12
        vals['quantity'] = 7
        protected.update(['equipment_count', 'quantity'])
    else:
        vals['overhead_usd'] = 0
        vals['parallel_crews'] = 1
        vals['quantity'] = 9
        protected.update(['overhead_usd', 'parallel_crews', 'quantity'])
    return separate(vals, protected), edge


def avoid(start, lo_span, banned):
    value = start
    while value in banned:
        value += 1
        if value > start + lo_span + 50:
            value += 17
    return value


def fill(tpl, mapping):
    for key in mapping:
        tpl = tpl.replace('[[' + key + ']]', mapping[key])
    return tpl


def make_row(seed, n, used):
    blob = digest(seed, n)
    kind = TYPES[n % 4]
    cue = CUES[kind][(n // 4) % 2]
    design = DESIGNS[n % 10]
    project, mat, col = choose_words(blob, n, cue, design, used)
    used.append(project)
    vals, edge = base_numbers(blob, n)
    style = (n + blob[7]) % 4
    if edge == 5:
        style = 2 if blob[8] % 2 == 0 else 3
    banned = set(vals.values())
    area = avoid(25000 + pick(blob, 9, 0, 4999), 5000, banned)
    banned.add(area)
    occ = avoid(40 + pick(blob, 10, 0, 45), 80, banned)
    mapping = {
        'project': project,
        'cue': cue,
        'material': mat,
        'color': col,
        'design': design,
        'eq': str(vals['equipment_count']),
        'unit': money(vals['unit_cost_usd'], style),
        'qty': str(vals['quantity']),
        'oh': money(vals['overhead_usd'], style),
        'weeks': str(vals['crew_weeks_per_unit']),
        'crews': str(vals['parallel_crews']),
        'area': f'{area:,}',
        'occ': str(occ),
    }
    text = fill(TEMPLATES[n % 10], mapping).strip()
    if '[[' in text:
        sys.stderr.write('unfilled marker\n')
        sys.exit(1)
    facts = {
        'project_name': project,
        'structure_type': kind,
        'primary_material': mat,
        'color_finish': col,
        'equipment_count': vals['equipment_count'],
        'unit_cost_usd': vals['unit_cost_usd'],
        'quantity': vals['quantity'],
        'overhead_usd': vals['overhead_usd'],
        'crew_weeks_per_unit': vals['crew_weeks_per_unit'],
        'parallel_crews': vals['parallel_crews'],
    }
    hx = seed_digest(seed, n).hex()
    body = '379-' + hx[:8] + '-' + f'{n:02d}'
    return {
        'id': 'v-' + body,
        'sample_no': SAMPLE,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    used = []
    n = 0
    while n < args.per_task:
        row = make_row(args.seed, n, used)
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')
        n += 1


if __name__ == '__main__':
    main()
