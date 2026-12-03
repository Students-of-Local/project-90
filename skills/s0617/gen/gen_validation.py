import argparse
import hashlib
import json
import sys

SAMPLE_NO = 617

NAMES = [
    'Quarry Road Branch',
    'Lantern Hill Branch',
    'Glassworks Branch',
    'Red Clover Branch',
    'Sycamore Bend Branch',
    'Little Fjord Branch',
    'Iron Lantern Branch',
    'Stone Orchard Branch',
    'Brightwater Branch',
    'Old Foundry Branch',
    'Maple Causeway Branch',
    'Silver Meadow Branch',
    'Copper Kettle Branch',
    'East Marrow Branch',
    'Pine Switch Branch',
    'Quiet Harbor Branch',
    'Millpond Branch',
    'West Orchard Branch',
    'Candlewick Branch',
    'Low Market Branch',
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def show(n, commas):
    if commas and n >= 1000:
        return f'{n:,}'
    return str(n)


def aside(i):
    carts = [
        'picture-book cart',
        'newspaper stick',
        'atlas stand',
        'hold shelf',
        'display case',
        'lobby bench',
        'book drop',
        'workroom truck',
        'storytime rug',
        'magazine rack',
    ]
    acts = [
        'was pushed in',
        'was emptied',
        'was covered',
        'was locked',
        'was restacked',
        'was squared up',
        'was cleared',
        'was turned around',
        'was straightened',
        'was left tidy',
    ]
    places = [
        'before lockup',
        'after the walk',
        'by the night lead',
        'near the stair',
        'along the window',
        'at the side door',
        'under the counter',
        'beside the desk',
        'inside the closet',
        'on the way out',
    ]
    cart = carts[i % 10]
    act = acts[(i // 10) % 10]
    place = places[(i // 100) % 10]
    return 'Floor note: the ' + cart + ' ' + act + ' ' + place + '.'


def status_cue(i):
    status = ('all_in_service', 'some_out_of_service', 'none_in_service')[i % 3]
    if status == 'all_in_service':
        cue = 'all in service'
    elif status == 'none_in_service':
        cue = 'none in service'
    elif i % 2 == 0:
        cue = 'out of service'
    else:
        cue = 'under repair'
    return status, cue


def numbers(seed, i, status):
    d = digest(seed, i)
    kind = i % 8
    co = int.from_bytes(d[0:2], 'big') % 3800 + 12
    rt = int.from_bytes(d[2:4], 'big') % 3800 + 12
    mt = int.from_bytes(d[4:6], 'big') % 24000 + 900
    ms = int.from_bytes(d[6:8], 'big') % (mt + 1)
    if status == 'all_in_service':
        et = int.from_bytes(d[8:10], 'big') % 24 + 1
        ei = et
    elif status == 'none_in_service':
        et = int.from_bytes(d[8:10], 'big') % 24 + 1
        ei = 0
    else:
        et = int.from_bytes(d[8:10], 'big') % 22 + 2
        ei = int.from_bytes(d[10:12], 'big') % (et - 1) + 1
    if kind == 0:
        co = 0
    elif kind == 1:
        rt = 0
    elif kind == 2:
        ms = 0
    elif kind == 3:
        ms = mt
    elif kind == 4:
        if rt <= co:
            rt = co + 1 + int.from_bytes(d[12:14], 'big') % 500
    elif kind == 5:
        co = d[14] % 20
        rt = d[15] % 20
    elif kind == 6:
        extra = digest(seed, 10000 + i)
        mt = 100000 + int.from_bytes(extra[0:3], 'big') % 400000
        ms = int.from_bytes(extra[3:6], 'big') % (mt + 1)
    else:
        rt = co
    if i % 10 == 1 and status == 'some_out_of_service':
        et = 2
        ei = 1
    if i % 10 == 2 and status == 'none_in_service':
        et = 1
        ei = 0
    if i % 10 == 3 and status == 'all_in_service':
        et = 1
        ei = 1
    commas = d[16] % 2 == 0 or kind == 6
    return co, rt, mt, ms, et, ei, commas


def condition(i, cue, status):
    phrase = cue
    if status == 'all_in_service' and i % 2 == 0:
        phrase = 'every item in service; card also says ' + cue
    frames = [
        'Condition copied from the hang tags: ' + phrase + '.',
        'The replacement condition reads ' + phrase + '.',
        'Status logged on the jacket: ' + phrase + '.',
        'I entered the condition as ' + phrase + '.',
        'Condition box: ' + phrase + '.',
        'Printer condition line: ' + phrase + '.',
        'We wrote the condition as ' + phrase + '.',
        'And the condition, I marked it ' + phrase + '.',
        'Noted the condition as ' + phrase + '.',
        'Condition reconcile: ' + phrase + '.',
    ]
    return frames[i % 10]


def layout_text(i, name, co, rt, mt, ms, et, ei, cond, note):
    slot = i % 10
    if slot == 0:
        lines = [
            name,
            'Night packet for ' + name + '. The technician compiled the book-drop slips, the catalog print, and the gear tags, then filed the page so the standing record stays maintained.',
            'A damp newspaper was set aside and was not added to any tally.',
            'Circulation was taken from the desk tape. Staff posted ' + co + ' checkouts after the self-check journal was included. The slot posted ' + rt + ' returns once the carts were emptied.',
            'Materials came from the catalog print and a floor walk. The print showed ' + mt + ' as the materials total. The walk showed ' + ms + ' on shelf after the trucks were parked.',
            'Equipment came from the tag drawer. The drawer showed ' + et + ' as the equipment total. The usable tags showed ' + ei + ' in service.',
            cond,
            note,
            'The packet keeps the records for circulation, materials, and equipment maintained in one file.',
        ]
    elif slot == 1:
        lines = [
            name,
            'Memorandum for ' + name + '. Please maintain the standing record by pulling the smudged equipment leaf and inserting this recount. The pencil marks were not copied forward. This page was compiled from a fresh walk.',
            'Equipment was recounted from hang tags. The walk counted ' + et + ' as the equipment total and counted ' + ei + ' in service.',
            cond,
            'Materials were checked next, because some trucks had been left in the aisle. The catalog counted ' + mt + ' as the materials total. The aisle count counted ' + ms + ' on shelf.',
            'Circulation was taken from the tape still in the drawer. The tape counted ' + co + ' checkouts and counted ' + rt + ' returns.',
            note,
            'Compiled figures above replace the smudged leaf so the records for circulation, materials, and equipment remain maintained together.',
        ]
    elif slot == 2:
        lines = [
            name,
            'To the records clerk, from the evening technician, about ' + name + '.',
            'Please file this before morning. I compiled the three counts after close so the shared jacket stays maintained. The drop was jammed and the damp paper was set aside.',
            'Shelf work came first. I logged ' + ms + ' on shelf during the walk, and I logged ' + mt + ' as the materials total from the catalog extract.',
            'Circulation was second. I logged ' + rt + ' returns from the slot and logged ' + co + ' checkouts from the desk tape.',
            'Gear was last. I logged ' + ei + ' in service and logged ' + et + ' as the equipment total.',
            cond,
            note,
        ]
    elif slot == 3:
        lines = [
            name,
            'Outgoing note for the opener at ' + name + '. I maintained the record through the evening and compiled the final figures onto this sheet so the opener does not rebuild them.',
            'The slot was busy. I entered ' + rt + ' returns before I entered ' + co + ' checkouts from the tape.',
            'The gear page was already messy. I entered ' + ei + ' in service and entered ' + et + ' as the equipment total.',
            cond,
            'Shelves were walked after a class left. I entered ' + ms + ' on shelf and entered ' + mt + ' as the materials total.',
            note,
            'Leave this sheet in the jacket that holds the records for circulation, materials, and equipment.',
        ]
    elif slot == 4:
        lines = [
            name,
            'Closing checklist for ' + name + ', used to compile the page for tonight and maintain the binder.',
            '[x] Desk tape. Result copied ' + co + ' checkouts.',
            '[x] Slot tally. Result copied ' + rt + ' returns.',
            '[x] Catalog extract. Result copied ' + mt + ' as the materials total.',
            '[x] Floor walk. Result copied ' + ms + ' on shelf.',
            '[x] Tag drawer. Result copied ' + et + ' as the equipment total.',
            '[x] Usable tags. Result copied ' + ei + ' in service.',
            '[x] ' + cond,
            note,
            'The ticks are the circulation, materials, and equipment compile. Filing the sheet maintains the records.',
        ]
    elif slot == 5:
        lines = [
            name,
            'Printer export for ' + name + '. The ribbon jammed halfway down the page. I compiled the wrapped lines back into order below, and this copy is what will maintain the binder. The torn half was blank.',
            'usable gear tallied ' + ei + ' in service',
            'full gear list tallied ' + et + ' as the equipment total',
            'desk tape tallied ' + co + ' checkouts',
            'floor tallied ' + ms + ' on shelf',
            'slot tallied ' + rt + ' returns',
            'catalog tallied ' + mt + ' as the materials total',
            cond,
            note,
            'Nothing was retyped except the line breaks. The records for circulation, materials, and equipment are all on this sheet.',
        ]
    elif slot == 6:
        lines = [
            name,
            'Dual signoff for ' + name + '. One person compiled the counts and the other checked them against the maintained binder. Where the two disagreed, the tape won and the losing pencil was erased.',
            'Shelf line. We wrote ' + ms + ' on shelf.',
            'Gear line. We wrote ' + et + ' as the equipment total.',
            'Desk line. We wrote ' + co + ' checkouts.',
            'Usable line. We wrote ' + ei + ' in service.',
            'Catalog line. We wrote ' + mt + ' as the materials total.',
            'Slot line. We wrote ' + rt + ' returns.',
            cond,
            'Signed in the binder by the evening pair.',
            note,
            'The signoff is the compiled record for circulation, materials, and equipment.',
        ]
    elif slot == 7:
        lines = [
            name,
            'Transcription of the closing memo for ' + name + '. This compile is for the maintained record, spoken while the lights were still half on. Skip the side comment about the sticky lock.',
            'Slot: I marked ' + rt + ' returns from the bin.',
            'Materials: I marked ' + mt + ' as the materials total.',
            'Gear patrons can use: I marked ' + ei + ' in service.',
            'Desk tape: I marked ' + co + ' checkouts.',
            'Full gear list: I marked ' + et + ' as the equipment total.',
            'Shelves: I marked ' + ms + ' on shelf.',
            cond,
            note,
            'End of memo. Type this into the records for circulation, materials, and equipment.',
        ]
    elif slot == 8:
        lines = [
            name,
            'Packet cover for ' + name + '. Several slips are clipped under this sheet. I compiled them in the order clipped and will maintain the binder by discarding the loose duplicates tomorrow. Those duplicates were blank and are not repeated here.',
            'Slip A, gear room. Noted ' + et + ' as the equipment total.',
            cond,
            'Slip B, public desk. Noted ' + co + ' checkouts on the tape and noted ' + ms + ' on shelf from the walk between questions.',
            'Slip C, back room. Noted ' + rt + ' returns in the slot count, noted ' + ei + ' in service on the usable tags, and noted ' + mt + ' as the materials total from the catalog print.',
            note,
        ]
    else:
        lines = [
            name,
            'Reconciliation for ' + name + '. The prior sheet was pulled, its figures were not brought forward, and the compile for tonight was written in its place so the record stays maintained. A coffee ring stained the corner and covered no figure.',
            'Catalog reconcile. Listed ' + mt + ' as the materials total.',
            'Usable gear reconcile. Listed ' + ei + ' in service.',
            'Slot reconcile. Listed ' + rt + ' returns.',
            'Full gear reconcile. Listed ' + et + ' as the equipment total.',
            'Desk reconcile. Listed ' + co + ' checkouts.',
            'Shelf reconcile. Listed ' + ms + ' on shelf.',
            cond,
            note,
            'This reconciliation is the compile that the records for circulation, materials, and equipment will keep.',
        ]
    return '\n'.join(lines)


def build_row(seed, i):
    status, cue = status_cue(i)
    co, rt, mt, ms, et, ei, commas = numbers(seed, i, status)
    shift = digest(seed, 50000)[0]
    name = NAMES[(shift + i) % len(NAMES)]
    text = layout_text(
        i,
        name,
        show(co, commas),
        show(rt, commas),
        show(mt, commas),
        show(ms, commas),
        show(et, commas),
        show(ei, commas),
        condition(i, cue, status),
        aside(i),
    )
    return {
        'id': 'v-617-' + str(i).zfill(2),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'library_name': name,
            'circulation_checkouts': co,
            'circulation_returns': rt,
            'materials_total': mt,
            'materials_on_shelf': ms,
            'equipment_total': et,
            'equipment_in_service': ei,
            'equipment_status': status,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build_row(args.seed, i), ensure_ascii=False, separators=(',', ':')))


if __name__ == '__main__':
    main()
