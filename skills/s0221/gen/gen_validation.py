#!/usr/bin/env python3
'''Blind validation cases for preparing detailed reports on audit findings.'''

import argparse
import hashlib
import json
import sys

NL = chr(10)

CAUSES = [
    'training',
    'system',
    'policy_gap',
    'oversight',
    'override',
    'none_noted',
]
RESPONSES = ['agreed', 'partially_agreed', 'disagreed', 'no_response']

CAUSE_CUES = {
    'training': ['staff were not trained', 'training gap'],
    'system': ['system does not enforce', 'system allows'],
    'policy_gap': ['no written procedure', 'policy does not address'],
    'oversight': ['no supervisory review', 'reviewer did not sign off'],
    'override': ['management override', 'bypassed by a manager'],
    'none_noted': ['no cause applicable'],
}

RESPONSE_CUES = {
    'agreed': ['management agrees', 'concurs with the finding'],
    'partially_agreed': ['management partially agrees', 'agrees in part'],
    'disagreed': ['management disagrees', 'does not concur'],
    'no_response': ['no response received', 'response outstanding'],
}

ENTITIES = [
    'Redcliff Paper Co',
    'Northline Freight Ltd',
    'Calder Machinery Inc',
    'Westbrook Clinics PC',
    'Ironvale Mining Co',
    'Sable Birch Ltd',
    'Marrow Textile Co',
    'Dunwick Foods Ltd',
    'Kepler Glass Inc',
    'Ostler Transit Co',
    'Brightwater Utilities Ltd',
    'Fenn Holt Co',
    'Quarry Lane Mills Inc',
    'Harrow Seed Co',
    'Linden Mutual Ltd',
    'Pellam Hardware Inc',
]

PERIOD_DATES = {
    'Year ended 31 December 2025': [
        '2026-02-11', '2026-03-06', '2026-01-29', '2026-04-16',
    ],
    'Year ended 30 June 2025': [
        '2025-08-14', '2025-09-02', '2025-07-24', '2025-08-29',
    ],
    'Year ended 30 September 2025': [
        '2025-11-13', '2025-12-04', '2025-10-30', '2026-01-15',
    ],
    'Year ended 31 March 2026': [
        '2026-05-07', '2026-06-18', '2026-04-22', '2026-05-28',
    ],
    'Year ended 28 February 2026': [
        '2026-04-09', '2026-05-01', '2026-03-19', '2026-04-27',
    ],
    'Six months ended 30 June 2025': [
        '2025-08-08', '2025-07-31', '2025-09-12', '2025-08-21',
    ],
    'Six months ended 31 December 2025': [
        '2026-02-05', '2026-03-11', '2026-01-22', '2026-02-26',
    ],
    'Nine months ended 30 September 2025': [
        '2025-11-06', '2025-12-18', '2025-10-23', '2026-01-08',
    ],
    'Quarter ended 31 March 2026': [
        '2026-04-15', '2026-05-06', '2026-04-30', '2026-05-20',
    ],
    'Quarter ended 30 September 2025': [
        '2025-10-16', '2025-11-07', '2025-10-29', '2025-11-19',
    ],
    'Three months ended 31 March 2025': [
        '2025-04-18', '2025-05-09', '2025-04-25', '2025-05-14',
    ],
    'Eight months ended 31 August 2025': [
        '2025-10-02', '2025-09-26', '2025-10-21', '2025-11-04',
    ],
}

PERIODS = list(PERIOD_DATES.keys())

