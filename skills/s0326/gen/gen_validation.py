#!/usr/bin/env python3
# Blind validation cases for clinical data-management productivity and quality monitoring.

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 326
NL = chr(10)

STUDIES = [
    'Helios Lung',
    'Northfield Cardio',
    'Brightpath Gut',
    'Cedar Valley Joint',
    'Maple Ridge Liver',
    'Quiet Harbor Lupus',
    'Westline Skin',
    'Orchard Peak Renal',
    'Silverlane Breath',
    'Pine Hollow Nerve',
]

MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]

KINDS = [
    'clean_pass',
    'stalled',
    'exact_ceiling',
    'high_volume',
    'decimal_target',
    'zero_queries',
    'near_miss',
    'single_packet',
    'partial_prompt',
    'backlog_late',
]

PASS_CUES = ['quality review passed', 'review: pass']
FAIL_CUES = ['quality review failed', 'review: fail']

PASS_NOTES = [
    'The reviewer found the worksheets internally consistent and left no defect memo.',
    'Page headers, visit labels, and units agreed on the pages that were pulled.',
    'The worksheet sample was internally consistent across screening and follow-up.',
    'No defect memo was attached to the worksheets in this cycle.',
    'Cross-checks of visit labels and units showed an internally consistent set.',
    'The pulled pages agreed on headers, visits, and units.',
    'Worksheet review closed with an internally consistent sample.',
    'The independent reader left the worksheets free of a defect memo.',
    'Visit labels and laboratory units were internally consistent on review.',
    'The worksheet sample held together across the listed visits.',
]