TESTS = [
    (
        'AP-14',
        'Accounts Payable',
        'Invoices released for payment before the receiver was posted',
        'Invoices held until the receiver was posted',
        'Payables Manual section E requires a posted receiver before payment',
    ),
    (
        'PR-22',
        'Payroll',
        'Former employees stayed active on the wage master',
        'Former employees were removed from the wage master',
        'Payroll Standard section H requires deactivation before the next pay date',
    ),
    (
        'IT-18',
        'Access Control',
        'Dormant accounts remained enabled past the review window',
        'Dormant accounts were disabled inside the review window',
        'Access Standard section C requires disabling dormant accounts after review',
    ),
    (
        'CR-11',
        'Cash Receipts',
        'Store deposits reached the bank after the cutoff',
        'Store deposits reached the bank by the cutoff',
        'Treasury Rule section B requires deposit of store collections in the same week',
    ),
    (
        'JE-09',
        'General Ledger',
        'Manual journals posted with a single preparer',
        'Manual journals posted with a second preparer',
        'Close Checklist section A requires a second preparer on every manual journal',
    ),
    (
        'FA-16',
        'Fixed Assets',
        'Asset disposals recorded without an approval form',
        'Asset disposals recorded with an approval form',
        'Capital Policy section F requires an approval form before a disposal is recorded',
    ),
    (
        'IN-07',
        'Inventory',
        'Cycle counts left unadjusted in the perpetual ledger',
        'Cycle counts were adjusted in the perpetual ledger',
        'Inventory Guide section D requires posting count adjustments before the month closes',
    ),
    (
        'RV-21',
        'Revenue',
        'Shipments billed without a signed delivery ticket',
        'Shipments billed against a signed delivery ticket',
        'Revenue Procedure section I requires a signed delivery ticket before billing',
    ),
    (
        'AR-12',
        'Accounts Receivable',
        'Credit memos issued without a second approval',
        'Credit memos issued with a second approval',
        'Credit Policy section C requires second approval on every credit memo',
    ),
    (
        'BK-05',
        'Bank Reconciliations',
        'Reconciling items older than the policy window stayed open',
        'Reconciling items were cleared inside the policy window',
        'Treasury Manual section G requires clearing reconciling items before the next close',
    ),
    (
        'VM-19',
        'Vendor Master',
        'New vendors added without a completed setup form',
        'New vendors added with a completed setup form',
        'Vendor Standard section B requires a completed setup form before activation',
    ),
    (
        'PC-08',
        'Petty Cash',
        'Petty cash vouchers reimbursed without receipts',
        'Petty cash vouchers reimbursed with receipts',
        'Cash Policy section E requires receipts for every petty cash voucher',
    ),
    (
        'TX-04',
        'Tax',
        'Sales tax codes left blank on customer invoices',
        'Sales tax codes were completed on customer invoices',
        'Tax Procedure section H requires a tax code on every customer invoice',
    ),
    (
        'CP-27',
        'Capital Projects',
        'Project change orders started without a budget revision',
        'Project change orders started after a budget revision',
        'Project Policy section D requires a budget revision before a change order starts',
    ),
    (
        'IC-31',
        'Intercompany',
        'Intercompany balances confirmed without supporting statements',
        'Intercompany balances confirmed with supporting statements',
        'Consolidation Memo section C requires supporting statements for each intercompany balance',
    ),
    (
        'GR-02',
        'Grants',
        'Grant draws submitted without the activity report',
        'Grant draws submitted with the activity report',
        'Grant Rule section F requires an activity report with each draw',
    ),
]

CITIES = [
    'Millford',
    'Brant Crossing',
    'Low Ridge',
    'East Wick',
    'Port Ellison',
    'Gray Landing',
    'Stone Ferry',
    'High Orchard',
    'Cedar Halt',
    'Red Mesa',
    'Fairwick',
    'Dunnsport',
]

PREPARERS = [
    'Lee Brennan',
    'Mina Cho',
    'Seth Adler',
    'Pilar Nunez',
    'Rafi Iqbal',
    'Dana Ferris',
    'Aiko Okada',
    'Theo Berg',
    'Nia Shah',
    'Kurt Vogel',
    'Eden Marsh',
    'Quinn Hale',
]

ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
EXHIBITS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
COUNTS = [3, 8, 4, 5, 6, 7, 4, 5, 6, 3]


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def randint(self, lo, hi):
        span = hi - lo + 1
        digest = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self.n += 1
        value = int.from_bytes(digest, 'big')
        return lo + (value % span)


def shuffled(bag, seq):
    items = list(seq)
    index = len(items) - 1
    while index > 0:
        swap = bag.randint(0, index)
        items[index], items[swap] = items[swap], items[index]
        index -= 1
    return items


def money(n):
    return '$' + str(int(n))


def header_lines(style):
    if style == 0:
        return [
            'Workpaper memorandum',
            'Keldridge Howe file copy kept in the {city} room under binder {binder}, exhibit {exhibit}.',
            '{prep} prepared the section and {reader} read it.',
            'Partner asked that a detailed report of the audit findings be prepared from this binder, one point at a time.',
            'The attribute sheet was prepared from the source register and footed to the trial balance before the deviations were called.',
            'Amounts in this memorandum are US dollars.',
            'The client named on the spine is {entity} and the name is not shortened anywhere in the file.',
            'Books covered by the testwork are {period} and no other months were mixed into the register.',
            'The release stamp on the index reads {date}.',
            'On the planning worksheet the amount set for the financial statements as a whole is {mat} and that figure was not changed after interim.',
        ]
    if style == 1:
        return [
            'Message from the senior',
            'To the engagement manager, from {prep}, copied to {reader}.',
            'File mark {binder}, exhibit {exhibit}, held in {city}.',
            'Please prepare the detailed report of audit findings from the notes below before the closing meeting.',
            'Amounts in this message are US dollars.',
            'I stamped the file on {date} once the sheets were complete.',
            'The client on this job is {entity}.',
            'We tested the books for {period}.',
            'I left the planning figure for the statements taken together at {mat} on the worksheet and I did not round it again.',
            'The register was footed before any voucher was pulled, and the tickets are clipped behind the message.',
        ]
    if style == 2:
        return [
            'Minutes of the closing meeting',
            'Session for {entity}, notes taken by {prep} and read back by {reader}.',
            'Room used in {city}, binder {binder}, exhibit {exhibit}.',
            'These minutes support preparation of the detailed report on audit findings and are not that report.',
            'Amounts discussed below are US dollars.',
            'The packet was marked ready on {date}.',
            'The accounts discussed are those for {period}.',
            'The chair reminded the room that the statements taken as a whole use {mat} from the planning sheet.',
            'The points were walked in the order listed below and no sheet was skipped.',
        ]
    if style == 3:
        return [
            'Transmittal to the file',
            'Pipe schedule pasted from the testing log follows the cover.',
            'Binder {binder} exhibit {exhibit} in the {city} cabinet, preparer {prep}, reader {reader}.',
            'Use the log and the notes under it to prepare the detailed report on audit findings.',
            'Amounts in the schedule are US dollars.',
            'Period printed on the log cover is {period}.',
            'Client printed on the log cover is {entity}.',
            'Planning amount for the statements taken as a whole is {mat}.',
            'Date the log was locked is {date}.',
            'Columns below are reference, cycle, items examined, items missed, selection amount, difference amount, and register amount.',
        ]
    if style == 4:
        return [
            'Field diary of the engagement',
            'Day notes by {prep}, checked by {reader}, {city} desk, binder {binder}, exhibit {exhibit}.',
            'These diary entries are the basis for preparing the detailed report on audit findings.',
            'Amounts in this diary are US dollars.',
            'Threshold used for the statements taken as a whole is {mat}.',
            'Pages tested belong to {period}.',
            'Name on the diary cover is {entity}.',
            'The diary was closed on {date}.',
            'Each entry below is one attribute test and the tickets are in the same order.',
        ]
    if style == 5:
        return [
            'Prepared-by-client bundle',
            'Cover sheet typed by the controller and ticked by {prep}, second tick by {reader}.',
            'Stored in {city}, binder {binder}, exhibit {exhibit}.',
            'This bundle supports preparation of the detailed report on audit findings.',
            'Amounts in this bundle are US dollars.',
            'Client name typed on the cover is {entity}.',
            'Figure the planning sheet holds for the statements as a whole is {mat}.',
            'Date the bundle was accepted into the file is {date}.',
            'Caption on the population tab is {period}.',
            'The rows below follow the order of the tabs.',
        ]
    if style == 6:
        return [
            'Engagement quality notes',
            'Read performed by {reader} on the section prepared by {prep}.',
            'Location {city}, binder {binder}, exhibit {exhibit}.',
            'These notes are the source for preparing the detailed report on audit findings.',
            'Amounts in these notes are US dollars.',
            'Period re-performed against is {period}.',
            'Date on the approval box is {date}.',
            'Figure for the statements as a whole that was accepted is {mat}.',
            'Client legal name on the engagement cover is {entity}.',
            'Points below are in the order of the attribute file.',
        ]
    if style == 7:
        return [
            'Index of schedules in the current file',
            'Index clerk {prep}, reviewer {reader}, cabinet in {city}, binder {binder}, exhibit {exhibit}.',
            'These schedules are the support for preparing the detailed report on audit findings.',
            'Amounts on these schedules are US dollars.',
            'Lock date on the index is {date}.',
            'Heading of the population schedule is {period}.',
            'Legal name on the lead schedule is {entity}.',
            'Cross-cast of the planning line for the statements as a whole is {mat}.',
            'Each schedule block below is one attribute test.',
        ]
    if style == 8:
        return [
            'Dictation for the findings file',
            'Voice of {prep}, typed by {reader}, {city} recording, binder {binder}, exhibit {exhibit}.',
            'This transcription is the source for preparing the detailed report on audit findings.',
            'Amounts spoken below are US dollars.',
            'The file being dictated is for {entity}.',
            'The dictation date is {date}.',
            'The threshold for the statements as a whole that should be cited is {mat}.',
            'The books described here are {period}.',
            'The tests follow in file order.',
        ]
    return [
        'Scope memo followed by the exception appendix',
        'Drafted by {prep} and cleared by {reader} in {city}, binder {binder}, exhibit {exhibit}.',
        'This memo and appendix are the source for preparing the detailed report on audit findings, which is still to be written.',
        'Amounts in this appendix are US dollars.',
        'Scope of the testwork is {period}.',
        'Amount carried from the planning sheet for the statements as a whole is {mat}.',
        'Memo date is {date}.',
        'The appendix that follows belongs to {entity}.',
        'Tests are listed in appendix order and each one has its own block.',
    ]