FAIL_NOTES = [
    'The reviewer found a miscoded visit label and filed a defect memo.',
    'A miscoded visit label was written up in a defect memo.',
    'The worksheet sample carried a miscoded visit label.',
    'A defect memo cites a miscoded visit label on the pulled pages.',
    'Visit coding on the sample did not hold together and a defect memo was filed.',
    'The independent reader wrote a defect memo for a miscoded visit label.',
    'One pulled page showed a miscoded visit label and the defect memo is in the packet.',
    'The defect memo names a miscoded visit label from the worksheet sample.',
    'Worksheet review turned up a miscoded visit label.',
    'A defect memo accompanies the packet because a visit label was miscoded.',
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def fmt_int(n):
    sign = '-' if n < 0 else ''
    return sign + str(abs(n))


def fmt_pct(value, as_words):
    if isinstance(value, float):
        shown = format(value, '.1f')
    else:
        shown = str(int(value))
    if as_words:
        return shown + ' percent'
    return shown + '%'


def make_id(i):
    suffix = 's326-' + format(i, '02d')
    if len(suffix) > 40:
        suffix = format(i, 'x')[-40:]
    return 'v-' + suffix


def filing_line(i):
    colors = [
        'manila', 'blue', 'green', 'gray', 'tan',
        'ivory', 'navy', 'olive', 'rust', 'slate',
    ]
    places = [
        'Riverside file room',
        'Harbor file room',
        'Lakeside file room',
        'Union file room',
        'Market file room',
        'Summit file room',
        'Prairie file room',
        'Canyon file room',
        'Meadow file room',
        'Bridge file room',
    ]
    tabs = [
        'intake', 'cleaning', 'coding', 'queries', 'locks',
        'archive', 'safety', 'labs', 'visits', 'closeout',
    ]
    cabinets = [
        'north', 'south', 'east', 'west', 'upper',
        'lower', 'inner', 'outer', 'front', 'rear',
    ]
    return (
        'Records clerk: place the ' + colors[i % 10]
        + ' jacket in the ' + places[(i // 10) % 10]
        + ' under the ' + tabs[(i // 100) % 10]
        + ' tab of the ' + cabinets[(i // 1000) % 10]
        + ' cabinet.'
    )


def pick_extra(h, forbidden):
    sites = 4 + (h[12] % 9)
    staff = 2 + (h[13] % 5)
    blocked = set(forbidden)
    while sites in blocked:
        sites += 1
    blocked.add(sites)
    while staff in blocked:
        staff += 1
    return sites, staff


def counts_for(kind, h):
    if kind == 'clean_pass':
        items_total = 12 + h[0] % 70
        items_completed = items_total
        items_on_time = items_total
        target = [90, 95, 98, 100][h[1] % 4]
        qmax = 3 + h[2] % 25
        qopen = h[3] % qmax
    elif kind == 'stalled':
        items_total = 4 + h[0] % 25
        items_completed = 0
        items_on_time = 0
        target = [80, 85, 90, 95][h[1] % 4]
        qmax = h[2] % 12
        qopen = qmax + 1 + (h[3] % 9)
    elif kind == 'exact_ceiling':
        items_total = 6 + h[0] % 45
        items_completed = 1 + (h[1] % items_total)
        items_on_time = items_completed
        target = 100
        qmax = h[2] % 18
        qopen = qmax
    elif kind == 'high_volume':
        items_total = 1800 + int.from_bytes(h[0:2], 'big') % 6000
        span = items_total - 2
        items_completed = 1 + int.from_bytes(h[2:4], 'big') % span
        cap = max(1, items_completed // 4)
        items_on_time = int.from_bytes(h[4:6], 'big') % cap
        target = [90, 95, 97][h[6] % 3]
        qmax = 8 + h[7] % 30
        qopen = qmax + 15 + (h[8] % 40)
    elif kind == 'decimal_target':
        items_total = 9 + h[0] % 40
        items_completed = 2 + h[1] % (items_total - 1)
        items_on_time = h[2] % (items_completed + 1)
        target = [87.5, 92.5, 97.5][h[3] % 3]
        qmax = 2 + h[4] % 20
        qopen = h[5] % (qmax + 6)
    elif kind == 'zero_queries':
        items_total = 8 + h[0] % 30
        items_completed = 1 + h[1] % items_total
        items_on_time = h[2] % (items_completed + 1)
        target = [75, 85, 90][h[3] % 3]
        qmax = 0
        qopen = 0
    elif kind == 'near_miss':
        items_total = 20 + h[0] % 50
        items_completed = items_total - (h[1] % 3)
        if items_completed < 2:
            items_completed = items_total
        items_on_time = items_completed - 1
        target = 99.5
        qmax = 4 + h[2] % 10
        qopen = h[3] % (qmax + 1)
    elif kind == 'single_packet':
        items_total = 1
        items_completed = 1 if h[0] % 2 == 0 else 0
        items_on_time = 0 if items_completed == 0 else (h[1] % 2)
        target = [80, 100, 90][h[2] % 3]
        qmax = 1 + h[3] % 8
        qopen = h[4] % (qmax + 3)
    elif kind == 'partial_prompt':
        items_total = 16 + h[0] % 40
        room = max(1, items_total // 3)
        items_completed = 1 + h[1] % room
        items_on_time = items_completed
        target = 75
        qmax = 5 + h[2] % 15
        qopen = h[3] % qmax
    elif kind == 'backlog_late':
        items_total = 30 + h[0] % 70
        items_completed = items_total
        items_on_time = h[1] % max(1, items_total // 5)
        target = 92.5
        qmax = 6 + h[2] % 12
        qopen = qmax + 1
    else:
        raise ValueError(kind)
    return {
        'items_total': items_total,
        'items_completed': items_completed,
        'items_on_time': items_on_time,
        'on_time_target_pct': target,
        'queries_open': qopen,
        'queries_target_max': qmax,
    }


def unpack(p):
    return (
        p['study'],
        p['month'],
        p['t'],
        p['c'],
        p['o'],
        p['q'],
        p['m'],
        p['pct'],
        p['cue'],
        p['note'],
        p['filing'],
        p['sites'],
        p['staff'],
    )


def layout_email(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'CENTRAL DATA MANAGEMENT DESK',
        'Weekly source note for the cleaning cycle',
        '',
        'Protocol name in the header: ' + study,
        'Reporting month: ' + month,
        'Preparer: Morgan Ellison, Riverside office',
        '',
        'The lead data manager keeps this note as the weekly source packet for the cleaning cycle. The desk uses it to monitor work productivity on the queue and to monitor quality of the worksheets, and to ensure compliance with standard operating procedures. Figures below are copied from the work-item register, the query log, and the procedure card. This note does not score the cycle.',
        '',
        'Work-item register',
        'The register lists ' + t + ' data-management work items for the cycle.',
        'Status markings show ' + c + ' items completed.',
        'Among those completed rows, ' + o + ' items were finished on or before the due date.',
        '',
        'Timeliness procedure',
        'The standard operating procedure sets the on-time completion target at ' + pct + '.',
        '',
        'Query aging procedure',
        'Still open on the query log: ' + q + '.',
        'That procedure caps open queries at ' + m + '.',
        '',
        'Coverage aside from the work queue',
        'Sites active in the cycle: ' + sites + '.',
        'Data managers rostered at the Riverside office: ' + staff + '.',
        '',
        'Worksheet read',
        note,
        'Quality-review line: ' + cue,
        '',
        'Packets behind the register, described only:',
        'screening-visit reconciliation',
        'adverse-event coding',
        'laboratory unit checks',
        'concomitant-medication dictionary review',
        '',
        filing,
    ]
    return NL.join(lines)


def layout_work_orders(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'WORK ORDER CLOSEOUT PACKET',
        'Data-management operations, Harbor clinic network',
        'Preparer: Riley Cho',
        'Reporting month: ' + month,
        '',
        'Operations uses this closeout packet to monitor quality of the delivered cleaning work and to monitor productivity of the work orders, so the lead can ensure compliance with standard operating procedures. Each figure sits in the schedule cell the vendor returned. Narrative lines name the work and do not add a second tally.',
        '',
        'Quality section',
        note,
        'Quality-review line: ' + cue,
        '',
        'Open-query schedule',
        'Open queries carried on this packet: ' + q,
        'Maximum open queries written into the standard operating procedure: ' + m,
        '',
        'Timeliness schedule',
        'On-time completion target printed on the procedure card: ' + pct,
        'Completed items that met the due date: ' + o,
        'Items whose status is marked completed: ' + c,
        'Work items listed on the attached register: ' + t,
        '',
        'Header block',
        'Study or protocol: ' + study,
        '',
        'Other headcount on the packet, not part of the work-item register',
        'Clinic sites named on the cover: ' + sites,
        'Coordinators signing the closeout: ' + staff,
        '',
        'Work orders named in the packet:',
        'entry of screening forms',
        'query letters sent back to sites',
        'external laboratory reconciliation',
        '',
        filing,
    ]
    return NL.join(lines)


def layout_minutes(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'DATA REVIEW HUDDLE MINUTES',
        'Chair: Avery Lang',
        'Room: Cedar conference room',
        'Reporting month: ' + month,
        '',
        'The huddle met to monitor work productivity or quality and to ensure compliance with standard operating procedures. The chair read from the live queue and from the procedure manual. Clinical operations and central data management attended. No separate score sheet was signed in the room.',
        '',
        'Study named on the agenda: ' + study,
        '',
        'Quality outcome read into the minutes',
        note,
        'Quality-review line: ' + cue,
        '',
        'The chair then read the timeliness standard from the procedure manual: ' + pct + '.',
        'The procedure manual states the open-query maximum as ' + m + '.',
        'The query report brought into the room showed ' + q + ' open queries.',
        '',
        'Productivity tally taken off the queue board',
        'Work items on the board: ' + t,
        'Finished on or before the due date: ' + o,
        'Marked completed: ' + c,
        '',
        'People and sites in the room, recorded apart from the queue tally',
        'Sites represented at the huddle: ' + sites,
        'Data managers present: ' + staff,
        '',
        'Follow-up recorded in words only: keep the coding queue moving, continue site follow-up, and bring the same packet to the next huddle.',
        '',
        filing,
    ]
    return NL.join(lines)


def layout_vendor(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'VENDOR ACTIVITY LOG',
        'External data-coordination desk',
        'Preparer: Cameron Brooks',
        'Reporting month: ' + month,
        '',
        'This monthly activity log is the exhibit internal data management uses to monitor productivity of outsourced work items and to monitor quality of the query backlog, so compliance with standard operating procedures can be checked. Quantities below come from the vendor schedule. Service lines are descriptions, not an added count.',
        '',
        'Activity schedule',
        'Listed work items: ' + t,
        'Finished on or before the due date: ' + o,
        'Marked completed: ' + c,
        '',
        'Protocol printed on the log header: ' + study,
        '',
        'Query schedule',
        'Open queries returned with the log: ' + q,
        '',
        'Quality section',
        note,
        'Quality-review line: ' + cue,
        '',
        'Procedure references on the facing page',
        'On-time completion target: ' + pct,
        'Open-query maximum: ' + m,
        '',
        'Context counts that are not work items',
        'Sites sending data to the vendor: ' + sites,
        'Vendor analysts rostered to this protocol: ' + staff,
        '',
        'Service lines:',
        'form receipt and imaging',
        'edit-check programming support',
        'query letter dispatch',
        '',
        filing,
    ]
    return NL.join(lines)


def layout_handover(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'NIGHT-SHIFT HANDOVER',
        'Data-management operations',
        'Outgoing lead: Drew Patel',
        'Reporting month: ' + month,
        '',
        'The outgoing shift leaves this handover so the day crew can monitor quality of the open work and monitor productivity against the standard operating procedures. Counts were read off the boards at handover. The narrative note at the bottom does not change those counts.',
        '',
        'Query board at handover shows ' + q + ' open queries.',
        note,
        'Quality-review line: ' + cue,
        '',
        'Protocol still in the header slot: ' + study,
        'The shift shows ' + c + ' items marked completed.',
        'The full work-item list holds ' + t + ' items.',
        'Of the completed items, ' + o + ' were on or before the due date.',
        '',
        'Procedure card left on the desk',
        'Open-query maximum: ' + m,
        'On-time completion target: ' + pct,
        '',
        'Staffing note, separate from the work-item list',
        'Sites still on the night board: ' + sites,
        'Data managers on the night rota: ' + staff,
        '',
        'Narrative for the incoming lead: corrected laboratory ranges are still owed. That remark is not a further tally.',
        '',
        filing,
    ]
    return NL.join(lines)


def layout_binder(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'QUALITY ASSURANCE INSPECTION BINDER',
        'Section: data-management work review',
        'Inspector pack prepared by Jordan Hale',
        'Reporting month: ' + month,
        '',
        'Inspectors use this binder to monitor work productivity and to monitor quality while they ensure compliance with standard operating procedures. Procedure excerpts are copied into the front pocket. The productivity leaf is the register summary for the inspection window.',
        '',
        'Procedure excerpts',
        'On-time completion target: ' + pct,
        'Maximum open queries: ' + m,
        '',
        'Binder spine label: ' + study,
        '',
        'Reviewer endorsement',
        note,
        'Quality-review line: ' + cue,
        '',
        'Productivity leaf',
        'On-time completions: ' + o,
        'Open queries on the facing leaf: ' + q,
        'Work items in the listing: ' + t,
        'Completed markings: ' + c,
        '',
        'Inspection coverage, not a second work-item tally',
        'Sites in the inspection sample: ' + sites,
        'Data managers interviewed: ' + staff,
        '',
        'Sampling narrative: the inspector pulled the screening visit, the week-four visit, and the discontinuation visit. Those pulls illustrate coverage and are not an extra tally.',
        '',
        filing,
    ]
    return NL.join(lines)


def layout_board(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'METRICS BOARD EXPORT',
        'Plain-text dump from the data-management board',
        'Prepared by Quinn Adler',
        'Reporting month: ' + month,
        '',
        'The board is the live display the data-management lead monitors for work productivity and for quality signals used to ensure compliance with standard operating procedures. The export below freezes one reading. Filter labels for coding, labs, and visits were on screen and do not restate the figures.',
        '',
        'Completed markings frozen on the board: ' + c,
        'Work items listed on the board: ' + t,
        'Items finished on or before the due date: ' + o,
        'Open queries frozen on the board: ' + q,
        '',
        'Footer strip taken from the procedure manual',
        'On-time completion target: ' + pct,
        note,
        'Quality-review line: ' + cue,
        'Protocol filter: ' + study,
        'Open-query maximum: ' + m,
        '',
        'Separate roster widgets on the same board',
        'Sites in the protocol filter: ' + sites,
        'Data managers signed in during the reading: ' + staff,
        '',
        'Filters that were visible and are not counted here: coding queue, laboratory queue, and visit-tracking queue.',
        '',
        filing,
    ]
    return NL.join(lines)


def layout_memo(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'INTERNAL MEMORANDUM',
        'To: Study operations',
        'From: Skyler Ramos, Data Management',
        'Reporting month: ' + month,
        '',
        'Subject: Source packet used to monitor productivity and quality under the standard operating procedures',
        '',
        'Retain this memorandum with the procedure manual. The desk monitors work productivity from the register and monitors quality from the query log and the worksheet review, in order to ensure compliance with standard operating procedures. Cells below were copied from those systems for the month named above.',
        '',
        'Open-query maximum stated by the procedure: ' + m,
        'On-time completion target stated by the procedure: ' + pct,
        'Open queries copied from the clinical query log: ' + q,
        note,
        'Quality-review line: ' + cue,
        '',
        'The memorandum header carries the protocol ' + study + '.',
        'Due-date performance from the work register shows ' + o + ' items finished on or before the due date.',
        'The register lists ' + t + ' work items.',
        'Completed status was marked on ' + c + ' items.',
        '',
        'Roster kept with the memorandum, apart from the register',
        'Sites covered by the packet: ' + sites,
        'Data managers assigned: ' + staff,
        '',
        'Distribution is data management, clinical operations, and the independent reviewer. The annex holds the form inventory, the coding conventions, and the laboratory-range notes.',
        '',
        filing,
    ]
    return NL.join(lines)


def layout_desk(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'SERVICE DESK ROLLUP',
        'Data-management request channel',
        'Compiled by Rowan Blake',
        'Reporting month: ' + month,
        '',
        'This rollup is the weekly operational record. The channel owner uses it to monitor work productivity on tickets and to monitor quality, and to ensure compliance with standard operating procedures. Ticket titles at the foot are examples of the work, not additional figures.',
        '',
        'Protocol on the tickets in this batch: ' + study,
        'Open data queries still carried by the batch: ' + q,
        'Tickets marked completed: ' + c,
        note,
        'Quality-review line: ' + cue,
        'Work items opened in the cycle: ' + t,
        'On-time completion target from the procedure: ' + pct,
        'Tickets finished on or before the due date: ' + o,
        'Procedure maximum for open queries: ' + m,
        '',
        'Channel roster, not a ticket tally',
        'Sites writing in during the month: ' + sites,
        'Data managers covering the channel: ' + staff,
        '',
        'Sample ticket titles:',
        'missing visit date at screening',
        'laboratory unit mismatch on chemistry',
        'concomitant medication spelling',
        '',
        filing,
    ]
    return NL.join(lines)


def layout_visit(p):
    study, month, t, c, o, q, m, pct, cue, note, filing, sites, staff = unpack(p)
    lines = [
        'ON-SITE MONITORING REPORT',
        'Data-management section',
        'Author: Parker Nguyen',
        'Reporting month: ' + month,
        '',
        'During the visit the monitor reviewed how the site and the central desk handle the work queue. This section is the record used to monitor work productivity and to monitor quality against the standard operating procedures. Pharmacy accountability and consent versions were reviewed in another section and are not counted here.',
        '',
        'Field notes from the work-register review',
        'Items finished on or before the due date: ' + o,
        'Work items listed for the visit window: ' + t,
        note,
        'Quality-review line: ' + cue,
        'The standard operating procedure maximum for open queries: ' + m,
        'Protocol confirmed on the consent log: ' + study,
        'On-time completion target read from the procedure binder: ' + pct,
        'Items marked completed in the site file: ' + c,
        'Open queries observed in the query workbook: ' + q,
        '',
        'Visit staffing, recorded apart from the register',
        'Sites visited in the window: ' + sites,
        'Data managers who walked the monitor through the queue: ' + staff,
        '',
        filing,
    ]
    return NL.join(lines)


LAYOUTS = [
    layout_email,
    layout_work_orders,
    layout_minutes,
    layout_vendor,
    layout_handover,
    layout_binder,
    layout_board,
    layout_memo,
    layout_desk,
    layout_visit,
]


def build_rows(seed, n):
    if n < 0:
        n = 0
    shift = digest(seed, 99991)[0] % len(STUDIES)
    hashes = []
    statuses = []
    for i in range(n):
        h = digest(seed, i)
        hashes.append(h)
        if h[9] % 2 == 0:
            statuses.append('compliant')
        else:
            statuses.append('non_compliant')
    if n >= 2 and len(set(statuses)) < 2:
        if statuses[0] == 'compliant':
            statuses[0] = 'non_compliant'
        else:
            statuses[0] = 'compliant'
    rows = []
    for i in range(n):
        h = hashes[i]
        kind = KINDS[i % len(KINDS)]
        raw = counts_for(kind, h)
        status = statuses[i]
        cue_i = (i + h[10]) % 2
        if status == 'compliant':
            cue = PASS_CUES[cue_i]
            note = PASS_NOTES[i % len(PASS_NOTES)]
        else:
            cue = FAIL_CUES[cue_i]
            note = FAIL_NOTES[i % len(FAIL_NOTES)]
        target = raw['on_time_target_pct']
        study = STUDIES[(i + shift) % len(STUDIES)]
        facts = {
            'study': study,
            'items_total': raw['items_total'],
            'items_completed': raw['items_completed'],
            'items_on_time': raw['items_on_time'],
            'on_time_target_pct': target,
            'queries_open': raw['queries_open'],
            'queries_target_max': raw['queries_target_max'],
            'quality_status': status,
        }
        forbidden = {
            facts['items_total'],
            facts['items_completed'],
            facts['items_on_time'],
            facts['queries_open'],
            facts['queries_target_max'],
            int(target),
        }
        sites, staff = pick_extra(h, forbidden)
        payload = {
            'study': study,
            'month': MONTHS[h[21] % 12],
            't': fmt_int(facts['items_total']),
            'c': fmt_int(facts['items_completed']),
            'o': fmt_int(facts['items_on_time']),
            'q': fmt_int(facts['queries_open']),
            'm': fmt_int(facts['queries_target_max']),
            'pct': fmt_pct(target, as_words=((i + h[14]) % 2 == 1)),
            'cue': cue,
            'note': note,
            'filing': filing_line(i),
            'sites': fmt_int(sites),
            'staff': fmt_int(staff),
        }
        text = LAYOUTS[i % len(LAYOUTS)](payload) + NL
        rows.append({
            'id': make_id(i),
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