def finding_template(style):
    if style == 0:
        return (
            'Reference {ref} covers {area}. '
            'The register that was footed shows {pv}. '
            'Items pulled for the attribute test were {ss}. '
            'Those items add to {sv}. '
            'Items that missed the attribute were {ex}. '
            'Dollars attached to the misses are {ea}. '
            'What the test showed was {cond}. '
            'The rule held beside it was {crit}. '
            'Reason wording in the interview log is {cause}. '
            'Client wording in the reply log is {resp}. '
            'Tickets for this attribute are clipped to the back of the sheet.'
        )
    if style == 1:
        return (
            'In {area} the sheet records {cond}. '
            'Policy language quoted there is {crit}. '
            'Reason wording carried up is {cause}. '
            'The test is keyed under {ref}. '
            'Count of items opened was {ss}. '
            'Count of items that failed was {ex}. '
            'Sum of the opened items was {sv}. '
            'Sum of the failed items was {ea}. '
            'Footed register for that cycle was {pv}. '
            'Client wording carried up is {resp}. '
            'No replacement item was pulled after the first pass.'
        )
    if style == 2:
        return (
            'The reply read into the minutes was {resp}. '
            'The reason read into the minutes was {cause}. '
            'Members heard that {cond}. '
            'The standard read aloud was {crit}. '
            'This point sat in {area} under {ref}. '
            'Misses reported in the room were {ex}. '
            'Items the team opened were {ss}. '
            'Dollar difference reported was {ea}. '
            'Dollar selection reported was {sv}. '
            'Dollar register reported was {pv}. '
            'Nobody added a point after the chair moved on.'
        )
    if style == 3:
        return (
            '{ref} | {area} | {ss} | {ex} | {sv} | {ea} | {pv}'
            + NL
            + 'Note tied to {ref} for the cycle {area}. '
            + 'Description kept under the row is {cond}. '
            + 'Requirement kept under the row is {crit}. '
            + 'Reason wording under the schedule is {cause}. '
            + 'Client wording under the schedule is {resp}. '
            + 'The row was exported with the other rows and was not retyped.'
        )
    if style == 4:
        return (
            'Register footed today shows {pv}. '
            'Selection ticked today shows {sv}. '
            'Difference measured today shows {ea}. '
            'Misses counted today were {ex}. '
            'Items opened today were {ss}. '
            'Code used today is {ref} for {area}. '
            'Standard copied today is {crit}. '
            'Result written today is {cond}. '
            'Reason wording in the diary is {cause}. '
            'Client wording in the diary is {resp}. '
            'This entry was written before leaving the client site.'
        )
    if style == 5:
        return (
            'Tab label {area} with code {ref}. '
            'The controller footed the tab to {pv}. '
            'The controller listed the selection at {sv}. '
            'The controller listed the count of lines at {ss}. '
            'Tick on failed lines is {ex}. '
            'Tick on the difference is {ea}. '
            'Exception language on the tab is {cond}. '
            'Policy language on the tab is {crit}. '
            'Reason wording on the client sheet is {cause}. '
            'Client wording on the client sheet is {resp}. '
            'The tab matches the binder index.'
        )
    if style == 6:
        return (
            'Reply reread was {resp}. '
            'Reason wording in the review note is {cause}. '
            'The test was found at {ref} inside {area}. '
            'Standard re-performed to is {crit}. '
            'Result re-performed is {cond}. '
            'Recount of items opened is {ss}. '
            'Recount of misses is {ex}. '
            'Recount of the register is {pv}. '
            'Recount of the selection is {sv}. '
            'Recount of the difference is {ea}. '
            'No open question remained on the arithmetic of this sheet.'
        )
    if style == 7:
        return (
            'Schedule mark {ref} shows items examined {ss} and items missed {ex}. '
            'Cycle name on the schedule is {area}. '
            'Result sentence on the schedule is {cond}. '
            'Selection amount on the schedule is {sv}. '
            'Register amount on the schedule is {pv}. '
            'Difference amount on the schedule is {ea}. '
            'Rule sentence on the schedule is {crit}. '
            'Reason wording in the margin is {cause}. '
            'Client wording in the margin is {resp}. '
            'The schedule matches the index by reference.'
        )
    if style == 8:
        return (
            'Next test is {area}, code {ref}. '
            'Items looked at were {ss}. '
            'Those items were worth {sv}. '
            'They came out of a register of {pv}. '
            'Bad items on the tape were {ex}. '
            'Dollars off on the tape were {ea}. '
            'The result said aloud is {cond}. '
            'The rule said aloud is {crit}. '
            'Reason wording on the tape is {cause}. '
            'Client wording on the tape is {resp}. '
            'The tape pauses after this test.'
        )
    return (
        'Population block shows {pv} for code {ref}. '
        'Difference block shows {ea}. '
        'Miss block shows {ex}. '
        'Selection block shows {sv}. '
        'Count block shows {ss}. '
        'Cycle block names {area}. '
        'Reason wording in the appendix is {cause}. '
        'Client wording in the appendix is {resp}. '
        'Rule block quotes {crit}. '
        'Result block quotes {cond}. '
        'This block was copied from the appendix and not rewritten.'
    )


FOOTERS = [
    'End of the workpaper memorandum. The legal letter is filed in a different section.',
    'End of the message from the senior. The paper copy will be brought to the review.',
    'The meeting adjourned after the last point. No other test was added in the room.',
    'End of the transmittal. The pipe schedule is the full log for this section.',
    'End of the field diary. Later days are filed in a different section.',
    'End of the prepared-by-client bundle. Open items sit on a separate list that is not part of these tests.',
    'End of the engagement quality notes. No further comment was left on this section.',
    'End of the schedule index. Cross references to the permanent file are on the front cover only.',
    'End of the dictation. The recording stops after the last test.',
    'End of the scope memo and of the exception appendix.',
]


def finding_text(style, finding):
    return finding_template(style).format(
        ref=finding['control_ref'],
        area=finding['area'],
        cond=finding['condition'],
        crit=finding['criteria'],
        cause=finding['cause_cue'],
        resp=finding['response_cue'],
        ss=str(int(finding['sample_size'])),
        ex=str(int(finding['exceptions'])),
        sv=money(finding['sample_value']),
        ea=money(finding['error_amount']),
        pv=money(finding['population_value']),
    )


def render(doc):
    header = NL.join(header_lines(doc['layout'])).format(
        entity=doc['entity'],
        period=doc['audit_period'],
        date=doc['report_date'],
        mat=money(doc['materiality']),
        prep=doc['preparer'],
        reader=doc['reader'],
        city=doc['city'],
        binder=doc['binder'],
        exhibit=doc['exhibit'],
    )
    parts = [header]
    for finding in doc['findings']:
        parts.append(finding_text(doc['layout'], finding))
    parts.append(FOOTERS[doc['layout']])
    return NL.join(parts)


def balance(finding):
    if finding['sample_size'] < 1:
        finding['sample_size'] = 1
    if finding['sample_value'] < 1:
        finding['sample_value'] = 1
    if finding['population_value'] < finding['sample_value']:
        finding['population_value'] = finding['sample_value']
    if finding['cause'] == 'none_noted':
        finding['exceptions'] = 0
        finding['error_amount'] = 0
        finding['condition'] = finding['ok']
        finding['cause_cue'] = CAUSE_CUES['none_noted'][0]
    else:
        if finding['exceptions'] < 1:
            finding['exceptions'] = 1
        if finding['exceptions'] > finding['sample_size']:
            finding['exceptions'] = finding['sample_size']
        if finding['error_amount'] < 1:
            finding['error_amount'] = 1
        if finding['error_amount'] > finding['sample_value']:
            finding['error_amount'] = finding['sample_value']
        finding['condition'] = finding['bad']
        if finding['cause_cue'] not in CAUSE_CUES[finding['cause']]:
            finding['cause_cue'] = CAUSE_CUES[finding['cause']][0]
    if finding['response_cue'] not in RESPONSE_CUES[finding['management_response']]:
        finding['response_cue'] = RESPONSE_CUES[finding['management_response']][0]


def first_bad(findings):
    for finding in findings:
        if finding['cause'] != 'none_noted':
            return finding
    finding = findings[-1]
    finding['cause'] = 'oversight'
    finding['cause_cue'] = 'no supervisory review'
    finding['exceptions'] = 1
    finding['error_amount'] = 1
    finding['condition'] = finding['bad']
    return finding


def apply_edges(slot, doc):
    findings = doc['findings']
    if slot == 1:
        picked = first_bad(findings)
        picked['exceptions'] = picked['sample_size']
        picked['error_amount'] = picked['sample_value']
    elif slot == 2:
        picked = first_bad(findings)
        picked['exceptions'] = picked['sample_size']
        picked['error_amount'] = max(1, picked['sample_value'] // 10)
    elif slot == 3:
        picked = first_bad(findings)
        picked['sample_size'] = 1
        picked['exceptions'] = 1
    elif slot == 4:
        findings[0]['population_value'] = findings[0]['sample_value']
    elif slot == 5:
        picked = first_bad(findings)
        picked['error_amount'] = 1
        picked['population_value'] = picked['sample_value'] * 80
    elif slot == 7:
        picked = first_bad(findings)
        if picked['sample_size'] < 40:
            picked['sample_size'] = 40
        picked['exceptions'] = 1
    elif slot == 8:
        picked = first_bad(findings)
        if picked['sample_value'] <= doc['materiality']:
            picked['sample_value'] = doc['materiality'] + 5000
        if picked['population_value'] < picked['sample_value']:
            picked['population_value'] = picked['sample_value'] * 3
        picked['error_amount'] = doc['materiality']
    for finding in findings:
        balance(finding)


def public_finding(finding):
    return {
        'control_ref': finding['control_ref'],
        'area': finding['area'],
        'condition': finding['condition'],
        'criteria': finding['criteria'],
        'cause': finding['cause'],
        'sample_size': int(finding['sample_size']),
        'exceptions': int(finding['exceptions']),
        'sample_value': int(finding['sample_value']),
        'error_amount': int(finding['error_amount']),
        'population_value': int(finding['population_value']),
        'management_response': finding['management_response'],
    }


def build(seed, per_task):
    bag = Bag(seed)
    entities = shuffled(bag, ENTITIES)
    layouts = shuffled(bag, list(range(10)))
    cause_shift = bag.randint(0, 5)
    response_shift = bag.randint(0, 3)
    rows = []
    cursor = 0
    for i in range(per_task):
        slot = i % 10
        period = PERIODS[bag.randint(0, len(PERIODS) - 1)]
        report_date = PERIOD_DATES[period][bag.randint(0, 3)]
        prep_index = bag.randint(0, len(PREPARERS) - 1)
        reader_index = bag.randint(0, len(PREPARERS) - 1)
        if reader_index == prep_index:
            reader_index = (reader_index + 1) % len(PREPARERS)
        city = CITIES[bag.randint(0, len(CITIES) - 1)]
        binder = ''
        for _unused in range(4):
            binder += ALPHABET[bag.randint(0, len(ALPHABET) - 1)]
        if slot == 9:
            materiality = bag.randint(120, 860) * 100 + bag.randint(13, 87)
        elif slot == 0:
            materiality = bag.randint(5, 18) * 1000
        else:
            materiality = bag.randint(20, 350) * 1000
        tests = shuffled(bag, TESTS)
        findings = []
        count = COUNTS[slot]
        for j in range(count):
            ref, area, bad, ok, crit = tests[j]
            sample_size = bag.randint(12, 75)
            sample_value = bag.randint(15, 2500) * 100
            population_value = sample_value * bag.randint(3, 20)
            exceptions = bag.randint(1, sample_size)
            error_amount = sample_value * bag.randint(1, 40) // 100
            if error_amount < 1:
                error_amount = 1
            if error_amount > sample_value:
                error_amount = sample_value
            cause = CAUSES[(cursor + cause_shift) % 6]
            response = RESPONSES[(cursor + response_shift) % 4]
            if cause == 'none_noted':
                exceptions = 0
                error_amount = 0
                condition = ok
                cause_cue = CAUSE_CUES['none_noted'][0]
            else:
                condition = bad
                cause_cue = CAUSE_CUES[cause][(cursor // 6) % 2]
            response_cue = RESPONSE_CUES[response][(cursor // 4) % 2]
            findings.append({
                'control_ref': ref,
                'area': area,
                'condition': condition,
                'criteria': crit,
                'cause': cause,
                'sample_size': sample_size,
                'exceptions': exceptions,
                'sample_value': sample_value,
                'error_amount': error_amount,
                'population_value': population_value,
                'management_response': response,
                'cause_cue': cause_cue,
                'response_cue': response_cue,
                'ok': ok,
                'bad': bad,
            })
            cursor += 1
        doc = {
            'entity': entities[i % len(entities)],
            'audit_period': period,
            'report_date': report_date,
            'materiality': materiality,
            'findings': findings,
            'layout': layouts[i % 10],
            'preparer': PREPARERS[prep_index],
            'reader': PREPARERS[reader_index],
            'city': city,
            'binder': binder,
            'exhibit': EXHIBITS[i % 26],
        }
        apply_edges(slot, doc)
        text = render(doc)
        rows.append({
            'id': 'v-221-' + f'{i:02d}',
            'sample_no': 221,
            'input': text,
            'facts': {
                'entity': doc['entity'],
                'audit_period': doc['audit_period'],
                'report_date': doc['report_date'],
                'materiality': int(doc['materiality']),
                'findings': [public_finding(finding) for finding in doc['findings']],
            },
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True, separators=(',', ':')) + NL)


if __name__ == '__main__':
    main()
